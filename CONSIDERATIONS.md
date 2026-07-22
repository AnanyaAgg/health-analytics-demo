# Synthetic Cohort — Design Considerations & Methodology

*Prepared for review. A talking-points reference for how this 500-patient
synthetic dataset was designed and why it is fit for prototyping population-level
analysis.*

---

## 1. Purpose
Provide a **realistic but fully synthetic** patient population to prototype
care-provider analytics (population health, risk stratification, cohort
comparisons) **without touching real patient data** — no privacy, consent, or
PHI exposure, and safe to share and deploy publicly.

## 2. What it is
- **500 fictional adults**, each with **~1 year (2025) of daily** wearable-style
  metrics (~142,000 patient-day rows).
- Same **data types/attributes** as the source personal-health dataset (the
  4-year wearable file): resting heart rate, steps, active calories, distance,
  and sleep (duration, efficiency, deep, REM) — plus demographics, synthetic
  contact identifiers, and health-status flags.
- **No glucose / CGM data** and **no real individuals** are included.
- **Fully deterministic** (fixed random seed) → reproducible and auditable.

## 3. Demographic representativeness (US adults, 18+)
Categories are allocated by **exact proportional quota** (not random draw), so
the cohort matches national distributions up to rounding. Targets used:

| Attribute | Target distribution (approx.) | Source basis |
|---|---|---|
| **Sex** | Female 51% / Male 48.5% / Nonbinary-Other 0.5% | US Census / ACS |
| **Age (18+)** | 18-24: 12%, 25-34: 18%, 35-44: 17%, 45-54: 16%, 55-64: 16%, 65-74: 12%, 75+: 9% | US Census age structure |
| **Race/Ethnicity** | White NH 59%, Hispanic 19%, Black 13.5%, Asian 6%, AI/AN 1.3%, Two+/Other 1.2% | US Census / ACS |
| **Region** | South 38.5%, West 23.9%, Midwest 20.8%, Northeast 16.8% | US Census regions |
| **Urbanicity** | Urban 80% / Rural 20% | US Census urban-rural |
| **Minimum age** | 18 (adults only) | Design requirement |

## 4. Health-status calibration (CDC / NHANES-style prevalence)
Non-glucose conditions are assigned so cohort prevalence matches national
estimates; BMI is drawn to hit the obesity target:

| Condition | Cohort | US estimate (basis) |
|---|---|---|
| Obesity (BMI ≥ 30) | ~45% | ~42% (CDC/NHANES) |
| Hypertension | ~45% | ~45-48% (AHA) |
| Current smoking | ~12% | ~12% (CDC) |

## 5. Built-in relationships (so analysis has something real to find)
Health is **intentionally correlated with demographics**, not random:
- **BMI ↔ resting HR ≈ +0.65** — higher BMI, higher resting heart rate.
- **Steps ↔ resting HR ≈ −0.9** — more active patients have lower resting HR…
- …**but BMI / fitness confounds that link.** Fitter people both move more *and*
  weigh less. This is a deliberate, teachable **confounding** example — an honest
  way to demonstrate correlation-vs-causation to stakeholders.
- **Longitudinal structure:** seasonality (more activity in summer), weekly
  patterns (lower on weekends), and per-patient improving/stable/declining
  trends.

## 5a. Attention (risk) score
A transparent composite 0–100 score per patient from BMI, hypertension, smoking,
resting heart rate, activity level, and age — used only to **rank and bucket**
patients (High / Moderate / Low) for triage. It is an illustrative
prioritisation aid, **not** a validated clinical risk model.

## 6. Realistic imperfections
- **Missing data** is modelled explicitly: each patient has a *device wear rate*
  (35-99% of days), and individual metrics drop out at metric-specific rates —
  so the data looks like real wearable feeds, not a perfect grid.
- Values are clipped to **physiological ranges**.
- **Contact identifiers (name, email, ZIP, phone) are fully fabricated** and
  match no real person; emails use the reserved `example.com` domain. ZIP codes
  are region-consistent but random.

## 7. Limitations — state these plainly
- **Not real patients; not real evidence.** The embedded correlations are
  *designer-imposed*, chosen to be plausible — they are **not** empirical
  findings and must not be presented as clinical evidence.
- **Not suitable for training deployable clinical models** or making claims about
  real populations; it is a **prototyping / demonstration** dataset only.
- **Marginal distributions are calibrated; joint distributions are simplified.**
  Real-world interactions (e.g., race × region × income × access) are not fully
  modelled. Social determinants beyond the listed attributes are absent.
- **One year, daily granularity, single simulated device.** No intraday CGM
  traces, labs, medications, diagnoses-over-time, or clinical notes.
- Prevalence targets are **approximate** and rounded; sources are national
  aggregates, not a specific health-system population.

## 8. Reproducibility & governance
- Single script, fixed seed → identical output every run; parameters
  (cohort size, distributions, prevalence targets, date range) are all
  centralised and editable at the top of `cohort_gen.py`.
- No real data of any kind is used as input.

---

*Bottom line to leadership:* this lets us **build and demo the full analytics
pipeline now** — safely, publicly, and reproducibly — and swap in real,
governed data later without changing the application code.
