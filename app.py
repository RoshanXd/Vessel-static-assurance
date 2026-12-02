"""Vessel Static Data Assurance dashboard (Streamlit).

Run with:  streamlit run app.py

Design and UI helpers follow the Voyage Emissions Estimator (same theme tokens,
KPI cards, Lucide icons), so both tools look like one suite. Like that app, it always
has data to show: synthetic demo data by default, or your own uploaded CSVs.
"""

from __future__ import annotations

import datetime as dt
import io

import altair as alt
import pandas as pd
import streamlit as st

from vsa import analytics, audit, pipeline, rules, synth
from vsa.positions import section_rows
from vsa.schema import BAY_COLUMNS, FIELD_BY_NAME, REFERENCE_COLUMNS, VESSEL_COLUMNS, XREF_FIELDS, data_dictionary

# Design tokens (kept in sync with .streamlit/config.toml and the Voyage Emissions Estimator)
NAVY, NAVY_2, TEAL, TEAL_LIGHT, ORANGE = "#0B1F33", "#13365A", "#0F766E", "#14B8A6", "#EA580C"
INK, MUTED, GRID = "#0F172A", "#64748B", "#E2E8F0"
RAG_COLORS = {"Red": "#DC2626", "Amber": "#D97706", "Green": "#16A34A"}
SEV_COLORS = {"Critical": "#B91C1C", "Major": "#D97706", "Minor": "#0369A1"}

ICONS = {
    "ship": '<path d="M12 10.19V14"/><path d="M12 2v3"/><path d="M19 13V7a2 2 0 0 0-2-2H7a2 2 0 0 0-2 2v6"/><path d="M19.38 20A11.6 11.6 0 0 0 21 14l-8.19-3.64a2 2 0 0 0-1.62 0L3 14a11.6 11.6 0 0 0 2.81 7.76"/><path d="M2 21c.6.5 1.2 1 2.5 1 2.5 0 2.5-2 5-2 1.3 0 1.9.5 2.5 1s1.2 1 2.5 1c2.5 0 2.5-2 5-2 1.3 0 1.9.5 2.5 1"/>',
    "alert": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
    "check": '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/>',
    "shield": '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/>',
    "list": '<path d="M3 12h.01"/><path d="M3 18h.01"/><path d="M3 6h.01"/><path d="M8 12h13"/><path d="M8 18h13"/><path d="M8 6h13"/>',
    "gauge": '<path d="m12 14 4-4"/><path d="M3.34 19a10 10 0 1 1 17.32 0"/>',
    "file": '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/>',
}


def icon(name: str, size: int = 20, color: str = "currentColor") -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
            f'stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>')


