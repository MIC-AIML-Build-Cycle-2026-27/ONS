# ONS — Role 5: Consolidation & Rate Engine

## What This Module Does
1. **HBL-to-MBL Consolidation Matching (`consolidation_matcher.py`)**: Scores House Bills of Lading (HBLs) against Master Bills of Lading (MBLs) using fuzzy cargo description matching (`rapidfuzz`), destination check, and weight validation.
   - `>= 80`: `AUTO_MATCH`
   - `40` to `< 80`: `HUMAN_REVIEW` (written to `human_queue.csv` with a plain-English `reason`)
   - `< 40`: `NO_MATCH`
2. **Rate Ingestion & Storage (`ingest_rates.py`, `data_loader.py`)**: Loads spot rates from CSV into PostgreSQL (`ons_db` -> `spot_rates`) with a `rate_date` column to preserve rate history. `load_rates_from_db()` reads from PostgreSQL, while `load_rates()` remains available as a CSV fallback.
3. **Quote-vs-Spot Margin Check (`rate_engine.py`)**: Compares `quoted_rate_usd` against `spot_rate_usd` (`pct_change`). Uses each quote's optional `margin_target_pct` if provided, or falls back to `DEFAULT_MARGIN_TARGET_PCT` (`10.0%`). Marks moves exceeding the target threshold as `STALE` and others as `FRESH`.

## Setup & Running
1. Create a local `.env` file inside `ONS/` (do not commit `.env` to GitHub):

    DB_HOST=localhost
    DB_PORT=5432
    DB_NAME=ons_db
    DB_USER=postgres
    DB_PASSWORD=your_password_here

2. Ingest rates into PostgreSQL:

    python ingest_rates.py

3. Run consolidation and rate verification:

    python test_results.py

## Outputs & Column Schemas

### 1. `human_queue.csv` (Ambiguous HBL Matches for Human Review)
| Column | Type | Description |
| --- | --- | --- |
| `hbl_id` | string | House Bill of Lading identifier |
| `shipper` | string | Shipper name from the HBL |
| `best_mbl_id` | string | Highest-scoring candidate Master Bill of Lading ID |
| `container_no` | string | Container number of the best-matching MBL |
| `confidence_score` | float | Match confidence score (`0.0`–`100.0`) |
| `reason` | string | Why review is needed (e.g., `destination mismatch`, `weight mismatch`, `low description score`) |

### 2. PostgreSQL Table: `spot_rates` (Historical Spot Rates)
| Column | Type | Description |
| --- | --- | --- |
| `id` | serial PK | Auto-incrementing row ID |
| `route_id` | varchar | Trade lane / route identifier (e.g., `RT-NYC`) |
| `origin` | varchar | Origin port/city |
| `destination` | varchar | Destination port/city |
| `carrier` | varchar | Carrier name (e.g., `Hapag-Lloyd`) |
| `spot_rate_usd` | numeric(10, 2) | Spot rate in USD |
| `rate_date` | date | Date of the rate snapshot (keeps history over time) |
| `created_at` | timestamp | Record insertion timestamp |

### 3. Quote Evaluation Output (`evaluate_quotes` in `rate_engine.py`)
| Field | Type | Description |
| --- | --- | --- |
| `quote_id` | string | Quote identifier |
| `route_id` | string | Route identifier matched against spot rates |
| `quoted_rate_usd` | float | Quoted rate in USD |
| `spot_rate_usd` | float or null | Latest spot rate in USD (`null` if missing) |
| `pct_change` | float or null | Percentage difference between spot rate and quoted rate |
| `margin_target_pct` | float | Threshold percentage used (`margin_target_pct` from quote or default `10.0%`) |
| `rate_status` | string | `STALE`, `FRESH`, or `MISSING_RATE` |

## Optional Note: Plain PostgreSQL vs. TimescaleDB
Plain PostgreSQL (`spot_rates` with `rate_date`) handles our current dataset size and history tracking cleanly. If rate history grows into millions of time-series rows later, **TimescaleDB** can be enabled as a PostgreSQL extension (`CREATE EXTENSION IF NOT EXISTS timescaledb;`) and `spot_rates` can be converted into a hypertable partitioned on `rate_date` without rewriting application queries.