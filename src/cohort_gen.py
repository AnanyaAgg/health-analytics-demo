"""
US-representative synthetic patient cohort generator.

Builds N fictional adults (18+) whose demographics are calibrated to US Census /
ACS distributions and whose health-condition prevalences are calibrated to CDC /
NHANES estimates, then gives each patient a year of daily wearable-style metrics.

Health is correlated with demographics on purpose (BMI and age drive resting HR,
glucose, activity) so realistic relationships — and confounding — appear.

100% synthetic. Deterministic given a seed. Imported by the app AND by the
download-builder so both produce identical data.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# =====================================================================
# US POPULATION TARGETS (approximate, adults 18+)
#   Sources cited in CONSIDERATIONS.md: US Census/ACS 2020-2022, CDC/NHANES.
# =====================================================================
SEX_DIST = {"Female": 0.51, "Male": 0.485, "Nonbinary/Other": 0.005}

AGE_BANDS = [  # (low, high, share of adults)
    (18, 24, 0.12), (25, 34, 0.18), (35, 44, 0.17), (45, 54, 0.16),
    (55, 64, 0.16), (65, 74, 0.12), (75, 90, 0.09),
]

RACE_DIST = {
    "White (non-Hispanic)": 0.59, "Hispanic/Latino": 0.19, "Black": 0.135,
    "Asian": 0.06, "American Indian/Alaska Native": 0.013, "Two+/Other": 0.012,
}

REGION_DIST = {"South": 0.385, "West": 0.239, "Midwest": 0.208, "Northeast": 0.168}
URBANICITY_DIST = {"Urban": 0.80, "Rural": 0.20}

# Health-condition prevalence targets (adults)
TARGET_OBESITY = 0.42        # BMI >= 30  (CDC/NHANES ~41.9%)
TARGET_DIABETES = 0.14       # diagnosed + undiagnosed (~14.7%)
TARGET_PREDIABETES = 0.35    # of all adults (~38%, we use a conservative 35%)
TARGET_HYPERTENSION = 0.45   # (~48% by AHA definition; we use 45%)
TARGET_SMOKING = 0.12        # current smokers (~11.5%)

DATE_START, DATE_END = "2025-01-01", "2025-12-31"   # one year of daily data

# ---- Name / contact pools (synthetic identifiers) -------------------------
FIRST_F = ["Maria", "Aisha", "Emily", "Sofia", "Grace", "Priya", "Nina", "Leah",
           "Chloe", "Fatima", "Hana", "Zoe", "Rosa", "Amara", "Yuki", "Elena"]
FIRST_M = ["James", "Mohammed", "Liam", "Diego", "Noah", "Arjun", "Omar", "Ethan",
           "Wei", "Andre", "Luis", "Kofi", "Hiro", "Marcus", "Ravi", "Sam"]
FIRST_N = ["Alex", "Jordan", "Taylor", "Sam", "Riley", "Casey", "Jamie", "Avery"]
LAST = ["Smith", "Johnson", "Garcia", "Nguyen", "Patel", "Kim", "Okafor", "Rossi",
        "Ali", "Chen", "Lopez", "Williams", "Ahmed", "Silva", "Cohen", "Ivanov",
        "Diallo", "Tanaka", "Reyes", "Brown"]
REGION_ZIP = {
    "Northeast": ["010", "021", "100", "112", "191"],
    "Midwest": ["481", "531", "553", "606", "631"],
    "South": ["302", "331", "372", "750", "770"],
    "West": ["802", "900", "941", "970", "981"],
}


def _logistic(x):
    return 1.0 / (1.0 + np.exp(-x))


def _quota(rng, dist, n):
    """Allocate exact proportional counts per category, then shuffle.

    Guarantees the cohort matches the target distribution (up to rounding),
    rather than leaving it to finite-sample randomness — cleaner to present.
    """
    keys = list(dist)
    p = np.array(list(dist.values()), dtype=float)
    p = p / p.sum()
    counts = np.floor(p * n).astype(int)
    order = np.argsort(-(p * n - counts))          # largest remainder first
    for i in range(n - counts.sum()):
        counts[order[i]] += 1
    arr = np.repeat(keys, counts)
    rng.shuffle(arr)
    return arr


# ---------------------------------------------------------------------
# 1. Patients
# ---------------------------------------------------------------------
def make_patients(n: int, seed: int = 2026) -> pd.DataFrame:
    rng = np.random.default_rng(seed)

    sex = _quota(rng, SEX_DIST, n)
    race = _quota(rng, RACE_DIST, n)
    region = _quota(rng, REGION_DIST, n)
    urbanicity = _quota(rng, URBANICITY_DIST, n)

    # Age: allocate exact band counts, then a uniform age inside each band
    band_dist = {i: b[2] for i, b in enumerate(AGE_BANDS)}
    band_idx = _quota(rng, band_dist, n).astype(int)
    age = np.array([rng.integers(AGE_BANDS[i][0], AGE_BANDS[i][1] + 1) for i in band_idx])

    # Height (cm) by sex; BMI calibrated so ~42% are obese; weight follows
    h_mean = np.where(sex == "Male", 177.0, np.where(sex == "Female", 163.5, 170.0))
    height = np.clip(rng.normal(h_mean, 7.2), 148, 202)
    bmi = np.clip(rng.normal(28.8, 6.4, n), 16, 56)       # mean/sd → ~42% ≥30
    weight = bmi * (height / 100) ** 2

    # Latent fitness (higher = fitter): mild inverse link to BMI + noise
    fitness = -0.06 * (bmi - 28.8) + rng.normal(0, 0.9, n)

    # Smoking (calibrated to ~12%), a bit higher rural / midlife
    smoke_logit = (-1.75 + 0.5 * (urbanicity == "Rural")
                   - 0.02 * np.abs(age - 45) + rng.normal(0, 0.3, n))
    smoker = rng.random(n) < _logistic(smoke_logit)

    # --- Conditions (non-glucose), calibrated to US prevalence ---
    htn_p = _logistic(-0.75 + 0.05 * (age - 40) + 0.05 * (bmi - 25) + 0.3 * smoker)
    hypertension = rng.random(n) < htn_p

    # Resting HR baseline: BMI/age up, fitness down, female slightly up
    rhr_base = np.clip(
        61 + 0.45 * (bmi - 25) + 0.08 * (age - 40) + 2 * (sex == "Female")
        + 3 * smoker - 6 * fitness + rng.normal(0, 2, n), 42, 98)

    steps_base = np.clip(
        8200 + 3000 * fitness - 230 * (bmi - 25) - 35 * (age - 40)
        + rng.normal(0, 600, n), 1500, 20000)

    sleep_base = np.clip(7.0 + 0.3 * fitness - 0.2 * (bmi >= 30)
                         - 0.15 * smoker + rng.normal(0, 0.35, n), 4.5, 9.0)
    eff_base = np.clip(89 + 2 * fitness - 3 * (bmi >= 30) + rng.normal(0, 2, n), 70, 99)

    wear = np.clip(rng.normal(0.78, 0.14, n), 0.35, 0.99)
    trend = rng.choice(["improving", "stable", "declining"], size=n, p=[0.25, 0.5, 0.25])

    # Composite attention score (0-100) for provider stratification (no glucose)
    risk = (30 * (bmi >= 30) + 26 * hypertension + 16 * smoker
            + np.clip((rhr_base - 60) * 0.9, 0, 22)
            + np.clip((40 - steps_base / 250), 0, 16) + 0.2 * np.maximum(age - 45, 0))
    risk = np.clip(risk, 0, 100)
    tier = np.where(risk >= 65, "High", np.where(risk >= 38, "Moderate", "Low"))

    # Synthetic identifiers (names / email / zip / phone)
    names, emails, zips, phones = [], [], [], []
    for i in range(n):
        pool = FIRST_F if sex[i] == "Female" else FIRST_M if sex[i] == "Male" else FIRST_N
        first = pool[rng.integers(len(pool))]
        last = LAST[rng.integers(len(LAST))]
        names.append(f"{first} {last}")
        emails.append(f"{first.lower()}.{last.lower()}{i+1:04d}@example.com")
        zips.append(REGION_ZIP[region[i]][rng.integers(5)] + f"{rng.integers(0, 100):02d}")
        phones.append(f"(555) {rng.integers(200, 1000):03d}-{rng.integers(0, 10000):04d}")

    return pd.DataFrame({
        "patient_id": [f"P{i+1:04d}" for i in range(n)],
        "name": names, "email": emails, "zip": zips, "phone": phones,
        "age": age, "sex": sex, "race_ethnicity": race, "region": region,
        "urbanicity": urbanicity,
        "height_cm": height.round(1), "weight_kg": weight.round(1), "bmi": bmi.round(1),
        "smoker": smoker, "hypertension": hypertension,
        "resting_hr_baseline": rhr_base.round(1),
        "steps_baseline": steps_base.round(0).astype(int),
        "device_wear_rate": wear.round(2), "health_trend": trend,
        "risk_score": risk.round(1), "risk_tier": tier,
        # internal helpers (dropped before export)
        "_sleep_base": sleep_base, "_eff_base": eff_base, "_bmi": bmi,
    })


# ---------------------------------------------------------------------
# 2. Daily longitudinal metrics
# ---------------------------------------------------------------------
def make_daily(patients: pd.DataFrame, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    dates = pd.date_range(DATE_START, DATE_END, freq="D")
    n = len(dates)
    doy = dates.dayofyear.values
    season = np.sin(2 * np.pi * (doy - 80) / 365)
    weekend = (dates.dayofweek.values >= 5).astype(float)
    tf = np.arange(n) / n

    frames = []
    for _, p in patients.iterrows():
        sign = {"improving": -1, "stable": 0, "declining": 1}[p["health_trend"]]

        rhr = p["resting_hr_baseline"] + 1.2 * season + sign * 3.0 * tf + rng.normal(0, 2.2, n)
        steps = (p["steps_baseline"] * (1 + 0.18 * season) * (1 - 0.15 * weekend)
                 * (1 - sign * 0.15 * tf) + rng.normal(0, p["steps_baseline"] * 0.22, n))
        steps = np.clip(steps, 100, 35000)
        active_cal = steps * 0.045 + 250 + rng.normal(0, 90, n)
        distance = np.clip(steps / 1350 + rng.normal(0, 0.5, n), 0, None)
        sleep_h = np.clip(p["_sleep_base"] + 0.3 * np.sin(2 * np.pi * (doy - 15) / 365)
                          + rng.normal(0, 0.7, n), 3, 11)
        eff = np.clip(p["_eff_base"] + 2 * season + rng.normal(0, 3.5, n), 60, 100)
        deep = np.clip(sleep_h * (0.20 - (p["_bmi"] - 24) * 0.004) + rng.normal(0, 0.2, n), 0.1, None)
        rem = np.clip(sleep_h * 0.22 + rng.normal(0, 0.22, n), 0.1, None)

        df = pd.DataFrame({
            "patient_id": p["patient_id"], "date": dates,
            "resting_hr": rhr.round(0), "steps": steps.round(0).astype(int),
            "active_calories": active_cal.round(0).astype(int),
            "distance_km": distance.round(2), "sleep_hours": sleep_h.round(2),
            "sleep_efficiency": eff.round(0), "deep_sleep_hours": deep.round(2),
            "rem_sleep_hours": rem.round(2),
        })
        df = df[rng.random(n) < p["device_wear_rate"]]        # wear-rate gaps
        for col, frac in [("resting_hr", 0.10), ("sleep_hours", 0.08),
                          ("sleep_efficiency", 0.10), ("deep_sleep_hours", 0.10),
                          ("rem_sleep_hours", 0.10)]:
            df.loc[rng.random(len(df)) < frac, col] = np.nan
        frames.append(df)

    return pd.concat(frames, ignore_index=True)


def action_items(row: pd.Series) -> list[str]:
    """Top care recommendations for a patient, most severe first (illustrative)."""
    items = []
    if row["hypertension"]:
        items.append(("Confirm blood pressure; consider hypertension follow-up", 4))
    if row["smoker"]:
        items.append(("Offer smoking-cessation counseling", 4))
    if row["bmi"] >= 30:
        items.append((f"Weight management support (BMI {row['bmi']:.0f})", 3))
    if row["resting_hr_baseline"] >= 80:
        items.append(("Elevated resting heart rate — cardiovascular check", 3))
    if row["steps_baseline"] < 5000:
        items.append(("Low activity — set a gradual daily-steps goal", 2))
    if row["bmi"] < 18.5:
        items.append(("Underweight — nutritional assessment", 2))
    if not items:
        items.append(("No flags — routine preventive care", 1))
    items.sort(key=lambda x: -x[1])
    return [t for t, _ in items[:3]]


def public_patients(patients: pd.DataFrame) -> pd.DataFrame:
    return patients[[c for c in patients.columns if not c.startswith("_")]].copy()
