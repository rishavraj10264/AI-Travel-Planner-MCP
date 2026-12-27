"""MCP AI Travel Planner — a polished, self-contained trip planning dashboard.

Demo mode is an offline planning draft with no API keys or external services.
Full mode uses the original Agno + Ollama + MCP architecture for tool-assisted
research.  The UI is intentionally available in both modes.

Run with::

    streamlit run app.py
"""

from __future__ import annotations

import asyncio
import base64
import html
import json
import math
import os
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from textwrap import dedent
from typing import Any

import streamlit as st

from maps_service import MapsAPIError, compute_route_legs, get_place_details, research_place, search_places
from weather_service import WeatherError, packing_tips, weather_for_destination, weather_to_markdown
from planner import (
    ACCOMMODATION_OPTIONS,
    PACE_OPTIONS,
    PREFERENCE_OPTIONS,
    STYLE_OPTIONS,
    build_demo_plan,
    format_inr,
    generate_ics_content,
    plan_to_ics,
    plan_to_json,
    plan_to_markdown,
)


DEMO_MODE = "Demo (offline — no keys needed)"
FULL_MODE = "Full MCP + Ollama"


# A small, dependency-free design system.  Streamlit's native components stay
# accessible; the custom classes give the output a warm editorial feel.
STYLE = r"""
<style>
:root {
  --ink: #173b4d;
  --muted: #647b88;
  --teal: #0f766e;
  --teal-dark: #0b5752;
  --mint: #e7f4ef;
  --coral: #ef7d63;
  --cream: #f7faf8;
  --line: #dce9e4;
}
.stApp, [data-testid="stAppViewContainer"] {
  background: linear-gradient(180deg, #f4f9f7 0%, #fbfcfb 48%, #f4f8f7 100%);
  color: var(--ink);
}
[data-testid="stHeader"] { background: transparent; }
.block-container { max-width: 1180px; padding: 1.5rem 2.2rem 5rem; }
[data-testid="stSidebar"] {
  background: #eef7f3;
  border-right: 1px solid var(--line);
}
[data-testid="stSidebar"] .stMarkdown { color: var(--ink); }
[data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3 { color: var(--ink); }
.hero {
  position: relative;
  isolation: isolate;
  overflow: hidden;
  min-height: 370px;
  border-radius: 28px;
  padding: 2.25rem 2.5rem 2rem;
  color: white;
  background: #102f3d;
  box-shadow: 0 24px 60px rgba(23, 59, 77, .22);
  margin-bottom: 1.5rem;
}
.hero-art {
  position: absolute;
  inset: 0;
  z-index: 0;
  width: 100%;
  height: 100%;
  object-fit: contain;
  object-position: right center;
}
.hero-overlay {
  position: absolute;
  inset: 0;
  z-index: 1;
  background: linear-gradient(90deg, rgba(12,39,52,.99) 0%, rgba(12,39,52,.94) 29%, rgba(12,39,52,.48) 57%, rgba(12,39,52,.04) 100%), linear-gradient(0deg, rgba(10,35,45,.22), transparent 65%);
}
.hero-copy { position: relative; z-index: 2; max-width: 580px; }
.hero-top { display: flex; align-items: center; justify-content: space-between; gap: 1rem; position: relative; z-index: 2; }
.hero-kicker { font-size: .72rem; font-weight: 800; letter-spacing: .16em; color: #d8fff1; }
.hero-pill { font-size: .66rem; font-weight: 700; letter-spacing: .08em; padding: .45rem .7rem; border: 1px solid rgba(255,255,255,.35); border-radius: 999px; color: #effff9; }
.hero h1 { color: white; font-size: clamp(2rem, 3.6vw, 3rem); line-height: 1.06; letter-spacing: -.045em; margin: 1.25rem 0 .75rem; max-width: 560px; position: relative; z-index: 2; }
.hero h1 span { color: #c9f5df; }
.hero p { color: #e2f5ee; font-size: 1rem; max-width: 510px; line-height: 1.55; position: relative; z-index: 2; }
.hero-features { display: flex; flex-wrap: wrap; gap: .55rem; margin-top: 1.35rem; position: relative; z-index: 2; max-width: 540px; }
.hero-features span { background: rgba(255,255,255,.13); border: 1px solid rgba(255,255,255,.18); border-radius: 999px; padding: .42rem .7rem; font-size: .76rem; color: #f0fff9; backdrop-filter: blur(8px); }
.hero-float {
  position: absolute;
  z-index: 3;
  display: flex;
  flex-direction: column;
  gap: .18rem;
  padding: .75rem .9rem;
  border: 1px solid rgba(255,255,255,.35);
  border-radius: 16px;
  background: rgba(237,255,248,.17);
  color: white;
  box-shadow: 0 14px 28px rgba(4,24,32,.22);
  backdrop-filter: blur(14px);
  transform: rotate(-5deg);
}
.hero-float span { font-size: .58rem; font-weight: 850; letter-spacing: .12em; color: #d8fff1; }
.hero-float strong { font-size: .9rem; font-weight: 850; letter-spacing: -.02em; }
.hero-float-one { right: 4%; bottom: 10%; }
.hero-float-two { right: 31%; top: 10%; transform: rotate(5deg); }
.hero-float-two strong { font-size: .75rem; }
.side-brand { padding: .6rem .2rem 1.2rem; }
.side-brand-mark { display: inline-flex; align-items: center; justify-content: center; width: 38px; height: 38px; border-radius: 12px; background: var(--teal); color: white; font-size: 1.25rem; margin-bottom: .65rem; }
.side-brand-name { font-size: 1.12rem; font-weight: 800; letter-spacing: -.02em; }
.side-brand-sub { color: var(--muted); font-size: .78rem; margin-top: .2rem; }
.form-card { margin: 0 0 1.5rem; }
.form-heading { font-size: 1.25rem; font-weight: 800; letter-spacing: -.025em; margin-bottom: .2rem; }
.form-subheading { color: var(--muted); font-size: .88rem; margin-bottom: 1rem; }
[data-testid="stForm"] {
  background: rgba(255,255,255,.88);
  border: 1px solid var(--line);
  border-radius: 22px;
  padding: 1.35rem 1.4rem 1.1rem;
  box-shadow: 0 8px 24px rgba(23,59,77,.05);
}
[data-testid="stForm"] label p { color: var(--ink); font-weight: 650; }
.stButton > button, .stDownloadButton > button, [data-testid="stFormSubmitButton"] > button {
  border-radius: 13px !important;
  font-weight: 750 !important;
  letter-spacing: -.01em;
  min-height: 2.65rem;
  transition: transform .15s ease, box-shadow .15s ease;
}
.stButton > button:hover, .stDownloadButton > button:hover, [data-testid="stFormSubmitButton"] > button:hover { transform: translateY(-1px); }
button[kind="primary"], [data-testid="stFormSubmitButton"] > button[kind="primary"] {
  background: linear-gradient(110deg, var(--teal), #19958a) !important;
  border: none !important;
  box-shadow: 0 7px 18px rgba(15,118,110,.2);
}
.plan-header { display: flex; justify-content: space-between; align-items: flex-start; gap: 1rem; margin: 2rem 0 1rem; }
.plan-kicker { color: var(--teal); font-size: .7rem; font-weight: 850; letter-spacing: .13em; text-transform: uppercase; margin-bottom: .35rem; }
.plan-header h2 { font-size: 2rem; line-height: 1.1; letter-spacing: -.04em; margin: 0 0 .35rem; color: var(--ink); }
.plan-header p { color: var(--muted); margin: 0; font-size: .9rem; }
.plan-stamp { flex-shrink: 0; padding: .65rem .85rem; border-radius: 14px; background: var(--mint); color: var(--teal-dark); font-size: .75rem; font-weight: 800; text-align: center; }
.notice { border-radius: 14px; padding: .8rem 1rem; margin: .75rem 0 1rem; font-size: .86rem; line-height: 1.45; }
.notice.sample { background: #fff5df; border: 1px solid #f3dfb2; color: #79591b; }
.notice.live { background: #e9f7f1; border: 1px solid #c6e9da; color: #17634f; }
.kpi-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: .75rem; margin: 1rem 0 1.5rem; }
.kpi { background: white; border: 1px solid var(--line); border-radius: 17px; padding: 1rem; min-height: 112px; box-shadow: 0 5px 16px rgba(23,59,77,.04); }
.kpi-label { color: var(--muted); font-size: .65rem; font-weight: 850; letter-spacing: .1em; text-transform: uppercase; }
.kpi-value { color: var(--ink); font-size: 1.45rem; font-weight: 850; letter-spacing: -.045em; margin: .45rem 0 .25rem; }
.kpi-note { color: var(--muted); font-size: .72rem; line-height: 1.35; }
.section-heading { display: flex; align-items: center; gap: .65rem; margin: 1.6rem 0 .75rem; color: var(--ink); font-size: 1.15rem; font-weight: 850; letter-spacing: -.025em; }
.section-number { display: inline-flex; align-items: center; justify-content: center; width: 29px; height: 29px; border-radius: 9px; background: var(--mint); color: var(--teal); font-size: .72rem; font-weight: 850; }
.summary-card { background: linear-gradient(115deg, #e9f6f0, #f7fbf8); border: 1px solid #d4ebe1; border-radius: 18px; padding: 1.15rem 1.25rem; color: #284f58; font-size: .96rem; line-height: 1.6; }
.highlight-list { list-style: none; padding: 0; margin: .8rem 0 0; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: .55rem; }
.highlight-list li { background: white; border: 1px solid var(--line); border-radius: 12px; padding: .7rem .8rem; color: #42616c; font-size: .82rem; line-height: 1.4; }
.highlight-list li:before { content: "✦"; color: var(--coral); margin-right: .45rem; }
.data-table { width: 100%; border-collapse: separate; border-spacing: 0; overflow: hidden; border: 1px solid var(--line); border-radius: 14px; font-size: .82rem; }
.data-table th { background: #edf6f2; color: #3c626a; text-align: left; font-size: .68rem; letter-spacing: .06em; text-transform: uppercase; padding: .75rem .85rem; }
.data-table td { background: white; color: #365762; padding: .75rem .85rem; border-top: 1px solid #edf2ef; vertical-align: top; line-height: 1.4; }
.data-table td:first-child { font-weight: 750; color: var(--ink); }
.stay-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: .8rem; margin: .8rem 0 1.2rem; }
.stay-card { background: white; border: 1px solid var(--line); border-radius: 17px; padding: 1rem; min-height: 190px; }
.stay-card.recommended { border: 2px solid #75bbaa; background: linear-gradient(150deg, #f2fbf6, white); }
.stay-badge { display: inline-block; color: var(--teal); background: var(--mint); border-radius: 999px; padding: .25rem .5rem; font-size: .63rem; font-weight: 850; letter-spacing: .06em; text-transform: uppercase; }
.stay-name { font-size: 1.05rem; font-weight: 850; margin: .65rem 0 .25rem; color: var(--ink); }
.stay-price { color: var(--teal); font-size: 1.2rem; font-weight: 850; margin-bottom: .55rem; }
.stay-card p { color: var(--muted); font-size: .78rem; line-height: 1.45; }
.chip-row { display: flex; flex-wrap: wrap; gap: .4rem; margin: .5rem 0 1rem; }
.chip { display: inline-block; padding: .35rem .6rem; border-radius: 999px; background: #edf6f2; color: #39716b; font-size: .73rem; font-weight: 700; }
.budget-row { display: grid; grid-template-columns: minmax(150px, 1.2fr) minmax(100px, 2fr) 90px; gap: .8rem; align-items: center; padding: .7rem 0; border-bottom: 1px solid #edf2ef; font-size: .84rem; }
.budget-row:last-child { border-bottom: 0; }
.budget-name { font-weight: 750; color: var(--ink); }
.budget-track { height: 9px; border-radius: 999px; background: #e7efec; overflow: hidden; }
.budget-fill { display: block; height: 100%; border-radius: 999px; background: linear-gradient(90deg, var(--teal), #62bda5); }
.budget-amount { text-align: right; font-weight: 800; color: var(--teal-dark); }
.timeline-item { display: grid; grid-template-columns: 105px 1fr; gap: .85rem; padding: .85rem 0; border-bottom: 1px solid #edf2ef; }
.timeline-item:last-child { border-bottom: 0; }
.timeline-time { color: var(--teal); font-size: .78rem; font-weight: 850; padding-top: .15rem; }
.timeline-body { position: relative; padding-left: 1rem; border-left: 2px solid #d9eee6; }
.activity-title { color: var(--ink); font-size: .94rem; font-weight: 800; }
.timeline-body p { color: var(--muted); font-size: .82rem; line-height: 1.45; margin: .35rem 0 .5rem; }
.activity-meta { display: flex; flex-wrap: wrap; gap: .35rem .75rem; color: #52727a; font-size: .72rem; }
.activity-tip { margin-top: .5rem; padding: .5rem .65rem; border-radius: 9px; background: #f5f9f7; color: #54716f; font-size: .75rem; line-height: 1.4; }
.day-meta { color: var(--muted); font-size: .78rem; margin-bottom: .35rem; }
.check-list { list-style: none; padding: 0; margin: .5rem 0; }
.check-list li { padding: .55rem 0; border-bottom: 1px solid #edf2ef; color: #42616c; font-size: .84rem; line-height: 1.45; }
.check-list li:before { content: "□"; color: var(--teal); font-weight: 900; margin-right: .55rem; }
.two-col { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1rem; }
.info-card { background: white; border: 1px solid var(--line); border-radius: 15px; padding: 1rem; }
.info-card h4 { color: var(--ink); margin: 0 0 .5rem; font-size: .92rem; }
.info-card p, .info-card li { color: var(--muted); font-size: .8rem; line-height: 1.45; }
.info-card ul { padding-left: 1.1rem; margin: 0; }
.export-panel { background: #173b4d; border-radius: 18px; padding: 1rem 1.1rem; margin: 1rem 0 1.25rem; }
.export-panel .export-title { color: white; font-size: .9rem; font-weight: 800; margin-bottom: .2rem; }
.export-panel .export-subtitle { color: #bed7d5; font-size: .75rem; margin-bottom: .75rem; }
.map-result { background: white; border: 1px solid var(--line); border-radius: 18px; padding: 1rem; margin: .75rem 0; }
.map-result h4 { color: var(--ink); margin: 0 0 .35rem; }
.map-result p { color: var(--muted); font-size: .84rem; line-height: 1.45; }
.fare-estimate { background: #fff8e9; border: 1px solid #f0dfb9; border-radius: 15px; padding: 1rem; margin-top: .8rem; }
.fare-estimate h4 { color: #76551c; margin: 0 0 .4rem; }
.photo-attribution { color: var(--muted); font-size: .7rem; margin-top: .35rem; }
.footer-note { color: var(--muted); font-size: .75rem; text-align: center; margin-top: 2rem; line-height: 1.5; }
@media (max-width: 800px) {
  .block-container { padding: 1rem 1rem 3rem; }
  .hero { min-height: 340px; padding: 1.5rem; border-radius: 20px; }
  .hero-art { object-fit: cover; object-position: 65% center; }
  .hero-overlay { background: linear-gradient(90deg, rgba(12,39,52,.98), rgba(12,39,52,.62)); }
  .hero-float { display: none; }
  .hero-pill { display: none; }
  .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .stay-grid, .two-col, .highlight-list { grid-template-columns: 1fr; }
  .timeline-item { grid-template-columns: 80px 1fr; }
  .plan-header { display: block; }
  .plan-stamp { display: inline-block; margin-top: .7rem; }
}
</style>
"""


