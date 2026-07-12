"""
Health Analytics Demo — interactive EDA of (synthetic) wearable + CGM data.

100% synthetic data. Built to mirror a real personal-health analytics project
without exposing anyone's data. Run with:  streamlit run src/app.py
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from synth_data import METRICS, build_daily_metrics, dataset_summary, load_cgm

st.set_page_config(page_title="Health Analytics Demo", page_icon="❤️", layout="wide")

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


@st.cache_data(show_spinner="Generating synthetic data…")
def get_data():
    dm = build_daily_metrics()
    return dm, dataset_summary(dm)


@st.cache_data(show_spinner=False)
def get_cgm():
    return load_cgm()


dm, summary = get_data()
cgm = get_cgm()

AVAILABLE = {k: v for k, v in METRICS.items()
             if k in dm.columns and dm[k].notna().sum() > 30}


def metric_picker(key: str, default: str = "resting_hr"):
    keys = list(AVAILABLE)
    idx = keys.index(default) if default in keys else 0
    choice = st.selectbox(
        "Metric", keys, index=idx,
        format_func=lambda k: f"{AVAILABLE[k]['label']} ({AVAILABLE[k]['unit']})",
        key=key,
    )
    return choice, AVAILABLE[choice]


# ---- Sidebar --------------------------------------------------------------
st.sidebar.title("❤️ Health Analytics")
page = st.sidebar.radio(
    "View",
    [
        "Overview",
        "Q1 · Heart rate over time",
        "Q2 · Seasonal patterns",
        "Q3 · Health trajectory phases",
        "Q4 · Stability vs. fluctuation",
        "🩸 CGM (glucose)",
    ],
)
st.sidebar.caption(
    f"{summary['date_min']:%b %Y} – {summary['date_max']:%b %Y}  ·  "
    f"{summary['total_records']:,} records"
)
st.sidebar.info("🧪 **Demo** — all data is synthetic. No real person's data.")


# ===========================================================================
# OVERVIEW
# ===========================================================================
if page == "Overview":
    st.title("Health Analytics — interactive demo")
    st.info(
        "🧪 This is a **public demo built entirely on synthetic data.** It mirrors "
        "a real personal-health analytics project (4 years of wearable metrics + a "
        "continuous glucose monitor report) so the analysis is realistic — but no "
        "real person's data is shown."
    )
    st.write(
        "Four (simulated) years of health data — heart rate, steps, sleep, activity, "
        "glucose, and more. Use the sidebar to explore each question."
    )

    c1, c2, c3 = st.columns(3)
    c1.metric("Total records", f"{summary['total_records']:,}")
    c2.metric("Record types", len(summary["type_counts"]))
    span_days = (summary["date_max"] - summary["date_min"]).days
    c3.metric("Time span", f"{span_days / 365:.1f} years")

    st.subheader("Records by type")
    counts = pd.DataFrame(summary["type_counts"].items(), columns=["type", "records"])
    fig = px.bar(counts, x="records", y="type", orientation="h")
    fig.update_layout(yaxis=dict(autorange="reversed"), height=450)
    st.plotly_chart(fig, use_container_width=True)


# ===========================================================================
# Q1 · HEART RATE OVER TIME
# ===========================================================================
elif page == "Q1 · Heart rate over time":
    st.title("Q1 · How has resting heart rate changed over 4 years?")
    st.caption(
        "Resting-HR proxy = the daily minimum heart rate from the wearable. "
        "A downward trend generally signals improving fitness."
    )

    df = dm.dropna(subset=["resting_hr"]).copy()
    window = st.slider("Rolling-average window (days)", 7, 90, 30, step=7)
    df["rolling"] = df["resting_hr"].rolling(window, min_periods=1).mean()

    fig = go.Figure()
    fig.add_scatter(x=df["day"], y=df["resting_hr"], mode="markers",
                    name="Daily resting HR", marker=dict(size=3, opacity=0.35))
    fig.add_scatter(x=df["day"], y=df["rolling"], mode="lines",
                    name=f"{window}-day average", line=dict(width=3))
    fig.update_layout(height=500, yaxis_title="Heart rate (bpm)", xaxis_title=None,
                      legend=dict(orientation="h", y=1.02, yanchor="bottom"))
    st.plotly_chart(fig, use_container_width=True)

    c1, c2, c3 = st.columns(3)
    c1.metric("Average resting HR", f"{df['resting_hr'].mean():.0f} bpm")
    first_yr = df[df["day"] < df["day"].min() + pd.Timedelta(days=365)]
    last_yr = df[df["day"] > df["day"].max() - pd.Timedelta(days=365)]
    delta = last_yr["resting_hr"].mean() - first_yr["resting_hr"].mean()
    c2.metric("First-year avg", f"{first_yr['resting_hr'].mean():.0f} bpm")
    c3.metric("Latest-year avg", f"{last_yr['resting_hr'].mean():.0f} bpm",
              delta=f"{delta:+.0f} bpm", delta_color="inverse")
    st.caption(f"Based on {len(df):,} days with valid resting-HR readings.")


# ===========================================================================
# Q2 · SEASONAL PATTERNS
# ===========================================================================
elif page == "Q2 · Seasonal patterns":
    st.title("Q2 · Are there seasonal patterns across the year?")
    st.caption("Averages the chosen metric by calendar month (pooled across "
               "all years) to reveal recurring seasonal cycles.")

    col, meta = metric_picker("q2_metric", default="steps")
    df = dm.dropna(subset=[col]).copy()
    df["month"] = df["day"].dt.month
    df["year"] = df["day"].dt.year

    monthly = df.groupby("month")[col].agg(["mean", "std", "count"]).reindex(range(1, 13))
    fig = go.Figure()
    fig.add_bar(x=MONTHS, y=monthly["mean"],
                error_y=dict(type="data", array=monthly["std"], visible=True),
                name=meta["label"])
    fig.update_layout(height=430, yaxis_title=f"{meta['label']} ({meta['unit']})",
                      title="Average by month (all years pooled)")
    st.plotly_chart(fig, use_container_width=True)

    pivot = df.pivot_table(index="year", columns="month", values=col, aggfunc="mean")
    pivot = pivot.reindex(columns=range(1, 13))
    heat = px.imshow(pivot, x=MONTHS, y=pivot.index.astype(str),
                     color_continuous_scale="Viridis", aspect="auto",
                     labels=dict(color=meta["unit"]))
    heat.update_layout(height=380, title="Month × year detail")
    st.plotly_chart(heat, use_container_width=True)

    hi, lo = monthly["mean"].idxmax(), monthly["mean"].idxmin()
    st.info(f"**Highest** on average in **{MONTHS[hi-1]}** "
            f"({monthly['mean'][hi]:.0f} {meta['unit']}), **lowest** in "
            f"**{MONTHS[lo-1]}** ({monthly['mean'][lo]:.0f} {meta['unit']}).")


# ===========================================================================
# Q3 · HEALTH TRAJECTORY PHASES
# ===========================================================================
elif page == "Q3 · Health trajectory phases":
    st.title("Q3 · What phases exist in the health trajectory?")
    st.caption("Smooths the metric over time and shades stretches where it is "
               "improving, declining, or holding steady.")

    col, meta = metric_picker("q3_metric", default="resting_hr")
    df = dm.dropna(subset=[col]).copy().set_index("day")

    smooth_win = st.slider("Smoothing window (days)", 14, 120, 45, step=7)
    s = df[col].resample("D").mean().interpolate(limit=14)
    smooth = s.rolling(smooth_win, min_periods=smooth_win // 2, center=True).mean()

    change = smooth.diff(smooth_win)
    thresh = 0.25 * smooth.std()
    raw = np.where(change > thresh, 1, np.where(change < -thresh, -1, 0))
    if not meta["higher_is_better"]:
        raw = -raw
    phase = pd.Series(raw, index=smooth.index)

    fig = go.Figure()
    fig.add_scatter(x=s.index, y=s.values, mode="markers",
                    name="Daily", marker=dict(size=3, opacity=0.25))
    fig.add_scatter(x=smooth.index, y=smooth.values, mode="lines",
                    name=f"{smooth_win}-day trend", line=dict(width=3, color="#111"))
    colors = {1: "rgba(0,170,90,0.12)", -1: "rgba(220,60,60,0.12)"}
    grp = (phase != phase.shift()).cumsum()
    for _, run in phase.groupby(grp):
        v = run.iloc[0]
        if v == 0 or pd.isna(v):
            continue
        fig.add_vrect(x0=run.index[0], x1=run.index[-1],
                      fillcolor=colors[v], line_width=0, layer="below")
    fig.update_layout(height=520, yaxis_title=f"{meta['label']} ({meta['unit']})",
                      legend=dict(orientation="h", y=1.02, yanchor="bottom"))
    st.plotly_chart(fig, use_container_width=True)
    st.markdown("🟩 **green = improving**  ·  🟥 **red = declining**  ·  "
                "unshaded = steady  *(direction accounts for whether higher or "
                "lower is healthier for this metric)*")

    counts = phase.value_counts(normalize=True)
    c1, c2, c3 = st.columns(3)
    c1.metric("Improving", f"{counts.get(1, 0):.0%} of days")
    c2.metric("Steady", f"{counts.get(0, 0):.0%} of days")
    c3.metric("Declining", f"{counts.get(-1, 0):.0%} of days")


# ===========================================================================
# Q4 · STABILITY VS. FLUCTUATION
# ===========================================================================
elif page == "Q4 · Stability vs. fluctuation":
    st.title("Q4 · Which markers are most stable vs. most variable?")
    st.caption("Ranks metrics by coefficient of variation (CV = std ÷ mean), a "
               "scale-free measure of spread. Lower = steadier.")

    rows = []
    for k, meta in AVAILABLE.items():
        s = dm[k].dropna()
        if len(s) < 30 or s.mean() == 0:
            continue
        rows.append({"metric": meta["label"], "cv": s.std() / s.mean(),
                     "mean": s.mean(), "unit": meta["unit"], "n": len(s)})
    rank = pd.DataFrame(rows).sort_values("cv")

    fig = px.bar(rank, x="cv", y="metric", orientation="h", color="cv",
                 color_continuous_scale="RdYlGn_r",
                 labels={"cv": "Coefficient of variation"})
    fig.update_layout(height=430, yaxis=dict(autorange="reversed"),
                      coloraxis_showscale=False)
    st.plotly_chart(fig, use_container_width=True)

    c1, c2 = st.columns(2)
    c1.metric("Most stable", rank.iloc[0]["metric"], f"CV {rank.iloc[0]['cv']:.2f}")
    c2.metric("Most variable", rank.iloc[-1]["metric"], f"CV {rank.iloc[-1]['cv']:.2f}")
    st.dataframe(
        rank.assign(cv=rank["cv"].round(3), mean=rank["mean"].round(1))
            .rename(columns={"cv": "CV", "mean": "avg", "n": "days"}),
        hide_index=True, use_container_width=True)


# ===========================================================================
# CGM (GLUCOSE)
# ===========================================================================
elif page == "🩸 CGM (glucose)":
    st.title("🩸 Continuous glucose monitor — 14-day report")
    s = cgm["summary"]
    tir = cgm["time_in_range"]
    lo, hi = cgm["targets"]["low"], cgm["targets"]["high"]
    tir_target = tir["Target (70-180)"]
    below = tir["Very Low (<54)"] + tir["Low (54-69)"]
    above = tir["High (181-250)"] + tir["Very High (>250)"]
    st.caption(f"{cgm['device']} · {cgm['period']['start']} → {cgm['period']['end']} "
               f"({cgm['period']['days']} days). AGP-style read-out. "
               "Synthetic data — not medical advice.")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Average glucose", f"{s['avg_glucose']} mg/dL")
    c2.metric("GMI (est. A1C)", f"{s['gmi_pct']}%", help="Goal ≤7.0%")
    c3.metric("Time in range", f"{tir_target}%", help="70–180 mg/dL · goal >70%")
    c4.metric("Variability (CV)", f"{s['cv_pct']}%", help="Lower = steadier · goal ≤36%")

    # --- Time in Range bar ---
    st.subheader("Time in ranges")
    tir_colors = {"Very Low (<54)": "#7e1e9c", "Low (54-69)": "#e03b3b",
                  "Target (70-180)": "#2ca02c", "High (181-250)": "#f5c518",
                  "Very High (>250)": "#e8830c"}
    fig = go.Figure()
    for band, pct in tir.items():
        fig.add_bar(x=[pct], y=["Time in range"], orientation="h", name=band,
                    marker_color=tir_colors[band],
                    text=f"{band}: {pct}%" if pct > 0 else "",
                    textposition="inside", insidetextanchor="middle")
    fig.update_layout(barmode="stack", height=180, xaxis_title="% of readings",
                      xaxis=dict(range=[0, 100]), showlegend=True,
                      legend=dict(orientation="h", y=-0.4))
    st.plotly_chart(fig, use_container_width=True)
    control = "excellent" if tir_target >= 90 else "good" if tir_target >= 70 else "below goal"
    low_txt = "no lows" if below == 0 else f"only {below}% mild lows"
    st.success(f"**{tir_target}% in target** with {low_txt} — {control} control. "
               f"{above}% mildly high.")

    # --- GMI gauge ---
    st.subheader("GMI — estimated A1C vs. management goal")
    gfig = go.Figure(go.Indicator(
        mode="gauge+number", value=s["gmi_pct"], number={"suffix": "%"},
        gauge={"axis": {"range": [5, 9]}, "bar": {"color": "#1f6feb"},
               "steps": [{"range": [5, 6.5], "color": "rgba(0,170,90,0.35)"},
                         {"range": [6.5, 7], "color": "rgba(245,197,24,0.45)"},
                         {"range": [7, 9], "color": "rgba(232,59,59,0.35)"}],
               "threshold": {"line": {"color": "black", "width": 3},
                             "thickness": 0.85, "value": 7}}))
    gfig.update_layout(height=280, margin=dict(t=10, b=10))
    st.plotly_chart(gfig, use_container_width=True)
    zone = ("green (well within goal)" if s["gmi_pct"] <= 6.5
            else "amber (near goal)" if s["gmi_pct"] <= 7 else "red (above goal)")
    st.caption(f"GMI estimates lab A1C from average glucose. The black line is the "
               f"**≤7% management goal**. The value **{s['gmi_pct']}%** sits in the "
               f"{zone} zone.")

    # --- Diurnal pattern ---
    st.subheader("Typical day — average glucose by time")
    dd = cgm["diurnal_df"].copy()
    dd_wrap = pd.concat([dd, dd.iloc[[0]].assign(hour=24)], ignore_index=True)
    fig = go.Figure()
    fig.add_hrect(y0=lo, y1=hi, fillcolor="rgba(0,170,90,0.10)", line_width=0,
                  annotation_text="target 70–180", annotation_position="top left")
    fig.add_scatter(x=dd_wrap["hour"], y=dd_wrap["avg"], mode="lines+markers",
                    line=dict(width=3, color="#1f6feb"), name="Avg glucose")
    peak = dd.loc[dd["avg"].idxmax()]
    trough = dd.loc[dd["avg"].idxmin()]
    fig.update_layout(height=430, yaxis_title="Glucose (mg/dL)",
                      xaxis=dict(title="Hour of day", tickmode="array",
                                 tickvals=[0, 4, 8, 12, 16, 20, 24],
                                 ticktext=["12am", "4am", "8am", "12pm", "4pm", "8pm", "12am"]))
    st.plotly_chart(fig, use_container_width=True)
    st.info(f"Glucose is **lowest overnight** (~{trough['avg']:.0f} at "
            f"{int(trough['hour'])}:00) and **peaks in the afternoon** "
            f"(~{peak['avg']:.0f} at {int(peak['hour'])}:00) — a classic post-meal "
            "rise. The average curve stays inside the target band.")

    # --- 14-day daily trend ---
    st.subheader("Daily average over the 14 days")
    daily = cgm["daily_df"]
    fig = go.Figure()
    fig.add_hrect(y0=lo, y1=hi, fillcolor="rgba(0,170,90,0.10)", line_width=0)
    fig.add_scatter(x=daily["date"], y=daily["avg"], mode="lines+markers",
                    line=dict(width=3, color="#1f6feb"), name="Daily avg")
    fig.update_layout(height=400, yaxis_title="Glucose (mg/dL)", xaxis_title=None)
    st.plotly_chart(fig, use_container_width=True)
    trend = daily["avg"].iloc[-1] - daily["avg"].iloc[0]
    st.info(f"Daily average moved from **{daily['avg'].iloc[0]:.0f} → "
            f"{daily['avg'].iloc[-1]:.0f} mg/dL** over two weeks ({trend:+.0f}), "
            f"with a high of {daily['avg'].max():.0f} on "
            f"{daily.loc[daily['avg'].idxmax(), 'date']:%b %-d}.")

    with st.expander("Sensor engagement (scans per day)"):
        fig = px.bar(daily, x="date", y="scans")
        fig.update_layout(height=300, yaxis_title="Scans / views", xaxis_title=None)
        st.plotly_chart(fig, use_container_width=True)
        st.caption(f"Averaged {s['avg_scans_per_day']} checks/day; sensor active "
                   f"{s['time_cgm_active_pct']}% of the time. Scans reflect how "
                   "often the user *looked* — the sensor records continuously.")

    # --- Goals scorecard ---
    st.subheader("Measured against clinical goals")
    goals = [
        {"Metric": "Time in range (70–180)", "Value": f"{tir_target}%", "Goal": ">70%", "met": tir_target > 70},
        {"Metric": "Time low (<70)", "Value": f"{below}%", "Goal": "<4%", "met": below < 4},
        {"Metric": "Time high (>180)", "Value": f"{above}%", "Goal": "<25%", "met": above < 25},
        {"Metric": "Variability (CV)", "Value": f"{s['cv_pct']}%", "Goal": "≤36%", "met": s["cv_pct"] <= 36},
        {"Metric": "GMI (est. A1C)", "Value": f"{s['gmi_pct']}%", "Goal": "≤7%", "met": s["gmi_pct"] <= 7},
    ]
    score = pd.DataFrame(goals)
    score["Status"] = score["met"].map({True: "✅ Met", False: "⚠️ Off goal"})
    met_count = int(score["met"].sum())
    st.dataframe(score.drop(columns="met"), hide_index=True, use_container_width=True)
    st.caption(f"**{met_count} of {len(goals)} clinical targets met.**")

    # --- Interpretation ---
    st.subheader("📋 Summary — what this data suggests")
    safety = ("**zero low-glucose events**" if s["low_glucose_events"] == 0
              else f"**{s['low_glucose_events']} brief low-glucose event(s)**")
    st.markdown(f"""
Over these **14 days**, the picture is one of **well-managed glucose**:

- **Overall control.** Average glucose **{s['avg_glucose']} mg/dL**, estimated A1C
  (GMI) **{s['gmi_pct']}%** — {'inside' if s['gmi_pct'] <= 7 else 'above'} the ≤7%
  management goal; met **{met_count} of {len(goals)}** standard targets.
- **Safety.** **{tir_target}% time in range** with {safety} — lows are the more
  dangerous direction, so this is reassuring.
- **Stability.** Variability (CV **{s['cv_pct']}%**) is {'under' if s['cv_pct'] <= 36 else 'over'}
  the 36% threshold — glucose is {'steady' if s['cv_pct'] <= 36 else 'swingy'}.
- **Pattern to watch.** Glucose peaks (**~{dd['avg'].max():.0f} mg/dL**) in the
  afternoon — a post-meal rise worth looking at if flattening it is a goal.

**Bottom line:** a well-controlled two-week snapshot; the main opportunity is the
afternoon peak.
""")
    st.warning("⚠️ Synthetic data, shown for demonstration. This is **not medical "
               "advice or a diagnosis.**", icon="⚠️")
