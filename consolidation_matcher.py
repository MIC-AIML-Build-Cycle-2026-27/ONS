import csv
from pathlib import Path
from rapidfuzz import fuzz
from data_loader import load_hbls, load_mbls


def evaluate_hbl_against_mbl(hbl, mbl):
    cargo_score = fuzz.token_set_ratio(
        hbl["cargo_desc"].lower(),
        mbl["cargo_summary"].lower(),
    )

    same_dest = hbl["destination"].strip().lower() == mbl["destination"].strip().lower()
    valid_weight = 0 < hbl["weight_kg"] <= mbl["total_weight_kg"]

    total_score = cargo_score
    if same_dest:
        total_score = total_score + 15
    else:
        total_score = total_score - 25

    if not valid_weight:
        total_score = total_score - 20

    if total_score > 100:
        total_score = 100
    if total_score < 0:
        total_score = 0

    # Pick a short, plain-English reason for why this match might be unsure
    if not same_dest:
        reason = "destination mismatch"
    elif not valid_weight:
        reason = "weight mismatch"
    elif cargo_score < 70:
        reason = "low description score"
    else:
        reason = "borderline match score"

    return round(total_score, 1), reason


def score_hbl_against_mbl(hbl, mbl):
    score, _ = evaluate_hbl_against_mbl(hbl, mbl)
    return score


def match_single_hbl(hbl, mbls):
    best_mbl_id = None
    best_container = None
    best_score = -1
    best_reason = ""

    for mbl in mbls:
        score, reason = evaluate_hbl_against_mbl(hbl, mbl)
        if score > best_score:
            best_score = score
            best_mbl_id = mbl["mbl_id"]
            best_container = mbl["container_no"]
            best_reason = reason

    if best_score >= 80:
        status = "AUTO_MATCH"
        review_reason = ""
    elif best_score >= 40:
        status = "HUMAN_REVIEW"
        review_reason = best_reason
    else:
        status = "NO_MATCH"
        best_mbl_id = None
        best_container = None
        review_reason = ""

    return {
        "hbl_id": hbl["hbl_id"],
        "shipper": hbl["shipper"],
        "matched_mbl_id": best_mbl_id,
        "best_mbl_id": best_mbl_id,
        "container_no": best_container,
        "confidence_score": best_score,
        "match_status": status,
        "reason": review_reason,
    }


def save_human_queue(match_results, csv_path="data/human_queue.csv"):
    path = Path(csv_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    review_rows = []
    for row in match_results:
        if row["match_status"] == "HUMAN_REVIEW":
            review_rows.append({
                "hbl_id": row["hbl_id"],
                "shipper": row["shipper"],
                "best_mbl_id": row["best_mbl_id"],
                "container_no": row["container_no"],
                "confidence_score": row["confidence_score"],
                "reason": row["reason"],
            })

    fieldnames = [
        "hbl_id",
        "shipper",
        "best_mbl_id",
        "container_no",
        "confidence_score",
        "reason",
    ]
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(review_rows)

    return review_rows


def run_consolidation_matching(hbls, mbls, human_queue_path="data/human_queue.csv"):
    results = []
    for hbl in hbls:
        results.append(match_single_hbl(hbl, mbls))

    if human_queue_path:
        save_human_queue(results, csv_path=human_queue_path)

    return results


if __name__ == "__main__":
    mbls = load_mbls()
    hbls = load_hbls()
    matches = run_consolidation_matching(hbls, mbls)

    for row in matches:
        print(
            f"{row['hbl_id']} | {row['match_status']:12s} | "
            f"MBL: {str(row['matched_mbl_id']):7s} | Score: {row['confidence_score']} | "
            f"Reason: {row['reason']}"
        )