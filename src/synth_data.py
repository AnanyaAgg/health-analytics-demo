"""
Synthetic health data generator for the PUBLIC demo dashboard.

Everything here is fabricated with fixed random seeds — no real person's data.
It reproduces the *shape* and *patterns* of the private project (4 years of
wearable metrics + a 14-day CGM report) so the visualisations look realistic.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# Same metric registry as the real dashboard
METRICS = {
    "resting_hr":       {"label": "Resting heart rate", "unit": "bpm",   "higher_is_better": False},
    "steps":            {"label": "Steps",              "unit": "steps", "higher_is_better": True},
    "active_calories":  {"label": "Active calories",    "unit": "kcal",  "higher_is_better": True},
    "distance":         {"label": "Distance",           "unit": "km",    "higher_is_better": True},
    "sleep_hours":      {"label": "Sleep duration",     "unit": "hours", "higher_is_better": True},
    "sleep_efficiency": {"label": "Sleep efficiency",   "unit": "%",     "higher_is_better": True},
    "deep_sleep_hours": {"label": "Deep sleep",         "unit": "hours", "higher_is_better": True},
    "rem_sleep_hours":  {"label": "REM sleep",          "unit": "hours", "higher_is_better": True},
}

# Plausible per-type record counts for the Overview (fabricated, not sensitive)
TYPE_COUNTS = {
    "blood-glucose": 7800, "activity": 5200, "food": 4600, "habit": 4400,
    "sleep": 3000, "zonescore": 2800, "daily": 2250, "weightprediction": 1000,
    "nutrition": 960, "workout": 480, "measurement": 97, "drill": 69,
    "summary": 69, "weight": 2,
}


# ---- Synthetic 4-year daily metrics ---------------------------------------
def build_daily_metrics() -> pd.DataFrame:
    rng = np.random.default_rng(42)
    days = pd.date_range("2022-05-30", "2026-05-01", freq="D")
    n = len(days)
    yrs = np.arange(n) / 365.0
    doy = days.dayofyear.values
    season = np.sin(2 * np.pi * (doy - 80) / 365)   # +1 ≈ summer, −1 ≈ winter
    dow = days.dayofweek.values                      # 0=Mon … 6=Sun

    # Resting HR: gently improving (falling) over 4 years, mild summer bump
    resting_hr = 56 - 1.3 * yrs + 1.4 * season + rng.normal(0, 2.0, n)

    # Steps: seasonal (more when warm), slight long-term rise, lower on Sundays
    steps = (9000 + 2600 * season + 450 * yrs
             - 1500 * (dow == 6) + rng.normal(0, 2200, n))
    steps = np.clip(steps, 1500, 32000)

    active_calories = steps * 0.05 + 300 + rng.normal(0, 120, n)
    distance = steps / 1350 + rng.normal(0, 0.7, n)

    sleep_hours = 7.1 + 0.35 * np.sin(2 * np.pi * (doy - 15) / 365) \
        - 0.3 * (dow == 4) + rng.normal(0, 0.7, n)          # shorter Fri nights
    sleep_hours = np.clip(sleep_hours, 3.5, 10.5)

    sleep_efficiency = np.clip(89 + 2 * season + rng.normal(0, 3.5, n), 65, 100)
    deep_sleep_hours = np.clip(sleep_hours * 0.19 + rng.normal(0, 0.2, n), 0.2, None)
    rem_sleep_hours = np.clip(sleep_hours * 0.22 + rng.normal(0, 0.25, n), 0.2, None)

    df = pd.DataFrame({
        "day": days,
        "resting_hr": resting_hr.round(0),
        "steps": steps.round(0),
        "active_calories": active_calories.round(0),
        "distance": distance.round(2),
        "sleep_hours": sleep_hours.round(2),
        "sleep_efficiency": sleep_efficiency.round(0),
        "deep_sleep_hours": deep_sleep_hours.round(2),
        "rem_sleep_hours": rem_sleep_hours.round(2),
    })

    # Realistic missingness: wearable didn't capture every day/metric
    def punch_holes(col, frac):
        mask = rng.random(n) < frac
        df.loc[mask, col] = np.nan

    punch_holes("resting_hr", 0.18)
    for c in ["sleep_hours", "sleep_efficiency", "deep_sleep_hours", "rem_sleep_hours"]:
        punch_holes(c, 0.12)
    punch_holes("steps", 0.04)
    return df


def dataset_summary(dm: pd.DataFrame) -> dict:
    return {
        "total_records": sum(TYPE_COUNTS.values()),
        "type_counts": dict(sorted(TYPE_COUNTS.items(), key=lambda x: -x[1])),
        "date_min": dm["day"].min(),
        "date_max": dm["day"].max(),
    }


# ---- Synthetic 14-day CGM (glucose) report --------------------------------
def load_cgm() -> dict:
    rng = np.random.default_rng(7)
    dates = pd.date_range("2026-06-01", periods=14, freq="D")

    # Diurnal curve (2-hourly): overnight low, dawn rise, lunch & dinner peaks
    hours = list(range(0, 24, 2))
    shape = {0: 118, 2: 114, 4: 116, 6: 124, 8: 138, 10: 128,
             12: 134, 14: 149, 16: 140, 18: 133, 20: 142, 22: 126}
    diurnal = [{"hour": h, "avg": shape[h] + int(rng.normal(0, 1.5))} for h in hours]

    daily_avg = np.clip(132 + rng.normal(0, 7, 14), 115, 160).round(0)
    scans = np.clip(rng.normal(40, 35, 14), 0, 200).round(0).astype(int)
    daily = [{"date": d.strftime("%Y-%m-%d"), "avg": int(a), "scans": int(s)}
             for d, a, s in zip(dates, daily_avg, scans)]

    avg_glucose = int(round(daily_avg.mean()))
    gmi = round(3.31 + 0.02392 * avg_glucose, 1)   # standard GMI formula

    return {
        "_provenance": "100% synthetic demo data — not a real person.",
        "patient": "Sample patient",
        "device": "FreeStyle Libre 3 (simulated)",
        "period": {"start": "2026-06-01", "end": "2026-06-14", "days": 14},
        "targets": {"low": 70, "high": 180},
        "summary": {
            "avg_glucose": avg_glucose,
            "gmi_pct": gmi,
            "cv_pct": 19.4,
            "time_cgm_active_pct": 88,
            "avg_scans_per_day": int(scans.mean()),
            "low_glucose_events": 1,
        },
        "time_in_range": {
            "Very Low (<54)": 0, "Low (54-69)": 1, "Target (70-180)": 89,
            "High (181-250)": 9, "Very High (>250)": 1,
        },
        "daily": daily,
        "diurnal": diurnal,
        "daily_df": pd.DataFrame(daily).assign(date=lambda d: pd.to_datetime(d["date"])),
        "diurnal_df": pd.DataFrame(diurnal),
    }
