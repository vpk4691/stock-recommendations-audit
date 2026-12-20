import datetime as dt
from collections import Counter


def add_days(date_str: str, days: int) -> str:
    date = dt.date.fromisoformat(date_str)
    return (date + dt.timedelta(days=days)).isoformat()


def horizon_is_mature(recommendation_date: dt.date, horizon_days: int, today=None) -> bool:
    today = today or dt.date.today()
    return recommendation_date + dt.timedelta(days=horizon_days) <= today


def categorize_alpha(alpha: float) -> str:
    percentage_points = alpha * 100
    if percentage_points >= 10:
        return "Excellent"
    if percentage_points >= 2:
        return "Good"
    if percentage_points >= -2:
        return "Bad"
    return "Very Poor"


def compute_return(entry: float, exit_price: float) -> float:
    if entry == 0:
        raise ValueError("Entry price cannot be zero")
    return exit_price / entry - 1


def compute_recommendation_alpha(action: str, stock_return: float, benchmark_return: float) -> float:
    raw_alpha = stock_return - benchmark_return
    if action in {"buy", "hold"}:
        return raw_alpha
    if action == "sell":
        return -raw_alpha
    raise ValueError(f"Unsupported recommendation action: {action}")


def summarize_alphas(alphas):
    if not alphas:
        return {
            "avg_alpha": None,
            "hit_rate": None,
            "category_counts": {},
        }

    categories = [categorize_alpha(value) for value in alphas]
    return {
        "avg_alpha": sum(alphas) / len(alphas),
        "hit_rate": sum(1 for value in alphas if value > 0) / len(alphas),
        "category_counts": dict(Counter(categories)),
    }
