# Synthetic Cohort (500 patients) — Data Dictionary

100% synthetic. 500 US-representative adults (18+), each with ~1 year (2025) of
daily wearable-style metrics. **No glucose data; no real individuals.**
See `CONSIDERATIONS.md` for methodology.

## Files
| File | Rows | Description |
|---|---|---|
| `patients.csv` | 500 | One row per patient: identifiers, demographics, flags, risk |
| `daily_metrics.csv` | ~142k | One row per patient per recorded day |
| `cohort_combined.csv` | ~142k | `daily_metrics` joined to `patients` |
| `synthetic_cohort_500.zip` | — | Everything above + both docs |

## `patients.csv`
| Column | Type | Notes |
|---|---|---|
| `patient_id` | str | `P0001`–`P0500` (join key) |
| `name`, `email`, `zip`, `phone` | str | **fabricated** identifiers (example.com) |
| `age` | int | 18–90 |
| `sex` | cat | Female / Male / Nonbinary-Other |
| `race_ethnicity` | cat | Census categories |
| `region` | cat | South / West / Midwest / Northeast |
| `urbanicity` | cat | Urban / Rural |
| `height_cm`, `weight_kg`, `bmi` | float | BMI is a key confounder |
| `smoker` | bool | current smoker |
| `hypertension` | bool | clinical flag |
| `resting_hr_baseline` | float | patient's central resting HR (bpm) |
| `steps_baseline` | int | patient's central daily steps |
| `device_wear_rate` | float | 0.35–0.99; fraction of days with data |
| `health_trend` | cat | improving / stable / declining |
| `risk_score` | float | 0–100 composite attention score (illustrative) |
| `risk_tier` | cat | Low / Moderate / High |

## `daily_metrics.csv`
| Column | Unit |
|---|---|
| `patient_id`, `date` | — |
| `resting_hr` | bpm |
| `steps` | count |
| `active_calories` | kcal |
| `distance_km` | km |
| `sleep_hours` | hours |
| `sleep_efficiency` | % |
| `deep_sleep_hours`, `rem_sleep_hours` | hours |

`NaN` = intentional missingness (simulated device gaps).