CSS = f"""
<style>
.block-container {{ padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1320px; }}
[data-testid="stHeader"] {{ background: transparent; }}
.hero {{ border-radius: 18px; padding: 24px 30px; color: #F8FAFC;
  background: radial-gradient(circle at 1px 1px, rgba(255,255,255,0.07) 1px, transparent 0) 0 0 / 22px 22px,
              linear-gradient(120deg, {NAVY} 0%, {NAVY_2} 55%, {TEAL} 100%);
  box-shadow: 0 10px 30px -12px rgba(11,31,51,0.45); }}
.hero-eyebrow {{ font-size: .75rem; letter-spacing: .14em; text-transform: uppercase; color: #5EEAD4; font-weight: 600; }}
.hero h1 {{ font-family: Manrope, sans-serif; font-size: 2rem; font-weight: 800; margin: 6px 0; color: #FFF; padding: 0; }}
.hero p {{ color: #CBD5E1; margin: 0; max-width: 780px; }}
.chips {{ display: flex; gap: 8px; flex-wrap: wrap; margin-top: 14px; }}
.chip {{ font-size: .78rem; font-weight: 600; padding: 4px 10px; border-radius: 999px; background: rgba(255,255,255,.10);
  border: 1px solid rgba(255,255,255,.16); color: #E2E8F0; }}
.kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin-top: 16px; }}
.kpi {{ background: #FFF; border: 1px solid {GRID}; border-radius: 14px; padding: 14px 16px; box-shadow: 0 1px 2px rgba(15,23,42,.04); }}
.kpi-label {{ font-size: .74rem; font-weight: 600; letter-spacing: .05em; text-transform: uppercase; color: {MUTED}; }}
.kpi-value {{ font-family: Manrope, sans-serif; font-size: 1.65rem; font-weight: 800; color: {INK}; font-variant-numeric: tabular-nums; }}
.kpi-value .unit {{ font-size: .9rem; font-weight: 600; color: {MUTED}; margin-left: 4px; }}
.kpi-sub {{ font-size: .8rem; color: {MUTED}; }}
.kpi.dark {{ background: linear-gradient(140deg, {NAVY} 0%, {NAVY_2} 100%); border-color: {NAVY}; }}
.kpi.dark .kpi-label {{ color: #94A3B8; }} .kpi.dark .kpi-value {{ color: #FFF; }} .kpi.dark .kpi-sub {{ color: #CBD5E1; }}
.rag {{ display: inline-flex; align-items: center; gap: 5px; font-size: .74rem; font-weight: 700; padding: 3px 9px; border-radius: 999px; }}
.rag.Red {{ background: #FEE2E2; color: #991B1B; }} .rag.Amber {{ background: #FEF3C7; color: #92400E; }} .rag.Green {{ background: #DCFCE7; color: #166534; }}
.note {{ display: flex; gap: 10px; padding: 12px 14px; border-radius: 12px; background: #F0FDFA; border: 1px solid #99F6E4; color: #134E4A; font-size: .9rem; margin: 8px 0 4px; }}
.warnbox {{ display: flex; gap: 10px; padding: 12px 14px; border-radius: 12px; background: #FFF7ED; border: 1px solid #FED7AA; color: #7C2D12; font-size: .9rem; margin: 8px 0 4px; }}
.section-title {{ font-family: Manrope, sans-serif; font-size: 1.08rem; font-weight: 700; color: {INK}; margin: 18px 0 4px; }}
.brand {{ display: flex; align-items: center; gap: 10px; padding: 4px 0 14px; border-bottom: 1px solid #1E4468; margin-bottom: 8px; }}
.brand-mark {{ width: 38px; height: 38px; border-radius: 10px; display: grid; place-items: center; background: linear-gradient(135deg, {TEAL_LIGHT}, {TEAL}); }}
.brand-name {{ font-family: Manrope, sans-serif; font-weight: 800; font-size: 1.02rem; color: #F8FAFC; line-height: 1.1; }}
.brand-sub {{ font-size: .74rem; color: #94A3B8; }}
.footer {{ margin-top: 30px; padding-top: 16px; border-top: 1px solid {GRID}; color: {MUTED}; font-size: .8rem; line-height: 1.6; }}
</style>
"""


def html(markup: str):
    st.markdown(" ".join(line.strip() for line in markup.splitlines()), unsafe_allow_html=True)


def kpi(label, value, unit="", sub="", dark=False):
    return (f'<div class="kpi{" dark" if dark else ""}"><div class="kpi-label">{label}</div>'
            f'<div class="kpi-value">{value}<span class="unit">{unit}</span></div><div class="kpi-sub">{sub}</div></div>')


def section(title):
    html(f'<div class="section-title">{title}</div>')


def chart_style(c):
    return (c.configure(font="Inter").configure_view(stroke=None)
            .configure_axis(labelColor=MUTED, titleColor=MUTED, gridColor=GRID, domainColor=GRID, tickColor=GRID,
                            labelFontSize=11, titleFontSize=12, titleFontWeight=500)
            .configure_legend(labelColor=INK, titleColor=MUTED, orient="bottom"))


def show(x) -> str:
    """Display value: blank for missing, whole numbers without a trailing .0."""
    if x is None or (isinstance(x, float) and x != x):
        return ""
    if isinstance(x, float) and x.is_integer():
        return f"{int(x):,}" if abs(x) >= 10_000 else str(int(x))
    return str(x)


def csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------

@st.cache_data(show_spinner=False)
def demo(n: int, seed: int):
    res = pipeline.run(n=n, seed=seed)
    r = res["synth"]
    return {
        "vessels": r.vessels, "bays": r.bays, "reference": r.reference, "bayplan": r.bayplan,
        "findings": res["findings"], "findings2": res["findings2"], "scores": res["scores"],
        "scores2": res["scores2"], "risk": res["risk"], "sample": res["sample"], "estimate": res["estimate"],
        "register": res["register"], "trail": res["trail"].to_frame(), "cycle": res["cycle"],
        "eval_recall": res["eval"]["recall_by_type"].reset_index(),
        "eval_internal": res["eval_internal"]["recall_by_type"].reset_index(),
        "overall_recall": res["eval"]["overall_recall"], "internal_recall": res["eval_internal"]["overall_recall"],
        "calibration": res["calibration"], "as_of": res["as_of"],
    }


