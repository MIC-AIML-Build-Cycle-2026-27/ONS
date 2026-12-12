from pathlib import Path
from data_loader import load_hbls, load_mbls, load_quotes, load_rates, load_rates_from_db
from consolidation_matcher import run_consolidation_matching
from rate_engine import evaluate_quotes


def resolve_data_file(filename):
    base_dir = Path(__file__).resolve().parent
    candidates = [
        base_dir / "data" / filename,
        base_dir.parent / "data" / filename,
    ]
    for path in candidates:
        if path.exists():
            return str(path)
    return str(base_dir / "data" / filename)


def main():
    mbls = load_mbls(resolve_data_file("mbls.csv"))
    hbls = load_hbls(resolve_data_file("hbls.csv"))
    quotes = load_quotes(resolve_data_file("quotes.csv"))
    human_queue_path = resolve_data_file("human_queue.csv")

    matches = run_consolidation_matching(hbls, mbls, human_queue_path=human_queue_path)

    auto_count = sum(1 for m in matches if m["match_status"] == "AUTO_MATCH")
    review_count = sum(1 for m in matches if m["match_status"] == "HUMAN_REVIEW")
    no_match_count = sum(1 for m in matches if m["match_status"] == "NO_MATCH")

    print("=== CONSOLIDATION SUMMARY ===")
    print(f"Total HBLs: {len(matches)} | AUTO_MATCH: {auto_count} | HUMAN_REVIEW: {review_count} | NO_MATCH: {no_match_count}")
    print(f"Saved human queue to: {human_queue_path}")

    for row in matches:
        if row["match_status"] == "HUMAN_REVIEW":
            print(
                f"  [QUEUE] {row['hbl_id']} ({row['shipper']}) -> {row['best_mbl_id']} "
                f"[{row['container_no']}] score={row['confidence_score']} reason='{row['reason']}'"
            )

    try:
        rates = load_rates_from_db()
        rate_source = "PostgreSQL (spot_rates)"
    except Exception as exc:
        rates = load_rates(resolve_data_file("rates.csv"))
        rate_source = f"CSV fallback ({exc})"

    quote_results = evaluate_quotes(quotes, rates)
    stale_count = sum(1 for q in quote_results if q["rate_status"] == "STALE")
    fresh_count = sum(1 for q in quote_results if q["rate_status"] == "FRESH")
    missing_count = sum(1 for q in quote_results if q["rate_status"] == "MISSING_RATE")

    print("\n=== RATE CHECK SUMMARY ===")
    print(f"Rate source: {rate_source}")
    print(f"Total Quotes: {len(quote_results)} | STALE: {stale_count} | FRESH: {fresh_count} | MISSING_RATE: {missing_count}")

    for q in quote_results:
        print(
            f"  {q['quote_id']} ({q['route_id']}): quote={q['quoted_rate_usd']} "
            f"spot={q['spot_rate_usd']} diff={q['pct_change']}% "
            f"target={q['margin_target_pct']}% -> {q['rate_status']}"
        )


if __name__ == "__main__":
    main()