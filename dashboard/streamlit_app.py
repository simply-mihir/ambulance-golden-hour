"""GoldenHour AI: Streamlit dashboard.  Run: streamlit run dashboard/streamlit_app.py

Reads the same CityService as the REST API and the React dashboard, so every number matches.
"""

from __future__ import annotations

import html
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402
import plotly.express as px  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402

from dashboard import theme as T  # noqa: E402
from src.api.app import CityService  # noqa: E402

st.set_page_config(page_title="GoldenHour AI", page_icon="🚑", layout="wide", initial_sidebar_state="expanded")
T.register_plotly_template()
st.markdown(T.CSS, unsafe_allow_html=True)

STRATEGIES = {
    "underserved_population": "Maximum people covered",
    "equity_weighted": "Equity-weighted (favour poorly covered wards)",
    "top_population_nodes": "Most populous gaps",
    "core_underserved": "Core only (stations inside the core radius)",
}
MODES = {"ambulance_reach": "Ambulance reach (base to home)", "hospital_access": "Hospital access (home to hospital)"}
SPACING = 1000.0


@st.cache_resource(show_spinner="Loading road network and population (first run only)...")
def service() -> CityService:
    svc = CityService()
    svc.get_plan(svc.meta()["default_threshold_min"], "underserved_population", SPACING, svc.meta()["default_scenario"])
    return svc


svc = service()
meta = svc.meta()
fmt = lambda n: f"{n:,.0f}"  # noqa: E731
esc = html.escape


# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.markdown('<div class="brand">Golden<b>Hour</b> AI</div><div class="tagline">Emergency accessibility planner</div>',
                unsafe_allow_html=True)
    page = st.radio(
        "Section",
        ["Overview", "Coverage map", "Station siting", "Wards and equity", "Hospitals", "Emergency capability", "Algorithms", "Assumptions"],
        label_visibility="collapsed",
    )
    st.markdown("---")
    target = st.select_slider("Golden-hour target (minutes)", meta["thresholds_min"], value=meta["default_threshold_min"])
    delay = st.select_slider("Dispatch delay (minutes)", meta["dispatch_delay_options_min"], value=0,
                             help="Call handling and crew turnout. Travel budget = target minus delay.")
    threshold = max(1, target - delay)
    scen_names = {"free_flow": "Free flow", "normal": "Normal", "peak": "Peak", "measured": "Measured (calibrated)"}
    scen_names = {k: v for k, v in scen_names.items() if k in meta["traffic_scenarios"]}
    cal = meta.get("traffic_calibration") or {}
    scenario = st.radio(
        "Traffic scenario", list(scen_names), index=list(scen_names).index(meta["default_scenario"]),
        format_func=lambda s: f"{scen_names[s]}  (x{meta['traffic_scenarios'][s]})", horizontal=False,
        help=(cal.get("note") or "") if "measured" in scen_names else None,
    )
    busy = st.select_slider("Bases busy (share of the time)", meta["busy_options_pct"], value=0, format_func=lambda b: f"{b}%",
                            help="Chance the nearest base is already out on a call; the call then goes to the next-nearest base.")
    k = st.slider("New stations to add", 0, meta["max_k"], 3)
    strategy = st.selectbox("Siting objective", list(STRATEGIES), format_func=STRATEGIES.get)
    mode = st.selectbox("Travel question", list(MODES), format_func=MODES.get)
    st.markdown("---")
    st.caption("Times are estimated road travel times under an assumed congestion multiplier, "
               "not measured response times. See Assumptions.")

args = dict(threshold_min=threshold, k=k, mode=mode, scenario=scenario,
            candidate_strategy=strategy, min_candidate_spacing_m=SPACING, busy_pct=busy)

base_args = {k: v for k, v in args.copy().items() if k != "busy_pct"}  # only the overview models busy bases

@st.cache_data(show_spinner=False)
def _overview(**a):
    return svc.overview_v1(**a)