@st.cache_data(show_spinner=False)
def check_uploaded(v_bytes: bytes, b_bytes: bytes | None, r_bytes: bytes | None, as_of: dt.date):
    read = lambda b: pd.read_csv(io.BytesIO(b), dtype={"imo_no": str, "mmsi": str, "call_sign": str})  # noqa: E731
    v = read(v_bytes)
    b = pd.read_csv(io.BytesIO(b_bytes)) if b_bytes else None
    ref = read(r_bytes) if r_bytes else None
    f = rules.run_rules(v, b, ref, as_of)
    return v, b, ref, f, audit.vessel_scores(v, f)


def templates():
    r = synth.generate(n=3, seed=99, rate=0.0)
    return r.vessels[VESSEL_COLUMNS], r.bays[BAY_COLUMNS], r.reference[REFERENCE_COLUMNS]


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------

st.set_page_config(page_title="Vessel Static Data Assurance", page_icon=":material/directions_boat:", layout="wide")
html(CSS)

with st.sidebar:
    html(f"""<div class="brand"><div class="brand-mark">{icon("shield", 22, "#FFFFFF")}</div>
    <div><div class="brand-name">Vessel Static</div><div class="brand-sub">Data assurance prototype</div></div></div>""")
    st.caption("Demo data")
    n = st.slider("Synthetic vessel profiles", 40, 400, 160, 20)
    seed = st.number_input("Random seed", 1, 999, 7, help="Change it to see a different synthetic fleet.")
    st.caption("All demo data is synthetic. No company data is used.")

with st.spinner("Running validation rules and audit…"):
    D = demo(n, int(seed))

k = analytics.kpis(D["vessels"], D["findings"], D["scores"])
html(f"""
<div class="hero"><div class="hero-eyebrow">Ship planning · master data quality</div>
<h1>Vessel Static Data Assurance</h1>
<p>Automated validation, cross-referencing and audit of vessel profiles (particulars and bay / row / tier structure)
before they are used for ship planning.</p>
<div class="chips"><span class="chip">{k['profiles']} profiles</span><span class="chip">{len(rules.RULES)} rules</span>
<span class="chip">Audit date {D['as_of']}</span><span class="chip">Synthetic demo data</span></div></div>""")

tabs = st.tabs(["Overview", "Findings", "Vessel drill-down", "Audit & recurrence", "Check your file", "Rules & dictionary"])