# A compact visual layer keeps the page focused on the trip rather than the
# dashboard chrome. The original styles remain available to legacy renderers,
# while these rules simplify the main experience.
SIMPLIFIED_STYLE = r"""
<style>
:root { --ink:#172b3a; --muted:#687b88; --teal:#0f766e; --teal-dark:#0b5752; --mint:#e7f4ef; --line:#dfe8ed; }
.stApp, [data-testid="stAppViewContainer"] { background:#f6f8fb; color:var(--ink); font-family:Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
[data-testid="stHeader"] { background:transparent; }
.block-container { max-width:1100px; padding:1rem 1.5rem 3rem; }
[data-testid="stSidebar"] { background:#f0f5f7; border-right:1px solid var(--line); }
.hero { min-height:170px; padding:1.35rem 1.6rem; border-radius:20px; margin-bottom:1rem; box-shadow:0 12px 32px rgba(23,59,77,.14); }
.hero-art { object-fit:cover; object-position:center; opacity:.72; }
.hero-overlay { background:linear-gradient(90deg, rgba(12,39,52,.98) 0%, rgba(12,39,52,.91) 42%, rgba(12,39,52,.28) 100%); }
.hero-copy { max-width:610px; }
.hero-kicker { font-size:.68rem; }
.hero h1 { font-size:2rem; margin:.45rem 0 .35rem; }
.hero p { font-size:.88rem; line-height:1.4; }
.hero-features, .hero-float, .hero-pill { display:none; }
.side-brand { padding:.3rem .1rem 1rem; }
.side-brand-mark { width:32px; height:32px; border-radius:10px; margin-bottom:.45rem; }
.side-brand-name { font-size:1rem; }
[data-testid="stForm"] { padding:1rem 1.1rem; border-radius:16px; box-shadow:0 5px 18px rgba(23,59,77,.04); }
.form-heading { font-size:1.05rem; }
.form-subheading { margin-bottom:.65rem; }
.stButton > button, .stDownloadButton > button, [data-testid="stFormSubmitButton"] > button { min-height:2.3rem; border-radius:10px; }
.plan-header { margin:1.2rem 0 .65rem; }
.plan-header h2 { font-size:1.55rem; }
.plan-header p { font-size:.82rem; }
.plan-stamp { padding:.5rem .7rem; border-radius:11px; }
.notice { padding:.65rem .8rem; margin:.5rem 0; font-size:.8rem; }
.map-result { padding:.85rem; border-radius:14px; }
.export-panel { display:none; }
.compact-activity { padding:.65rem 0; border-bottom:1px solid #edf2f4; }
.compact-activity:last-child { border-bottom:0; }
.compact-activity strong { color:var(--ink); font-size:.88rem; }
.compact-activity p { color:var(--muted); font-size:.78rem; margin:.2rem 0 0; }
.compact-empty { background:#fff; border:1px solid var(--line); border-radius:14px; padding:1rem; color:var(--muted); }
.footer-note { margin-top:1rem; font-size:.7rem; }
@media (max-width:800px) {
  .block-container { padding:.75rem .8rem 2rem; }
  .hero { min-height:155px; padding:1.1rem; }
  .hero h1 { font-size:1.65rem; }
  .hero-art { object-position:70% center; }
  .plan-header { display:block; }
}
</style>
"""


def esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def fmt_date(value: str) -> str:
    try:
        return datetime.strptime(value, "%Y-%m-%d").strftime("%d %b %Y")
    except (ValueError, TypeError):
        return str(value)


def inject_style() -> None:
    st.markdown(STYLE + SIMPLIFIED_STYLE, unsafe_allow_html=True)


def render_hero() -> None:
    image_path = Path(__file__).parent / "assets" / "trip_studio_hero.jpg"
    image_uri = ""
    if image_path.exists():
        encoded = base64.b64encode(image_path.read_bytes()).decode("ascii")
        image_uri = f"data:image/jpeg;base64,{encoded}"
    image_html = f'<img class="hero-art" src="{image_uri}" alt="3D travel planning dashboard" />' if image_uri else ""
    st.markdown(
        f"""
        <section class="hero">
          {image_html}
          <div class="hero-overlay"></div>
          <div class="hero-copy">
            <div class="hero-kicker">TRIP STUDIO</div>
            <h1>Your trip, <span>simplified.</span></h1>
            <p>Real places, routes and weather—only the details that matter.</p>
          </div>
        </section>
        """,
        unsafe_allow_html=True,
    )


def _sync_maps_key_from_sidebar() -> None:
    """Keep the shared Maps key in sync when it is edited in the sidebar."""
    st.session_state.maps_explorer_key = st.session_state.get("sidebar_google_maps_key", "")


def render_sidebar() -> tuple[str, str, str, str | None]:
    with st.sidebar:
        st.markdown("### ✈️ Trip Studio")
        mode = st.radio(
            "Mode",
            [DEMO_MODE, FULL_MODE],
            index=0,
            help="Demo creates an offline sample with estimates, not exact live places, fares, or hotel prices. Full mode uses your local Ollama model and MCP tools.",
        )
        google_maps_key = ""
        ollama_model = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
        ollama_host = os.getenv("OLLAMA_HOST") or None
        if mode == FULL_MODE:
            st.markdown("#### Advanced setup")
            google_maps_key = st.text_input(
                "Google Maps API key",
                value=os.getenv("GOOGLE_MAPS_API_KEY", ""),
                type="password",
                key="sidebar_google_maps_key",
                on_change=_sync_maps_key_from_sidebar,
            )
            ollama_model = st.text_input("Ollama model", value=ollama_model)
            ollama_host = st.text_input("Ollama host (optional)", value=ollama_host or "") or None
            st.caption("Full mode also needs Node.js/npx and a running Ollama server.")
        else:
            st.caption("Offline sample only — not exact places, fares, or hotel prices. Live Maps and weather are in the main tabs.")
    return mode, google_maps_key, ollama_model, ollama_host


