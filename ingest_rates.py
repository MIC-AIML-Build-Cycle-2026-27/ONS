import csv
import os
from datetime import date
from pathlib import Path
import psycopg2
from dotenv import load_dotenv


# Load DB credentials from .env in D:\ONS_Role5\ONS\.env
ENV_PATH = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=ENV_PATH)


def get_db_connection():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "ons_db"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD"),
    )


def create_rates_table(conn):
    create_sql = """
    CREATE TABLE IF NOT EXISTS spot_rates (
        id SERIAL PRIMARY KEY,
        route_id VARCHAR(50) NOT NULL,
        origin VARCHAR(100),
        destination VARCHAR(100),
        carrier VARCHAR(100) DEFAULT 'Hapag-Lloyd',
        spot_rate_usd NUMERIC(10, 2) NOT NULL,
        rate_date DATE NOT NULL DEFAULT CURRENT_DATE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (route_id, carrier, rate_date)
    );
    """
    with conn.cursor() as cur:
        cur.execute(create_sql)
    conn.commit()


def find_rates_csv():
    base_dir = Path(__file__).resolve().parent
    candidates = [
        base_dir / "data" / "rates.csv",
        base_dir.parent / "data" / "rates.csv",
    ]
    for path in candidates:
        if path.exists():
            return path
    raise FileNotFoundError("Could not find data/rates.csv")


def ingest_rates_from_csv(csv_path=None, rate_date=None, carrier="Hapag-Lloyd"):
    path = Path(csv_path) if csv_path else find_rates_csv()
    effective_date = rate_date or date.today()

    conn = get_db_connection()
    try:
        create_rates_table(conn)
        inserted_count = 0

        with path.open("r", encoding="utf-8") as f, conn.cursor() as cur:
            reader = csv.DictReader(f)
            for row in reader:
                route_id = row["route_id"].strip()
                origin = row.get("origin", "").strip()
                destination = row.get("destination", "").strip()
                spot_rate = float(row["spot_rate_usd"])
                row_carrier = row.get("carrier", carrier).strip() or carrier

                cur.execute(
                    """
                    INSERT INTO spot_rates (route_id, origin, destination, carrier, spot_rate_usd, rate_date)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (route_id, carrier, rate_date)
                    DO UPDATE SET
                        origin = EXCLUDED.origin,
                        destination = EXCLUDED.destination,
                        spot_rate_usd = EXCLUDED.spot_rate_usd;
                    """,
                    (route_id, origin, destination, row_carrier, spot_rate, effective_date),
                )
                inserted_count = inserted_count + 1

        conn.commit()
        print(f"Loaded {inserted_count} rate rows into Postgres table 'spot_rates' for {effective_date}.")
    finally:
        conn.close()


if __name__ == "__main__":
    ingest_rates_from_csv()