# ---------------------------------------------------------------- Overview
with tabs[0]:
    html('<div class="kpis">' + "".join([
        kpi("Profiles fit for planning", f"{k['green']}", f"/ {k['profiles']}", f"{k['clean_profiles_pct']:.0f}% have no findings"),
        kpi("Red: critical issues", k["red"], "", "Block before planning", dark=True),
        kpi("Amber: major issues", k["amber"], "", "Fix within SLA"),
        kpi("DQ score", f"{k['avg_dq_score']:.1f}", "/ 100", "Severity-weighted average"),
        kpi("Accuracy", f"{k['avg_accuracy']:.1f}", "%", "Fields matching documents"),
        kpi("Consistency", f"{k['avg_consistency']:.1f}", "%", f"Completeness {k['avg_completeness']:.1f}%"),
    ]) + "</div>")

    c1, c2 = st.columns([1.2, 1], gap="medium")
    with c1, st.container(border=True):
        section("Where the discrepancies are (Pareto by rule)")
        p = analytics.pareto(D["findings"], "rule_id", "rule_name")
        if len(p):
            order = list(p["rule_id"])
            bars = alt.Chart(p).mark_bar(color=NAVY_2, cornerRadiusEnd=3).encode(
                x=alt.X("rule_id:N", sort=order, title="Rule (hover for name)", axis=alt.Axis(labelAngle=0)),
                y=alt.Y("findings:Q", title="Findings"),
                tooltip=["rule_id", "rule_name", "findings", alt.Tooltip("cum_share:Q", format=".0%")])
            line = alt.Chart(p).mark_line(color=ORANGE, point=True).encode(
                x=alt.X("rule_id:N", sort=order), y=alt.Y("cum_share:Q", title="Cumulative share", axis=alt.Axis(format="%")))
            st.altair_chart(chart_style(alt.layer(bars, line).resolve_scale(y="independent").properties(height=330)),
                            width="stretch")
            n80 = int((p["cum_share"] < 0.8).sum()) + 1
            lead = p.iloc[0]
            st.caption(f"{n80} of {len(p)} rules account for 80% of findings. Largest: {lead.rule_id} "
                       f"({lead.rule_name}), {lead.share:.0%}.")
    with c2, st.container(border=True):
        section("Planning readiness by vessel size")
        s = D["scores"].groupby(["size_class", "planning_readiness"]).size().rename("profiles").reset_index()
        s["rank"] = s["planning_readiness"].map({"Red": 0, "Amber": 1, "Green": 2})
        st.altair_chart(chart_style(alt.Chart(s).mark_bar(size=26).encode(
            y=alt.Y("size_class:N", title=None, sort=["Feeder", "Panamax", "Neo-Panamax", "ULCV"]),
            x=alt.X("profiles:Q", stack="normalize", title="Share of profiles", axis=alt.Axis(format="%")),
            color=alt.Color("planning_readiness:N", title=None, legend=alt.Legend(orient="top"),
                            scale=alt.Scale(domain=list(RAG_COLORS), range=list(RAG_COLORS.values()))),
            order=alt.Order("rank:Q"),
            # Height includes legend and axis in Streamlit's fit-to-container sizing, so leave room.
            tooltip=["size_class", "planning_readiness", "profiles"]).properties(height=290)), width="stretch")
        section("Suggested root causes")
        rc = analytics.root_cause_summary(D["findings"])
        st.altair_chart(chart_style(alt.Chart(rc).mark_bar(color=TEAL, cornerRadiusEnd=3).encode(
            y=alt.Y("suggested_root_cause:N", sort="-x", title=None, axis=alt.Axis(labelLimit=240)),
            x=alt.X("findings:Q", title="Findings"),
            tooltip=["suggested_root_cause", "findings", "vessels", "critical"]).properties(height=34 * max(len(rc), 1))),
            width="stretch")

    with st.container(border=True):
        section("Not-ready rate by source channel")
        ch = analytics.segment_rates(D["scores"], "source_channel")
        st.dataframe(ch.rename(columns={"source_channel": "Source channel", "profiles": "Profiles", "red": "Red",
                                        "amber": "Amber", "avg_dq_score": "Avg DQ score",
                                        "findings_per_profile": "Findings / profile", "not_ready_pct": "Not ready %"}),
                     hide_index=True, width="stretch",
                     column_config={"Avg DQ score": st.column_config.NumberColumn(format="%.1f"),
                                    "Findings / profile": st.column_config.NumberColumn(format="%.2f"),
                                    "Not ready %": st.column_config.ProgressColumn(format="%.0f%%", min_value=0, max_value=100)})
        html(f'<div class="note">{icon("alert", 18, TEAL)}<div>Read this as a hypothesis to test, not a verdict: '
             'the synthetic data deliberately makes copied and scanned sources riskier, to show how the analysis would '
             'surface such a pattern in real audit data.</div></div>')

# ---------------------------------------------------------------- Findings
with tabs[1]:
    f = D["register"]
    c = st.columns(4)
    sev = c[0].multiselect("Severity", list(SEV_COLORS), default=list(SEV_COLORS))
    dim = c[1].multiselect("Dimension", sorted(f["dimension"].unique()), default=sorted(f["dimension"].unique()))
    rule_sel = c[2].multiselect("Rule", sorted(f["rule_id"].unique()))
    stat = c[3].multiselect("Status", audit.STATUSES, default=["Open", "Under review"])
    view = f[f["severity"].isin(sev) & f["dimension"].isin(dim) & f["status"].isin(stat)]
    if rule_sel:
        view = view[view["rule_id"].isin(rule_sel)]
    st.caption(f"{len(view)} of {len(f)} findings · statuses are simulated for the demo")
    cols = ["finding_id", "severity", "rule_id", "rule_name", "vessel_id", "vessel_name", "field", "location",
            "coded_value", "expected_value", "suggested_root_cause", "status", "due_date", "message"]
    st.dataframe(view[cols], hide_index=True, width="stretch", height=480)
    st.download_button("Download findings (CSV)", csv_bytes(view[cols]), "vessel_static_findings.csv", "text/csv",
                       icon=":material/download:", type="primary")

