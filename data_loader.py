import csv
from pathlib import Path
from ingest_rates import get_db_connection

def load_mbls(csv_path="data/mbls.csv"):
    rows = []
    with Path(csv_path).open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rows.append({
                "mbl_id": row["mbl_id"],
                "container_no": row["container_no"],
                "destination": row["destination"],
                "cargo_summary": row["cargo_summary"],
                "total_weight_kg": float(row["total_weight_kg"]),
            })
    return rows


def load_hbls(csv_path="data/hbls.csv"):
    rows = []
    with Path(csv_path).open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rows.append({
                "hbl_id": row["hbl_id"],
                "shipper": row["shipper"],
                "cargo_desc": row["cargo_desc"],
                "weight_kg": float(row["weight_kg"]),
                "destination": row["destination"],
                "expected_mbl": row.get("expected_mbl", ""),
            })
    return rows


def load_rates(csv_path="data/rates.csv"):
    rows = []
    with Path(csv_path).open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rows.append({
                "route_id": row["route_id"],
                "origin": row["origin"],
                "destination": row["destination"],
                "spot_rate_usd": float(row["spot_rate_usd"]),
            })
    return rows


def load_quotes(csv_path="data/quotes.csv"):
    rows = []
    with Path(csv_path).open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            raw_target = row.get("margin_target_pct", "")
            target_pct = float(raw_target.strip()) if raw_target and raw_target.strip() else None
            rows.append({
                "quote_id": row["quote_id"],
                "route_id": row["route_id"],
                "quoted_rate_usd": float(row["quoted_rate_usd"]),
                "margin_target_pct": target_pct,
            })
    return rows

if __name__ == "__main__":
    print("MBLs loaded:", len(load_mbls()))
    print("HBLs loaded:", len(load_hbls()))
    print("Rates loaded:", len(load_rates()))
    print("Quotes loaded:", len(load_quotes()))




def load_rates_from_db(carrier=None):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            if carrier:
                cur.execute(
                    """
                    SELECT DISTINCT ON (route_id, carrier)
                        route_id,
                        origin,
                        destination,
                        carrier,
                        spot_rate_usd::float AS spot_rate_usd,
                        rate_date
                    FROM spot_rates
                    WHERE carrier = %s
                    ORDER BY route_id, carrier, rate_date DESC, id DESC;
                    """,
                    (carrier,),
                )
            else:
                cur.execute(
                    """
                    SELECT DISTINCT ON (route_id, carrier)
                        route_id,
                        origin,
                        destination,
                        carrier,
                        spot_rate_usd::float AS spot_rate_usd,
                        rate_date
                    FROM spot_rates
                    ORDER BY route_id, carrier, rate_date DESC, id DESC;
                    """,
                )

            columns = [desc[0] for desc in cur.description]
            rows = cur.fetchall()
            return [dict(zip(columns, row)) for row in rows]
    finally:
        conn.close()

if __name__ == "__main__":
    print("MBLs loaded:", len(load_mbls()))
    print("HBLs loaded:", len(load_hbls()))
    print("Rates loaded:", len(load_rates()))
    print("Quotes loaded:", len(load_quotes()))