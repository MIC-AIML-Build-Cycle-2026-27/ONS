import csv
from pathlib import Path

data_dir = Path("data")
data_dir.mkdir(exist_ok=True)

mbls = [
    {
        "mbl_id": "MBL-101",
        "container_no": "MSKU4829104",
        "destination": "Los Angeles",
        "cargo_summary": "Cotton T-Shirts and Garments",
        "total_weight_kg": 14500,
    },
    {
        "mbl_id": "MBL-102",
        "container_no": "HLXU7739201",
        "destination": "Hamburg",
        "cargo_summary": "Industrial Valves and Steel Pipes",
        "total_weight_kg": 18200,
    },
    {
        "mbl_id": "MBL-103",
        "container_no": "CMAU9012345",
        "destination": "Rotterdam",
        "cargo_summary": "Ceramic Tiles and Bathroom Fittings",
        "total_weight_kg": 21000,
    },
    {
        "mbl_id": "MBL-104",
        "container_no": "OOLU3344556",
        "destination": "New York",
        "cargo_summary": "LED Lighting Fixtures and Cables",
        "total_weight_kg": 12400,
    },
    {
        "mbl_id": "MBL-105",
        "container_no": "EGLV6655443",
        "destination": "Chennai",
        "cargo_summary": "Solar Panels and Inverter Units",
        "total_weight_kg": 16800,
    },
]

hbls = [
    # Clear auto-match cases (including minor spelling differences)
    {"hbl_id": "HBL-01", "shipper": "Tirupur Knitwear", "cargo_desc": "Cotton T-Shirt bales", "weight_kg": 1800, "destination": "Los Angeles", "expected_mbl": "MBL-101"},
    {"hbl_id": "HBL-02", "shipper": "Knitwear Tirupur", "cargo_desc": "Coton T-Shrts & Garments", "weight_kg": 2100, "destination": "Los Angeles", "expected_mbl": "MBL-101"},
    {"hbl_id": "HBL-03", "shipper": "Bavaria Mech", "cargo_desc": "Industrial Valvs & Steal Pipe", "weight_kg": 3200, "destination": "Hamburg", "expected_mbl": "MBL-102"},
    {"hbl_id": "HBL-04", "shipper": "Morbi Ceramics", "cargo_desc": "Ceramic Tils & Bath Fittings", "weight_kg": 4100, "destination": "Rotterdam", "expected_mbl": "MBL-103"},
    {"hbl_id": "HBL-05", "shipper": "BrightLite Co", "cargo_desc": "LED Light Fixtures and Cabls", "weight_kg": 1500, "destination": "New York", "expected_mbl": "MBL-104"},
    {"hbl_id": "HBL-06", "shipper": "SunGrid India", "cargo_desc": "Solar Pannels and Inverters", "weight_kg": 2900, "destination": "Chennai", "expected_mbl": "MBL-105"},
    {"hbl_id": "HBL-07", "shipper": "Apparel Hub", "cargo_desc": "Knitted Cotton Garments", "weight_kg": 1650, "destination": "Los Angeles", "expected_mbl": "MBL-101"},
    {"hbl_id": "HBL-08", "shipper": "MetalWorks Ltd", "cargo_desc": "Steel Pipe Fittings and Valves", "weight_kg": 2750, "destination": "Hamburg", "expected_mbl": "MBL-102"},

    # Tricky / ambiguous cases (similar wording, different destination, or partial overlap)
    {"hbl_id": "HBL-09", "shipper": "TileCraft", "cargo_desc": "Ceramic Tiles", "weight_kg": 2200, "destination": "Los Angeles", "expected_mbl": "REVIEW_OR_NONE"},
    {"hbl_id": "HBL-10", "shipper": "GreenPower", "cargo_desc": "Solar Panels", "weight_kg": 2400, "destination": "Hamburg", "expected_mbl": "REVIEW_OR_NONE"},
    {"hbl_id": "HBL-11", "shipper": "ValveTech", "cargo_desc": "Brass Valves", "weight_kg": 900, "destination": "Rotterdam", "expected_mbl": "REVIEW_OR_NONE"},
    {"hbl_id": "HBL-12", "shipper": "LampStudio", "cargo_desc": "Decorative Lamps", "weight_kg": 1100, "destination": "New York", "expected_mbl": "REVIEW_OR_NONE"},
    {"hbl_id": "HBL-13", "shipper": "Textile Exports", "cargo_desc": "Cotton Fabric Rolls", "weight_kg": 1950, "destination": "Chennai", "expected_mbl": "REVIEW_OR_NONE"},

    # Clearly unrelated / no-match cases
    {"hbl_id": "HBL-14", "shipper": "SpiceValley", "cargo_desc": "Whole Cardamom Sacks", "weight_kg": 1200, "destination": "Dubai", "expected_mbl": "NO_MATCH"},
    {"hbl_id": "HBL-15", "shipper": "AutoSpares Pro", "cargo_desc": "Brake Pads and Clutch Plates", "weight_kg": 1700, "destination": "Tokyo", "expected_mbl": "NO_MATCH"},
]

rates = [
    {"route_id": "RT-LA", "origin": "Chennai", "destination": "Los Angeles", "spot_rate_usd": 2420.0},
    {"route_id": "RT-HAM", "origin": "Chennai", "destination": "Hamburg", "spot_rate_usd": 1980.0},
    {"route_id": "RT-RTM", "origin": "Chennai", "destination": "Rotterdam", "spot_rate_usd": 2150.0},
    {"route_id": "RT-NYC", "origin": "Chennai", "destination": "New York", "spot_rate_usd": 2750.0},
    {"route_id": "RT-MAA", "origin": "Singapore", "destination": "Chennai", "spot_rate_usd": 950.0},
]

quotes = [
    {"quote_id": "Q-01", "route_id": "RT-LA", "quoted_rate_usd": 2000.0},   # +21.0% -> stale (>10%)
    {"quote_id": "Q-02", "route_id": "RT-HAM", "quoted_rate_usd": 1900.0},  # +4.2%  -> fresh (<=10%)
    {"quote_id": "Q-03", "route_id": "RT-RTM", "quoted_rate_usd": 1800.0},  # +19.4% -> stale (>10%)
    {"quote_id": "Q-04", "route_id": "RT-NYC", "quoted_rate_usd": 2600.0},  # +5.8%  -> fresh (<=10%)
    {"quote_id": "Q-05", "route_id": "RT-MAA", "quoted_rate_usd": 1100.0},  # -13.6% -> stale (moved >10%)
    {"quote_id": "Q-06", "route_id": "RT-LA", "quoted_rate_usd": 2250.0},   # +7.6%  -> fresh (<=10%)
]


def write_csv(filename, fieldnames, rows):
    path = data_dir / filename
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


write_csv("mbls.csv", ["mbl_id", "container_no", "destination", "cargo_summary", "total_weight_kg"], mbls)
write_csv("hbls.csv", ["hbl_id", "shipper", "cargo_desc", "weight_kg", "destination", "expected_mbl"], hbls)
write_csv("rates.csv", ["route_id", "origin", "destination", "spot_rate_usd"], rates)
write_csv("quotes.csv", ["quote_id", "route_id", "quoted_rate_usd"], quotes)

print("Created 4 CSV files in the 'data' folder successfully!")