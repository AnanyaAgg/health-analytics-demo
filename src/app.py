"""
Health Analytics — care-provider + patient dashboard on a synthetic,
US-representative 500-patient cohort (wearable metrics only). 100% synthetic.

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
    TARGET_OBESITY, TARGET_HYPERTENSION, TARGET_SMOKING,
    action_items, make_daily, make_patients, public_patients,
)

st.set_page_config(page_title="Health Analytics", page_icon="🩺", layout="wide")
ROOT = Path(__file__).resolve().parent.parent
N = 500

METRICS = {
    "resting_hr": ("Resting heart rate", "bpm", False),
    "steps": ("Steps", "steps", True),
    "active_calories": ("Active calories", "kcal", True),
    "distance_km": ("Distance", "km", True),
    "sleep_hours": ("Sleep duration", "hours", True),
    "sleep_efficiency": ("Sleep efficiency", "%", True),
    "deep_sleep_hours": ("Deep sleep", "hours", True),
    "rem_sleep_hours": ("REM sleep", "hours", True),
}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
TIER_EMOJI = {"High": "🔴 High", "Moderate": "🟡 Moderate", "Low": "🟢 Low"}
TIER_COLOR = {"High": "#e03b3b", "Moderate": "#f5c518", "Low": "#2ca02c"}


# ---- Data -----------------------------------------------------------------
@st.cache_data(show_spinner="Generating synthetic cohort…")
def get_cohort():
    pat = make_patients(N)
    patients = public_patients(pat)
    daily = make_daily(pat)
    means = daily.groupby("patient_id")[list(METRICS)].mean().add_prefix("mean_")
    pagg = patients.merge(means.reset_index(), on="patient_id")
    return patients, daily, pagg


@st.cache_data(show_spinner="Packaging download…")
def zip_bytes():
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


def disclaimer():
    st.caption("⚠️ **Not a medical diagnosis.** Synthetic data shown for "
               "demonstration only; nothing here is clinical advice.")


# ---- Reusable charts ------------------------------------------------------
def metric_trend(pdaily, metric, cohort_mean=None, win=21):
    label, unit, _ = METRICS[metric]
    d = pdaily.dropna(subset=[metric]).sort_values("date")
    d = d.assign(roll=d[metric].rolling(win, min_periods=1).mean())
    fig = go.Figure()
    fig.add_scatter(x=d["date"], y=d[metric], mode="markers",
                    marker=dict(size=3, opacity=0.3), name="daily")
    fig.add_scatter(x=d["date"], y=d["roll"], mode="lines",
                    line=dict(width=3), name=f"{win}-day avg")
    if cohort_mean is not None:
        fig.add_hline(y=cohort_mean, line_dash="dot", line_color="gray",
                      annotation_text="cohort avg")
    fig.update_layout(height=380, yaxis_title=f"{label} ({unit})", xaxis_title=None,
                      legend=dict(orientation="h", y=1.02, yanchor="bottom"))
    return fig


def seasonal_chart(pdaily, metric):
    label, unit, _ = METRICS[metric]
    d = pdaily.dropna(subset=[metric]).copy()
    d["m"] = d["date"].dt.month
    monthly = d.groupby("m")[metric].mean().reindex(range(1, 13))
    fig = px.bar(x=MONTHS, y=monthly.values)
    fig.update_layout(height=320, yaxis_title=f"{label} ({unit})",
                      xaxis_title=None, title="Average by month")
    return fig


# ===========================================================================
# ROUTER
# ===========================================================================
pid = st.query_params.get("pid")

st.sidebar.title("🩺 Health Analytics")
st.sidebar.caption(f"{len(patients):,} synthetic patients · "
                   f"{len(daily):,} daily records · 2025")

if pid:
    st.sidebar.button("← Back to list", on_click=st.query_params.clear,
                      use_container_width=True)
    section = "patient"
else:
    section = st.sidebar.radio(
        "Navigate",
        ["🏠 Overview", "📋 Ranked patients", "🧑 My health (user view)",
         "ℹ️ About & data"], key="nav")
st.sidebar.info("🧪 Synthetic, US-representative demo. No real people.")


# ===========================================================================
# OVERVIEW
# ===========================================================================
if section == "🏠 Overview":
    st.title("Population health overview")
    disclaimer()

    high = (patients["risk_tier"] == "High").sum()
    obese = (patients["bmi"] >= 30).sum()
    low_act = (patients["steps_baseline"] < 5000).sum()
    high_hr = (patients["resting_hr_baseline"] >= 80).sum()

    st.subheader("What's in this dataset")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Patients", f"{len(patients):,}")
    c2.metric("Daily records", f"{len(daily):,}")
    c3.metric("Metrics tracked", len(METRICS))
    c4.metric("Time span", "12 months (2025)")
    st.caption("Wearable-style metrics per patient per day: "
               + ", ".join(v[0].lower() for v in METRICS.values()) + ".")

    st.divider()
    st.subheader("🚩 Who needs attention")
    a, b, c, d = st.columns(4)
    a.metric("High-risk patients", high)
    b.metric("Obese (BMI ≥ 30)", obese)
    c.metric("Low activity (<5k steps)", low_act)
    d.metric("Elevated resting HR (≥80)", high_hr)
    st.warning(f"**Call to action:** {high} patients are flagged **High risk**. "
               "Open the **📋 Ranked patients** tab to review them top-down — "
               "they're ordered by attention score.")

    st.divider()
    g1, g2 = st.columns(2)
    with g1:
        tc = patients["risk_tier"].value_counts().reindex(["High", "Moderate", "Low"])
        fig = px.pie(values=tc.values, names=tc.index, hole=0.5,
                     color=tc.index, color_discrete_map=TIER_COLOR,
                     title="Risk tiers")
        fig.update_layout(height=340)
        st.plotly_chart(fig, use_container_width=True)
    with g2:
        prev = pd.DataFrame({
            "Condition": ["Obesity", "Hypertension", "Smoking"],
            "Cohort": [(patients["bmi"] >= 30).mean(), patients["hypertension"].mean(),
                       patients["smoker"].mean()],
            "US target": [TARGET_OBESITY, TARGET_HYPERTENSION, TARGET_SMOKING]})
        m = prev.melt("Condition", var_name="s", value_name="rate")
        fig = px.bar(m, x="Condition", y="rate", color="s", barmode="group",
                     text_auto=".0%", title="Prevalence vs. US targets")
        fig.update_layout(height=340, yaxis_tickformat=".0%",
                          legend=dict(orientation="h", y=1.02, yanchor="bottom"))
        st.plotly_chart(fig, use_container_width=True)


# ===========================================================================
# RANKED PATIENTS
# ===========================================================================
elif section == "📋 Ranked patients":
    st.title("Ranked patient list")
    st.write("Ordered by **attention score** — most in need of review first. "
             "Click **Open →** to view a patient's page.")
    disclaimer()

    f1, f2, f3 = st.columns(3)
    tiers = f1.multiselect("Risk tier", ["High", "Moderate", "Low"])
    sexes = f2.multiselect("Sex", sorted(patients["sex"].unique()))
    search = f3.text_input("Search name / ID")

    view = patients.copy()
    if tiers:
        view = view[view["risk_tier"].isin(tiers)]
    if sexes:
        view = view[view["sex"].isin(sexes)]
    if search:
        s = search.lower()
        view = view[view["name"].str.lower().str.contains(s)
                    | view["patient_id"].str.lower().str.contains(s)]

    view = view.sort_values("risk_score", ascending=False).reset_index(drop=True)
    view["Rank"] = view.index + 1
    view["Tier"] = view["risk_tier"].map(TIER_EMOJI)
    view["Top concern"] = view.apply(lambda r: action_items(r)[0], axis=1)
    view["Open"] = "?pid=" + view["patient_id"]

    st.caption(f"{len(view)} patients shown.")
    st.dataframe(
        view[["Rank", "patient_id", "name", "age", "sex", "risk_score",
              "Tier", "Top concern", "Open"]],
        hide_index=True, use_container_width=True, height=560,
        column_config={
            "patient_id": "ID", "name": "Name", "age": "Age", "sex": "Sex",
            "risk_score": st.column_config.ProgressColumn(
                "Attention score", min_value=0, max_value=100, format="%d"),
            "Open": st.column_config.LinkColumn("Profile", display_text="Open →"),
        })
    st.caption("Tip: if a link doesn't open, use the jump box below.")
    jump = st.selectbox("Jump to patient", [""] + view["patient_id"].tolist())
    if jump:
        st.query_params["pid"] = jump
        st.rerun()


# ===========================================================================
# PATIENT DETAIL
# ===========================================================================
elif section == "patient":
    row = patients[patients["patient_id"] == pid]
    if row.empty:
        st.error(f"No patient {pid}.")
        st.stop()
    p = row.iloc[0]
    pdaily = daily[daily["patient_id"] == pid].sort_values("date")

    st.title(f"{p['name']}  ·  {p['patient_id']}")
    st.markdown(f"**{p['age']} yr · {p['sex']} · {p['race_ethnicity']} · "
                f"{p['region']}**  —  Risk tier: **{TIER_EMOJI[p['risk_tier']]}**")
    disclaimer()

    tabs = st.tabs(["📋 Summary & actions", "📈 Trends", "🔍 Insights",
                    "🪪 Info & contact"])

    # -- Summary & actions --
    with tabs[0]:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Attention score", f"{p['risk_score']:.0f}/100")
        c2.metric("BMI", f"{p['bmi']:.1f}")
        c3.metric("Resting HR", f"{p['resting_hr_baseline']:.0f} bpm")
        c4.metric("Avg steps", f"{p['steps_baseline']:,.0f}")

        fig = go.Figure(go.Indicator(
            mode="gauge+number", value=p["risk_score"],
            title={"text": "Attention score"},
            gauge={"axis": {"range": [0, 100]}, "bar": {"color": "#333"},
                   "steps": [{"range": [0, 38], "color": "rgba(44,160,44,0.4)"},
                             {"range": [38, 65], "color": "rgba(245,197,24,0.5)"},
                             {"range": [65, 100], "color": "rgba(224,59,59,0.4)"}]}))
        fig.update_layout(height=250, margin=dict(t=40, b=10))
        st.plotly_chart(fig, use_container_width=True)

        st.subheader("Top 3 recommended actions")
        for i, item in enumerate(action_items(p), 1):
            st.markdown(f"**{i}.** {item}")
        flags = [f for f, on in [("Hypertension", p["hypertension"]),
                                 ("Smoker", p["smoker"]),
                                 ("Obesity", p["bmi"] >= 30)] if on]
        st.caption("Flags: " + (", ".join(flags) if flags else "none") +
                   f"  ·  health trend on record: **{p['health_trend']}**")

    # -- Trends --
    with tabs[1]:
        metric = st.selectbox("Choose a metric", list(METRICS),
                              format_func=lambda k: f"{METRICS[k][0]} ({METRICS[k][1]})")
        win = st.slider("Rolling-average window (days)", 7, 60, 21, step=7)
        st.plotly_chart(metric_trend(pdaily, metric, daily[metric].mean(), win),
                        use_container_width=True)
        st.caption(f"Dotted line = cohort average. Device wear rate: "
                   f"{p['device_wear_rate']:.0%} of days.")

    # -- Insights --
    with tabs[2]:
        metric = st.selectbox("Metric for insight views", list(METRICS),
                              format_func=lambda k: f"{METRICS[k][0]}", key="ins")
        c1, c2 = st.columns(2)
        with c1:
            st.plotly_chart(seasonal_chart(pdaily, metric), use_container_width=True)
        with c2:
            # Where this patient sits vs the whole cohort
            val = pdaily[metric].mean()
            col = f"mean_{metric}"
            pctile = (pagg[col] < val).mean()
            fig = px.histogram(pagg, x=col, nbins=40)
            fig.add_vline(x=val, line_color="#e03b3b", line_width=3,
                          annotation_text="this patient")
            fig.update_layout(height=320, xaxis_title=METRICS[metric][0],
                              title=f"Patient is at the {pctile:.0%} percentile")
            st.plotly_chart(fig, use_container_width=True)

        st.subheader("This patient vs. cohort (all metrics)")
        rows = []
        for mk, (lbl, unit, _) in METRICS.items():
            v = pdaily[mk].mean()
            cohort = daily[mk].mean()
            pctile = (pagg[f"mean_{mk}"] < v).mean()
            rows.append({"Metric": lbl, "Patient avg": round(v, 1),
                         "Cohort avg": round(cohort, 1),
                         "Percentile": f"{pctile:.0%}"})
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)

    # -- Info & contact --
    with tabs[3]:
        info = {
            "Patient ID": p["patient_id"], "Name": p["name"], "Age": p["age"],
            "Sex": p["sex"], "Race / ethnicity": p["race_ethnicity"],
            "Region": p["region"], "Urbanicity": p["urbanicity"], "ZIP": p["zip"],
            "Email": p["email"], "Phone": p["phone"],
            "Height (cm)": p["height_cm"], "Weight (kg)": p["weight_kg"],
            "BMI": p["bmi"], "Hypertension": "Yes" if p["hypertension"] else "No",
            "Smoker": "Yes" if p["smoker"] else "No",
        }
        st.table(pd.DataFrame(info.items(), columns=["Field", "Value"]))


# ===========================================================================
# USER VIEW (patient-facing)
# ===========================================================================
elif section == "🧑 My health (user view)":
    st.title("My health")
    st.caption("A patient-facing view — pick which record is 'you'.")
    me = st.selectbox("I am", patients["patient_id"],
                      format_func=lambda x: f"{x} · {patients.loc[patients.patient_id==x,'name'].iloc[0]}")
    p = patients[patients["patient_id"] == me].iloc[0]
    mydaily = daily[daily["patient_id"] == me].sort_values("date")
    disclaimer()

    st.subheader(f"Hi {p['name'].split()[0]} 👋 — here's your year in review")
    c1, c2, c3 = st.columns(3)
    c1.metric("Avg resting HR", f"{mydaily['resting_hr'].mean():.0f} bpm")
    c2.metric("Avg daily steps", f"{mydaily['steps'].mean():,.0f}")
    c3.metric("Avg sleep", f"{mydaily['sleep_hours'].mean():.1f} h")

    st.markdown("**Your top wellness tips**")
    for i, item in enumerate(action_items(p), 1):
        st.markdown(f"{i}. {item}")

    metric = st.selectbox("See your trend for", list(METRICS),
                          format_func=lambda k: f"{METRICS[k][0]} ({METRICS[k][1]})")
    st.plotly_chart(metric_trend(mydaily, metric, daily[metric].mean()),
                    use_container_width=True)
    st.plotly_chart(seasonal_chart(mydaily, metric), use_container_width=True)


# ===========================================================================
# ABOUT & DATA
# ===========================================================================
else:
    st.title("About & data")
    st.download_button("⬇️ Download full synthetic cohort (ZIP)", data=zip_bytes(),
                       file_name="synthetic_cohort_500.zip", mime="application/zip",
                       type="primary")
    st.caption("patients.csv, daily_metrics.csv, cohort_combined.csv + docs.")
    st.divider()
    doc = ROOT / "CONSIDERATIONS.md"
    st.markdown(doc.read_text() if doc.exists() else "Methodology doc not found.")
