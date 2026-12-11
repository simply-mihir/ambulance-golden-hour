"""Design tokens and shared styling for the Streamlit dashboard."""

from __future__ import annotations

import plotly.graph_objects as go
import plotly.io as pio

INK = "#14213D"        # deep navy: text, sidebar
MUTED = "#5B6677"
PAPER = "#F6F4EF"      # warm page background
SURFACE = "#FFFFFF"
BORDER = "#E4DFD3"
COVERED = "#1F8A70"    # teal green: inside the golden window
LATE = "#E9A23B"       # amber: 10-20 min
UNCOVERED = "#C8102E"  # emergency red: beyond target
HOSPITAL = "#2B59C3"
STATION = "#7B2CBF"    # proposed stations
BAND_COLORS = [COVERED, LATE, UNCOVERED, "#7A0A1E", "#3A0A12"]
HEAD_FONT = "Manrope, 'Segoe UI', sans-serif"
BODY_FONT = "Inter, 'Segoe UI', sans-serif"

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Manrope:wght@600;700;800&family=JetBrains+Mono:wght@500&display=swap');
html, body, [class*="css"], .stApp {{ font-family: {BODY_FONT}; color: {INK}; }}
h1, h2, h3, h4 {{ font-family: {HEAD_FONT}; letter-spacing: -0.01em; color: {INK}; }}
h1 {{ font-weight: 800; font-size: 2rem; margin-bottom: .15rem; }}
h2 {{ font-weight: 700; font-size: 1.25rem; margin-top: 1.6rem; }}
h3 {{ font-weight: 700; font-size: 1.05rem; }}
.block-container {{ padding-top: 2.2rem; max-width: 1280px; }}
header[data-testid="stHeader"] {{ background: transparent; }}

section[data-testid="stSidebar"] {{ background: {INK}; }}
section[data-testid="stSidebar"] * {{ color: #E8ECF4; }}
section[data-testid="stSidebar"] label, section[data-testid="stSidebar"] p {{ font-size: .86rem; }}
section[data-testid="stSidebar"] [data-testid="stSelectbox"] div, section[data-testid="stSidebar"] [data-testid="stSelectbox"] input {{
  background-color: #1F2F55 !important; color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important; border-color: #2E4272 !important; }}
section[data-testid="stSidebar"] [data-testid="stSelectbox"] svg {{ fill: #FFFFFF; }}
section[data-testid="stSidebar"] hr {{ border-color: #2E4272; }}
.brand {{ font-family: {HEAD_FONT}; font-weight: 800; font-size: 1.35rem; letter-spacing: -0.01em; }}
.brand b {{ color: #FF5A6E; font-weight: 800; }}
.tagline {{ font-size: .78rem; color: #9FB0D0; margin: -.2rem 0 1rem; }}

.eyebrow {{ font-family: {HEAD_FONT}; text-transform: uppercase; letter-spacing: .12em; font-size: .72rem;
  font-weight: 700; color: {UNCOVERED}; margin-bottom: .2rem; }}
.lede {{ font-size: 1.05rem; color: {MUTED}; max-width: 62rem; margin: .1rem 0 1.1rem; }}

.kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(158px, 1fr)); gap: 14px; margin: .6rem 0 1.2rem; }}
.kpi {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 14px; padding: 16px 18px 14px;
  box-shadow: 0 1px 2px rgba(20,33,61,.04); }}
.kpi .label {{ font-size: .74rem; text-transform: uppercase; letter-spacing: .08em; color: {MUTED}; font-weight: 600; }}
.kpi .value {{ font-family: 'JetBrains Mono', monospace; font-weight: 500; font-size: 1.85rem; color: {INK}; margin-top: 4px; }}
.kpi .sub {{ font-size: .8rem; color: {MUTED}; margin-top: 2px; }}
.kpi.accent {{ border-left: 5px solid {COVERED}; }}
.kpi.warn {{ border-left: 5px solid {UNCOVERED}; }}
.kpi .up {{ color: {COVERED}; font-weight: 600; }}

.card {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 14px; padding: 16px 20px; margin-bottom: 12px; }}
.card h4 {{ margin: 0 0 6px; font-size: .95rem; }}
.note {{ background: #FFF6E5; border: 1px solid #F1D9A6; border-radius: 12px; padding: 10px 14px; font-size: .86rem; color: #5F4510; }}
.pill {{ display: inline-block; padding: 2px 10px; border-radius: 999px; font-size: .74rem; font-weight: 600;
  background: #E7F4F0; color: {COVERED}; border: 1px solid #BFE3D9; }}
.pill.red {{ background: #FBE9EC; color: {UNCOVERED}; border-color: #F2BEC7; }}
.pill.blue {{ background: #E8EEFB; color: {HOSPITAL}; border-color: #C4D2F3; }}
.footer {{ color: {MUTED}; font-size: .78rem; margin-top: 2.5rem; border-top: 1px solid {BORDER}; padding-top: .8rem; }}

div[data-testid="stDataFrame"] {{ border: 1px solid {BORDER}; border-radius: 12px; overflow: hidden; }}
.stTabs [data-baseweb="tab-list"] {{ gap: 6px; }}
.stTabs [data-baseweb="tab"] {{ font-family: {HEAD_FONT}; font-weight: 700; }}
</style>
"""


def register_plotly_template() -> None:
    pio.templates["goldenhour"] = go.layout.Template(
        layout=dict(
            font=dict(family=BODY_FONT, color=INK, size=13),
            title=dict(font=dict(family=HEAD_FONT, size=15)),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            colorway=[HOSPITAL, COVERED, LATE, UNCOVERED, STATION],
            xaxis=dict(gridcolor="#ECE8DD", linecolor=BORDER, zeroline=False),
            yaxis=dict(gridcolor="#ECE8DD", linecolor=BORDER, zeroline=False),
            margin=dict(l=10, r=10, t=40, b=10),
            legend=dict(orientation="h", y=-0.2),
            hoverlabel=dict(font_family=BODY_FONT),
        )
    )
    pio.templates.default = "goldenhour"


def kpi(label: str, value: str, sub: str = "", kind: str = "") -> str:
    return f'<div class="kpi {kind}"><div class="label">{label}</div><div class="value">{value}</div><div class="sub">{sub}</div></div>'


def kpi_row(items: list[str]) -> str:
    return '<div class="kpis">' + "".join(items) + "</div>"