# ---------------------------------------------------------------- Vessel drill-down
with tabs[2]:
    sc = D["scores"].copy()
    sc["label"] = sc["vessel_id"] + " · " + sc["vessel_name"].astype(str) + " · " + sc["planning_readiness"]
    worst_first = sc.sort_values(["dq_score", "vessel_id"])
    choice = st.selectbox("Vessel profile (lowest DQ score first)", worst_first["label"])
    vid = choice.split(" · ")[0]
    srow = sc[sc["vessel_id"] == vid].iloc[0]
    vrow = D["vessels"][D["vessels"]["vessel_id"] == vid].iloc[0]
    vf = D["findings"][D["findings"]["vessel_id"] == vid]
    html('<div class="kpis">' + "".join([
        kpi("Planning readiness", f'<span class="rag {srow.planning_readiness}">{srow.planning_readiness}</span>', "",
            f"{srow.critical} critical · {srow.major} major · {srow.minor} minor"),
        kpi("DQ score", f"{srow.dq_score:.0f}", "/ 100", "Severity-weighted"),
        kpi("Accuracy", f"{srow.accuracy:.0f}", "%", "Against documentation"),
        kpi("Size class", srow.size_class, "", f"{vrow.teu_capacity} TEU nominal"),
    ]) + "</div>")

    left, right = st.columns([1, 1.15], gap="medium")
    with left, st.container(border=True):
        section("Particulars: coded vs documentation")
        ref = D["reference"]
        doc = ref[ref["imo_no"].astype(str) == str(vrow["imo_no"])]
        rows = []
        for fname in XREF_FIELDS:
            coded = vrow.get(fname)
            documented = doc.iloc[0][fname] if len(doc) else None
            flagged = not vf[(vf["field"] == fname)].empty
            rows.append({"": "⚠" if flagged else "✓", "Field": FIELD_BY_NAME[fname].label,
                         "Coded": show(coded), "Documented": show(documented)})
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", height=420,
                     column_config={"": st.column_config.TextColumn(width=30)})
        if doc.empty:
            html(f'<div class="warnbox">{icon("alert", 18, ORANGE)}<div>No documentation record under this IMO '
                 '(see rule X00).</div></div>')
    with right, st.container(border=True):
        section("Bay structure profile")
        vb = D["bays"][D["bays"]["vessel_id"] == vid].copy()
        flagged_locs = set(vf["location"].dropna())
        vb["loc"] = vb["bay"].map(lambda x: f"{int(x):02d}") + vb["section"]
        vb["issue"] = vb["loc"].isin(flagged_locs).map({True: "Finding", False: "OK"})
        vb["height"] = vb["tiers"].where(vb["section"] == "D", -vb["tiers"])
        vb["bay_label"] = vb["bay"].map(lambda x: f"{int(x):02d}")
        st.altair_chart(chart_style(alt.Chart(vb).mark_bar(width={"band": 0.85}).encode(
            x=alt.X("bay_label:N", title="Bay (bow → stern)", sort=sorted(vb["bay_label"].unique())),
            y=alt.Y("height:Q", title="Tiers (deck ↑ / hold ↓)"),
            color=alt.Color("issue:N", title=None, scale=alt.Scale(domain=["OK", "Finding"], range=[TEAL_LIGHT, "#DC2626"])),
            tooltip=["loc", "rows", "tiers", "tier_start", "row_00", "reefer_slots"]).properties(height=300)),
            width="stretch")
        st.caption("Bars above zero are deck stacks, below zero hold stacks. Red sections carry a finding. "
                   "Row numbering per section follows the ISO convention (00 centre, odd starboard, even port).")
        if len(vb):
            sel = st.selectbox("Inspect a bay section", vb["loc"])
            x = vb[vb["loc"] == sel].iloc[0]
            rows_list = section_rows(int(x["rows"]), bool(x["row_00"]))
            port = sorted([r for r in rows_list if r % 2 == 0 and r != 0], reverse=True)
            stbd = sorted([r for r in rows_list if r % 2 == 1])
            centre = ["00"] if 0 in rows_list else []
            st.code("Port  " + " ".join(f"{r:02d}" for r in port) + "  | " + " ".join(centre) + " |  "
                    + " ".join(f"{r:02d}" for r in stbd) + "  Starboard\n"
                    + f"Tiers {int(x['tier_start']):02d} … {int(x['tier_start'] + 2 * (x['tiers'] - 1)):02d}", language=None)
    section("Findings for this vessel")
    st.dataframe(vf[["severity", "rule_id", "rule_name", "field", "location", "coded_value", "expected_value", "message"]],
                 hide_index=True, width="stretch")

