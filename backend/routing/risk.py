"""
Weather risk classification, load-weight rules, and route ranking logic.
"""

RISK_LEVELS = ("Low", "Moderate", "High", "Severe", "No Travel")

LOW = 0
MODERATE = 1
HIGH = 2
SEVERE = 3
NO_TRAVEL = 4


def classify_wind(wind_mph: float) -> int:
    if wind_mph >= 55:
        return NO_TRAVEL
    if wind_mph >= 45:
        return SEVERE
    if wind_mph >= 35:
        return HIGH
    if wind_mph >= 25:
        return MODERATE
    return LOW


def classify_rain(rain_in_hr: float) -> int:
    if rain_in_hr > 1.00:
        return NO_TRAVEL
    if rain_in_hr > 0.50:
        return SEVERE
    if rain_in_hr > 0.25:
        return HIGH
    if rain_in_hr >= 0.10:
        return MODERATE
    return LOW


def classify_snow(snow_in_hr: float) -> int:
    if snow_in_hr > 3.0:
        return NO_TRAVEL
    if snow_in_hr > 2.0:
        return SEVERE
    if snow_in_hr > 1.0:
        return HIGH
    if snow_in_hr >= 0.5:
        return MODERATE
    return LOW


def apply_load_rules(wind_mph: float, load_weight_lb: float) -> tuple[int, str | None]:
    """
    Apply truck load-weight rules on top of wind speed:
      - >= 55 mph -> No Travel for any load
      - 45-54 mph + > 30,000 lb -> No Travel
      - 35-44 mph + > 40,000 lb -> Severe
    """
    if wind_mph >= 55:
        return NO_TRAVEL, "Wind >= 55 mph (No Travel for any load)"
    if 45 <= wind_mph < 55 and load_weight_lb > 30000:
        return NO_TRAVEL, "Wind 45-54 mph with load > 30,000 lb (No Travel)"
    if 35 <= wind_mph < 45 and load_weight_lb > 40000:
        return SEVERE, "Wind 35-44 mph with load > 40,000 lb (Severe)"
    return LOW, None


def evaluate_checkpoint_risk(
    wind_mph: float,
    rain_in_hr: float,
    snow_in_hr: float,
    load_weight_lb: float,
) -> dict:
    """Return overall risk level, numeric score (0-4), and triggered rule details."""
    wind_risk = classify_wind(wind_mph)
    rain_risk = classify_rain(rain_in_hr)
    snow_risk = classify_snow(snow_in_hr)
    load_risk, load_reason = apply_load_rules(wind_mph, load_weight_lb)

    overall_score = max(wind_risk, rain_risk, snow_risk, load_risk)
    reasons = []
    if wind_risk > LOW:
        reasons.append(f"Wind {wind_mph:.1f} mph ({RISK_LEVELS[wind_risk]})")
    if rain_risk > LOW:
        reasons.append(f"Rain {rain_in_hr:.2f} in/hr ({RISK_LEVELS[rain_risk]})")
    if snow_risk > LOW:
        reasons.append(f"Snow {snow_in_hr:.2f} in/hr ({RISK_LEVELS[snow_risk]})")
    if load_reason and load_risk >= wind_risk:
        reasons.append(load_reason)

    return {
        "risk_score": overall_score,
        "risk_level": RISK_LEVELS[overall_score],
        "load_rule_triggered": bool(load_reason and load_risk > wind_risk),
        "reasons": reasons or ["Clear / favorable conditions"],
    }


def summarize_route_risk(checkpoints: list[dict], total_distance_miles: float, duration_minutes: float) -> dict:
    """
    Aggregate risk miles across checkpoints and compute ranking metrics.
    Each checkpoint represents the segment from its mile_marker to the next checkpoint (or end).
    """
    miles_by_level = {level: 0.0 for level in RISK_LEVELS}

    if not checkpoints:
        miles_by_level["Low"] = total_distance_miles
        avg_risk = 0.0
    else:
        weighted_score_sum = 0.0
        for idx, cp in enumerate(checkpoints):
            next_mile = (
                checkpoints[idx + 1]["mile_marker"]
                if idx + 1 < len(checkpoints)
                else total_distance_miles
            )
            seg_miles = max(0.0, next_mile - cp["mile_marker"])
            miles_by_level[cp["risk_level"]] += seg_miles
            weighted_score_sum += cp["risk_score"] * seg_miles

        avg_risk = (
            weighted_score_sum / total_distance_miles
            if total_distance_miles > 0
            else sum(cp["risk_score"] for cp in checkpoints) / len(checkpoints)
        )

    return {
        "no_travel_miles": round(miles_by_level["No Travel"], 1),
        "severe_miles": round(miles_by_level["Severe"], 1),
        "high_miles": round(miles_by_level["High"], 1),
        "moderate_miles": round(miles_by_level["Moderate"], 1),
        "low_miles": round(miles_by_level["Low"], 1),
        "avg_risk": round(avg_risk, 3),
        "duration_minutes": round(duration_minutes, 1),
        "distance_miles": round(total_distance_miles, 1),
    }


def route_rank_key(summary: dict) -> tuple:
    """
    Ranking priority:
      0. Fewest No Travel miles (safety gate)
      1. Fewest Severe miles
      2. Fewest High miles
      3. Lowest average risk
      4. Shortest travel time
    """
    return (
        summary["no_travel_miles"],
        summary["severe_miles"],
        summary["high_miles"],
        summary["avg_risk"],
        summary["duration_minutes"],
    )
