import datetime as dt
from typing import Dict, List

CATEGORY_THRESHOLDS = [
    (0.10, "Excellent"),
    (0.02, "Good"),
    (-0.02, "Bad"),
    (float("-inf"), "Very Poor"),
]


def add_days(date_str: str, days: int) -> str:
    date = dt.datetime.strptime(date_str, "%Y-%m-%d").date()
    return (date + dt.timedelta(days=days)).strftime("%Y-%m-%d")


def categorize_alpha(alpha: float) -> str:
    for threshold, label in CATEGORY_THRESHOLDS:
        if alpha >= threshold:
            return label
    return "Very Poor"


def compute_return(entry_price: float, exit_price: float) -> float:
    return (exit_price / entry_price) - 1.0


def summarize_scores(recs: List[Dict]) -> Dict:
    alphas = [r["alpha"] for r in recs if r.get("alpha") is not None]
    if not alphas:
        return {"avg_alpha": None, "hit_rate": None, "categories": {}}

    avg_alpha = sum(alphas) / len(alphas)
    hit_rate = sum(1 for a in alphas if a > 0) / len(alphas)
    categories = {}
    for rec in recs:
        if rec.get("alpha") is None:
            continue
        categories[rec["category"]] = categories.get(rec["category"], 0) + 1

    return {
        "avg_alpha": avg_alpha,
        "hit_rate": hit_rate,
        "categories": categories,
    }