# ---------------------------------------------------------------- Audit
with tabs[3]:
    est = D["estimate"]
    cyc = D["cycle"]
    html('<div class="kpis">' + "".join([
        kpi("Audit sample", est["sample_size"], "profiles", f"{est['targeted_n']} risk-targeted + {est['n']} random"),
        kpi("Estimated error rate", f"{est['rate']:.0%}", "", f"95% CI {est['ci_low']:.0%}–{est['ci_high']:.0%}"),
        kpi("True rate (synthetic)", f"{est['true_rate']:.0%}", "", "Known only because data is synthetic", dark=True),
        kpi("Missed by rules, in sample", f"{est['missed_in_sample']}", f"/ {est['missed_by_rules']}",
            "What only the manual audit can catch"),
    ]) + "</div>")
    a, b = st.columns([1, 1], gap="medium")
    with a, st.container(border=True):
        section("Risk ranking and audit sample")
        st.dataframe(D["sample"][["sample_type", "vessel_id", "vessel_name", "risk_score", "days_since_verified",
                                  "size_class", "source_channel", "open_findings"]],
                     hide_index=True, width="stretch", height=360,
                     column_config={"risk_score": st.column_config.ProgressColumn("Risk", min_value=0, max_value=100, format="%.0f")})
        need = audit.required_sample_size(0.4, 0.10, population=len(D["vessels"]))
        st.caption(f"Risk = {', '.join(f'{k} {w:.0%}' for k, w in audit.RISK_WEIGHTS.items())}. "
                   f"To estimate a ~40% error rate within ±10 points you need ~{need} random profiles from "
                   f"{len(D['vessels'])}.")
    with b, st.container(border=True):
        section("Cycle 1 → cycle 2: what came back?")
        mix = pd.DataFrame({"Status": ["Persistent", "Recurring", "New"],
                            "Findings": [cyc["persistent"], cyc["recurring"], cyc["new"]]})
        st.altair_chart(chart_style(alt.Chart(mix).mark_bar(cornerRadiusEnd=3).encode(
            y=alt.Y("Status:N", sort=None, title=None), x=alt.X("Findings:Q"),
            color=alt.Color("Status:N", legend=None, scale=alt.Scale(domain=["Persistent", "Recurring", "New"],
                                                                      range=["#B91C1C", ORANGE, NAVY_2])),
            tooltip=["Status", "Findings"]).properties(height=200)), width="stretch")
        st.caption(f"Cycle 1: {cyc['cycle1']} findings, {cyc['resolved_from_cycle1']} resolved by cycle 2. "
                   "Persistent = not yet rectified; recurring = same vessel and rule came back.")
        br = cyc["by_rule"]
        st.dataframe(br[br["recurring_rule"]][["rule_id", "rule_name", "Cycle 1", "Cycle 2", "vessels_c1", "vessels_c2"]]
                     .rename(columns={"vessels_c1": "Vessels C1", "vessels_c2": "Vessels C2"}),
                     hide_index=True, width="stretch", height=260)
    with st.container(border=True):
        section("Rule engine performance against planted defects")
        rec = D["eval_recall"].merge(D["eval_internal"][["defect_type", "recall"]], on="defect_type",
                                     suffixes=("", "_internal"))
        long = rec.melt(id_vars="defect_type", value_vars=["recall", "recall_internal"], var_name="Rule set", value_name="Recall")
        long["Rule set"] = long["Rule set"].map({"recall": "All rules", "recall_internal": "Internal rules only"})
        st.altair_chart(chart_style(alt.Chart(long).mark_bar().encode(
            y=alt.Y("defect_type:N", title=None, sort=list(rec.sort_values("recall")["defect_type"])),
            x=alt.X("Recall:Q", axis=alt.Axis(format="%")), yOffset="Rule set:N",
            color=alt.Color("Rule set:N", scale=alt.Scale(range=[TEAL, "#94A3B8"])),
            tooltip=["defect_type", "Rule set", alt.Tooltip("Recall:Q", format=".0%")]).properties(height=520)),
            width="stretch")
        st.caption(f"Overall recall {D['overall_recall']:.0%} with documentation and bay plan checks vs "
                   f"{D['internal_recall']:.0%} with internal rules only. Zero recall on stack-weight keying "
                   "is a known control gap (stack weights are not in any documentation extract).")