def render_trip_form() -> tuple[dict[str, Any], bool]:
    """Keep the main form short; personalization is optional and collapsed."""
    with st.form("trip_details"):
        st.markdown(
            """
            <div class="form-card">
              <div class="form-heading">Trip details</div>
              <div class="form-subheading">The essentials for your itinerary.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        c1, c2, c3 = st.columns(3)
        with c1:
            origin = st.text_input(
                "From",
                value=st.session_state.get("trip_origin", ""),
                placeholder="e.g. Bhubaneswar airport",
                key="trip_origin_input",
            )
        with c2:
            destination = st.text_input(
                "To / destination",
                value=st.session_state.get("trip_destination", ""),
                placeholder="e.g. Bhubaneswar",
                key="trip_destination_input",
            )
        with c3:
            start_date = st.date_input("Start date", value=date.today(), min_value=date.today(), key="trip_start_date")
        c1, c2, c3 = st.columns(3)
        with c1:
            num_days = st.number_input("Days", min_value=1, max_value=30, value=7, key="trip_num_days")
        with c2:
            travelers = st.number_input("Travelers", min_value=1, max_value=20, value=1, key="trip_travelers")
        with c3:
            budget = st.number_input("Budget (INR)", min_value=1000, max_value=5000000, step=1000, value=200000, key="trip_budget")
        submitted = st.form_submit_button("Create trip plan", type="primary")

    with st.expander("Optional preferences"):
        c1, c2 = st.columns(2)
        with c1:
            accommodation = st.selectbox("Stay preference", ACCOMMODATION_OPTIONS, key="trip_accommodation")
            pace = st.selectbox("Travel pace", PACE_OPTIONS, index=1, key="trip_pace")
        with c2:
            travel_style = st.selectbox("Travel style", STYLE_OPTIONS, index=1, key="trip_style")
            interests = st.multiselect(
                "Interests",
                PREFERENCE_OPTIONS,
                default=["Sightseeing", "Food & dining"],
                key="trip_interests",
            )
        preferences = st.text_area(
            "Anything else?",
            placeholder="e.g. vegetarian food, step-free access, slow mornings",
            height=70,
            key="trip_preferences",
        )
    st.caption("Budget is for the whole group in INR.")
    return {
        "origin": origin.strip(),
        "destination": destination.strip(),
        "start_date": start_date,
        "num_days": int(num_days),
        "budget": int(budget),
        "travelers": int(travelers),
        "accommodation": accommodation,
        "pace": pace,
        "travel_style": travel_style,
        "interests": list(interests),
        "preferences": preferences.strip(),
    }, submitted


def combine_preferences(form: dict[str, Any]) -> str:
    prefs = form["preferences"].strip() or "General sightseeing"
    if form["interests"]:
        prefs = f"{prefs}, {', '.join(form['interests'])}"
    return prefs


def make_live_plan(raw: str, form: dict[str, Any]) -> dict[str, Any]:
    start = form["start_date"]
    end = start + timedelta(days=form["num_days"] - 1)
    return {
        "mode": "Full",
        "verification_status": "unverified_agent_draft",
        "origin": form.get("origin", ""),
        "destination": form["destination"],
        "country": "Tool-assisted research response",
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "num_days": form["num_days"],
        "travelers": form["travelers"],
        "budget": form["budget"],
        "currency": "INR",
        "pace": form["pace"],
        "travel_style": form["travel_style"],
        "accommodation": form["accommodation"],
        "preferences": combine_preferences(form),
        "raw_markdown": raw,
        "assumptions": [
            "Review the agent's sources and verify prices, opening hours, distances, and entry rules before booking.",
            "A value is exact only when a live provider returned it. Missing prices, routes, or sources must remain unavailable, not invented.",
        ],
    }


async def run_mcp_travel_planner(
    destination: str,
    num_days: int,
    preferences: str,
    budget: int,
    google_maps_key: str,
    ollama_model: str = "llama3.1:8b",
    ollama_host: str | None = None,
    travelers: int = 1,
    pace: str = "Balanced",
    travel_style: str = "Balanced",
    accommodation: str = "Any",
    start_date: date | None = None,
    weather_report: dict[str, Any] | None = None,
    origin: str = "",
):
    """Run the original MCP agent, now with a richer research contract.

    Agno is imported lazily so the offline Demo mode remains usable even when
    the optional agent dependencies have not been installed.
    """
    mcp_tools = None
    try:
        from agno.agent import Agent
        from agno.models.ollama import Ollama
        from agno.tools.mcp import MultiMCPTools

        os.environ["GOOGLE_MAPS_API_KEY"] = google_maps_key
        mcp_tools = MultiMCPTools(
            [
                "npx -y @openbnb/mcp-server-airbnb --ignore-robots-txt",
                "npx @gongrzhe/server-travelplanner-mcp",
            ],
            env={"GOOGLE_MAPS_API_KEY": google_maps_key},
            timeout_seconds=60,
            allow_partial_failure=True,
        )
        await mcp_tools.connect()
        tools = [mcp_tools]
        if os.getenv("GOOGLE_API_KEY") or os.getenv("GOOGLE_CSE_ID"):
            from agno.tools.googlesearch import GoogleSearchTools

            tools.append(GoogleSearchTools())

        ollama_kwargs = {"host": ollama_host} if ollama_host else {}
        travel_planner = Agent(
            name="Travel Planner",
            role="Creates complete, practical, source-aware travel itineraries",
            model=Ollama(id=ollama_model, **ollama_kwargs),
            description=dedent(
                """\
                You are a professional travel consultant. Create a complete trip briefing
                immediately, without asking clarifying questions. Use Airbnb and Google
                Maps MCP tools for real listings, addresses, distances, and directions when
                available. Use web search for current information when its credentials are
                configured. Never invent a live price, opening hour, availability, distance,
                or source. If a tool is unavailable, say that the exact value is unavailable
                and tell the traveler which official provider must confirm it.
                """
            ),
            instructions=[
                "Return one complete Markdown trip briefing, not a question or a partial outline.",
                "Use the traveler's dates, group size, total budget, pace, style, stay preference, and interests.",
                "Calculate distances and travel times between locations with Google Maps MCP whenever possible.",
                "For major places include the Google Maps place link, exact address/coordinates, and a photo reference or URL when the tools provide them; never invent a photo.",
                "For taxi fares use only a live taxi-provider quote; Google Routes distance/duration is not a fare. Never invent or calculate an exact fare.",
                "For every activity include time, exact place/address, and route distance/duration when returned by Google. Include cost only when a live provider supplied it; otherwise write 'exact cost unavailable'. Include reservation needs and a buffer.",
                "Include three accommodation options, a dining plan, arrival/local/day-trip transport, and a budget table with contingency.",
                "Include a booking checklist, packing list, weather guidance, documents/visa checks, health, safety, currency, language, connectivity, and cultural etiquette.",
                "Add alternatives for bad weather and accessibility needs. Include sources/URLs for live facts when the tools provide them.",
                "Use these headings: Trip overview; Budget; Accommodation; Transportation; Day-by-day itinerary; Food plan; Booking checklist; Packing list; Practical information; Sources and verification notes.",
                "Use a Day 1, Day 2, ... heading for each day so the calendar export can recognize the schedule.",
            ],
            tools=tools,
            add_datetime_to_context=True,
            markdown=True,
            debug_mode=False,
        )
        trip_date = start_date or date.today()
        weather_context = (
            weather_to_markdown(weather_report)
            if weather_report
            else "No live weather report was supplied. Do not claim current conditions; say weather is unavailable and recommend checking an official forecast."
        )
        prompt = f"""
        Create an extremely useful, complete travel plan now for:
        Origin / From: {origin or 'Not provided — ask the traveler for the pickup point before calculating routes'}
        Destination / To: {destination}
        Dates: {trip_date.isoformat()} for {num_days} days
        Travelers: {travelers}
        Total budget: {format_inr(budget)} (INR) for the whole group
        Pace: {pace}
        Travel style: {travel_style}
        Accommodation preference: {accommodation}
        Interests and preferences: {preferences}

        CURRENT WEATHER AND FORECAST:
        {weather_context}

        Do not ask questions. Use all available research tools proactively. Do not fill missing
        live facts with assumptions or invented numbers. If an exact provider price is unavailable,
        write 'exact cost unavailable' instead of a guessed amount. Show any provider-supplied
        budget, price, or cost in Indian rupees (INR, ₹), not USD, and identify its source.
        Include Google Maps place links and photo references for major places when available.
        Treat Google Routes distance/duration as route data only, never as a taxi fare.
        The final answer must stand alone: a traveler should be able to book, navigate, eat,
        pack, and handle practical issues without needing another planning conversation.

        REQUIRED STRUCTURE:
        1. Trip overview — trip summary, highlights, weather/season guidance, and assumptions.
        2. Budget — category table with accommodation, food, activities, local transport,
           arrival/departure, contingency, per-person total, and nightly stay price only when
           a live provider supplied it; otherwise mark the exact price unavailable.
        3. Accommodation — three specific options with area, nightly price, amenities,
           distance to center/transport, cancellation notes, and a recommended choice.
        4. Transportation — airport transfer, local transit, intercity/day-trip options,
           costs, accessibility, and booking tips.
        5. Day-by-day itinerary — one Day N heading per day. For every activity give
           start/end time, title, exact Google place/address, description, Google Routes
           distance and travel time from the previous stop, provider-confirmed cost or
           'exact cost unavailable', reservation/ticket note, and a buffer. Include
           breakfast/lunch/dinner and a realistic evening.
        6. Food plan — specific restaurants or market suggestions, cuisine, price range,
           address/area, distance, dietary options, and reservation advice.
        7. Booking checklist — what to reserve, when to do it, and what to recheck.
        8. Packing list — documents, clothing by season, health, technology, and day items.
        9. Practical information — weather, currency, language, emergency contacts, entry
           documents, insurance/health, connectivity, safety, etiquette, and accessibility.
        10. Sources and verification notes — list tool-provided source URLs and explicitly
            identify anything that still needs to be verified.

        Use Google Maps MCP for ALL distance calculations and location services, Airbnb MCP
        for real accommodation data when available, and web search for current information
        when configured. Do not fabricate live facts or sources. Treat every agent-generated
        place, hotel, fare, or price as UNVERIFIED unless a tool response and source URL are
        explicitly supplied; otherwise label it 'unverified' or 'exact cost unavailable'.
        """
        response = await travel_planner.arun(prompt)
        content = response.content
        if not content:
            raise RuntimeError("The travel agent returned an empty response.")
        return content if isinstance(content, str) else str(content)
    finally:
        if mcp_tools is not None:
            try:
                await mcp_tools.close()
            except Exception:
                # Cleanup must not hide the useful connection/generation error.
                pass


def _render_maps_result_detailed(result: dict[str, Any]) -> None:
    """Legacy detailed renderer retained for advanced use."""
    place = result["place"]
    st.markdown(
        f'<div class="map-result"><h4>{esc(place.get("name", "Place"))}</h4><p>{esc(place.get("address") or "Address not returned by Google Places.")}</p></div>',
        unsafe_allow_html=True,
    )
    left, right = st.columns([1, 1])
    with left:
        if result.get("photo_bytes"):
            st.image(result["photo_bytes"], caption=place.get("name", "Place photo"), width="stretch")
            attribution = result.get("photo_attribution") or {}
            if attribution.get("text"):
                if attribution.get("uri"):
                    st.markdown(f"Photo: [{esc(attribution['text'])}]({attribution['uri']})")
                else:
                    st.caption(f"Photo: {attribution['text']}")
        else:
            st.info("No Google place photo is available for this result.")
        if result.get("map_bytes"):
            st.image(result["map_bytes"], caption="Google Maps location · map data © Google", width="stretch")
    with right:
        if place.get("rating") is not None:
            reviews = place.get("review_count")
            st.write(f"★ {place['rating']}" + (f" · {reviews:,} reviews" if reviews is not None else ""))
        if place.get("latitude") is not None and place.get("longitude") is not None:
            st.write(f"📍 {place['latitude']:.5f}, {place['longitude']:.5f}")
        if place.get("maps_url"):
            st.markdown(f"[Open this exact place in Google Maps]({place['maps_url']})")
        if place.get("phone"):
            st.write(f"📞 {place['phone']}")
        if place.get("opening_hours"):
            with st.expander("Opening hours returned by Google"):
                for day in place["opening_hours"]:
                    st.write(day)
    for warning in result.get("warnings") or []:
        st.warning(warning)

    route = result.get("route")
    if route:
        st.markdown("#### Distance & route")
        c1, c2, c3 = st.columns(3)
        c1.metric("Road distance", f"{route['distance_km']:.2f} km")
        c2.metric("Route duration", f"{route['duration_min']:.0f} min")
        c3.metric("Source", "Google Routes")
        st.markdown(f"[Open driving directions in Google Maps]({route['maps_url']})")
        if route.get("steps"):
            rows = [
                [step.get("instruction") or "Continue", f"{step['distance_km']:.2f} km", f"{step['duration_min']:.0f} min"]
                for step in route["steps"]
            ]
            st.markdown(table_html(["Route step", "Distance", "Time"], rows), unsafe_allow_html=True)
        st.caption("Distance is for the returned route. Duration can change with traffic and exact pickup/drop-off points.")
    elif result.get("route_error"):
        st.warning(result["route_error"])

    quote = result.get("fare_quote")
    st.markdown("#### Taxi cost")
    if quote and quote.get("amount") is not None:
        st.metric("Taxi-app quoted fare", format_inr(float(quote["amount"])))
        source = quote.get("provider") or "taxi app / driver"
        quoted_at = quote.get("quoted_at") or ""
        st.caption(
            f"Exact amount entered from {source}. This is a user-supplied quote, not independently verified by Google."
            + (f" Quote time: {quoted_at}." if quoted_at else "")
        )
    else:
        st.info(
            "Google Routes provides road distance and duration, **not a taxi price**. "
            "No fare is guessed here. Enter the exact amount shown in your taxi app when you use the lookup above."
        )

    if result.get("candidates"):
        with st.expander("Other matching places"):
            for candidate in result["candidates"]:
                st.markdown(
                    f"**{esc(candidate.get('name', 'Place'))}**  \n"
                    f"{esc(candidate.get('address', ''))}  \n"
                    f"[Open in Google Maps]({candidate.get('maps_url', '#')})"
                )


def render_maps_result(result: dict[str, Any]) -> None:
    """Render only the essential place and route details by default."""
    place = result["place"]
    st.markdown(
        f'<div class="map-result"><h4>{esc(place.get("name", "Place"))}</h4>'
        f'<p>{esc(place.get("address") or "Address not returned by Google Places.")}</p></div>',
        unsafe_allow_html=True,
    )
    if place.get("maps_url"):
        st.markdown(f"[Open exact place in Google Maps]({place['maps_url']})")

    route = result.get("route")
    photo = result.get("photo_bytes")
    if photo or route:
        left, right = st.columns([1, 1.25])
        with left:
            if photo:
                st.image(photo, caption=place.get("name", "Place photo"), width="stretch")
                attribution = result.get("photo_attribution") or {}
                if attribution.get("text"):
                    st.caption(f"Photo: {attribution['text']}")
        with right:
            if route:
                c1, c2 = st.columns(2)
                c1.metric("Road distance", f"{route['distance_km']:.2f} km")
                c2.metric("Duration", f"{route['duration_min']:.1f} min")
                if route.get("maps_url"):
                    st.markdown(f"[Driving directions]({route['maps_url']})")
                st.caption("Source: Google Routes · route values can change with traffic and pickup points.")
            elif result.get("route_error"):
                st.warning(result["route_error"])

    quote = result.get("fare_quote")
    if quote and quote.get("amount") is not None:
        st.metric("Taxi-app quoted fare", format_inr(float(quote["amount"])))
        st.caption(f"User-supplied from {quote.get('provider', 'taxi app / driver')}; not independently verified.")
    else:
        st.caption("Taxi fare is not supplied by Google Routes; no estimate is shown.")

    with st.expander("Details & turn-by-turn"):
        if result.get("map_bytes"):
            st.image(result["map_bytes"], caption="Google Maps location · map data © Google", width="stretch")
        if place.get("rating") is not None:
            reviews = place.get("review_count")
            st.write(f"★ {place['rating']}" + (f" · {reviews:,} reviews" if reviews is not None else ""))
        if place.get("latitude") is not None and place.get("longitude") is not None:
            st.write(f"Coordinates: {place['latitude']:.5f}, {place['longitude']:.5f}")
        if place.get("phone"):
            st.write(f"Phone: {place['phone']}")
        if place.get("opening_hours"):
            st.write("Opening hours")
            for day in place["opening_hours"]:
                st.write(day)
        if route and route.get("steps"):
            rows = [
                [step.get("instruction") or "Continue", f"{step['distance_km']:.2f} km", f"{step['duration_min']:.1f} min"]
                for step in route["steps"]
            ]
            st.markdown(table_html(["Route step", "Distance", "Time"], rows), unsafe_allow_html=True)
        for warning in result.get("warnings") or []:
            st.warning(warning)
        if result.get("candidates"):
            st.write("Other matches")
            for candidate in result["candidates"]:
                st.markdown(
                    f"**{esc(candidate.get('name', 'Place'))}**  \n"
                    f"{esc(candidate.get('address', ''))}  \n"
                    f"[Open in Google Maps]({candidate.get('maps_url', '#')})"
                )


def _optional_inr(raw: Any, label: str) -> float | None:
    """Parse an optional provider-confirmed INR amount without guessing."""
    text = str(raw or "").strip()
    if not text:
        return None
    # Accept the same INR formatting used in the result (for example ₹1,200),
    # but reject malformed grouping instead of silently changing the quote.
    text = text.replace("₹", "").strip()
    if "," in text:
        if not re.fullmatch(r"\d{1,3}(?:,\d{2,3})+(?:\.\d+)?", text):
            raise MapsAPIError(f"Enter a valid INR {label} with correct comma grouping.")
        text = text.replace(",", "")
    try:
        amount = float(text)
    except ValueError as exc:
        raise MapsAPIError(f"Enter a numeric {label}, or leave it blank.") from exc
    if not math.isfinite(amount) or amount < 0:
        raise MapsAPIError(f"Enter a valid non-negative {label}, or leave it blank.")
    return amount


def render_hotel_lookup(maps_key: str, destination: str) -> None:
    """Find a real hotel and record its provider-confirmed nightly price."""
    with st.expander("Hotel & exact nightly price"):
        st.caption(
            "Google Places can confirm the hotel name and address. It does not provide an exact nightly price; "
            "enter the price from your booking provider."
        )
        hotel_query = st.text_input(
            "Hotel name or area",
            key="hotel_query",
            placeholder="e.g. hotel near Lingaraj Temple",
        )
        if st.button("Search hotels", key="search_hotels"):
            if not maps_key:
                st.error("A Google Maps API key is required for hotel search.")
            elif not hotel_query.strip():
                st.error("Enter a hotel name or area.")
            else:
                search_query = hotel_query.strip()
                if destination.strip() and destination.strip().lower() not in search_query.lower():
                    if "hotel" in search_query.lower():
                        search_query = f"{search_query} in {destination.strip()}"
                    else:
                        search_query = f"{search_query} hotel in {destination.strip()}"
                try:
                    with st.spinner("Searching Google Places for hotels..."):
                        candidates = search_places(maps_key, search_query, limit=5)
                    if not candidates:
                        raise MapsAPIError("No hotel matches were found. Try a more specific hotel name or area.")
                    st.session_state.hotel_candidates = candidates
                    st.session_state.hotel_search_query = hotel_query.strip()
                    st.session_state.hotel_place_choice = "0"
                    st.session_state.hotel_research = None
                    st.success(f"Found {len(candidates)} hotel match(es). Choose the exact hotel.")
                except MapsAPIError as exc:
                    st.error(str(exc))
                except Exception as exc:
                    st.error(f"Hotel search failed: {exc}")

        candidates = st.session_state.get("hotel_candidates") or []
        if candidates:
            if st.session_state.get("hotel_search_query") != hotel_query.strip():
                st.warning("The hotel query changed. Search again before loading a hotel.")
            options = [str(index) for index in range(len(candidates))]

            def hotel_label(index: str) -> str:
                item = candidates[int(index)]
                return f"{item.get('name', 'Hotel')} — {item.get('address') or 'address not returned'}"

            selected_option = st.radio(
                "Choose exact hotel",
                options,
                format_func=hotel_label,
                key="hotel_place_choice",
            )
            selected = candidates[int(selected_option)]
            selected_id = str(selected.get("id") or selected.get("resource") or "")
            if st.button("Load hotel", key="load_hotel"):
                if not maps_key:
                    st.error("A Google Maps API key is required for hotel details.")
                else:
                    try:
                        with st.spinner("Loading the selected hotel..."):
                            place = get_place_details(maps_key, selected)
                    except MapsAPIError as exc:
                        place = selected
                        st.warning(f"Using the Google search result; full details were unavailable: {exc}")
                    st.session_state.hotel_research = {"place": place}
                    st.session_state.hotel_nightly_price = ""
                    st.session_state.hotel_price_source = ""
                    st.success("Hotel loaded. Enter its booking-provider price below.")

        hotel_result = st.session_state.get("hotel_research")
        if hotel_result:
            place = hotel_result["place"]
            st.markdown(
                f"**{esc(place.get('name', 'Hotel'))}**  \n"
                f"{esc(place.get('address') or 'Address not returned')}  \n"
                f"[Open hotel in Google Maps]({place.get('maps_url', '#')})"
            )
            nightly = st.text_input(
                "Exact nightly price (₹; blank = unavailable)",
                key="hotel_nightly_price",
                placeholder="Enter the booking-provider price",
            )
            source = st.text_input(
                "Price source / booking page",
                key="hotel_price_source",
                placeholder="e.g. hotel website or booking app",
            )
            if st.button("Save hotel details", key="save_hotel"):
                try:
                    amount = _optional_inr(nightly, "nightly hotel price")
                    st.session_state.live_hotel = {
                        "place": place,
                        "exact_nightly_inr": amount,
                        "price_source": source.strip() or "traveler entry",
                    }
                    st.success("Hotel details saved to the trip result.")
                except MapsAPIError as exc:
                    st.error(str(exc))


def render_maps_explorer(maps_key: str, origin_default: str = "", destination_default: str = "") -> None:
    """Find real Google places, choose the right match, and calculate routes.

    This workflow deliberately does not use the LLM or the offline sample to
    fill in places. The traveler selects a Google result before a route is
    requested, so an ambiguous search cannot silently become the itinerary.
    """
    with st.container():
        st.markdown("### Find a real place")
        st.caption("Google Places supplies real selected place names; Google Routes supplies road distance and driving time, not taxi fares. Enter exact prices only from a provider quote.")
        key = st.text_input(
            "Google Maps API key for live lookup",
            value=maps_key,
            type="password",
            key="maps_explorer_key",
            help="Enable Places API (New), Routes API, and Place Photos in Google Cloud. Maps Static API enables the optional map image. The key is used only by the server.",
        )
        maps_key = key or maps_key or os.getenv("GOOGLE_MAPS_API_KEY", "")
        if "maps_origin" not in st.session_state:
            st.session_state.maps_origin = origin_default or st.session_state.get("trip_origin", "")
        if "maps_query" not in st.session_state:
            st.session_state.maps_query = destination_default or st.session_state.get("trip_destination", "")
        c1, c2 = st.columns(2)
        with c1:
            origin = st.text_input(
                "From / pickup point",
                placeholder="e.g. Bhubaneswar airport or your hotel",
                key="maps_origin",
            )
        with c2:
            query = st.text_input(
                "Place name or address",
                placeholder="e.g. Lingaraj Temple or an exact address",
                key="maps_query",
            )
        fare_amount = 0.0
        fare_provider = ""
        with st.expander("Optional taxi-app quote"):
            c1, c2 = st.columns(2)
            with c1:
                fare_amount = st.number_input(
                    "Exact quote (₹; 0 = not supplied)",
                    min_value=0,
                    max_value=1000000,
                    value=0,
                    step=1,
                    key="maps_fare_quote",
                )
            with c2:
                fare_provider = st.text_input(
                    "Quote source",
                    placeholder="e.g. Ola, Uber, or driver",
                    key="maps_fare_provider",
                )
        if not maps_key:
            st.info("Enter a Google Maps API key above, or set GOOGLE_MAPS_API_KEY. Use Demo in Trip details for an offline draft.")

        if st.button("Search places", key="search_maps_places"):
            if not maps_key:
                st.error("A Google Maps API key is required for live place results.")
            elif not query.strip():
                st.error("Enter a place name or address.")
            else:
                try:
                    with st.spinner("Searching Google Places for real matches..."):
                        candidates = search_places(maps_key, query.strip(), limit=5)
                    if not candidates:
                        raise MapsAPIError("No matching places were found. Try an exact venue name or address.")
                    st.session_state.maps_candidates = candidates
                    st.session_state.maps_search_query = query.strip()
                    st.session_state.maps_research = None
                    st.session_state.maps_place_choice = "0"
                    st.success(f"Found {len(candidates)} Google place match(es). Choose the exact one below.")
                except MapsAPIError as exc:
                    st.error(str(exc))
                except Exception as exc:
                    st.error(f"Place search failed: {exc}")

        candidates = st.session_state.get("maps_candidates") or []
        if candidates:
            if st.session_state.get("maps_search_query") != query.strip():
                st.warning("The place query changed. Click Search real places again before loading a route.")
            options = [str(index) for index in range(len(candidates))]

            def candidate_label(index: str) -> str:
                item = candidates[int(index)]
                return f"{item.get('name', 'Place')} — {item.get('address') or 'address not returned'}"

            selected_option = st.radio(
                "Choose the exact Google place",
                options,
                format_func=candidate_label,
                key="maps_place_choice",
            )
            selected_place = candidates[int(selected_option)]
            selected_id = str(selected_place.get("id") or selected_place.get("resource") or "")
            if st.button("Load place & route", key="load_maps_place"):
                if not maps_key:
                    st.error("A Google Maps API key is required for live place results.")
                else:
                    quote = None
                    if float(fare_amount) > 0:
                        quote = {
                            "amount": float(fare_amount),
                            "provider": fare_provider.strip() or "taxi app / driver",
                            "quoted_at": datetime.now().isoformat(timespec="seconds"),
                        }
                    try:
                        with st.spinner("Loading the selected Google place and route..."):
                            result = research_place(
                                maps_key,
                                query.strip(),
                                origin.strip() or None,
                                place_id=selected_id or None,
                                candidate_pool=candidates if selected_id else [selected_place],
                                fare_quote=quote,
                            )
                        st.session_state.maps_research = result
                        st.session_state.live_taxi_quote = quote
                        st.success("✅ Selected Google place loaded. Route values below come from Google Routes.")
                    except MapsAPIError as exc:
                        st.error(str(exc))
                    except Exception as exc:
                        st.error(f"Maps research failed: {exc}")

        result = st.session_state.get("maps_research")
        if result:
            render_maps_result(result)
            if st.button("Add to route", key="add_live_stop"):
                stops = list(st.session_state.get("live_stops") or [])
                place = result["place"]
                place_id = str(place.get("id") or place.get("resource") or place.get("name"))
                if any(str(item.get("id") or item.get("resource") or item.get("name")) == place_id for item in stops):
                    st.info("This place is already in the live route.")
                else:
                    st.session_state.live_stops = stops + [place]
                    st.session_state.live_itinerary = None
                    st.success("Place added. Add more real places, then calculate the complete route.")
        else:
            st.caption("Search for a place, choose the exact match, then load it. Add an origin for road distance and duration.")
        render_live_route_builder(maps_key, origin)
        render_hotel_lookup(maps_key, destination_default or st.session_state.get("trip_destination", "") or query.strip())


def render_live_itinerary(itinerary: dict[str, Any]) -> None:
    """Render only real selected places and Routes API leg values."""
    st.markdown("##### ✅ Live multi-stop route")
    stops = itinerary.get("stops") or []
    for index, stop in enumerate(stops, start=1):
        cost = stop.get("exact_cost_inr")
        if cost is not None:
            source = stop.get("cost_source") or "traveler entry"
            cost_text = f"Exact cost entered: {format_inr(float(cost))} · {source}"
        else:
            cost_text = "Exact cost: unavailable — check the venue or booking provider"
        st.markdown(
            f"**{index}. {esc(stop.get('name', 'Place'))}**  \n"
            f"{esc(stop.get('address') or 'Address not returned')}<br>"
            f"{esc(cost_text)}  \n"
            f"[Open this exact place in Google Maps]({stop.get('maps_url', '#')})",
            unsafe_allow_html=True,
        )

    legs = itinerary.get("legs") or []
    if legs:
        st.markdown("#### Travel between the selected places")
        for index, leg in enumerate(legs, start=1):
            route = leg.get("route") or {}
            st.markdown(f"**Leg {index}: {esc(leg.get('origin', 'Origin'))} → {esc(leg.get('destination', 'Destination'))}**")
            c1, c2, c3 = st.columns(3)
            c1.metric("Road distance", f"{float(route.get('distance_km', 0)):.2f} km")
            c2.metric("Route duration", f"{float(route.get('duration_min', 0)):.1f} min")
            c3.metric("Source", route.get("source", "Google Routes"))
            if route.get("maps_url"):
                st.markdown(f"[Open driving directions]({route['maps_url']})")
            leg_cost = leg.get("exact_cost_inr")
            if leg_cost is not None:
                source = leg.get("cost_source") or "traveler entry"
                st.write(f"Exact travel cost: {format_inr(float(leg_cost))} · {source}")
            else:
                st.caption("Exact travel cost unavailable — add a provider quote in Optional provider prices.")
            if route.get("steps"):
                with st.expander(f"Turn-by-turn steps for leg {index}"):
                    rows = [
                        [step.get("instruction") or "Continue", f"{float(step.get('distance_km', 0)):.2f} km", f"{float(step.get('duration_min', 0)):.1f} min"]
                        for step in route["steps"]
                    ]
                    st.markdown(table_html(["Route step", "Distance", "Time"], rows), unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        c1.metric("Combined road distance", f"{float(itinerary.get('total_distance_m', 0)) / 1000:.2f} km")
        c2.metric("Combined driving time", f"{float(itinerary.get('total_duration_s', 0)) / 60:.1f} min")
        leg_costs = [leg.get("exact_cost_inr") for leg in legs]
        if legs and all(value is not None for value in leg_costs):
            st.metric("Exact travel total", format_inr(sum(float(value) for value in leg_costs)))
            st.caption("Total of provider-confirmed leg quotes only; hotel and activity prices are separate.")
        elif legs:
            missing_legs = sum(value is None for value in leg_costs)
            st.info(f"{missing_legs} travel leg(s) still need an exact provider quote. No travel total is guessed.")
        st.caption(
            "Distance and duration are the values returned by Google Routes for these legs at fetch time. "
            "They are not straight-line distances or taxi fares; traffic and exact pickup points can change them."
        )

    quote = itinerary.get("taxi_quote")
    if quote and quote.get("amount") is not None:
        st.metric("Taxi-app quoted fare", format_inr(float(quote["amount"])))
        st.caption(f"User-supplied quote from {quote.get('provider', 'taxi app / driver')}; not independently verified.")
    costs = [stop.get("exact_cost_inr") for stop in stops]
    if costs and all(value is not None for value in costs):
        st.metric("Entered exact place costs", format_inr(sum(float(value) for value in costs)))
        st.caption("This total includes only costs you entered from a provider; transport and other trip costs are separate.")
    elif stops:
        missing = sum(value is None for value in costs)
        st.info(f"{missing} selected place(s) still need a provider-confirmed price. No missing cost or trip total is guessed.")


def render_live_trip_summary() -> bool:
    """Show real selected places, hotel details, and provider-confirmed costs."""
    hotel = st.session_state.get("live_hotel")
    itinerary = st.session_state.get("live_itinerary")
    maps_result = st.session_state.get("maps_research")
    if itinerary:
        places = itinerary.get("stops") or []
    elif maps_result:
        places = [maps_result["place"]]
    else:
        places = []
    if not hotel and not places and not itinerary:
        return False

    st.markdown("### Live trip result")
    legs = (itinerary or {}).get("legs") or []
    if itinerary:
        # A calculated route is the source of truth for its actual endpoints.
        origin = itinerary.get("origin") or st.session_state.get("maps_origin", "")
        destination = legs[-1].get("destination") if legs else ""
    else:
        origin = st.session_state.get("maps_origin") or st.session_state.get("trip_origin", "")
        destination = st.session_state.get("maps_query") or st.session_state.get("trip_destination", "")
    if not destination:
        destination = st.session_state.get("trip_destination") or st.session_state.get("maps_query", "")
    if origin or destination:
        st.markdown(f"**{esc(origin or 'From')} → {esc(destination or 'To')}**")

    if hotel:
        place = hotel.get("place") or {}
        st.markdown("#### Hotel")
        st.markdown(
            f"**{esc(place.get('name', 'Hotel'))}**  \n"
            f"{esc(place.get('address') or 'Address not returned')}"
        )
        nightly = hotel.get("exact_nightly_inr")
        if nightly is not None:
            source = hotel.get("price_source") or "traveler entry"
            st.write(f"Exact nightly price: **{format_inr(float(nightly))}** · {esc(source)}")
        else:
            st.caption("Exact nightly price unavailable — enter the booking-provider quote in Hotel & exact nightly price.")

    if places:
        st.markdown("#### Places to visit")
        for place in places:
            place_cost = place.get("exact_cost_inr")
            if place_cost is not None:
                cost_text = f" · exact cost {format_inr(float(place_cost))} ({place.get('cost_source') or 'provider quote'})"
            else:
                cost_text = " · exact cost unavailable"
            st.markdown(
                f"- **{esc(place.get('name', 'Place'))}** — {esc(place.get('address') or 'address not returned')}{esc(cost_text)}"
            )

    if legs:
        st.markdown("#### Travel")
        for index, leg in enumerate(legs, start=1):
            route = leg.get("route") or {}
            cost = leg.get("exact_cost_inr")
            cost_text = (
                f"{format_inr(float(cost))} · {leg.get('cost_source') or 'provider quote'}"
                if cost is not None
                else "exact cost unavailable"
            )
            st.markdown(
                f"{index}. **{esc(leg.get('origin', 'Origin'))} → {esc(leg.get('destination', 'Destination'))}**  \n"
                f"{float(route.get('distance_km', 0)):.2f} km · {float(route.get('duration_min', 0)):.1f} min · {esc(cost_text)}"
            )
        leg_costs = [leg.get("exact_cost_inr") for leg in legs]
        if all(value is not None for value in leg_costs):
            st.metric("Exact travel total", format_inr(sum(float(value) for value in leg_costs)))
        else:
            st.caption("Exact travel total unavailable until every leg has a provider-confirmed quote.")
    return True


def _clear_live_route_state() -> None:
    """Clear saved stops and their dynamic cost widgets before a rerun."""
    st.session_state.live_stops = []
    st.session_state.live_itinerary = None
    st.session_state.live_taxi_quote = None
    for key in list(st.session_state.keys()):
        if key.startswith("live_stop_cost_") or key.startswith("live_leg_cost_"):
            del st.session_state[key]


def _reset_live_trip_for_new_route() -> None:
    """Prevent a previous trip's places, hotel, and quotes leaking into a new route."""
    _clear_live_route_state()
    st.session_state.maps_research = None
    st.session_state.live_hotel = None
    st.session_state.hotel_research = None
    st.session_state.hotel_candidates = []


def render_live_route_builder(maps_key: str, origin: str) -> None:
    """Let the traveler save selected real places and route them in order."""
    st.markdown("#### Build a live multi-stop route")
    stops = list(st.session_state.get("live_stops") or [])
    if not stops:
        st.caption("Use “Add to route” after loading each real place. Stops are routed in the order added.")
        return

    st.button("Clear saved live route", key="clear_live_route", on_click=_clear_live_route_state)
    st.caption(
        "These are the exact Google places you selected. A price field is optional: leave it blank when the provider has not given an exact price."
    )
    for index, stop in enumerate(stops):
        st.markdown(f"{index + 1}. **{esc(stop.get('name', 'Place'))}** — {esc(stop.get('address') or '')}")
    with st.expander("Optional provider prices"):
        for index, stop in enumerate(stops):
            cost_key = f"live_stop_cost_{index}"
            source_key = f"live_stop_cost_source_{index}"
            if cost_key not in st.session_state:
                st.session_state[cost_key] = ""
            if source_key not in st.session_state:
                st.session_state[source_key] = ""
            c1, c2 = st.columns([1, 2])
            with c1:
                st.text_input(
                    f"Exact cost for stop {index + 1} (₹, optional)",
                    key=cost_key,
                    placeholder="Blank = unavailable",
                )
            with c2:
                st.text_input(
                    "Cost source",
                    key=source_key,
                    placeholder="Venue or booking provider",
                )
        for index, stop in enumerate(stops):
            if index == 0:
                leg_origin = origin.strip() or "Origin"
            else:
                leg_origin = stops[index - 1].get("name", "Previous stop")
            leg_cost_key = f"live_leg_cost_{index}"
            leg_source_key = f"live_leg_cost_source_{index}"
            if leg_cost_key not in st.session_state:
                st.session_state[leg_cost_key] = ""
            if leg_source_key not in st.session_state:
                st.session_state[leg_source_key] = ""
            st.markdown(f"**Travel quote {index + 1}: {esc(leg_origin)} → {esc(stop.get('name', 'Destination'))}**")
            c1, c2 = st.columns(2)
            with c1:
                st.text_input(
                    f"Exact travel cost for leg {index + 1} (₹, optional)",
                    key=leg_cost_key,
                    placeholder="Provider quote",
                )
            with c2:
                st.text_input(
                    "Travel cost source",
                    key=leg_source_key,
                    placeholder="Taxi app, transfer provider, or driver",
                )

    if st.button("Calculate route", key="calculate_live_route"):
        if not maps_key:
            st.error("A Google Maps API key is required for live routes.")
        elif not origin.strip():
            st.error("Enter the pickup point/origin before calculating the route.")
        else:
            try:
                updated_stops: list[dict[str, Any]] = []
                for index, stop in enumerate(stops):
                    item = dict(stop)
                    raw_cost = str(st.session_state.get(f"live_stop_cost_{index}", "")).strip()
                    amount = _optional_inr(raw_cost, f"cost for stop {index + 1}")
                    if amount is not None:
                        item["exact_cost_inr"] = amount
                        item["cost_source"] = str(st.session_state.get(f"live_stop_cost_source_{index}", "")).strip() or "traveler entry"
                    else:
                        item.pop("exact_cost_inr", None)
                        item.pop("cost_source", None)
                    updated_stops.append(item)
                with st.spinner("Calculating Google Routes for every leg..."):
                    itinerary = compute_route_legs(maps_key, origin.strip(), updated_stops)
                for index, leg in enumerate(itinerary.get("legs") or []):
                    raw_leg_cost = str(st.session_state.get(f"live_leg_cost_{index}", "")).strip()
                    leg_amount = _optional_inr(raw_leg_cost, f"travel cost for leg {index + 1}")
                    if leg_amount is not None:
                        leg["exact_cost_inr"] = leg_amount
                        leg["cost_source"] = str(st.session_state.get(f"live_leg_cost_source_{index}", "")).strip() or "traveler entry"
                    else:
                        leg.pop("exact_cost_inr", None)
                        leg.pop("cost_source", None)
                itinerary["generated_at"] = datetime.now().isoformat(timespec="seconds")
                itinerary["taxi_quote"] = st.session_state.get("live_taxi_quote")
                st.session_state.live_stops = updated_stops
                st.session_state.live_itinerary = itinerary
                st.success("✅ Live route calculated from the selected Google places.")
            except MapsAPIError as exc:
                st.error(str(exc))
            except Exception as exc:
                st.error(f"Live route calculation failed: {exc}")

    itinerary = st.session_state.get("live_itinerary")
    if itinerary:
        render_live_itinerary(itinerary)


def maps_result_for_export(result: dict[str, Any]) -> dict[str, Any]:
    """Remove binary images and legacy estimates from portable trip data."""
    return {
        key: value
        for key, value in result.items()
        if key not in {"photo_bytes", "map_bytes", "fare"}
    }


def maps_result_to_markdown(result: dict[str, Any]) -> str:
    place = result.get("place") or {}
    route = result.get("route") or {}
    quote = result.get("fare_quote")
    lines = [
        "## Live Google place & route",
        "",
        f"**{place.get('name', 'Place')}**",
        "",
        f"Address: {place.get('address') or 'Not returned by Google Places'}",
        "",
    ]
    if place.get("latitude") is not None and place.get("longitude") is not None:
        lines.append(f"Coordinates: {place['latitude']}, {place['longitude']}")
        lines.append("")
    if place.get("maps_url"):
        lines += [f"[Open exact place in Google Maps]({place['maps_url']})", ""]
    if route:
        lines += [
            f"Road distance: **{route['distance_km']:.2f} km**",
            f"Route duration: **{route['duration_min']:.1f} minutes**",
            f"Source: {route.get('source', 'Google Routes')}",
            "",
        ]
        if route.get("maps_url"):
            lines += [f"[Open driving directions]({route['maps_url']})", ""]
    if quote and quote.get("amount") is not None:
        lines += [
            f"Taxi-app quoted fare: **{format_inr(float(quote['amount']))}** — user-supplied from {quote.get('provider', 'taxi app / driver')}; not independently verified.",
            "",
        ]
    else:
        lines += ["Taxi fare: not supplied by Google Routes; no exact fare is guessed.", ""]
    return "\n".join(lines)


def live_hotel_to_markdown(hotel: dict[str, Any]) -> str:
    place = hotel.get("place") or {}
    nightly = hotel.get("exact_nightly_inr")
    price_text = format_inr(float(nightly)) if nightly is not None else "unavailable — booking-provider quote needed"
    source = hotel.get("price_source") or "traveler entry"
    return "\n".join([
        "## Hotel",
        "",
        f"**{place.get('name', 'Hotel')}** — {place.get('address') or 'address not returned'}",
        "",
        f"Exact nightly price: **{price_text}** · Source: {source}",
        "",
        f"[Open hotel in Google Maps]({place.get('maps_url', '#')})",
        "",
    ])


def live_itinerary_to_markdown(itinerary: dict[str, Any]) -> str:
    lines = ["## Live multi-stop itinerary", ""]
    for index, stop in enumerate(itinerary.get("stops") or [], start=1):
        cost = stop.get("exact_cost_inr")
        if cost is not None:
            source = stop.get("cost_source") or "traveler entry"
            cost_text = f"{format_inr(float(cost))} (entered from {source})"
        else:
            cost_text = "unavailable — check provider"
        lines += [
            f"{index}. **{stop.get('name', 'Place')}** — {stop.get('address') or 'address not returned'}",
            f"   - Exact cost: {cost_text}",
            f"   - [Google Maps place]({stop.get('maps_url', '#')})",
        ]
    lines += ["", "| Leg | From | To | Road distance | Duration | Exact travel cost |", "|---|---|---|---:|---:|---|"]
    legs = itinerary.get("legs") or []
    for index, leg in enumerate(legs, start=1):
        route = leg.get("route") or {}
        leg_cost = leg.get("exact_cost_inr")
        cost_text = f"{format_inr(float(leg_cost))} ({leg.get('cost_source') or 'traveler entry'})" if leg_cost is not None else "unavailable — provider quote needed"
        lines.append(
            f"| {index} | {leg.get('origin', '')} | {leg.get('destination', '')} | "
            f"{float(route.get('distance_km', 0)):.2f} km | {float(route.get('duration_min', 0)):.1f} min | {cost_text} |"
        )
    leg_costs = [leg.get("exact_cost_inr") for leg in legs]
    if legs and all(value is not None for value in leg_costs):
        lines += ["", f"**Exact travel total: {format_inr(sum(float(value) for value in leg_costs))}** (provider-confirmed leg quotes only)."]
    elif legs:
        lines += ["", "Exact travel total: unavailable until every leg has a provider-confirmed quote."]
    lines += [
        "",
        f"Combined road distance: **{float(itinerary.get('total_distance_m', 0)) / 1000:.2f} km** · "
        f"Combined driving time: **{float(itinerary.get('total_duration_s', 0)) / 60:.1f} min**",
        "",
        "Source: Google Places + Google Routes. Distances and durations describe the returned routes; taxi fares are not included unless a user-supplied quote is shown.",
        "",
    ]
    quote = itinerary.get("taxi_quote")
    if quote and quote.get("amount") is not None:
        lines += [f"Taxi-app quoted fare: **{format_inr(float(quote['amount']))}** (user-supplied; not independently verified).", ""]
    return "\n".join(lines)


def _weather_value(value: Any, suffix: str = "") -> str:
    return "—" if value is None else f"{value}{suffix}"


def render_weather_report(report: dict[str, Any]) -> None:
    location = report.get("location") or {}
    location_name = ", ".join(str(part) for part in [location.get("name"), location.get("country")] if part) or report.get("query", "Destination")
    current = report.get("current") or {}
    st.markdown(
        f'<div class="map-result"><h4>🌤️ {esc(location_name)}</h4><p>Current weather and forecast from {esc(report.get("source", "Open-Meteo"))}</p></div>',
        unsafe_allow_html=True,
    )
    c1, c2, c3, c4 = st.columns(4)
    cards = [
        ("Temperature", _weather_value(current.get("temperature_c"), "°C")),
        ("Feels like", _weather_value(current.get("feels_like_c"), "°C")),
        ("Humidity", _weather_value(current.get("humidity"), "%")),
        ("Wind", _weather_value(current.get("wind_kmh"), " km/h")),
    ]
    for column, (label, value) in zip([c1, c2, c3, c4], cards):
        with column:
            st.metric(label, value)
    st.markdown(
        f"**{esc(current.get('weather', 'Changing conditions'))}** · "
        f"Precipitation {_weather_value(current.get('precipitation_mm'), ' mm')} · "
        f"Reported {_weather_value(current.get('time'))}"
    )
    st.markdown("#### Trip-day forecast")
    trip_days = report.get("trip_days") or []
    if trip_days:
        rows = [
            [
                item.get("date", ""),
                item.get("weather", "Changing conditions"),
                f"{_weather_value(item.get('min_c'), '°C')} / {_weather_value(item.get('max_c'), '°C')}",
                _weather_value(item.get("precipitation_probability"), "%"),
                _weather_value(item.get("wind_kmh"), " km/h"),
            ]
            for item in trip_days
        ]
        st.markdown(table_html(["Date", "Conditions", "Min / Max", "Rain chance", "Wind"], rows), unsafe_allow_html=True)
    else:
        st.info(report.get("forecast_note", "Trip forecast is not currently available."))
    if report.get("forecast_note"):
        st.caption(report["forecast_note"])
    with st.expander("Packing recommendations"):
        for tip in packing_tips(report):
            st.markdown(f"- {tip}")
    st.caption(f"Source: {report.get('source', 'Open-Meteo')} · Retrieved: {report.get('fetched_at', '')}")


def render_weather_explorer(form: dict[str, Any]) -> None:
    with st.container():
        st.caption("Current conditions and trip forecast from Open-Meteo. No API key is needed.")
        destination = st.text_input(
            "Weather destination",
            value=form["destination"],
            key="weather_destination",
            placeholder="e.g., Paris or Bhubaneswar",
        )
        if st.button("Get weather", key="fetch_weather_report"):
            if not destination.strip():
                st.error("Enter a destination for the weather report.")
            else:
                try:
                    with st.spinner("Fetching current weather and trip forecast..."):
                        report = weather_for_destination(
                            destination.strip(),
                            start_date=form["start_date"],
                            num_days=form["num_days"],
                        )
                    st.session_state.weather_report = report
                    st.success("✅ Current weather and forecast loaded.")
                except WeatherError as exc:
                    st.error(str(exc))
                except Exception as exc:
                    st.error(f"Weather lookup failed: {exc}")
        report = st.session_state.get("weather_report")
        if report:
            render_weather_report(report)


def _weather_matches_destination(report: dict[str, Any], destination: str) -> bool:
    query = str(report.get("query", "")).strip().lower()
    destination = destination.strip().lower()
    return bool(query and destination and (query == destination or query in destination or destination in query))


def render_weather_tab(plan: dict[str, Any]) -> None:
    report = st.session_state.get("weather_report")
    if report and _weather_matches_destination(report, plan["destination"]):
        render_weather_report(report)
    else:
        st.info("Use the current weather lookup above to add this destination's weather and trip forecast.")


def table_html(headers: list[str], rows: list[list[Any]]) -> str:
    head = "".join(f"<th>{esc(item)}</th>" for item in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{esc(cell)}</td>" for cell in row) + "</tr>"
        for row in rows
    )
    return f'<table class="data-table"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>'


def render_plan_header(plan: dict[str, Any], is_sample: bool) -> None:
    badge = "SAMPLE · ESTIMATES" if is_sample else ("OFFLINE · ESTIMATES" if plan["mode"] == "Demo" else "AGENT DRAFT · VERIFY SOURCES")
    route_title = f"{plan.get('origin', '')} → {plan['destination']}" if plan.get("origin") else plan["destination"]
    st.markdown(
        f"""
        <div class="plan-header">
          <div>
            <div class="plan-kicker">{esc(badge)} · {esc(plan['mode'])} MODE</div>
            <h2>{esc(route_title)}</h2>
            <p>{esc(fmt_date(plan['start_date']))} → {esc(fmt_date(plan['end_date']))} · {plan['num_days']} days · {plan['travelers']} traveler(s)</p>
          </div>
          <div class="plan-stamp">{format_inr(plan['budget'])}<br><span style="font-weight:500">total budget · INR</span></div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    notice = st.session_state.get("plan_notice", "")
    if notice:
        css_class = "sample" if is_sample or plan["mode"] == "Demo" else "live"
        st.markdown(f'<div class="notice {css_class}">{esc(notice)}</div>', unsafe_allow_html=True)


def render_kpis(plan: dict[str, Any]) -> None:
    cards = [
        ("TOTAL BUDGET", format_inr(plan["budget"]), f"{plan.get('per_person', 'See budget tab')} per person" if plan["mode"] == "Demo" else "Whole group · INR"),
        ("TRIP LENGTH", f"{plan['num_days']} days", f"{fmt_date(plan['start_date'])} → {fmt_date(plan['end_date'])}"),
        ("DAILY RHYTHM", plan["pace"], plan["travel_style"]),
        ("STAY ESTIMATE", plan.get("nightly_stay", "See plan"), "Per night · group" if plan["mode"] == "Demo" else "Agent estimate"),
    ]
    columns = st.columns(4)
    for column, (label, value, note) in zip(columns, cards):
        with column:
            st.markdown(
                f'<div class="kpi"><div class="kpi-label">{esc(label)}</div><div class="kpi-value">{esc(value)}</div><div class="kpi-note">{esc(note)}</div></div>',
                unsafe_allow_html=True,
            )


def render_overview(plan: dict[str, Any]) -> None:
    st.markdown('<div class="section-heading"><span class="section-number">01</span> Trip overview</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="summary-card">{esc(plan["summary"])}</div>', unsafe_allow_html=True)
    if plan.get("highlights"):
        items = "".join(f"<li>{esc(item)}</li>" for item in plan["highlights"])
        st.markdown(f'<ul class="highlight-list">{items}</ul>', unsafe_allow_html=True)
    st.markdown('<div class="section-heading"><span class="section-number">02</span> At a glance</div>', unsafe_allow_html=True)
    rows = [
        ["From / To", f"{plan.get('origin') or 'Not provided'} → {plan['destination']}"],
        ["Destination", f"{plan['destination']} · {plan.get('country', '')}"],
        ["Dates", f"{fmt_date(plan['start_date'])} → {fmt_date(plan['end_date'])}"],
        ["Travelers", str(plan["travelers"])],
        ["Pace / style", f"{plan['pace']} · {plan['travel_style']}"],
        ["Stay preference", plan.get("accommodation", "Any")],
        ["Interests", plan.get("preferences", "General sightseeing")],
    ]
    st.markdown(table_html(["Detail", "Your plan"], rows), unsafe_allow_html=True)
    if plan["mode"] == "Demo":
        st.markdown(
            '<div class="notice sample"><strong>Offline sample:</strong> Place suggestions, distances, and prices are estimates, not exact live results. '
            'Use Live Google places & exact routes above for selected Google places and Routes API values.</div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            '<div class="notice sample"><strong>Verify before booking:</strong> Only values returned by a live provider are exact. '
            'If a provider did not supply a price or route, it is left unavailable rather than invented.</div>',
            unsafe_allow_html=True,
        )


def render_days(plan: dict[str, Any]) -> None:
    st.markdown('<div class="section-heading"><span class="section-number">03</span> Your day-by-day route</div>', unsafe_allow_html=True)
    for day in plan["days"]:
        label = f"Day {day['day']} · {day['theme']} · {fmt_date(day['date'])}"
        with st.expander(label, expanded=day["day"] == 1):
            day_meta = f'{day["buffer"]} · Times are a flexible framework'
            if day.get("preference_note"):
                day_meta += f' · {day["preference_note"]}'
            st.markdown(f'<div class="day-meta">{esc(day_meta)}</div>', unsafe_allow_html=True)
            for activity in day["activities"]:
                st.markdown(
                    f"""
                    <div class="timeline-item">
                      <div class="timeline-time">{esc(activity['time'])}</div>
                      <div class="timeline-body">
                        <div class="activity-title">{esc(activity['title'])}</div>
                        <p>{esc(activity['description'])}</p>
                        <div class="activity-meta"><span>📍 {esc(activity['location'])}</span><span>💵 {esc(activity['cost'])}</span><span>↔ {esc(activity['transport'])}</span></div>
                        <div class="activity-tip"><strong>Local tip:</strong> {esc(activity['tip'])}</div>
                      </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )


def render_stay_food(plan: dict[str, Any]) -> None:
    st.markdown('<div class="section-heading"><span class="section-number">04</span> Stay, food & getting around</div>', unsafe_allow_html=True)
    if plan.get("stays"):
        st.markdown("#### Choose your base", unsafe_allow_html=True)
        cards = []
        for stay in plan["stays"]:
            recommended = " recommended" if stay.get("recommended") else ""
            badge = '<div class="stay-badge">Recommended</div>' if stay.get("recommended") else ""
            cards.append(
                f'<div class="stay-card{recommended}">{badge}<div class="stay-name">{esc(stay["name"])}</div>'
                f'<div class="stay-price">{esc(stay["price"])} <span style="font-size:.7rem;color:var(--muted)">/ night</span></div>'
                f'<p><strong>{esc(stay["best_for"])}</strong><br>{esc(stay["area"])}<br><br>{esc(stay["booking"])}</p></div>'
            )
        st.markdown(f'<div class="stay-grid">{"".join(cards)}</div>', unsafe_allow_html=True)
    if plan.get("food"):
        st.markdown("#### Eat well without overplanning", unsafe_allow_html=True)
        rows = [[meal["name"], meal["what"], meal["estimate"], meal["tip"]] for meal in plan["food"]["meals"]]
        st.markdown(table_html(["Meal", "Suggestion", "Estimate", "Tip"], rows), unsafe_allow_html=True)
        chips = "".join(f'<span class="chip">{esc(dish)}</span>' for dish in plan["food"]["dishes"])
        st.markdown(f'<div class="chip-row">{chips}</div>', unsafe_allow_html=True)
        st.caption(plan["food"]["dietary_note"])
    if plan.get("transport"):
        st.markdown("#### Transportation game plan", unsafe_allow_html=True)
        rows = [[item["title"], item["detail"], item["estimate"], item["tip"]] for item in plan["transport"]]
        st.markdown(table_html(["Leg", "Recommendation", "Estimate", "Tip"], rows), unsafe_allow_html=True)


def render_budget(plan: dict[str, Any]) -> None:
    st.markdown('<div class="section-heading"><span class="section-number">05</span> Budget, without surprises</div>', unsafe_allow_html=True)
    if not plan.get("budget_breakdown"):
        st.info("The live agent included its own budget breakdown in the Full document tab.")
        return
    rows = []
    for item in plan["budget_breakdown"]:
        rows.append([item["category"], format_inr(item["amount"]), f"{item['percent']}%", item["note"]])
    st.markdown(table_html(["Category", "Estimate", "Share", "What it covers"], rows), unsafe_allow_html=True)
    budget_rows = "".join(
        f'<div class="budget-row"><div class="budget-name">{esc(item["category"])}</div>'
        f'<div class="budget-track"><span class="budget-fill" style="width:{item["percent"]}%"></span></div>'
        f'<div class="budget-amount">{format_inr(item["amount"])}</div></div>'
        for item in plan["budget_breakdown"]
    )
    st.markdown(f'<div style="margin-top:1rem">{budget_rows}</div>', unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    c1.metric("Total budget", format_inr(plan["budget"]))
    if plan["mode"] == "Demo":
        c2.metric("Per person", plan["per_person"])
        c3.metric("Nightly stay", plan["nightly_stay"])
    else:
        c2.metric("Travelers", plan["travelers"])
        c3.metric("Contingency", "See agent plan")
    st.caption("Estimates are for the whole group in INR. Keep the contingency untouched for price changes and unexpected expenses.")


def render_ready(plan: dict[str, Any]) -> None:
    st.markdown('<div class="section-heading"><span class="section-number">06</span> Ready to go</div>', unsafe_allow_html=True)
    if plan.get("booking_checklist"):
        st.markdown("#### Booking & verification checklist")
        items = "".join(f"<li><strong>{esc(item['when'])}</strong> — {esc(item['task'])}</li>" for item in plan["booking_checklist"])
        st.markdown(f'<ul class="check-list">{items}</ul>', unsafe_allow_html=True)
    if plan.get("packing"):
        st.markdown("#### Packing list")
        items = "".join(f"<li>{esc(item)}</li>" for item in plan["packing"])
        st.markdown(f'<ul class="check-list">{items}</ul>', unsafe_allow_html=True)
    if plan.get("practical"):
        st.markdown("#### Practical know-how")
        rows = [[key, value] for key, value in plan["practical"].items()]
        st.markdown(table_html(["Topic", "What to know"], rows), unsafe_allow_html=True)
    if plan.get("assumptions"):
        st.markdown("#### Assumptions & final checks")
        items = "".join(f"<li>{esc(item)}</li>" for item in plan["assumptions"])
        st.markdown(f'<ul class="check-list">{items}</ul>', unsafe_allow_html=True)


def raw_sections(raw: str) -> list[tuple[str, str]]:
    matches = list(re.finditer(r"(?m)^#{1,6}\s+(.+?)\s*$", raw or ""))
    if not matches:
        return [("Full plan", raw or "")]
    sections = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(raw)
        sections.append((match.group(1).strip(), raw[match.end():end].strip()))
    return sections


def render_maps_tab() -> None:
    result = st.session_state.get("maps_research")
    itinerary = st.session_state.get("live_itinerary")
    if result:
        render_maps_result(result)
    if itinerary:
        render_live_itinerary(itinerary)
    if not result and not itinerary:
        st.info("Use Live Google places & exact routes above to choose real places and calculate routes. Offline sample prices are not live quotes.")


def render_raw_plan(plan: dict[str, Any]) -> None:
    raw = plan.get("raw_markdown", "")
    groups: dict[str, list[str]] = {key: [] for key in ["overview", "days", "stay", "ready"]}
    for title, body in raw_sections(raw):
        lower = title.lower()
        text = f"## {title}\n\n{body}"
        if any(word in lower for word in ["day", "itinerary", "schedule"]):
            groups["days"].append(text)
        elif any(word in lower for word in ["accommodation", "stay", "food", "dining", "transport"]):
            groups["stay"].append(text)
        elif any(word in lower for word in ["practical", "packing", "booking", "safety", "health", "source", "verification"]):
            groups["ready"].append(text)
        else:
            groups["overview"].append(text)
    tabs = st.tabs(["Overview", "Daily itinerary", "Stay, food & transport", "Ready to go", "Full document", "Live places & routes", "Weather"])
    for tab, key in zip(tabs[:4], ["overview", "days", "stay", "ready"]):
        with tab:
            if groups[key]:
                st.markdown("\n\n".join(groups[key]))
            else:
                st.info("This section was not separately identified in the agent response; see Full document.")
    with tabs[4]:
        st.markdown(raw)
    with tabs[5]:
        render_maps_tab()
    with tabs[6]:
        render_weather_tab(plan)


def render_structured_plan(plan: dict[str, Any]) -> None:
    tabs = st.tabs(["Overview", "Day by day", "Stay & food", "Budget", "Ready to go", "Live places & routes", "Weather"])
    with tabs[0]:
        render_overview(plan)
    with tabs[1]:
        render_days(plan)
    with tabs[2]:
        render_stay_food(plan)
    with tabs[3]:
        render_budget(plan)
    with tabs[4]:
        render_ready(plan)
    with tabs[5]:
        render_maps_tab()
    with tabs[6]:
        render_weather_tab(plan)


def export_plan(plan: dict[str, Any]) -> None:
    slug = re.sub(r"[^a-z0-9]+", "-", plan["destination"].lower()).strip("-") or "trip"
    if plan["mode"] == "Demo":
        markdown = plan_to_markdown(plan)
        calendar = plan_to_ics(plan)
        structured = plan_to_json(plan)
    else:
        route_title = f"{plan.get('origin', '')} → {plan['destination']}" if plan.get("origin") else plan["destination"]
        markdown = (
            f"# {route_title}\n\n"
            "> **Unverified agent draft:** places, hotels, fares, and prices must be confirmed with their providers. "
            "Use the live result for provider-backed values.\n\n"
            f"{plan.get('raw_markdown', '')}"
        )
        start = datetime.strptime(plan["start_date"], "%Y-%m-%d")
        calendar = generate_ics_content(markdown, start)
        structured = json.dumps({k: v for k, v in plan.items() if k != "raw_markdown"} | {"raw_markdown": markdown}, ensure_ascii=False, indent=2)
    exported_data = json.loads(structured)
    weather_report = st.session_state.get("weather_report")
    if weather_report and _weather_matches_destination(weather_report, plan["destination"]):
        markdown += "\n" + weather_to_markdown(weather_report)
        exported_data["weather_report"] = weather_report
    maps_result = st.session_state.get("maps_research")
    if maps_result:
        markdown += "\n" + maps_result_to_markdown(maps_result)
        exported_data["maps_research"] = maps_result_for_export(maps_result)
    live_itinerary = st.session_state.get("live_itinerary")
    if live_itinerary:
        markdown += "\n" + live_itinerary_to_markdown(live_itinerary)
        exported_data["live_itinerary"] = live_itinerary
    live_hotel = st.session_state.get("live_hotel")
    if live_hotel:
        markdown += "\n" + live_hotel_to_markdown(live_hotel)
        exported_data["live_hotel"] = live_hotel
    structured = json.dumps(exported_data, ensure_ascii=False, indent=2)
    st.markdown("### Download")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.download_button("Markdown", data=markdown, file_name=f"{slug}-trip-plan.md", mime="text/markdown", key="download_markdown")
    with c2:
        st.download_button("Calendar", data=calendar, file_name=f"{slug}-calendar.ics", mime="text/calendar", key="download_calendar")
    with c3:
        st.download_button("Trip data", data=structured, file_name=f"{slug}-trip-data.json", mime="application/json", key="download_json")


def render_compact_demo_plan(plan: dict[str, Any]) -> None:
    """Show the useful itinerary without the old dashboard's extra sections."""
    st.markdown("### Offline sample itinerary — not exact live data")
    st.caption("Sample attractions and estimated amounts only; no live hotel, fare, or place verification is included.")
    for day in plan["days"]:
        label = f"Day {day['day']} · {fmt_date(day['date'])} · {day['theme']}"
        with st.expander(label, expanded=day["day"] == 1):
            for activity in day["activities"]:
                st.markdown(
                    f'<div class="compact-activity"><strong>{esc(activity["time"])} · {esc(activity["title"])}</strong>'
                    f'<p>📍 {esc(activity["location"])}<br>↔ {esc(activity["transport"])} · 💵 {esc(activity["cost"])}</p></div>',
                    unsafe_allow_html=True,
                )
    with st.expander("Budget breakdown"):
        rows = [
            [item["category"], format_inr(item["amount"]), item["note"]]
            for item in plan.get("budget_breakdown", [])
        ]
        if rows:
            st.markdown(table_html(["Category", "Amount", "Covers"], rows), unsafe_allow_html=True)
        st.caption(f"Nightly stay estimate: {plan.get('nightly_stay', 'see full export')} · Offline prices are estimates.")


def render_compact_full_plan(plan: dict[str, Any]) -> None:
    st.markdown("### Unverified Full MCP draft")
    st.caption(
        "The agent text is collapsed because it may contain unverified places, hotels, or prices. "
        "Use Live places & routes for provider-backed results; missing exact values remain unavailable."
    )
    with st.expander("Show unverified agent draft", expanded=False):
        st.markdown(plan.get("raw_markdown", ""))


def render_plan(plan: dict[str, Any]) -> None:
    is_sample = bool(st.session_state.get("plan_is_sample", False))
    render_plan_header(plan, is_sample)
    if plan["mode"] == "Demo":
        st.warning(
            "Offline sample only: the attractions, stay suggestions, transport, and prices below are illustrative. "
            "They are not verified live places, fares, or hotel details. Use Live places & routes for provider data."
        )
    else:
        st.warning(
            "Full-mode output is an agent draft, not a verified booking. Confirm every place, hotel, fare, and price "
            "with its provider before using it."
        )
    export_plan(plan)
    if plan["mode"] == "Demo":
        render_compact_demo_plan(plan)
    else:
        render_compact_full_plan(plan)
    st.markdown(
        '<div class="footer-note">Verify live prices, opening hours and routes with the provider before booking.</div>',
        unsafe_allow_html=True,
    )


def main() -> None:
    st.set_page_config(page_title="Trip Studio", page_icon="✈️", layout="wide")
    inject_style()
    render_hero()
    mode, google_maps_key, ollama_model, ollama_host = render_sidebar()

    tabs = st.tabs(["Trip details", "Live places & routes", "Weather"])
    with tabs[0]:
        if mode == DEMO_MODE and not st.session_state.get("trip_plan"):
            st.warning(
                "Demo mode creates an offline sample with estimates. It cannot provide exact places, fares, or hotel prices. "
                "Use Live places & routes for provider data."
            )
        form, submitted = render_trip_form()
        if mode == FULL_MODE:
            explorer_key = str(st.session_state.get("maps_explorer_key", "") or "").strip()
            if explorer_key:
                google_maps_key = explorer_key

        if submitted:
            previous_origin = st.session_state.get("trip_origin", "")
            previous_destination = st.session_state.get("trip_destination", "")
            if form["origin"] != previous_origin or form["destination"] != previous_destination:
                _reset_live_trip_for_new_route()
            # A failed new submission must not leave an older itinerary looking
            # like the result for the newly entered From/To values.
            st.session_state.trip_plan = None
            st.session_state.plan_is_sample = False
            st.session_state.trip_origin = form["origin"]
            st.session_state.trip_destination = form["destination"]
            # The Maps widgets are rendered after this tab, so the From/To
            # values can be copied into them before they are first created.
            st.session_state.maps_origin = form["origin"]
            st.session_state.maps_query = form["destination"]
        if submitted:
            if not form["destination"]:
                st.error("Enter a destination.")
            elif mode == FULL_MODE and not google_maps_key:
                st.error("Full mode needs a Google Maps API key. Enter it in the sidebar or Live places & routes tab.")
            else:
                try:
                    with st.spinner("Connecting to research tools..." if mode == FULL_MODE else "Building your trip..."):
                        if mode == DEMO_MODE:
                            plan = build_demo_plan(
                                destination=form["destination"],
                                num_days=form["num_days"],
                                preferences=combine_preferences(form),
                                budget=form["budget"],
                                start_date=form["start_date"],
                                travelers=form["travelers"],
                                pace=form["pace"],
                                travel_style=form["travel_style"],
                                accommodation=form["accommodation"],
                                interests=form["interests"],
                            )
                            plan["origin"] = form["origin"]
                            st.session_state.plan_notice = "Offline draft: places and prices are estimates. Use Live places & routes for real Google results."
                        else:
                            weather_report = st.session_state.get("weather_report")
                            if weather_report and not _weather_matches_destination(weather_report, form["destination"]):
                                weather_report = None
                            raw = asyncio.run(
                                run_mcp_travel_planner(
                                    destination=form["destination"],
                                    num_days=form["num_days"],
                                    preferences=combine_preferences(form),
                                    budget=form["budget"],
                                    google_maps_key=google_maps_key,
                                    ollama_model=ollama_model,
                                    ollama_host=ollama_host,
                                    travelers=form["travelers"],
                                    pace=form["pace"],
                                    travel_style=form["travel_style"],
                                    accommodation=form["accommodation"],
                                    start_date=form["start_date"],
                                    weather_report=weather_report,
                                    origin=form["origin"],
                                )
                            )
                            plan = make_live_plan(raw, form)
                            st.session_state.plan_notice = "Agent draft: verify provider sources before booking."
                    st.session_state.trip_plan = plan
                    st.session_state.plan_is_sample = mode == DEMO_MODE
                    st.success("Trip plan ready.")
                except Exception as exc:
                    st.error(f"I couldn't generate the plan: {exc}")
                    if mode == FULL_MODE:
                        st.info(f"Check Ollama (`{ollama_model}`) and Node.js/npx, or use Demo mode.")

    with tabs[1]:
        render_maps_explorer(
            google_maps_key or os.getenv("GOOGLE_MAPS_API_KEY", ""),
            form["origin"],
            form["destination"],
        )
    with tabs[2]:
        render_weather_explorer(form)

    # Render the result after the live widgets so a newly saved hotel or route
    # quote appears in Trip details during the same interaction.
    with tabs[0]:
        has_live_result = render_live_trip_summary()
        if st.session_state.get("trip_plan"):
            render_plan(st.session_state.trip_plan)
        elif not has_live_result:
            st.markdown(
                '<div class="compact-empty">Add your <strong>From</strong> and <strong>To</strong> details, or open <strong>Live places & routes</strong> to build a route with real Google places.</div>',
                unsafe_allow_html=True,
            )


if __name__ == "__main__":
    main()
