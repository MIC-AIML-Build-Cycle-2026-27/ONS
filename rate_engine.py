DEFAULT_MARGIN_TARGET_PCT = 10.0


def build_rate_lookup(rates):
    lookup = {}
    for rate in rates:
        lookup[rate["route_id"]] = float(rate["spot_rate_usd"])
    return lookup


def evaluate_single_quote(quote, rate_lookup, default_target_pct=DEFAULT_MARGIN_TARGET_PCT):
    route_id = quote["route_id"]
    quoted_rate = float(quote["quoted_rate_usd"])

    quote_target = quote.get("margin_target_pct")
    if quote_target is not None and quote_target != "":
        target_pct = float(quote_target)
    else:
        target_pct = float(default_target_pct)

    if route_id not in rate_lookup:
        return {
            "quote_id": quote["quote_id"],
            "route_id": route_id,
            "quoted_rate_usd": quoted_rate,
            "spot_rate_usd": None,
            "pct_change": None,
            "margin_target_pct": target_pct,
            "rate_status": "MISSING_RATE",
        }

    spot_rate = rate_lookup[route_id]
    pct_change = round(((spot_rate - quoted_rate) / quoted_rate) * 100, 2)

    if abs(pct_change) > target_pct:
        status = "STALE"
    else:
        status = "FRESH"

    return {
        "quote_id": quote["quote_id"],
        "route_id": route_id,
        "quoted_rate_usd": quoted_rate,
        "spot_rate_usd": spot_rate,
        "pct_change": pct_change,
        "margin_target_pct": target_pct,
        "rate_status": status,
    }


def evaluate_quotes(quotes, rates, default_target_pct=DEFAULT_MARGIN_TARGET_PCT):
    rate_lookup = build_rate_lookup(rates)
    results = []
    for quote in quotes:
        results.append(
            evaluate_single_quote(quote, rate_lookup, default_target_pct=default_target_pct)
        )
    return results


if __name__ == "__main__":
    from data_loader import load_quotes, load_rates

    sample_rates = load_rates()
    sample_quotes = load_quotes()
    evaluated = evaluate_quotes(sample_quotes, sample_rates)

    for item in evaluated:
        print(
            f"{item['quote_id']} | {item['route_id']} | "
            f"Quote: {item['quoted_rate_usd']} | Spot: {item['spot_rate_usd']} | "
            f"Diff: {item['pct_change']}% | Target: {item['margin_target_pct']}% | "
            f"Status: {item['rate_status']}"
        )