@st.cache_data(show_spinner=False)
def _cells(**a):
    return svc.coverage_cells(**a)


@st.cache_data(show_spinner=False)
def _wards(**a):
    return svc.wards(**a)["wards"]


@st.cache_data(show_spinner=False)
def _boundaries(**a):
    return svc.ward_boundaries(**a)


@st.cache_data(show_spinner=False)
def _optimize(threshold_min, k, strategy, scenario):
    return svc.optimize(threshold_min, k, strategy, SPACING, scenario)


def header(eyebrow: str, title: str, lede: str) -> None:
    st.markdown(f'<div class="eyebrow">{eyebrow}</div>', unsafe_allow_html=True)
    st.title(title)
    st.markdown(f'<div class="lede">{lede}</div>', unsafe_allow_html=True)
    st.caption("Call the hospital before you travel. Services and opening hours are graded from public sources, "
               "the hospital list may be incomplete, and no bed or specialist availability is known.")


def base_map(center=None, zoom=10.1, height=620) -> go.Figure:
    c = center or meta["center"]
    fig = go.Figure()
    fig.update_layout(
        map=dict(style="carto-positron", center=dict(lat=c[0], lon=c[1]), zoom=zoom),
        height=height, margin=dict(l=0, r=0, t=0, b=0), legend=dict(orientation="h", y=0.01, x=0.01, bgcolor="rgba(255,255,255,.85)"),
    )
    return fig


def add_markers(fig: go.Figure, hospitals, stations) -> None:
    if hospitals:
        fig.add_trace(go.Scattermap(
            lat=[h["lat"] for h in hospitals], lon=[h["lon"] for h in hospitals], mode="markers", name="Hospitals",
            marker=dict(size=9, color=T.HOSPITAL), text=[h["name"] for h in hospitals], hoverinfo="text"))
    if stations:
        fig.add_trace(go.Scattermap(
            lat=[s["lat"] for s in stations], lon=[s["lon"] for s in stations], mode="markers+text", name="Proposed stations",
            marker=dict(size=18, color=T.STATION), text=[str(s["rank"]) for s in stations], textfont=dict(color="white", size=11),
            hovertext=[f"Station {s['rank']}: {s['ward']}<br>+{s['marginal_population_gain']:,} people" for s in stations], hoverinfo="text"))


