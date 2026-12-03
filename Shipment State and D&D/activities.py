import json
import importlib
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone, date
from decimal import Decimal
from typing import Dict, List, Optional, Set
from zoneinfo import ZoneInfo
import asyncpg

try:
    activity = importlib.import_module("temporalio.activity")
except ModuleNotFoundError as exc:
    if exc.name != "temporalio":
        raise

    class _ActivityFallback:
        @staticmethod
        def defn(*, name=None):
            return lambda function: function

    activity = _ActivityFallback()

@dataclass
class MilestoneEvent:
    event_id: str
    container_id: str
    milestone: str
    occurred_at_iso: str
    carrier_scac: str
    port_unlocode: str

@dataclass
class TariffRule:
    rule_id: Optional[int]
    fee_type: str
    carrier_free_days: int
    port_buffer_days: int
    exclude_weekends: bool
    exclude_holidays: bool
    port_timezone: str
    daily_rate_tiers: List[Dict]

DEFAULT_RULES = {
    "DEMURRAGE": TariffRule(
        rule_id=None, fee_type="DEMURRAGE", carrier_free_days=4, port_buffer_days=1,
        exclude_weekends=True, exclude_holidays=True, port_timezone="UTC",
        daily_rate_tiers=[{"from_day": 1, "to_day": 4, "rate_usd": 185}, {"from_day": 5, "to_day": 999, "rate_usd": 260}]
    ),
    "DETENTION": TariffRule(
        rule_id=None, fee_type="DETENTION", carrier_free_days=5, port_buffer_days=0,
        exclude_weekends=True, exclude_holidays=True, port_timezone="UTC",
        daily_rate_tiers=[{"from_day": 1, "to_day": 4, "rate_usd": 150}, {"from_day": 5, "to_day": 999, "rate_usd": 225}]
    )
}

def parse_time(ts_string):
    #Standard UTC Timestamps
    clean_ts = ts_string.replace("Z", "+00:00")
    dt = datetime.fromisoformat(clean_ts)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt

def get_daily_rate(billable_day, tiers):
    #Shorting Tiers
    def sort_key(tier):
        return int(tier["from_day"])
        
    sorted_tiers = sorted(tiers, key=sort_key)
    
    for tier in sorted_tiers:
        if int(tier["from_day"]) <= billable_day <= int(tier["to_day"]):
            return Decimal(str(tier["rate_usd"]))
            
    #Return to highest tier if out of range
    if len(sorted_tiers) > 0:
        return Decimal(str(sorted_tiers[-1]["rate_usd"]))
    return Decimal("0.00")

