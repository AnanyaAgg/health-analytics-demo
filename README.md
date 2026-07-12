# Health Analytics — Interactive Demo

A public, shareable Streamlit + Plotly dashboard for exploring personal health
data: 4 years of wearable metrics (heart rate, steps, sleep, activity) plus a
14-day continuous glucose monitor (CGM) report.

**All data in this app is 100% synthetic** — generated with fixed random seeds to
mirror the shape and patterns of a real project, with no real person's data.

## Views
- **Overview** — dataset scale and record types
- **Q1** — resting heart rate over 4 years
- **Q2** — seasonal patterns (by month, with a year × month heatmap)
- **Q3** — health-trajectory phases (improving / declining / steady)
- **Q4** — stability vs. fluctuation (coefficient of variation)
- **CGM** — glucose: time-in-range, GMI gauge, diurnal curve, daily trend,
  clinical-goal scorecard, and a plain-language summary

## Run locally
```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
streamlit run src/app.py
```

## Deploy
See [DEPLOY.md](DEPLOY.md) — free on Streamlit Community Cloud, no secrets needed
(the data is synthetic, so the repo can be public).