# ---------------------------------------------------------------- Upload
with tabs[4]:
    html(f'<div class="note">{icon("file", 18, TEAL)}<div>Upload your own extract to run the same rules. '
         'Only <b>vessel_static.csv</b> is required; add the bay structure and documentation extract to enable '
         'structure and accuracy checks. Files stay in this session and are not stored.</div></div>')
    tv, tb, tr = templates()
    c = st.columns(3)
    c[0].download_button("Template: vessel_static.csv", csv_bytes(tv), "vessel_static.csv", "text/csv", icon=":material/download:")
    c[1].download_button("Template: bay_structure.csv", csv_bytes(tb), "bay_structure.csv", "text/csv", icon=":material/download:")
    c[2].download_button("Template: documentation_extract.csv", csv_bytes(tr), "documentation_extract.csv", "text/csv",
                         icon=":material/download:")
    u = st.columns(3)
    fv = u[0].file_uploader("vessel_static.csv", type="csv")
    fb = u[1].file_uploader("bay_structure.csv (optional)", type="csv")
    fr = u[2].file_uploader("documentation_extract.csv (optional)", type="csv")
    as_of = st.date_input("Audit date", value=dt.date.today())
    if fv:
        try:
            v, bb, rr, ff, ss = check_uploaded(fv.getvalue(), fb.getvalue() if fb else None,
                                               fr.getvalue() if fr else None, as_of)
        except Exception as e:  # show a readable error instead of a stack trace
            st.error(f"Could not check the file: {e}. Compare your columns with the template.")
        else:
            missing = [c for c in VESSEL_COLUMNS if c not in v.columns]
            if missing:
                st.warning(f"Columns missing from vessel_static.csv: {', '.join(missing)}")
            uk = analytics.kpis(v, ff, ss)
            html('<div class="kpis">' + "".join([
                kpi("Profiles", uk["profiles"]), kpi("Findings", uk["findings"], "", f"{uk['critical']} critical"),
                kpi("Red / Amber / Green", f"{uk['red']} / {uk['amber']} / {uk['green']}"),
                kpi("DQ score", f"{uk['avg_dq_score']:.1f}", "/ 100")]) + "</div>")
            st.dataframe(ff, hide_index=True, width="stretch")
            st.download_button("Download findings (CSV)", csv_bytes(ff), "findings.csv", "text/csv", type="primary",
                               icon=":material/download:")

# ---------------------------------------------------------------- Rules
with tabs[5]:
    section("Rule catalogue")
    st.dataframe(rules.rule_catalogue(), hide_index=True, width="stretch", height=420)
    section("Data dictionary and source-of-truth matrix")
    st.dataframe(data_dictionary(), hide_index=True, width="stretch", height=420)
    with st.expander("How the scores are calculated", icon=":material/functions:"):
        st.markdown(f"""
- **Completeness**: mandatory fields populated ÷ mandatory fields.
- **Accuracy**: cross-referenced fields matching documentation ÷ cross-referenced fields (0 if no document is found).
- **Consistency**: validity, consistency and uniqueness rules passed ÷ rules in those dimensions.
- **DQ score**: 100 minus a penalty for each distinct failed rule: Critical {audit.SEVERITY_PENALTY['Critical']},
  Major {audit.SEVERITY_PENALTY['Major']}, Minor {audit.SEVERITY_PENALTY['Minor']} (floored at 0). Severity-weighted,
  because a single wrong stack-weight limit matters more than a missing operator name.
- **Planning readiness**: Red if any Critical finding, Amber if any Major, otherwise Green.
- **Due dates**: Critical {audit.SLA_DAYS['Critical']} days, Major {audit.SLA_DAYS['Major']} days, Minor {audit.SLA_DAYS['Minor']} days.
""")

html("""<div class="footer">Prototype for a Vessel Static data assurance internship project. All data shown by default is synthetic;
no terminal or company data is used. Identification rules follow public standards (IMO number check digit, ITU MMSI MID
allocations, ISO 9711 bay/row/tier numbering). Icons <a href="https://lucide.dev" target="_blank">Lucide</a> (ISC);
fonts Inter &amp; Manrope (SIL OFL).</div>""")
