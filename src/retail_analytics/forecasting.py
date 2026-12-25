"""Revenue forecasting: moving average blended with a linear trend.

Deliberately transparent methods an analyst can explain to a store manager.
A hold-out backtest reports MAPE so the forecast is never presented
without an accuracy signal. This is not a machine-learning model and the
README says so.
"""

from __future__ import annotations


def moving_average(values: list[float], window: int = 3) -> list[float]:
    if window <= 0:
        raise ValueError("window must be positive")
    result = []
    for index in range(len(values)):
        chunk = values[max(0, index - window + 1): index + 1]
        result.append(round(sum(chunk) / len(chunk), 2))
    return result


def linear_trend(values: list[float]) -> tuple[float, float]:
    """Least-squares (slope, intercept) over x = 0..n-1."""
    n = len(values)
    if n < 2:
        return 0.0, (values[0] if values else 0.0)
    mean_x = (n - 1) / 2
    mean_y = sum(values) / n
    denominator = sum((x - mean_x) ** 2 for x in range(n))
    slope = sum((x - mean_x) * (y - mean_y) for x, y in enumerate(values)) / denominator
    return slope, mean_y - slope * mean_x


def _next_months(last_month: str, count: int) -> list[str]:
    year, month = (int(part) for part in last_month.split("-"))
    result = []
    for _ in range(count):
        month += 1
        if month > 12:
            year, month = year + 1, 1
        result.append(f"{year:04d}-{month:02d}")
    return result


def forecast_series(values: list[float], periods: int = 3, window: int = 3) -> list[float]:
    """Blend of last moving average and linear-trend projection (50/50)."""
    if not values or periods <= 0:
        return []
    slope, intercept = linear_trend(values)
    baseline = moving_average(values, window)[-1]
    forecasts = []
    for step in range(1, periods + 1):
        trend_value = intercept + slope * (len(values) - 1 + step)
        blended = 0.5 * baseline + 0.5 * trend_value
        forecasts.append(round(max(blended, 0.0), 2))
    return forecasts


def backtest_mape(values: list[float], holdout: int = 3, window: int = 3) -> float | None:
    """Mean absolute percentage error forecasting the last ``holdout`` points."""
    if len(values) <= holdout + 1:
        return None
    train, actual = values[:-holdout], values[-holdout:]
    predicted = forecast_series(train, periods=holdout, window=window)
    errors = [abs(a - p) / a for a, p in zip(actual, predicted) if a]
    return round(sum(errors) / len(errors) * 100, 2) if errors else None


def forecast_monthly_revenue(monthly_trend: list[dict], periods: int = 3) -> dict:
    values = [row["revenue_aud"] for row in monthly_trend]
    if len(values) < 2:
        return {"method": "moving-average + linear trend blend",
                "history_months": len(values), "forecast": [],
                "backtest_mape_pct": None,
                "note": "At least two months of history are needed to forecast."}
    predicted = forecast_series(values, periods=periods)
    months = _next_months(monthly_trend[-1]["month"], periods)
    return {
        "method": "3-month moving average blended 50/50 with least-squares linear trend",
        "history_months": len(values),
        "forecast": [
            {"month": month, "forecast_revenue_aud": value}
            for month, value in zip(months, predicted)
        ],
        "backtest_mape_pct": backtest_mape(values),
        "note": "Indicative only; seasonality and promotions are not modelled.",
    }