def calculate_clock_dd(start_ts, end_ts, rule, is_closed, port_holidays=None):
    if port_holidays is None:
        port_holidays = set()
        
    total_free_days = rule.carrier_free_days + rule.port_buffer_days
    port_tz = ZoneInfo(rule.port_timezone)

    if start_ts is None or end_ts <= start_ts:
        status = "CLOSED" if is_closed else "NOT_STARTED"
        return {
            "fee_type": rule.fee_type,
            "status": status,
            "total_free_days": total_free_days,
            "free_days_used": 0,
            "remaining_free_days": total_free_days,
            "billable_days": 0,
            "accrued_usd": "0.00",
            "tier_breakdown": []
        }

    total_seconds = (end_ts - start_ts).total_seconds()
    total_elapsed_days = int(total_seconds // 86400)
    
    free_days_used = 0
    billable_days = 0
    accrued_usd = Decimal("0.00")
    tier_charges = {}

    for day_offset in range(total_elapsed_days):
        #Convert UTC to local time to check holidays
        current_day_utc = start_ts + timedelta(days=day_offset)
        current_day_local = current_day_utc.astimezone(port_tz)
        
        is_weekend = current_day_local.weekday() >= 5
        is_holiday = current_day_local.date() in port_holidays

        if free_days_used < total_free_days:
            #free period
            if rule.exclude_weekends and is_weekend:
                continue
            if rule.exclude_holidays and is_holiday:
                continue
            free_days_used += 1
        else:
            #Start charging money.
            billable_days += 1
            daily_rate = get_daily_rate(billable_days, rule.daily_rate_tiers)
            accrued_usd += daily_rate
            
            #track of how many days spent in each tier
            rate_key = str(daily_rate)
            if rate_key not in tier_charges:
                tier_charges[rate_key] = {"rate": rate_key, "days": 0, "total": Decimal("0.00")}
                
            tier_charges[rate_key]["days"] += 1
            tier_charges[rate_key]["total"] += daily_rate

    breakdown = []
    for rate_key in tier_charges:
        charge = tier_charges[rate_key]
        breakdown.append({
            "rate_usd": charge["rate"],
            "days": charge["days"],
            "subtotal_usd": str(charge["total"])
        })

    status = "CLOSED" if is_closed else "ACTIVE"
    return {
        "fee_type": rule.fee_type,
        "status": status,
        "total_free_days": total_free_days,
        "free_days_used": free_days_used,
        "remaining_free_days": total_free_days - free_days_used,
        "billable_days": billable_days,
        "accrued_usd": str(accrued_usd),
        "tier_breakdown": breakdown
    }

def evaluate_shipment_dd(milestones, rules, as_of, port_holidays=None):
    clearance_ts = None
    if "CLEARANCE" in milestones:
        clearance_ts = parse_time(milestones["CLEARANCE"])
        
    gate_out_ts = None
    if "GATE_OUT" in milestones:
        gate_out_ts = parse_time(milestones["GATE_OUT"])
        
    empty_return_ts = None
    if "EMPTY_RETURN" in milestones:
        empty_return_ts = parse_time(milestones["EMPTY_RETURN"])

    #Demurrage at port
    demurrage_end = gate_out_ts
    if demurrage_end is None:
        demurrage_end = as_of
        
    demurrage = calculate_clock_dd(
        start_ts=clearance_ts,
        end_ts=demurrage_end,
        rule=rules["DEMURRAGE"],
        is_closed=(gate_out_ts is not None),
        port_holidays=port_holidays
    )

    # Detention outside the port
    detention_end = empty_return_ts
    if detention_end is None:
        detention_end = as_of
        
    detention = calculate_clock_dd(
        start_ts=gate_out_ts,
        end_ts=detention_end,
        rule=rules["DETENTION"],
        is_closed=(empty_return_ts is not None),
        port_holidays=port_holidays
    )

    total_usd = Decimal(demurrage["accrued_usd"]) + Decimal(detention["accrued_usd"])
    
    #risk level logic
    risk_level = "LOW"
    for clock in [demurrage, detention]:
        if clock["status"] == "ACTIVE":
            if clock["billable_days"] > 0:
                risk_level = "CRITICAL"
            elif clock["remaining_free_days"] <= 1:
                if risk_level != "CRITICAL":
                    risk_level = "HIGH"
            elif clock["remaining_free_days"] <= 3:
                if risk_level not in ["CRITICAL", "HIGH"]:
                    risk_level = "MEDIUM"

    return {
        "evaluated_at": as_of.isoformat(),
        "risk_level": risk_level,
        "total_accrued_dd_usd": str(total_usd),
        "demurrage": demurrage,
        "detention": detention
    }

class ShipmentActivities:
    def __init__(self, db_pool):
        self.db_pool = db_pool

    async def get_rules(self, conn, carrier, port):
        query = "SELECT * FROM dd_tariff_rules WHERE carrier_scac = $1 AND port_unlocode = $2"
        rows = await conn.fetch(query, carrier, port)
        
        #default rules, overwrite if we find custom ones in the DB
        rules = dict(DEFAULT_RULES)
        for row in rows:
            tiers = row["daily_rate_tiers"]
            if isinstance(tiers, str):
                tiers = json.loads(tiers)
                
            rules[row["fee_type"]] = TariffRule(
                rule_id=row["id"],
                fee_type=row["fee_type"],
                carrier_free_days=row["carrier_free_days"],
                port_buffer_days=row["port_buffer_days"],
                exclude_weekends=row["exclude_weekends"],
                exclude_holidays=row["exclude_holidays"],
                port_timezone=row["port_timezone"],
                daily_rate_tiers=tiers
            )
        return rules

    @activity.defn(name="evaluate_dd_and_audit")
    async def evaluate_dd_and_audit(self, event: MilestoneEvent, current_milestone: str, milestones: dict) -> dict:
        event_ts = parse_time(event.occurred_at_iso)
        
        async with self.db_pool.acquire() as conn:
            async with conn.transaction():
                #Check duplicates
                dup = await conn.fetchval("SELECT audit_id FROM shipment_audit_log WHERE event_id = $1", event.event_id)
                if dup:
                    return {"status": "SKIPPED_DUPLICATE"}

                rules = await self.get_rules(conn, event.carrier_scac, event.port_unlocode)
                
                #no holidays unless explicitly queried
                port_holidays = set()
                
                dd_snapshot = evaluate_shipment_dd(milestones, rules, event_ts, port_holidays)

                #Save the current state
                upsert_query = """
                    INSERT INTO shipments (container_id, carrier_scac, port_of_discharge, current_milestone, milestones, dd_risk_level, accrued_dd_usd)
                    VALUES ($1, $2, $3, $4, $5::jsonb, $6, $7)
                    ON CONFLICT (container_id) DO UPDATE SET 
                        current_milestone = EXCLUDED.current_milestone, 
                        milestones = EXCLUDED.milestones, 
                        dd_risk_level = EXCLUDED.dd_risk_level, 
                        accrued_dd_usd = EXCLUDED.accrued_dd_usd, 
                        updated_at = NOW()
                """
                await conn.execute(
                    upsert_query,
                    event.container_id, event.carrier_scac, event.port_unlocode, 
                    current_milestone, json.dumps(milestones), dd_snapshot["risk_level"], Decimal(dd_snapshot["total_accrued_dd_usd"])
                )

                #Save the audit log
                audit_query = """
                    INSERT INTO shipment_audit_log (event_id, container_id, event_type, new_milestone, event_timestamp, dd_snapshot)
                    VALUES ($1, $2, 'MILESTONE_INGESTED', $3, $4, $5::jsonb)
                """
                await conn.execute(
                    audit_query,
                    event.event_id, event.container_id, current_milestone, event_ts, json.dumps(dd_snapshot)
                )
                
        return dd_snapshot