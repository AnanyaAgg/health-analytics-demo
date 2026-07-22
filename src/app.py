"""
Health Analytics Demo — individual + care-provider views on a synthetic,
US-representative 500-patient cohort. 100% synthetic data.

Run:  streamlit run src/app.py
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from cohort_gen import (
    AGE_BANDS, RACE_DIST, REGION_DIST, SEX_DIST, URBANICITY_DIST,
    TARGET_DIABETES, TARGET_HYPERTENSION, TARGET_OBESITY, TARGET_PREDIABETES,
    TARGET_SMOKING, make_daily, make_patients, public_patients,
)
from synth_data import load_cgm

st.set_page_config(page_title="Health Analytics Demo", page_icon="🩺", layout="wide")
ROOT = Path(__file__).resolve().parent.parent
N_PATIENTS = 500
TIER_COLORS = {"Low": "#2ca02c", "Moderate": "#f5c518", "High": "#e03b3b"}


@st.cache_data(show_spinner="Generating synthetic cohort…")
def get_cohort():
    patients = make_patients(N_PATIENTS)
    pub = public_patients(patients)
    daily = make_daily(patients)
    pagg = daily.groupby("patient_id").agg(
        mean_rhr=("resting_hr", "mean"), mean_steps=("steps", "mean"),
        mean_glucose=("avg_glucose", "mean"), mean_sleep=("sleep_hours", "mean"),
        mean_eff=("sleep_efficiency", "mean")).reset_index()
    pagg = pub.merge(pagg, on="patient_id")
    return pub, daily, pagg


@st.cache_data(show_spinner="Packaging download…")
def build_zip_bytes():
    patients, daily, _ = get_cohort()
    combined = daily.merge(patients, on="patient_id", how="left")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("patients.csv", patients.to_csv(index=False))
        z.writestr("daily_metrics.csv", daily.to_csv(index=False))
        z.writestr("cohort_combined.csv", combined.to_csv(index=False))
        for doc in ["CONSIDERATIONS.md", "DATA_DICTIONARY.md"]:
            if (ROOT / doc).exists():
                z.writestr(doc, (ROOT / doc).read_text())
    return buf.getvalue()


patients, daily, pagg = get_cohort()

# ---- Sidebar --------------------------------------------------------------
st.sidebar.title("🩺 Health Analytics")
role = st.sidebar.radio("View as",
                        ["🩺 Care provider", "🧑 Individual patient", "ℹ️ About & data"])
st.sidebar.caption(f"{len(patients):,} synthetic patients · "
                   f"{len(daily):,} daily records · 2025")
st.sidebar.info("🧪 **Demo** — 100% synthetic, US-representative. No real people.")


# ===========================================================================
# CARE PROVIDER
# ===========================================================================
if role == "🩺 Care provider":
    st.title("Care-provider view — population analytics")
    t1, t2, t3, t4 = st.tabs(
        ["👥 Cohort overview", "📊 Population health",
         "⚠️ Risk stratification", "🔗 Correlations & confounding"])

    # -- Cohort overview --
    with t1:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Patients", f"{len(patients):,}")
        c2.metric("Daily records", f"{len(daily):,}")
        c3.metric("Median age", f"{patients['age'].median():.0f} yrs")
        c4.metric("Obesity rate", f"{(patients['bmi'] >= 30).mean():.0%}")
        st.caption("Demographics are quota-allocated to US Census / ACS targets "
                   "(see **About & data → methodology**).")

        a, b = st.columns(2)
        with a:
            fig = px.histogram(patients, x="age", nbins=24, title="Age distribution")
            fig.update_layout(height=320)
            st.plotly_chart(fig, use_container_width=True)
            fig = px.pie(patients, names="sex", title="Sex", hole=0.45)
            fig.update_layout(height=320)
            st.plotly_chart(fig, use_container_width=True)
        with b:
            rc = patients["race_ethnicity"].value_counts().reset_index()
            rc.columns = ["race_ethnicity", "n"]
            fig = px.bar(rc, x="n", y="race_ethnicity", orientation="h",
                         title="Race / ethnicity")
            fig.update_layout(height=320, yaxis=dict(autorange="reversed"))
            st.plotly_chart(fig, use_container_width=True)
            reg = patients["region"].value_counts().reset_index()
            reg.columns = ["region", "n"]
            fig = px.bar(reg, x="region", y="n", title="Region",
                         color="region")
            fig.update_layout(height=320, showlegend=False)
            st.plotly_chart(fig, use_container_width=True)

    # -- Population health --
    with t2:
        st.subheader("Condition prevalence vs. US targets")
        prev = pd.DataFrame({
            "Condition": ["Obesity", "Diabetes", "Prediabetes", "Hypertension", "Smoking"],
            "Cohort": [(patients["bmi"] >= 30).mean(), patients["diabetes"].mean(),
                       patients["prediabetes"].mean(), patients["hypertension"].mean(),
                       patients["smoker"].mean()],
            "US target": [TARGET_OBESITY, TARGET_DIABETES, TARGET_PREDIABETES,
                          TARGET_HYPERTENSION, TARGET_SMOKING]})
        m = prev.melt("Condition", var_name="series", value_name="rate")
        fig = px.bar(m, x="Condition", y="rate", color="series", barmode="group",
                     text_auto=".0%")
        fig.update_layout(height=380, yaxis_tickformat=".0%",
                          legend=dict(orientation="h", y=1.02, yanchor="bottom"))
        st.plotly_chart(fig, use_container_width=True)

        st.subheader("Distribution of key metrics across patients")
        metric = st.selectbox("Metric", ["mean_rhr", "mean_glucose", "mean_steps",
                                          "mean_sleep", "bmi"],
                              format_func=lambda k: {
                                  "mean_rhr": "Avg resting HR (bpm)",
                                  "mean_glucose": "Avg glucose (mg/dL)",
                                  "mean_steps": "Avg daily steps",
                                  "mean_sleep": "Avg sleep (hrs)",
                                  "bmi": "BMI"}[k])
        strat = st.radio("Split by", ["none", "sex", "region", "smoker"],
                         horizontal=True)
        fig = px.histogram(pagg, x=metric, nbins=40,
                           color=None if strat == "none" else strat,
                           barmode="overlay", opacity=0.75)
        fig.update_layout(height=360)
        st.plotly_chart(fig, use_container_width=True)

    # -- Risk stratification --
    with t3:
        st.subheader("Risk tiers")
        st.caption("Composite score (0–100) from BMI, diabetes, prediabetes, "
                   "hypertension, smoking, resting HR, activity, age. Illustrative.")
        colf1, colf2 = st.columns(2)
        sex_f = colf1.multiselect("Filter: sex", sorted(patients["sex"].unique()))
        reg_f = colf2.multiselect("Filter: region", sorted(patients["region"].unique()))
        view = patients.copy()
        if sex_f:
            view = view[view["sex"].isin(sex_f)]
        if reg_f:
            view = view[view["region"].isin(reg_f)]

        tier_counts = (view["risk_tier"].value_counts()
                       .reindex(["Low", "Moderate", "High"]).fillna(0).reset_index())
        tier_counts.columns = ["tier", "n"]
        a, b = st.columns([1, 1])
        with a:
            fig = px.bar(tier_counts, x="tier", y="n", color="tier",
                         color_discrete_map=TIER_COLORS, title=f"{len(view)} patients")
            fig.update_layout(height=340, showlegend=False)
            st.plotly_chart(fig, use_container_width=True)
        with b:
            fig = px.histogram(view, x="risk_score", nbins=30, title="Risk score spread")
            fig.update_layout(height=340)
            st.plotly_chart(fig, use_container_width=True)

        st.subheader("Highest-risk patients")
        cols = ["patient_id", "age", "sex", "bmi", "diabetes", "hypertension",
                "smoker", "resting_hr_baseline", "avg_glucose_baseline",
                "risk_score", "risk_tier"]
        st.dataframe(view.sort_values("risk_score", ascending=False)[cols].head(25),
                     hide_index=True, use_container_width=True)

    # -- Correlations & confounding --
    with t4:
        st.subheader("Relationships between drivers (patient-level)")
        st.caption("Each dot = one patient (year-averaged). A teaching example of "
                   "**confounding** lives here.")
        x = st.selectbox("X", ["mean_steps", "bmi", "age", "mean_glucose"], index=0)
        y = st.selectbox("Y", ["mean_glucose", "mean_rhr", "bmi"], index=0)
        color_by = st.selectbox("Color by (try BMI)", ["bmi", "none", "diabetes", "sex"])
        fig = px.scatter(pagg, x=x, y=y,
                         color=None if color_by == "none" else color_by,
                         color_continuous_scale="Turbo", opacity=0.8,
                         trendline="ols", trendline_scope="overall")
        fig.update_layout(height=460)
        st.plotly_chart(fig, use_container_width=True)
        r = pagg[x].corr(pagg[y])
        st.info(f"Correlation between **{x}** and **{y}**: **{r:+.2f}**.")
        if {x, y} == {"mean_steps", "mean_glucose"}:
            st.warning(
                "⚠️ **Confounding demo:** steps and glucose look negatively related, "
                "but color the dots by **BMI** — higher-BMI patients cluster at "
                "low-steps/high-glucose. BMI drives *both*, so the raw steps→glucose "
                "association overstates a direct effect. This is exactly the "
                "correlation-vs-causation trap to control for.")

        st.subheader("Correlation matrix")
        cm = pagg[["age", "bmi", "mean_rhr", "mean_steps", "mean_glucose",
                   "mean_sleep"]].corr().round(2)
        fig = px.imshow(cm, text_auto=True, color_continuous_scale="RdBu_r",
                        zmin=-1, zmax=1, aspect="auto")
        fig.update_layout(height=420)
        st.plotly_chart(fig, use_container_width=True)


# ===========================================================================
# INDIVIDUAL PATIENT
# ===========================================================================
elif role == "🧑 Individual patient":
    st.title("Individual patient view")
    pid = st.selectbox("Select patient", patients["patient_id"],
                       index=int(patients["risk_score"].idxmax()))  # start on a high-risk one
    p = patients[patients["patient_id"] == pid].iloc[0]
    pdaily = daily[daily["patient_id"] == pid].sort_values("date")

    tier = p["risk_tier"]
    st.markdown(f"### {pid} · {p['age']} yr · {p['sex']} · {p['race_ethnicity']}")
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("BMI", f"{p['bmi']:.1f}")
    c2.metric("Resting HR", f"{p['resting_hr_baseline']:.0f} bpm")
    c3.metric("Avg glucose", f"{p['avg_glucose_baseline']:.0f} mg/dL")
    c4.metric("Risk tier", tier)
    conds = [c for c in ["diabetes", "prediabetes", "hypertension", "smoker"] if p[c]]
    c5.metric("Flags", ", ".join(conds) if conds else "none")

    t1, t2, t3 = st.tabs(["📈 Trends", "😴 Sleep", "🩸 CGM example"])
    with t1:
        metric = st.selectbox("Metric", ["resting_hr", "steps", "avg_glucose",
                                         "active_calories", "distance_km"])
        win = st.slider("Rolling avg (days)", 7, 60, 21, step=7)
        d = pdaily.dropna(subset=[metric]).copy()
        d["roll"] = d[metric].rolling(win, min_periods=1).mean()
        fig = go.Figure()
        fig.add_scatter(x=d["date"], y=d[metric], mode="markers",
                        marker=dict(size=3, opacity=0.3), name="daily")
        fig.add_scatter(x=d["date"], y=d["roll"], mode="lines",
                        line=dict(width=3), name=f"{win}-day avg")
        fig.update_layout(height=420, yaxis_title=metric,
                          legend=dict(orientation="h", y=1.02, yanchor="bottom"))
        st.plotly_chart(fig, use_container_width=True)
        st.caption(f"Health trend on record: **{p['health_trend']}** · "
                   f"device wear rate **{p['device_wear_rate']:.0%}**.")
    with t2:
        d = pdaily.dropna(subset=["sleep_hours"])
        fig = go.Figure()
        fig.add_scatter(x=d["date"], y=d["sleep_hours"], mode="lines",
                        name="sleep hrs", line=dict(width=1.5))
        fig.add_scatter(x=d["date"],
                        y=d["sleep_hours"].rolling(14, min_periods=1).mean(),
                        mode="lines", name="14-day avg", line=dict(width=3))
        fig.update_layout(height=380, yaxis_title="Sleep (hours)")
        st.plotly_chart(fig, use_container_width=True)
        e = pdaily.dropna(subset=["sleep_efficiency"])
        st.metric("Avg sleep efficiency", f"{e['sleep_efficiency'].mean():.0f}%")
    with t3:
        st.caption("Illustrative 14-day CGM (AGP-style) — separate synthetic sample.")
        cgm = load_cgm()
        s = cgm["summary"]
        cc1, cc2, cc3 = st.columns(3)
        cc1.metric("Avg glucose", f"{s['avg_glucose']} mg/dL")
        cc2.metric("GMI (est A1C)", f"{s['gmi_pct']}%")
        cc3.metric("Time in range", f"{cgm['time_in_range']['Target (70-180)']}%")
        dd = cgm["diurnal_df"]
        fig = go.Figure()
        fig.add_hrect(y0=70, y1=180, fillcolor="rgba(0,170,90,0.10)", line_width=0)
        fig.add_scatter(x=dd["hour"], y=dd["avg"], mode="lines+markers",
                        line=dict(width=3, color="#1f6feb"))
        fig.update_layout(height=340, yaxis_title="Glucose (mg/dL)",
                          xaxis_title="Hour of day")
        st.plotly_chart(fig, use_container_width=True)


# ===========================================================================
# ABOUT & DATA
# ===========================================================================
else:
    st.title("About & data")
    st.download_button(
        "⬇️ Download full synthetic cohort (ZIP)",
        data=build_zip_bytes(), file_name="synthetic_cohort_500.zip",
        mime="application/zip", type="primary")
    st.caption("Contains patients.csv, daily_metrics.csv, cohort_combined.csv, "
               "and the methodology + data-dictionary docs.")
    st.divider()
    doc = ROOT / "CONSIDERATIONS.md"
    if doc.exists():
        st.markdown(doc.read_text())
    else:
        st.info("CONSIDERATIONS.md not found.")