# ---------------------------------------------------------------- pages
def page_overview() -> None:
    o = _overview(**args)
    header("City overview", f"{meta['city']}: who can an ambulance reach in {threshold} minutes?", esc(o["mode_note"]))
    gain = o["population_covered_pct"] - o["baseline_covered_pct"]
    st.markdown(T.kpi_row([
        T.kpi("Population inside window", f"{o['population_covered_pct']:.1f}%",
              f'<span class="up">+{gain:.1f} pp</span> vs today ({o["baseline_covered_pct"]:.1f}%)' if k else "Current network", "accent"),
        *([T.kpi("Expected with %d%% bases busy" % o["availability"]["busy_pct"], f"{o['availability']['expected_covered_pct']:.1f}%",
                 f"today {o['availability']['baseline_expected_covered_pct']:.1f}%")] if o.get("availability") and o["availability"]["busy_pct"] else []),
        T.kpi("Core area (within %d km)" % o["core"]["radius_km"], f"{o['core']['covered_pct']:.1f}%",
              "edge ring excluded: hospitals just outside the map are not modelled"),
        T.kpi("People covered", f"{o['population_covered'] / 1e5:.1f} lakh", f"of {o['population_total'] / 1e5:.1f} lakh represented"),
        T.kpi("People beyond target", f"{o['population_uncovered'] / 1e5:.1f} lakh", f"{100 - o['population_covered_pct']:.1f}% of population", "warn"),
        T.kpi("Mean travel time", f"{o['weighted_mean_time_min']:.1f} min", f"median {o['weighted_median_time_min']:.1f} min"),
        T.kpi("Slowest 10% wait over", f"{o['weighted_p90_time_min']:.1f} min", "90th percentile"),
    ]), unsafe_allow_html=True)
    if k:
        st.markdown(f'<div class="card"><h4>{esc(o["wow_headline"])}</h4>Objective: {esc(STRATEGIES[strategy])}.</div>', unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("### Share of people reached by travel time")
        cdf = pd.DataFrame(o["cdf"])
        fig = px.area(cdf, x="minutes", y="pct")
        fig.update_traces(line_color=T.HOSPITAL, fillcolor="rgba(43,89,195,.15)")
        fig.add_vline(x=threshold, line_dash="dash", line_color=T.UNCOVERED, annotation_text=f"{threshold} min target")
        fig.update_layout(height=340, xaxis_title="Minutes", yaxis_title="% of people reached", yaxis_range=[0, 100])
        st.plotly_chart(fig, width="stretch")
    with c2:
        st.markdown("### Coverage as stations are added")
        pts = pd.DataFrame(o["optimization_curve"])
        fig = px.line(pts, x="k", y="coverage_pct", markers=True)
        fig.update_traces(line_color=T.COVERED, marker=dict(size=9))
        fig.add_trace(go.Scatter(x=[k], y=[pts.loc[pts.k == k, "coverage_pct"].iloc[0]] if k in set(pts.k) else [None],
                                 mode="markers", marker=dict(size=16, color=T.UNCOVERED, symbol="circle-open", line=dict(width=3)),
                                 name="Selected", showlegend=False))
        fig.update_layout(height=340, xaxis_title="New stations", yaxis_title=f"% within {threshold} min", xaxis=dict(dtick=1))
        st.plotly_chart(fig, width="stretch")

    st.markdown("### Travel-time distribution")
    h = pd.DataFrame(o["histogram"])
    fig = px.bar(h, x="bucket", y="population", text=h["pct"].map(lambda v: f"{v:.1f}%"))
    lower = [int(b.split("-")[0].rstrip("+")) for b in h["bucket"]]
    fig.update_traces(marker_color=[T.COVERED if lo < threshold else T.UNCOVERED for lo in lower], textposition="outside")
    fig.update_layout(height=320, xaxis_title="Minutes", yaxis_title="People")
    st.plotly_chart(fig, width="stretch")


def page_map() -> None:
    header("Coverage map", "Where the golden hour is missed",
           "Each dot is a cluster of residents, coloured by estimated ambulance travel time. Red areas are beyond your target.")
    c = _cells(**base_args)
    df = pd.DataFrame(c["cells"])
    layer = st.radio("Layer", ["Travel-time bands", "Ward coverage"], horizontal=True)
    fig = base_map()
    if layer == "Ward coverage":
        gj = _boundaries(**base_args)
        ids = [f["properties"]["ward_id"] for f in gj["features"]]
        fig.add_trace(go.Choroplethmap(
            geojson=gj, featureidkey="properties.ward_id", locations=ids,
            z=[f["properties"]["pct_beyond_target"] for f in gj["features"]], zmin=0, zmax=100,
            colorscale=[[0, "#D9EFE8"], [0.15, "#F7E3B5"], [1, T.UNCOVERED]], marker_opacity=0.6, marker_line_width=0.3,
            colorbar=dict(title="% beyond<br>target", thickness=12, len=0.5),
            text=[f["properties"]["name"] for f in gj["features"]],
            hovertemplate="%{text}<br>%{z:.0f}% beyond target<extra></extra>"))
    else:
        in_window = df["travel_time_min"] <= threshold
        for name, mask, color in ((f"Within {threshold} min", in_window, T.COVERED), (f"Beyond {threshold} min", ~in_window, T.UNCOVERED)):
            d = df[mask]
            fig.add_trace(go.Scattermap(
                lat=d["lat"], lon=d["lon"], mode="markers", name=name,
                marker=dict(size=(d["population"] ** 0.5 / 4).clip(4, 16), color=color, opacity=0.7),
                text=[f"{r.ward}<br>{r.travel_time_min:.1f} min · {r.population:,} people" for r in d.itertuples()], hoverinfo="text"))
    add_markers(fig, c["hospitals"] if st.toggle("Show hospitals", True) else [], c["placed_stations"] if k else [])
    st.plotly_chart(fig, width="stretch")
    st.caption("Population dots are a sample of the largest settlement clusters. Totals elsewhere use all 83,000 cells.")


def page_siting() -> None:
    header("Station siting", "Where should the next ambulance stations go?",
           "Sites maximise the people who newly fall inside the target window. The result is polished by a swap search and "
           "checked against a proven upper bound, so you can see how close to the best possible it is.")
    if k == 0:
        st.info("Move **New stations to add** above zero to see a plan.")
        return
    o = _optimize(threshold, k, strategy, scenario)
    op, eq = o["optimality"], o["equity"]
    st.markdown(T.kpi_row([
        T.kpi("People newly covered", f"{o['newly_covered_population'] / 1e5:.2f} lakh", f"{o['coverage_pct_before']:.1f}% to {o['coverage_pct_after']:.1f}%", "accent"),
        T.kpi("Mean travel time", f"{o['mean_time_after_min']:.1f} min", f"was {o['mean_time_before_min']:.1f} min"),
        T.kpi("Slowest 10%", f"{o['p90_time_after_min']:.1f} min", f"was {o['p90_time_before_min']:.1f} min"),
        T.kpi("Certified quality", f"{op['certified_fraction_of_optimum'] * 100:.0f}%", "at least this share of the best possible"),
    ]), unsafe_allow_html=True)

    left, right = st.columns([3, 2])
    with left:
        fig = base_map(height=520)
        c = _cells(**base_args)
        d = pd.DataFrame(c["cells"])
        late = d[d["travel_time_min"] > threshold]
        fig.add_trace(go.Scattermap(lat=late["lat"], lon=late["lon"], mode="markers", name=f"Still beyond {threshold} min",
                                    marker=dict(size=7, color=T.UNCOVERED, opacity=0.55), hoverinfo="skip"))
        add_markers(fig, c["hospitals"], o["sites"])
        st.plotly_chart(fig, width="stretch")
    with right:
        st.markdown("### Recommended sites")
        sites = pd.DataFrame(o["sites"])[["rank", "ward", "marginal_population_gain", "coverage_pct_after"]]
        sites["marginal_population_gain"] = sites["marginal_population_gain"].map(fmt)
        sites["coverage_pct_after"] = sites["coverage_pct_after"].map(lambda v: f"{v:.2f}%")
        sites.columns = ["#", "Ward", "New people", "Coverage after"]
        st.dataframe(sites, hide_index=True, width="stretch")
        st.markdown(
            f'<div class="card"><h4>How good is this plan?</h4>'
            f'Method: {esc(op["method"])}.<br>Greedy alone covers {fmt(op["greedy_newly_covered_population"])} new people; '
            f'after {op["swaps_applied"]} swap(s) it covers {fmt(op["refined_newly_covered_population"])} '
            f'({op["improvement_over_greedy_pct"]:+.2f}%).<br>'
            f'<span class="pill">At least {op["certified_fraction_of_optimum"] * 100:.0f}% of the best possible</span> '
            f'over {op["candidates_considered"]} candidate sites. The gap is a worst-case bound, the true optimum may be closer.</div>',
            unsafe_allow_html=True)

    st.markdown("### Fairness across wards")
    b, a = eq["before"], eq["after"]
    comp = pd.DataFrame({
        "Measure": ["Wards below 80% coverage", "People living in those wards", "10th-percentile ward coverage (%)", "Median ward coverage (%)"],
        "Today": [b["wards_below_80_pct"], b["people_in_wards_below_80_pct"], b["p10_ward_coverage_pct"], b["median_ward_coverage_pct"]],
        "With stations": [a["wards_below_80_pct"], a["people_in_wards_below_80_pct"], a["p10_ward_coverage_pct"], a["median_ward_coverage_pct"]],
    })
    st.dataframe(comp, hide_index=True, width="stretch")
    st.caption(f"{b['wards_considered']} wards with 5,000+ people. Choose the equity-weighted objective in the sidebar to trade a few "
               "headline points for fewer under-served wards.")
    st.markdown("### Wards that gain most")
    st.dataframe(pd.DataFrame(o["top_improved_wards"]), hide_index=True, width="stretch")


def page_wards() -> None:
    header("Wards and equity", "Which wards are left behind?", "Wards are OpenStreetMap polygons; people outside every polygon are excluded from the ranking.")
    df = pd.DataFrame([w for w in _wards(**base_args) if not w.get("unassigned") and w["total_population"] >= 1000])
    if df.empty:
        st.warning("No wards to show.")
        return
    c1, c2 = st.columns([3, 2])
    with c1:
        st.markdown("### Largest populations beyond target")
        top = df.sort_values("uncovered_population", ascending=False).head(15).iloc[::-1]
        fig = px.bar(top, x="uncovered_population", y="ward", orientation="h", color="pct_beyond_target",
                     color_continuous_scale=[[0, T.LATE], [1, T.UNCOVERED]], range_color=[0, 100])
        fig.update_layout(height=470, xaxis_title="People beyond target", yaxis_title="", coloraxis_colorbar=dict(title="% beyond", thickness=10))
        st.plotly_chart(fig, width="stretch")
    with c2:
        st.markdown("### How coverage is spread")
        fig = px.histogram(df, x="coverage_pct", nbins=20)
        fig.update_traces(marker_color=T.HOSPITAL)
        fig.update_layout(height=470, xaxis_title="Ward coverage %", yaxis_title="Wards")
        st.plotly_chart(fig, width="stretch")
    st.markdown("### All wards")
    q = st.text_input("Filter by name", "")
    view = df[df["ward"].str.contains(q, case=False, na=False)] if q else df
    st.dataframe(
        view[["ward", "total_population", "coverage_pct", "avg_response_min", "p90_response_min", "uncovered_population"]]
        .sort_values("coverage_pct").rename(columns={
            "ward": "Ward", "total_population": "People", "coverage_pct": "Coverage %",
            "avg_response_min": "Mean min", "p90_response_min": "p90 min", "uncovered_population": "Beyond target"}),
        hide_index=True, width="stretch",
        column_config={"Coverage %": st.column_config.ProgressColumn(format="%.0f%%", min_value=0, max_value=100)})


def page_hospitals() -> None:
    header("Hospitals", "Which hospitals anchor the network?",
           "Each person is assigned to the hospital with the fastest road route to them. Catchment is not capacity unless bed counts are supplied.")
    res = svc.hospitals(threshold, scenario)
    st.caption(res["note"])
    rows = pd.DataFrame(res["hospitals"])
    rows["within_pct"] = (100 * rows["within_target_population"] / rows["catchment_population"].clip(lower=1)).round(1)
    top = rows.sort_values("catchment_population", ascending=False).head(15).iloc[::-1]
    fig = px.bar(top, x="catchment_population", y="name", orientation="h", color="within_pct",
                 color_continuous_scale=[[0, T.UNCOVERED], [0.5, T.LATE], [1, T.COVERED]], range_color=[0, 100])
    fig.update_layout(height=520, xaxis_title="People whose nearest hospital this is", yaxis_title="",
                      coloraxis_colorbar=dict(title=f"% within<br>{threshold} min", thickness=10))
    st.plotly_chart(fig, width="stretch")
    cols = ["name", "catchment_population", "within_pct", "median_access_min", "p90_access_min", "wards_served", "emergency_department"]
    if res["capacity_known"]:
        cols += ["beds", "people_per_bed"]
    st.dataframe(rows[cols].rename(columns={"beds": "Beds", "people_per_bed": "People per bed","name": "Hospital", "catchment_population": "Catchment", "within_pct": f"% within {threshold} min",
                                  "median_access_min": "Median min", "p90_access_min": "p90 min", "wards_served": "Wards", "emergency_department": "ED tag"}),
                 hide_index=True, width="stretch")


def page_capability() -> None:
    header("Emergency capability", "Can the hospital treat the emergency?",
           "The nearest hospital is not always the right one. Each emergency needs specific services; this page shows who can treat what "
           "and how many people live within the target time of one that can.")
    labels = {k: v for k, v in meta["emergencies"].items()}
    c1, c2 = st.columns(2)
    emergency = c1.selectbox("Emergency", list(labels), index=list(labels).index("cardiac"), format_func=labels.get)
    evidence = c2.select_slider("Weakest evidence that still counts", meta["evidence_levels"], value=meta["default_evidence"],
                                help="confirmed: curated file. tagged: OpenStreetMap speciality. name: facility name. probable: large hospitals assumed to offer a wide range.")
    cov = svc.capability_coverage(threshold, scenario, evidence)
    cur = next(r for r in cov["emergencies"] if r["emergency"] == emergency)
    general = next(r for r in cov["emergencies"] if r["emergency"] == "general")
    st.markdown(T.kpi_row([
        T.kpi("Within the target of a hospital that can treat", f"{cur['covered_pct']:.1f}%", cur["why"], "accent"),
        T.kpi("Capable hospitals", f"{cur['capable_hospitals']}", f"of {cov['hospitals_in_network']} in the network"),
        T.kpi("People beyond", f"{cur['people_beyond'] / 1e5:.1f} lakh", f"{cur['gap_vs_general_pp']:.1f} points worse than any emergency ({general['covered_pct']:.1f}%)", "warn"),
        T.kpi("Core area", f"{cur['core_covered_pct']:.1f}%", "within the core radius"),
    ]), unsafe_allow_html=True)
    fig = px.bar(pd.DataFrame(cov["emergencies"]), x="covered_pct", y="label", orientation="h", range_x=[0, 100],
                 color_discrete_sequence=[T.COVERED])
    fig.update_layout(height=300, xaxis_title=f"% of people within {threshold} min of a hospital that can treat it", yaxis_title="")
    st.plotly_chart(fig, width="stretch")
    st.markdown("**How much the answer depends on evidence**")
    st.dataframe(pd.DataFrame([{"Emergency": r["label"], **{lv: r["by_evidence_pct"][lv] for lv in meta["evidence_levels"]}} for r in cov["emergencies"]]),
                 hide_index=True, width="stretch")
    st.caption("Hospitals marked as not verified have no confirmed source for their services or emergency hours: call before travelling.")
    st.caption("A wide spread means the hospital list is not verified enough to be precise. Supply a curated capability file (config capability.curated_csv) to narrow it.")
    rows = svc.capability_hospitals(emergency, evidence)["hospitals"]
    st.markdown(f"**Who can treat: {labels[emergency].lower()}**")
    st.dataframe(pd.DataFrame([{"Hospital": r["name"], "Can treat": "yes" if r["capable"] else "no", "Kind": r["facility_class"].replace("_", " "),
                                "Missing": "; ".join(r["missing"]), "Verification": r["notice"] or "Verified", "Capabilities": ", ".join(f"{c} ({e})" for c, e in r["capabilities"].items())} for r in rows]),
                 hide_index=True, width="stretch")
    with st.expander(f"{len(cov['excluded_facilities'])} listed facilities cannot receive an emergency patient and are left out"):
        st.write(", ".join(f"{f['name']} ({f['class'].replace('_', ' ')})" for f in cov["excluded_facilities"]))
    st.markdown("**Check a patient location**")
    a, b = st.columns(2)
    lat = a.number_input("Latitude", value=float(meta["center"][0]), format="%.5f")
    lon = b.number_input("Longitude", value=float(meta["center"][1]), format="%.5f")
    try:
        chk = svc.capability_check(lat, lon, emergency, scenario, evidence)
        st.info(chk["verdict"])
        if chk["nearest_any"] and chk["nearest_capable"]:
            st.write(f"Nearest of any kind: **{chk['nearest_any']['name']}** ({chk['nearest_any']['minutes']} min). "
                     f"Nearest that can treat: **{chk['nearest_capable']['name']}** ({chk['nearest_capable']['minutes']} min).")
        for k in ("nearest_capable", "nearest_any"):
            x = chk.get(k)
            if x and x.get("notice") and not (k == "nearest_any" and chk["nearest_capable"] and x["name"] == chk["nearest_capable"]["name"]):
                st.warning(f"{x['name']}: {x['notice']}")
    except Exception as exc:  # outside the network
        st.warning(str(getattr(exc, "message", exc)))


def page_algorithms() -> None:
    header("Algorithms", "Built from scratch, verified against references",
           "Binary min-heap, Dijkstra, A* with landmark bounds, multi-source Dijkstra and lazy-greedy siting are implemented without a graph library. "
           "NetworkX is used only to check answers.")
    try:
        b = svc.latest_benchmark()
    except Exception:
        st.warning("No benchmark stored. Run `python -m scripts.benchmark_algorithms`.")
        b = None
    if b:
        st.markdown(T.kpi_row([
            T.kpi("A* speedup (median)", f"{b['astar_median_speedup']:.1f}x", "vs Dijkstra", "accent"),
            T.kpi("Nodes expanded", f"{b['astar_mean_nodes'] / 1e3:.1f}k", f"Dijkstra {b['dijkstra_mean_nodes'] / 1e3:.0f}k"),
            T.kpi("Cost mismatches", str(b["validation_mismatches"]), f"{b['num_queries']} random queries"),
            T.kpi("Road graph", f"{b['graph_nodes'] / 1e3:.0f}k nodes", f"{b['graph_edges'] / 1e3:.0f}k directed edges"),
        ]), unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("### Query time")
            fig = go.Figure(go.Bar(x=["Dijkstra", "A* + landmarks"], y=[b["dijkstra_median_ms"], b["astar_median_ms"]],
                                   marker_color=[T.MUTED, T.HOSPITAL], text=[f"{b['dijkstra_median_ms']:.0f} ms", f"{b['astar_median_ms']:.0f} ms"], textposition="outside"))
            fig.update_layout(height=300, yaxis_title="Median ms per query")
            st.plotly_chart(fig, width="stretch")
        with c2:
            st.markdown("### Correctness checks")
            for ch in b["checks"]:
                st.markdown(f'<span class="pill{"" if ch["passed"] else " red"}">{"PASS" if ch["passed"] else "FAIL"}</span> {esc(ch["name"])}', unsafe_allow_html=True)
        if b.get("stale"):
            st.warning("The stored benchmark was run on a different graph.")

    st.markdown("### Try a route")
    st.caption("Fastest route from the nearest ambulance base to any point in the city, computed live.")
    c1, c2, c3 = st.columns([1, 1, 1])
    lat = c1.number_input("Latitude", 12.80, 13.15, 12.97, 0.01, format="%.4f")
    lon = c2.number_input("Longitude", 77.40, 77.80, 77.75, 0.01, format="%.4f")
    algo = c3.selectbox("Algorithm", ["astar", "dijkstra"])
    r = svc.route_v1(lat, lon, algo, k, threshold, mode=mode, scenario=scenario, candidate_strategy=strategy, compare=True)
    st.markdown(T.kpi_row([
        T.kpi("Travel time", f"{r['travel_time_min']:.1f} min", f"{r['distance_m'] / 1000:.1f} km by road", "accent"),
        T.kpi("From", esc(r["nearest_hospital_name"] or r["source_type"]), f"{r['source_type']}"),
        T.kpi("Nodes expanded", fmt(r["nodes_expanded"]), f"{r['runtime_ms']:.2f} ms"),
    ]), unsafe_allow_html=True)
    path = r["path_coords"]
    fig = base_map(center=[sum(p[0] for p in path) / len(path), sum(p[1] for p in path) / len(path)], zoom=11, height=440)
    fig.add_trace(go.Scattermap(lat=[p[0] for p in path], lon=[p[1] for p in path], mode="lines", line=dict(width=5, color=T.HOSPITAL), name="Route"))
    fig.add_trace(go.Scattermap(lat=[path[0][0]], lon=[path[0][1]], mode="markers", marker=dict(size=14, color=T.COVERED), name="Start"))
    fig.add_trace(go.Scattermap(lat=[path[-1][0]], lon=[path[-1][1]], mode="markers", marker=dict(size=14, color=T.UNCOVERED), name="Destination"))
    st.plotly_chart(fig, width="stretch")


def page_assumptions() -> None:
    header("Assumptions", "What these numbers do and do not mean",
           "Everything is a scenario output built from open data. This page lists the inputs and shows how far the results move when they are wrong.")
    q = meta["data_quality"]
    st.markdown(T.kpi_row([
        T.kpi("People represented", f"{q['population_represented'] / 1e6:.2f}M", "source: WorldPop 100 m"),
        T.kpi("Road network", f"{meta['graph_stats']['nodes'] / 1e3:.0f}k nodes", f"{q.get('road_source', '')} · {q.get('explicit_speed_edge_pct', 0):.0f}% edges with tagged speed"),
        T.kpi("Hospitals", str(meta["graph_stats"]["hospitals"]), "OSM emergency=yes"),
        T.kpi("Wards", str(meta["graph_stats"]["wards"]), "OSM polygons"),
    ]), unsafe_allow_html=True)
    tabs = st.tabs(["Sensitivity", "Robustness", "Method notes"])
    for tab, name in zip(tabs[:2], ["sensitivity.md", "robustness.md"]):
        with tab:
            f = ROOT / "docs" / name
            st.markdown(f.read_text(encoding="utf-8").split("\n", 1)[1] if f.exists() else f"Run `python -m scripts.{name[:-3]}`.")
    with tabs[2]:
        st.markdown(
            "- **Travel times** are road-network estimates, not dispatch times. No call handling, crew turnout, vehicle availability or live traffic.\n"
            "- **Traffic scenarios** are uniform multipliers (free flow 0.85, normal 1.0, peak 1.35). Peak is an assumption. "
            + (f"The Measured scenario (x{meta['traffic_calibration']['multiplier']}) comes from {meta['traffic_calibration']['trips_used']} observed trips: "
               f"{meta['traffic_calibration']['source']}. {meta['traffic_calibration'].get('note', '')}\n" if meta.get("traffic_calibration") else "\n") +
            "- **Population** is a modelled 2020 estimate (WorldPop, 100 m, building-constrained), placed on the nearest road node.\n"
            "- **Hospitals** are OSM facilities tagged `emergency=yes`, minus labs, dental, eye and similar clinics, plus 14 added from their own websites. The list may be incomplete: call the hospital before you travel. What each can treat is graded by evidence (Emergency capability page).\n"
            "- **Study area** is a 25 km circle. The outer ring is under-covered partly because hospitals beyond it are not in the model.\n"
            "- **Siting** uses lazy greedy plus 1-swap local search with a submodular upper bound; the bound is relative to the 250 candidate sites.")
        for note in q.get("notes", []):
            st.caption(esc(str(note)))


{"Overview": page_overview, "Coverage map": page_map, "Station siting": page_siting,
 "Wards and equity": page_wards, "Hospitals": page_hospitals, "Emergency capability": page_capability, "Algorithms": page_algorithms,
 "Assumptions": page_assumptions}[page]()

st.markdown(f'<div class="footer">GoldenHour AI · {esc(meta["city"])} · road data © OpenStreetMap contributors · population WorldPop (CC BY 4.0) · '
            f'a planning aid, not an operational dispatch system.</div>', unsafe_allow_html=True)
