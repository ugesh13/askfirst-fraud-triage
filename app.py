"""Ask First: thin prototype (Code Relay 5.0, AI for Bharat, PS 03).

ALL DATA IS SYNTHETIC. The bank hold API, SMS and keypad are simulated.
Run:  streamlit run app.py
"""
import html
from datetime import datetime

import pandas as pd
import streamlit as st

from askfirst import engine, store, templates

st.set_page_config(
    page_title="Ask First, fraud triage",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ------------------------------------------------------------------ state
if "state" not in st.session_state:
    st.session_state.state = store.load() or store.fresh_state()
    store.save(st.session_state.state)
if "view" not in st.session_state:
    st.session_state.view = "home"
if "nav_tab" not in st.session_state:
    st.session_state.nav_tab = "Officer desk + phone"
if "demo_mode" not in st.session_state:
    st.session_state.demo_mode = False
if "demo_step" not in st.session_state:
    st.session_state.demo_step = 0
if "file_open" not in st.session_state:
    st.session_state.file_open = True

S = st.session_state.state

DEMO_STEPS = [
    {
        "title": "Home & 3-step flow",
        "say": "Show the one-line problem, the 3-step flow (Alert, Ask, Officer decides), and the synthetic-data badge. Click Next to open Sabitri (AF-1007).",
        "view": "home",
        "tab": "Officer desk + phone",
        "case": "AF-1007",
    },
    {
        "title": "Sabitri (AF-1007) & Innocent Twin",
        "say": "Point at the Innocent Twin card: Sabitri looks like a mule on burst/pass-through, but matches an SHG savings group. 'Where did this money come from?' wins on info gain.",
        "view": "desk",
        "tab": "Officer desk + phone",
        "case": "AF-1007",
    },
    {
        "title": "Officer approves 'Ask before hold'",
        "say": "Nothing is sent until the officer approves. Enter a one-line reason (e.g. 'SHG pattern, ask first') and click Approve.",
        "view": "desk",
        "tab": "Officer desk + phone",
        "case": "AF-1007",
    },
    {
        "title": "Customer replies on basic phone",
        "say": "On the phone on the right, press 1, then 3 (Savings group). Optionally switch the phone language to Odia draft.",
        "view": "desk",
        "tab": "Officer desk + phone",
        "case": "AF-1007",
    },
    {
        "title": "Officer closes Sabitri's case",
        "say": "Her reply is evidence only. Choose 'Close, no action', enter a reason, and click Confirm. Her money was never blocked.",
        "view": "desk",
        "tab": "Officer desk + phone",
        "case": "AF-1007",
    },
    {
        "title": "Kuni (AF-1008): officer approves hold",
        "say": "Kuni is a new SHG treasurer with a new account (HIGH, 95). Enter a reason and click Approve to place a scoped, 7-day expiring hold.",
        "view": "desk",
        "tab": "Officer desk + phone",
        "case": "AF-1008",
    },
    {
        "title": "Kuni contests & officer releases",
        "say": "On the phone, press 1 (contest), then 3. She jumps to Urgent in the queue. Choose 'Release the hold', enter a reason, and click Confirm.",
        "view": "desk",
        "tab": "Officer desk + phone",
        "case": "AF-1008",
    },
    {
        "title": "Tamper-evident audit chain",
        "say": "Click Verify chain (green). Then open the tamper demo, click 'Edit record without re-hashing', and Verify again to see the broken box turn red.",
        "view": "desk",
        "tab": "Audit log",
        "case": "AF-1008",
    },
]


def commit():
    store.save(S)
    st.rerun()


def do_reset():
    """Start the demo again (safe to call from a button callback)."""
    S.clear()
    S.update(store.fresh_state())
    store.save(S)
    st.session_state.view = "home"
    st.session_state.nav_tab = "Officer desk + phone"
    st.session_state["nav"] = "Officer desk + phone"
    st.session_state.case_sel = "AF-1007"
    st.session_state.demo_mode = False
    st.session_state.demo_step = 0
    st.session_state.file_open = True


def reset_all():
    do_reset()
    st.rerun()


def go_demo_step(idx):
    idx = max(0, min(idx, len(DEMO_STEPS) - 1))
    st.session_state.demo_step = idx
    step = DEMO_STEPS[idx]
    st.session_state.view = step["view"]
    st.session_state.nav_tab = step["tab"]
    st.session_state["nav"] = step["tab"]  # the guided demo drives the section switcher
    st.session_state.case_sel = step["case"]



# ------------------------------------------------------------------ styling
# Glass UI (5 Dec 2026) = reference UI + a glass layer at the end of the CSS (light white page, frosted panes, spotlight tabs).
# Reference UI (5 Dec 2026): a mono dashboard in the spirit of the supplied reference images.
#   canvas   soft off-white #EFEFED with paper grain, glass panes, 22px radius cards
#   tiles    one black hero tile, one white tile, two grey tiles; pills for tabs and buttons
#   dock     floating black pill at the bottom, real navigation (not decoration)
#   case file dark stage, teal folder, four tilted white evidence prints with a CLOSE FILE control
#   type     Urbanist (system fallback offline); IBM Plex Mono for hashes and the phone screen
#   colour   risk bands keep red / amber / green; everything else is black, white and grey
# Colours for Streamlit's own widgets come from .streamlit/config.toml.
_CSS = r"""<style>
@import url('https://fonts.googleapis.com/css2?family=Urbanist:wght@500;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap');
:root {
  color-scheme: light;
  --bg:#efefed; --glass:rgba(255,255,255,.64); --glass2:rgba(255,255,255,.78); --glass3:rgba(255,255,255,.94); --rim:rgba(255,255,255,.92);
  --float:#fcfcfb; --well:rgba(17,17,17,.06); --line:rgba(17,17,17,.09); --line2:rgba(17,17,17,.17);
  --text:#121212; --muted:#4f4f4c; --faint:#636360;
  --pill:#121212; --on-pill:#f6f6f4;
  --tile-a:#121212; --tile-b:#fcfcfb; --tile-c:#e2e2de; --tile-d:#d2d2cd;
  --shadow:0 1px 0 rgba(255,255,255,.8) inset, 0 22px 44px -30px rgba(0,0,0,.22);
  --shadow-lift:0 1px 2px rgba(17,17,17,.05), 0 14px 30px -16px rgba(0,0,0,.28);
  --high-fg:#8f3220; --high-bg:#f8e1da; --high-bd:#e6b5a8;
  --med-fg:#85580a;  --med-bg:#f5ead2;  --med-bd:#e2c98f;
  --low-fg:#1b5e4a;  --low-bg:#d5eee4;  --low-bd:#a3d3bf;
  --up:#22735c;
  --teal-1:#1c6f7a; --teal-2:#0c3f4a; --teal-3:#7fd0da;
}
.stApp, .stApp :is(p,span,div,h1,h2,h3,h4,h5,label,button,input,textarea,select,li,a,td,th,small,b,strong,em,figure):not([data-testid="stIconMaterial"]):not(pre *):not(code):not(.mono):not(.mono *) {
  font-family:'Urbanist','Avenir Next','Avenir','Segoe UI Variable Display','Segoe UI','Helvetica Neue',ui-sans-serif,system-ui,sans-serif;
  font-feature-settings:'tnum' 1,'lnum' 1; -webkit-font-smoothing:antialiased;
}
.af-lcd, .af-lcd *, .cf-lcd, .af-chain-box, .af-chain-box * { font-family:'IBM Plex Mono',ui-monospace,monospace !important; font-feature-settings:normal !important; }
.stApp { isolation:isolate; color:var(--text); font-weight:500;
  background:
    radial-gradient(62vmax 46vmax at 6% -10%, #e0e0dd 0, transparent 62%),
    radial-gradient(70vmax 50vmax at 104% 110%, #f9f9f7 0, transparent 60%),
    radial-gradient(46vmax 36vmax at 90% -8%, #e6e6e3 0, transparent 60%),
    var(--bg); }
/* paper grain, fixed behind everything */
.stApp::before { content:''; position:fixed; inset:0; z-index:-1; pointer-events:none; opacity:.5; mix-blend-mode:multiply;
  background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='240' height='240'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='2' stitchTiles='stitch'/><feColorMatrix values='0 0 0 0 .45 0 0 0 0 .45 0 0 0 0 .45 0 0 0 .22 0'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>"); }
[data-testid="stHeader"] { background:transparent; }
[data-testid="stMainBlockContainer"] { padding-top:1.6rem; padding-bottom:8rem; max-width:1240px; }
h1,h2,h3,h4 { color:var(--text); letter-spacing:-0.02em; font-weight:600; }
[data-testid="stHeading"] h3, .stMarkdown h3 { font-size:20px; line-height:1.25; padding:.25rem 0 .5rem 0; }
.stMarkdown p, .stMarkdown li { font-size:14px; line-height:1.55; }
[data-testid="stCaptionContainer"] { color:var(--muted); font-size:13px; }
.stMarkdown strong { font-weight:700; }
code { font-size:13px !important; }
*:focus-visible { outline:2px solid var(--text) !important; outline-offset:2px; }
svg.af-i { width:16px; height:16px; stroke:currentColor; fill:none; stroke-width:1.9; stroke-linecap:round; stroke-linejoin:round; flex-shrink:0; vertical-align:-3px; }

/* ---------- controls: black pill primary, glass pill secondary ---------- */
.stButton > button, [data-testid="stBaseButton-secondary"], [data-testid="stBaseButton-primary"] {
  min-height:40px; padding:0 18px; border-radius:999px; font-size:13.5px; font-weight:600; box-shadow:none;
  transition:background-color .2s, color .2s, border-color .2s; }
[data-testid="stBaseButton-secondary"] { background:var(--glass2); border:0; box-shadow:inset 0 0 0 1px var(--line2); color:var(--text); }
[data-testid="stBaseButton-secondary"]:hover { background:var(--glass3); color:var(--text); }
[data-testid="stBaseButton-primary"] { background:var(--pill); border:0; color:var(--on-pill); }
[data-testid="stBaseButton-primary"]:hover { background:#2b2b2a; color:var(--on-pill); }
[data-testid="stBaseButton-secondary"]:disabled { background:var(--well); color:#8a8a86; box-shadow:none; }
[data-baseweb="input"], [data-baseweb="select"] > div, [data-baseweb="base-input"] { border-radius:14px !important; background:var(--glass2) !important; }
[data-baseweb="input"] input { font-weight:500; }
[data-testid="stWidgetLabel"] p { font-size:12.5px; color:var(--muted); font-weight:600; }
[data-testid="stAlert"] { border-radius:16px; font-size:14px; }
.stAlertContainer:has([data-testid="stAlertContentInfo"]) { background:var(--glass2); box-shadow:inset 0 0 0 1px var(--line2); color:var(--text); }
[data-testid="stExpander"] { border-radius:18px; background:var(--glass); border:0 !important; box-shadow:inset 0 0 0 1px var(--rim), var(--shadow); }
[data-testid="stDataFrame"] { border-radius:18px; overflow:hidden; box-shadow:inset 0 0 0 1px var(--line2); }
[data-testid="stVerticalBlockBorderWrapper"] { border-radius:22px; }
hr { margin:1.5rem 0 1rem 0; border-color:var(--line); }

/* ---------- header ---------- */
.rf-head { display:flex; align-items:center; justify-content:space-between; gap:16px; flex-wrap:wrap; }
.rf-brand { display:flex; align-items:center; gap:14px; flex-wrap:wrap; min-width:0; }
.rf-logo { width:48px; height:48px; border-radius:16px; background:#121212; display:grid; place-items:center; flex:none; }
.rf-logo svg { width:26px; height:26px; }
.rf-name { font-size:22px; font-weight:700; letter-spacing:-0.02em; color:var(--text); }
.rf-build { flex-basis:100%; font-size:12px; color:var(--faint); margin-top:-6px; padding-left:62px; }
.rf-right { display:flex; align-items:center; gap:12px; }
.rf-live { display:inline-flex; align-items:center; gap:9px; height:40px; padding:0 16px 0 12px; border-radius:999px; background:var(--glass3); box-shadow:var(--shadow-lift); font-size:14px; font-weight:600; }
.rf-live i { width:10px; height:10px; border-radius:50%; background:#121212; position:relative; }
.rf-live i::after { content:''; position:absolute; inset:-4px; border-radius:50%; border:1.5px solid #121212; opacity:0; animation:rf-ping 2.2s cubic-bezier(.2,.6,.3,1) infinite; }
@keyframes rf-ping { 0%{transform:scale(.4);opacity:.9} 80%,100%{transform:scale(1.5);opacity:0} }
.rf-av { width:48px; height:48px; border-radius:50%; background:var(--glass3); display:grid; place-items:center; font-weight:700; font-size:14px; letter-spacing:.02em; box-shadow:0 0 0 4px rgba(255,255,255,.85), var(--shadow-lift); }
.rf-title { font-size:clamp(28px,2.6vw,38px); font-weight:600; letter-spacing:-0.025em; line-height:1.04; margin:22px 0 4px 0; color:var(--text); }
.rf-sub { display:flex; align-items:center; gap:7px; font-size:13px; color:var(--faint); margin-bottom:6px; }

.af-badge { display:inline-flex; align-items:center; gap:6px; padding:0 10px; height:22px; border-radius:999px; font-size:11.5px; font-weight:700; border:1px solid transparent; white-space:nowrap; }
.af-badge-sim  { background:var(--glass3); color:var(--text); border-color:var(--line2); }
.af-badge-odia { background:var(--med-bg); color:var(--med-fg); border-color:var(--med-bd); }
.af-badge-HIGH   { background:var(--high-bg); color:var(--high-fg); border-color:var(--high-bd); }
.af-badge-MEDIUM { background:var(--med-bg);  color:var(--med-fg);  border-color:var(--med-bd); }
.af-badge-LOW    { background:var(--low-bg);  color:var(--low-fg);  border-color:var(--low-bd); }
.af-dot { width:6px; height:6px; border-radius:50%; background:currentColor; }

/* ---------- KPI tiles (dashboard cards) ---------- */
.kp-row { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:16px; margin:14px 0 18px 0; }
.kp { --tx:#121212; --tm:rgba(18,18,18,.74); --tl:rgba(18,18,18,.66); --tline:rgba(18,18,18,.2); --tbar:rgba(18,18,18,.1);
  --tpill:rgba(255,255,255,.62); --tpill-fg:#1b5e4a; --tsolid:#121212; --tsoft:rgba(18,18,18,.3);
  display:grid; gap:12px; min-width:0; padding:18px 20px 14px; border-radius:22px; color:var(--tx); }
.kp-a { background:var(--tile-a); --tx:#f3f7f8; --tm:rgba(243,247,248,.78); --tl:rgba(243,247,248,.7); --tline:rgba(255,255,255,.24); --tbar:rgba(255,255,255,.14); --tpill:rgba(143,227,196,.16); --tpill-fg:#8fe3c4; --tsolid:#ffffff; --tsoft:rgba(255,255,255,.45); }
.kp-b { background:var(--tile-b); box-shadow:var(--shadow-lift); --tpill:#d5eee4; }
.kp-c { background:var(--tile-c); }
.kp-d { background:var(--tile-d); --tpill:rgba(255,255,255,.5); }
.kp .kp-l { font-size:12.5px !important; line-height:1.3 !important; padding:0 !important; letter-spacing:0 !important; display:flex; align-items:center; gap:6px; font-size:12.5px; font-weight:600; color:var(--tm); margin:0; }
.kp-l svg { width:14px; height:14px; stroke:currentColor; fill:none; stroke-width:1.8; stroke-linecap:round; opacity:.8; }
.kp-body { display:flex; align-items:flex-end; justify-content:space-between; gap:10px; }
.kp-val { font-size:30px; font-weight:600; letter-spacing:-0.025em; line-height:1.1; white-space:nowrap; }
.kp-val small { font-size:14px; font-weight:600; opacity:.7; letter-spacing:0; margin:0 2px; }
.kp-sub { display:flex; flex-wrap:wrap; align-items:center; gap:6px; margin-top:8px; font-size:12.5px; color:var(--tl); }
.kp-pill { white-space:nowrap; display:inline-flex; align-items:center; gap:5px; height:20px; padding:0 8px; border-radius:999px; background:var(--tpill); color:var(--tpill-fg); font-size:11px; font-weight:700; }
.kp-pill.warn { color:var(--high-fg); background:rgba(255,255,255,.6); }
.kp-pill b { width:5px; height:5px; border-radius:50%; background:currentColor; }
.kp-chart { flex:none; display:flex; align-items:flex-end; justify-content:flex-end; min-height:46px; }
.kp-more { display:block; border-top:1px dashed var(--tline); padding-top:10px; font-size:12.5px; font-weight:600; color:var(--tm); text-decoration:underline; text-decoration-color:var(--tline); text-underline-offset:3px; }
a.kp-more:hover { text-decoration-color:currentColor; }
.kp-bars { display:flex; align-items:stretch; gap:6px; height:48px; }
.kp-bars span { position:relative; width:22px; border-radius:8px; background:var(--tbar); overflow:hidden; }
.kp-bars span i { position:absolute; left:0; right:0; bottom:0; border-radius:8px; background:var(--tsoft); transform-origin:bottom; animation:rf-grow .9s cubic-bezier(.16,1,.3,1) both; }
.kp-bars span:last-child i { background:var(--tsolid); }
.kp-eq { display:flex; align-items:flex-end; gap:3px; height:48px; }
.kp-eq i { width:5px; border-radius:3px; background:var(--tsoft); transform-origin:bottom; animation:rf-grow .9s cubic-bezier(.16,1,.3,1) both; }
.kp-eq i.k { background:var(--tsolid); }
.kp-eq i.z { background:var(--tbar); }
@keyframes rf-grow { from { transform:scaleY(0); } }
.kp svg.spark path.ln { stroke-dasharray:1; stroke-dashoffset:1; animation:rf-draw 1.2s .2s cubic-bezier(.65,0,.35,1) forwards; }
@keyframes rf-draw { to { stroke-dashoffset:0; } }

/* ---------- pill tabs (section switcher) ---------- */
.st-key-nav { width:fit-content !important; max-width:100%; }
.st-key-nav [role="radiogroup"] { gap:0 !important; background:var(--well); border-radius:999px; padding:3px; flex-wrap:nowrap; }
.st-key-nav label { margin:0 !important; padding:0 16px; height:34px; display:flex; align-items:center; border-radius:999px; cursor:pointer; transition:background-color .2s; }
.st-key-nav label[data-testid="stRadioOption"] > div > div:first-child { display:none; }
.st-key-nav [data-testid="stWidgetLabel"] { display:none; }
.st-key-nav label p { font-size:13px; font-weight:600; color:var(--muted); white-space:nowrap; }
.st-key-nav label:hover p { color:var(--text); }
.st-key-nav label:has(input:checked) { background:var(--glass3); box-shadow:0 2px 8px rgba(20,40,56,.1); }
.st-key-nav label:has(input:checked) p { color:var(--text); }
.st-key-nav label:has(input:focus-visible) { outline:2px solid var(--text); outline-offset:2px; }

/* ---------- floating dock ---------- */
.st-key-dock { position:fixed !important; left:50%; bottom:18px; transform:translateX(-50%); z-index:1000; width:auto !important; max-width:calc(100vw - 20px);
  background:#121212; border-radius:999px; padding:8px 10px; gap:2px !important; flex-wrap:nowrap !important; align-items:center;
  box-shadow:0 22px 50px -14px rgba(0,0,0,.55), 0 0 0 1px rgba(255,255,255,.07); }
.st-key-dock [data-testid="stElementContainer"], .st-key-dock .stButton { width:auto !important; margin:0; }
.st-key-dock button { position:relative; width:44px !important; height:44px; min-height:44px; padding:0 !important; border-radius:50% !important; background:transparent !important;
  box-shadow:none !important; color:#f3f7f8 !important; opacity:.72; transition:opacity .2s, background-color .2s; }
.st-key-dock button:hover, .st-key-dock button:focus-visible { opacity:1; background:rgba(255,255,255,.13) !important; }
.st-key-dock button[data-testid="stBaseButton-primary"] { opacity:1; background:rgba(255,255,255,.14) !important; }
.st-key-dock button[data-testid="stBaseButton-primary"]::after { content:''; position:absolute; left:50%; bottom:2px; width:5px; height:5px; margin-left:-2.5px; border-radius:50%; background:#fff; }
.st-key-dock button:focus-visible { outline-color:#fff !important; }
.st-key-dock button [data-testid="stIconMaterial"] { font-size:22px; }
.st-key-dock button p { position:absolute; width:1px; height:1px; overflow:hidden; clip:rect(0 0 0 0); white-space:nowrap; }
.st-key-dock .rf-dock-sep { width:1px; height:24px; background:rgba(255,255,255,.18); margin:0 4px; }

/* ---------- home ---------- */
.af-hero h1 { font-size:clamp(28px,3.2vw,44px); line-height:1.08; letter-spacing:-0.03em; margin:18px 0 14px 0; padding:0; max-width:24ch; font-weight:600; }
.af-hero p  { font-size:16px; line-height:1.55; margin:0 0 18px 0; max-width:60ch; color:var(--muted); }
.fl-row { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:16px; margin:26px 0 8px 0; }
.fl { border-radius:22px; padding:20px; min-height:150px; display:grid; align-content:start; gap:10px; }
.fl-1 { background:var(--tile-a); color:#f3f7f8; } .fl-2 { background:var(--tile-b); box-shadow:var(--shadow-lift); } .fl-3 { background:var(--tile-c); }
.fl h3 { margin:0; padding:0 !important; font-size:18px !important; font-weight:600; color:inherit; display:flex; align-items:center; gap:10px; }
.fl-n { width:26px; height:26px; border-radius:50%; display:inline-grid; place-items:center; font-size:12px; font-weight:700; background:rgba(255,255,255,.16); }
.fl-2 .fl-n, .fl-3 .fl-n { background:rgba(18,18,18,.08); }
.fl p { margin:0; font-size:14px; line-height:1.5; opacity:.82; }
.af-sec-title { font-size:20px; font-weight:600; letter-spacing:-0.02em; margin:34px 0 12px 0; }
.af-walk-meta  { font-size:13px; color:var(--muted); margin-left:8px; }
.af-walk-title { font-size:22px; font-weight:600; margin:10px 0 4px 0; letter-spacing:-0.02em; }
.af-walk p { margin:4px 0 12px 0; font-size:14px; line-height:1.5; color:var(--muted); }
.af-footnote { font-size:13px; color:var(--muted); margin-top:26px; max-width:80ch; }
.st-key-walk1, .st-key-walk2 { background:var(--glass); border-radius:22px; padding:20px 20px 16px 20px; box-shadow:inset 0 0 0 1px var(--rim), var(--shadow); }

/* guided demo banner */
.st-key-demo_banner { padding:18px 22px !important; background:#121212 !important; border:0 !important; border-radius:22px !important; color:#f3f7f8; margin:12px 0 4px 0; }
.af-demo-step { font-size:12px; font-weight:700; color:#a9a9a5; }
.af-demo-title { font-size:17px; font-weight:600; margin:2px 0 4px 0; color:#f3f7f8; }
.af-demo-say { font-size:14px; line-height:1.5; color:rgba(243,247,248,.86); max-width:90ch; }
.st-key-demo_banner [data-testid="stBaseButton-primary"] { background:#f3f7f8; color:#121212; }
.st-key-demo_banner [data-testid="stBaseButton-secondary"] { background:rgba(255,255,255,.1); color:#f3f7f8; box-shadow:inset 0 0 0 1px rgba(255,255,255,.2); }
.st-key-demo_banner [data-testid="stBaseButton-secondary"]:disabled { background:rgba(255,255,255,.05); color:#8a8a86; }

/* ---------- case head + timeline ---------- */
.af-case-head { display:flex; align-items:center; gap:12px; flex-wrap:wrap; margin:22px 0 4px 0; }
.af-case-head h2 { margin:0; padding:0; font-size:24px; font-weight:600; letter-spacing:-0.025em; }
.af-case-meta { font-size:13px; color:var(--muted); } .af-case-meta b { font-weight:700; color:var(--text); }
.af-timeline { display:grid; grid-template-columns:repeat(6,1fr); gap:8px; margin:12px 0 18px 0; }
.af-tl-node { background:var(--glass); box-shadow:inset 0 0 0 1px var(--rim); border-radius:16px; padding:9px 12px; }
.af-tl-label { display:flex; align-items:center; gap:6px; font-size:12.5px; font-weight:600; color:var(--faint); }
.af-tl-time { color:var(--faint); font-size:12px; margin-top:2px; }
.af-tl-done { background:#121212; box-shadow:none; }
.af-tl-done .af-tl-label { color:#f3f7f8; } .af-tl-done .af-tl-time { color:rgba(243,247,248,.75); }

/* ---------- case file: dark stage, teal folder, tilted prints ---------- */
.st-key-casefile { background:radial-gradient(70% 80% at 50% 38%, #0e1415 0, #070909 70%); border-radius:24px; padding:30px 18px 14px 18px; margin:6px 0 22px 0; overflow:hidden;
  box-shadow:0 30px 60px -34px rgba(0,0,0,.6); }
.cf-scene { position:relative; height:352px; max-width:760px; margin:0 auto; }
.cf-folder { position:absolute; left:50%; top:74px; width:min(560px,94%); height:252px; transform:translateX(-50%); }
.cf-cover { position:absolute; left:0; top:0; width:49%; height:100%; border-radius:16px 4px 4px 16px;
  background:linear-gradient(135deg, rgba(255,255,255,.18) 0, transparent 38%), linear-gradient(180deg, var(--teal-1), #0a3a44 82%);
  box-shadow:inset 0 0 0 1px rgba(127,208,218,.5), 0 18px 34px -12px rgba(0,0,0,.7); }
.cf-spine { position:absolute; left:49%; top:0; width:2.2%; height:100%; background:linear-gradient(90deg, #9be3ec, #2d8c99); border-radius:2px; box-shadow:0 0 0 1px rgba(127,208,218,.4); }
.cf-papers { position:absolute; left:51.2%; right:0; top:0; height:100%; }
.cf-papers i { position:absolute; inset:0; border-radius:3px 8px 8px 3px; background:linear-gradient(180deg,#e9eef2,#d3dce2); box-shadow:0 8px 20px -10px rgba(0,0,0,.7); }
.cf-papers i:nth-child(1) { transform:translate(2px,-8px) rotate(-.6deg); opacity:.85; }
.cf-papers i:nth-child(2) { transform:translate(-2px,-3px) rotate(.5deg); opacity:.95; }
.cf-papers i:nth-child(3) { transform:translate(5px,8px); background:repeating-linear-gradient(180deg,transparent 0 17px,rgba(60,80,95,.18) 17px 18px),linear-gradient(180deg,#eef2f5,#dbe3e8); }
.cf-clip { position:absolute; right:-6px; bottom:-18px; width:46px; height:46px; }
.cf-cards { position:absolute; left:0; right:0; top:0; display:flex; justify-content:center; align-items:flex-start; gap:8px; padding:0 4px; }
.cf-card { flex:0 1 172px; min-width:118px; background:#fbfcfd; border-radius:4px; padding:7px 7px 10px 7px; color:#16222a;
  box-shadow:0 1px 0 rgba(255,255,255,.6) inset, 0 20px 30px -14px rgba(0,0,0,.75), 0 0 0 1px rgba(0,0,0,.08);
  transform:rotate(var(--r)) translateY(var(--y,0px)); transition:transform .45s cubic-bezier(.16,1,.3,1), box-shadow .45s; animation:cf-deal .9s cubic-bezier(.16,1,.3,1) both; animation-delay:var(--d,0s); }
.cf-card:hover { transform:rotate(0deg) translateY(-10px); z-index:3; }
@keyframes cf-deal { from { opacity:0; transform:translateY(34px) rotate(0deg) scale(.96); } }
.cf-img { height:150px; border-radius:2px; position:relative; overflow:hidden; color:#e8f6f8; padding:10px;
  background:radial-gradient(90% 70% at 50% 18%, #1d5964 0, #0d3039 62%, #082229 100%); display:flex; flex-direction:column; justify-content:space-between; }
.cf-cap { display:flex; align-items:baseline; justify-content:space-between; gap:6px; margin-top:9px; }
.cf-cap b { white-space:nowrap; font-size:13px; font-weight:700; letter-spacing:-0.01em; }
.cf-cap span { font-size:9px; font-weight:600; letter-spacing:.12em; text-transform:uppercase; color:#6b7780; white-space:nowrap; }
.cf-sub { font-size:11px; color:#56626b; margin-top:2px; line-height:1.3; }
.cf-big { font-size:44px; font-weight:600; letter-spacing:-0.04em; line-height:1; }
.cf-big small { font-size:18px; opacity:.6; font-weight:600; letter-spacing:0; }
.cf-mini { font-size:10.5px; letter-spacing:.02em; color:rgba(232,246,248,.78); line-height:1.35; }
.cf-seg { display:grid; grid-template-columns:repeat(6,1fr); gap:3px; }
.cf-seg i { height:6px; border-radius:2px; background:rgba(232,246,248,.16); } .cf-seg i.on { background:#7fd0da; }
.cf-ids { display:flex; flex-wrap:wrap; gap:3px; } .cf-ids em { font-style:normal; font-size:9.5px; font-weight:700; padding:1px 5px; border-radius:3px; background:rgba(127,208,218,.2); color:#bdeff5; }
.cf-vs { display:grid; gap:7px; } .cf-vs div { display:grid; gap:2px; font-size:9.5px; color:rgba(232,246,248,.8); }
.cf-vs div span { display:block; height:7px; border-radius:4px; background:rgba(232,246,248,.14); overflow:hidden; } .cf-vs div span i { display:block; height:100%; border-radius:4px; background:#7fd0da; }
.cf-vs div.warn span i { background:#f2a392; }
.cf-lcd { background:#b7cca4; color:#17240f; border-radius:3px; padding:7px 8px; font:500 10.5px/1.35 'IBM Plex Mono',ui-monospace,monospace; font-feature-settings:normal; min-height:76px; border:2px solid #05181d; }
.cf-key { font-size:46px; font-weight:600; line-height:1; letter-spacing:-0.03em; }
.cf-case { position:absolute; left:50%; top:136px; width:min(250px,44%); transform:translateX(-135%); color:#d7f1f4; z-index:0; pointer-events:none; }
.cf-shut { position:relative; height:352px; display:grid; place-items:center; }
.cf-shut .cf-cover { position:relative; width:250px; height:290px; border-radius:6px 16px 16px 6px; padding:26px 24px; color:#e6f7f9; display:flex; flex-direction:column; justify-content:flex-end; gap:6px;
  background:linear-gradient(225deg, rgba(255,255,255,.2) 0, transparent 40%), linear-gradient(180deg, var(--teal-1), #0a3a44 85%); }
.cf-shut .cf-cover::before { content:''; position:absolute; left:0; top:0; width:12px; height:100%; background:linear-gradient(90deg,#9be3ec,#2d8c99); border-radius:6px 0 0 6px; }
.cf-shut h4 { margin:0; font-size:22px; letter-spacing:.2em; text-transform:uppercase; font-weight:600; color:#e6f7f9; } .cf-shut p { margin:0; font-size:12px; opacity:.8; letter-spacing:.04em; }
.st-key-cf_toggle { display:flex; justify-content:center; }
.st-key-cf_toggle button { background:transparent !important; box-shadow:none !important; border:0 !important; color:#9fb6ba !important; letter-spacing:.24em; text-transform:uppercase; font-size:11px !important; min-height:34px; }
.st-key-cf_toggle button::before { content:''; width:6px; height:6px; border-radius:50%; background:#5ec3d2; margin-right:12px; box-shadow:0 0 8px #5ec3d2; }
.st-key-cf_toggle button:hover { color:#fff !important; }
.st-key-cf_toggle button p { font-size:11px !important; font-weight:600; letter-spacing:.24em; text-transform:uppercase; }

/* ---------- Innocent Twin detail ---------- */
.af-twin { background:var(--glass3); border-radius:22px; padding:22px; margin:6px 0 22px 0; box-shadow:var(--shadow-lift); }
.af-twin-title { font-size:18px; font-weight:600; letter-spacing:-0.015em; }
.af-twin-sub { font-size:13px; color:var(--muted); margin:2px 0 16px 0; }
.af-twin-grid { display:grid; grid-template-columns:1fr 1fr; gap:16px; } .af-twin-grid + .af-twin-grid { margin-top:16px; }
.af-pane { border-radius:16px; padding:14px 16px; border:1px solid; }
.af-pane h4 { margin:0 0 8px 0; padding:0; font-size:14px; font-weight:700; }
.af-pane ul { margin:0; padding-left:16px; font-size:13px; line-height:1.5; } .af-pane li { margin-bottom:4px; }
.af-pane p  { margin:0; font-size:14px; line-height:1.5; }
.af-pane-mule { background:var(--high-bg); border-color:var(--high-bd); } .af-pane-mule h4 { color:var(--high-fg); }
.af-pane-safe { background:var(--low-bg); border-color:var(--low-bd); } .af-pane-safe h4 { color:var(--low-fg); }
.af-twin-dist { margin-top:8px; font-size:12px; color:var(--muted); }
.af-sig-h { font-size:12.5px; font-weight:700; margin:0 0 8px 0; color:var(--muted); }
.af-sig { padding:7px 12px; border-radius:12px; margin-bottom:6px; font-size:13px; line-height:1.45; background:var(--float); box-shadow:inset 0 0 0 1px var(--line); }
.af-sig-match { border-left:3px solid #2F8F57; } .af-sig-diff { border-left:3px solid #B7791F; }
.af-bar-wrap { background:var(--well); border-radius:4px; height:7px; width:100%; margin:6px 0 14px 0; }
.af-bar-fill { background:#121212; height:7px; border-radius:4px; }
.af-rule { font-size:14px; line-height:1.5; }
.af-guardrail { margin-bottom:16px; background:#121212; color:#f3f7f8; border-radius:22px; padding:16px 18px; font-size:14px; }
.af-guardrail-h { display:flex; align-items:center; gap:8px; font-weight:700; }
.af-guardrail ul { margin:8px 0 0 0; padding-left:16px; line-height:1.5; font-size:13px; color:rgba(243,247,248,.86); } .af-guardrail li { margin-bottom:4px; }

/* ---------- Controls side panel (dark) ---------- */
.st-key-controls { background:#0e0e0e; border-radius:22px; padding:16px; color:#ededeb; margin-bottom:16px; gap:10px !important; }
.ctl-h { display:flex; justify-content:space-between; font-size:17px; font-weight:700; color:#f3f3f1; padding:2px 2px 8px 2px; }
.ctl-row { display:flex; justify-content:space-between; gap:12px; background:#1a1a1a; border-radius:12px; padding:11px 14px; font-size:13px; color:#a9a9a5; }
.ctl-row b { color:#f3f3f1; font-weight:600; text-align:right; }
.st-key-controls [data-testid="stWidgetLabel"] p { color:#a9a9a5; }
.st-key-controls [role="radiogroup"] { background:rgba(255,255,255,.08); border-radius:999px; padding:3px; gap:0 !important; width:fit-content; }
.st-key-controls label { margin:0 !important; padding:0 14px; height:32px; display:flex; align-items:center; border-radius:999px; }
.st-key-controls label[data-testid="stRadioOption"] > div > div:first-child { display:none; }
.st-key-controls label p { font-size:12.5px; font-weight:600; color:#a9a9a5; }
.st-key-controls label:has(input:checked) { background:rgba(255,255,255,.16); } .st-key-controls label:has(input:checked) p { color:#fff; }
.st-key-controls [data-testid="stBaseButton-secondary"] { background:transparent; color:#cfcfcb; box-shadow:inset 0 0 0 1px rgba(255,255,255,.14); }
.st-key-controls [data-testid="stBaseButton-secondary"]:hover { background:rgba(255,255,255,.08); color:#fff; }
.st-key-controls .stAlertContainer { background:rgba(242,196,98,.12) !important; color:#e8bd62 !important; box-shadow:none; }

/* ---------- Basic phone ---------- */
.st-key-phone { position:sticky; top:3.4rem; background:#1b1b1b; border:0 !important; border-radius:34px 34px 40px 40px !important; padding:16px !important; box-shadow:0 26px 46px -24px rgba(0,0,0,.6), inset 0 0 0 1px rgba(255,255,255,.08); }
.af-ph-top { display:flex; align-items:center; justify-content:center; gap:10px; margin-bottom:8px; }
.af-ph-speaker { width:48px; height:5px; border-radius:3px; background:#050505; } .af-ph-cam { width:7px; height:7px; border-radius:50%; background:#050505; }
.af-ph-brand { text-align:center; font-size:12px; letter-spacing:.02em; font-weight:600; color:#bdbdb9; margin-bottom:8px; }
.af-lcd { background:#B7CCA4; color:#17240F; font-family:'IBM Plex Mono',ui-monospace,monospace; font-feature-settings:normal; border:4px solid #050505; border-radius:10px; padding:0; min-height:300px; max-height:380px; overflow-y:auto; font-size:13px; line-height:1.4; }
.af-lcd-bar { display:flex; justify-content:space-between; align-items:center; background:#17240F; color:#DDEBCF; font-size:11px; padding:3px 10px; }
.af-lcd-bar svg { width:14px; height:11px; fill:currentColor; stroke:none; }
.af-lcd-body { padding:10px 12px 12px 12px; }
.af-lcd-msg + .af-lcd-msg { border-top:1px dashed #4A6137; margin-top:10px; padding-top:10px; }
.af-lcd-empty { color:#2A3B1D; }
.af-ph-soft { display:flex; justify-content:space-between; font-size:12px; font-weight:600; color:#bdbdb9; padding:8px 8px 10px 8px; }
.st-key-phone [data-testid="stBaseButton-secondary"] { background:#2b2b2b; color:#f4f4f2; box-shadow:inset 0 0 0 1px #4a4a48; border-radius:14px; font-weight:600; font-size:16px; min-height:40px; }
.st-key-phone [data-testid="stBaseButton-secondary"]:hover:not(:disabled) { background:#3a3a39; color:#fff; }
.st-key-phone [data-testid="stBaseButton-secondary"]:disabled { background:#242424; color:#9a9a96; box-shadow:inset 0 0 0 1px #343433; opacity:1; }
.st-key-phone button p { font-size:16px; }

/* ---------- audit chain ---------- */
.af-chain-row { display:flex; gap:4px; overflow-x:auto; padding:8px 2px 16px 2px; align-items:center; }
.af-chain-box { min-width:136px; border-radius:16px; padding:10px 14px; font-size:12px; line-height:1.5; font-family:'IBM Plex Mono',ui-monospace,monospace; font-feature-settings:normal; flex-shrink:0; border:1px solid; }
.af-chain-ok  { background:var(--low-bg);  border-color:var(--low-bd); color:var(--low-fg); }
.af-chain-bad { background:var(--high-bg); border-color:#C94A3F; color:var(--high-fg); border-width:2px; }
.af-chain-arrow { display:inline-flex; color:var(--muted); flex-shrink:0; padding:0 4px; font-size:14px; }
.af-chain-status { display:inline-flex; align-items:center; gap:8px; padding:5px 14px; border-radius:999px; font-weight:700; font-size:14px; border:1px solid; margin:4px 0 8px 0; }
.af-empty { display:flex; gap:12px; align-items:flex-start; background:var(--glass); border:1px dashed var(--line2); border-radius:18px; padding:16px; color:var(--muted); font-size:14px; line-height:1.5; }

@media (max-width: 1000px) {
  .kp-row { grid-template-columns:repeat(2,minmax(0,1fr)); }
  .fl-row { grid-template-columns:1fr; }
  .af-timeline { grid-template-columns:repeat(3,1fr); }
  .af-twin-grid { grid-template-columns:1fr; }
  .st-key-phone { position:static; }
  .cf-scene { height:auto; } .cf-folder, .cf-case { display:none; }
  .cf-cards { position:relative; flex-wrap:wrap; } .cf-card { flex:0 1 calc(50% - 8px); }
  .cf-shut { height:auto; padding:10px 0; }
}
@media (max-width: 560px) { .kp-row { grid-template-columns:1fr; } .rf-build { padding-left:0; } }
@media (prefers-reduced-motion: reduce) { * { transition:none !important; animation:none !important; } .kp svg.spark path.ln { stroke-dashoffset:0 !important; } }
/* =================== GLASS LAYER (5 Dec 2026): light white page, frosted translucent panes =================== */
:root {
  --bg:#f8fafd; --glass:rgba(255,255,255,.55); --glass2:rgba(255,255,255,.7); --glass3:rgba(255,255,255,.9); --rim:rgba(255,255,255,.95);
  --float:#ffffff; --well:rgba(24,36,64,.05); --line:rgba(24,36,64,.08); --line2:rgba(24,36,64,.16);
  --text:#111827; --muted:#465165; --faint:#5b6678; --pill:#161c2b; --on-pill:#f6f8fc;
  --tile-a:rgba(255,255,255,.6); --tile-b:rgba(255,255,255,.78); --tile-c:rgba(255,255,255,.6); --tile-d:rgba(255,255,255,.6);
  --gshadow:0 1px 0 rgba(255,255,255,.95) inset, 0 20px 40px -24px rgba(40,64,120,.3), 0 2px 8px rgba(40,64,120,.05);
  --gblur:blur(18px) saturate(1.55);
  --shadow:var(--gshadow); --shadow-lift:var(--gshadow);
}
.stApp { color:var(--text);
  background:
    radial-gradient(46vmax 36vmax at 6% -6%, rgba(158,198,255,.6), transparent 62%),
    radial-gradient(50vmax 40vmax at 98% 2%, rgba(214,196,255,.55), transparent 62%),
    radial-gradient(62vmax 44vmax at 72% 108%, rgba(160,232,210,.55), transparent 62%),
    radial-gradient(40vmax 30vmax at 0% 80%, rgba(255,214,200,.35), transparent 60%),
    #f8fafd; }
.stApp::before { display:none; }

/* frosted panes */
.kp, .fl, .af-twin, .af-tl-node, .st-key-walk1, .st-key-walk2, .st-key-controls, .st-key-demo_banner, .af-guardrail, .rf-live, .rf-av, .rf-logo,
[data-testid="stExpander"], .st-key-casefile, .st-key-phone, .st-key-dock, [data-testid="stDataFrame"] {
  -webkit-backdrop-filter:var(--gblur); backdrop-filter:var(--gblur);
  box-shadow:var(--gshadow), inset 0 0 0 1px rgba(255,255,255,.85), 0 0 0 1px rgba(24,36,64,.06);
}
[data-testid="stDataFrame"] { background:rgba(255,255,255,.5); }
.kp-a { background:linear-gradient(150deg, rgba(150,192,255,.5), rgba(255,255,255,.55) 70%);
  --tx:#111827; --tm:rgba(17,24,39,.74); --tl:rgba(17,24,39,.66); --tline:rgba(17,24,39,.2); --tbar:rgba(17,24,39,.09); --tpill:rgba(255,255,255,.75); --tpill-fg:#1b5e4a; --tsolid:#111827; --tsoft:rgba(17,24,39,.3); }
.kp-b { background:rgba(255,255,255,.78); --tpill:rgba(213,238,228,.9); }
.kp-c { background:linear-gradient(150deg, rgba(212,196,255,.5), rgba(255,255,255,.55) 70%); }
.kp-d { background:linear-gradient(150deg, rgba(160,232,210,.5), rgba(255,255,255,.55) 70%); --tpill:rgba(255,255,255,.75); }
.fl-1 { background:linear-gradient(150deg, rgba(150,192,255,.5), rgba(255,255,255,.55) 72%); color:var(--text); }
.fl-2 { background:rgba(255,255,255,.78); }
.fl-3 { background:linear-gradient(150deg, rgba(160,232,210,.5), rgba(255,255,255,.55) 72%); }
.fl-n, .fl-2 .fl-n, .fl-3 .fl-n { background:rgba(255,255,255,.8); box-shadow:0 0 0 1px rgba(24,36,64,.1); }
.st-key-walk1, .st-key-walk2 { background:rgba(255,255,255,.58); border-radius:22px; }
.af-twin { background:rgba(255,255,255,.66); }
.af-tl-node { background:rgba(255,255,255,.55); }
.af-tl-done { background:linear-gradient(150deg, rgba(150,192,255,.55), rgba(255,255,255,.7)); }
.af-tl-done .af-tl-label { color:var(--text); } .af-tl-done .af-tl-time { color:var(--muted); }
.af-guardrail { background:linear-gradient(150deg, rgba(160,232,210,.45), rgba(255,255,255,.6)); color:var(--text); }
.af-guardrail ul { color:var(--muted); }
.af-sig { background:rgba(255,255,255,.75); }
.af-bar-fill { background:linear-gradient(90deg,#6aa1ff,#161c2b); }
.rf-live, .rf-av { background:rgba(255,255,255,.7); }
.rf-logo { background:rgba(255,255,255,.75); }
.rf-logo svg path { stroke:#161c2b !important; filter:drop-shadow(0 1px 0 rgba(255,255,255,.9)); }
.rf-live i { background:#3f7bff; } .rf-live i::after { border-color:#3f7bff; }
[data-testid="stBaseButton-primary"] { background:linear-gradient(180deg,#2a3246,#161c2b); box-shadow:0 8px 18px -10px rgba(22,28,43,.6), inset 0 1px 0 rgba(255,255,255,.18); }
[data-testid="stBaseButton-primary"]:hover { background:linear-gradient(180deg,#363f56,#1d2436); }
[data-testid="stBaseButton-secondary"] { background:rgba(255,255,255,.7); -webkit-backdrop-filter:var(--gblur); backdrop-filter:var(--gblur); box-shadow:inset 0 0 0 1px rgba(24,36,64,.14), inset 0 1px 0 #fff; }
[data-testid="stBaseButton-secondary"]:hover { background:rgba(255,255,255,.95); }
[data-baseweb="input"], [data-baseweb="select"] > div, [data-baseweb="base-input"] { background:rgba(255,255,255,.7) !important; -webkit-backdrop-filter:var(--gblur); backdrop-filter:var(--gblur); }

/* demo banner + controls: glass, not dark */
.st-key-demo_banner { background:rgba(255,255,255,.66) !important; color:var(--text); }
.af-demo-step { color:var(--faint); } .af-demo-title { color:var(--text); } .af-demo-say { color:var(--muted); }
.st-key-demo_banner [data-testid="stBaseButton-primary"] { background:linear-gradient(180deg,#2a3246,#161c2b); color:#f6f8fc; }
.st-key-demo_banner [data-testid="stBaseButton-secondary"] { background:rgba(255,255,255,.75); color:var(--text); box-shadow:inset 0 0 0 1px rgba(24,36,64,.14); }
.st-key-demo_banner [data-testid="stBaseButton-secondary"]:disabled { background:rgba(24,36,64,.05); color:#8a93a3; }
.st-key-controls { background:rgba(255,255,255,.58); color:var(--text); }
.ctl-h { color:var(--text); }
.ctl-row { background:rgba(255,255,255,.65); color:var(--faint); box-shadow:inset 0 0 0 1px rgba(24,36,64,.06); } .ctl-row b { color:var(--text); }
.st-key-controls [data-testid="stWidgetLabel"] p { color:var(--faint); }
.st-key-controls [role="radiogroup"] { background:rgba(24,36,64,.06); }
.st-key-controls label p { color:var(--muted); }
.st-key-controls label:has(input:checked) { background:#fff; box-shadow:0 2px 8px rgba(40,64,120,.15); } .st-key-controls label:has(input:checked) p { color:var(--text); }
.st-key-controls [data-testid="stBaseButton-secondary"] { background:rgba(255,255,255,.7); color:var(--text); box-shadow:inset 0 0 0 1px rgba(24,36,64,.14); }
.st-key-controls [data-testid="stBaseButton-secondary"]:hover { background:#fff; color:var(--text); }
.st-key-controls .stAlertContainer { background:rgba(245,234,210,.8) !important; color:var(--med-fg) !important; }

/* phone: frosted silver body, light keypad, green LCD stays */
.st-key-phone { background:linear-gradient(160deg, rgba(255,255,255,.85), rgba(210,220,236,.7)); }
.af-ph-speaker, .af-ph-cam { background:rgba(24,36,64,.35); } .af-ph-brand, .af-ph-soft { color:var(--muted); }
.st-key-phone [data-testid="stBaseButton-secondary"] { background:rgba(255,255,255,.9); color:#111827; box-shadow:inset 0 0 0 1px rgba(24,36,64,.14), 0 2px 4px rgba(40,64,120,.08); }
.st-key-phone [data-testid="stBaseButton-secondary"]:hover:not(:disabled) { background:#fff; color:#000; }
.st-key-phone [data-testid="stBaseButton-secondary"]:disabled { background:rgba(255,255,255,.4); color:#8a93a3; box-shadow:inset 0 0 0 1px rgba(24,36,64,.08); }
.af-lcd { border-color:#2b3445; }

/* floating dock, light glass */
.st-key-dock { background:rgba(255,255,255,.62); box-shadow:0 22px 44px -18px rgba(40,64,120,.45), inset 0 1px 0 #fff, 0 0 0 1px rgba(24,36,64,.08); }
.st-key-dock button { color:#2a3345 !important; opacity:.8; }
.st-key-dock button:hover, .st-key-dock button:focus-visible { background:rgba(255,255,255,.9) !important; opacity:1; }
.st-key-dock button[data-testid="stBaseButton-primary"] { background:#fff !important; opacity:1; box-shadow:0 6px 14px -6px rgba(60,100,200,.55), 0 0 18px rgba(120,170,255,.4) !important; }
.st-key-dock button[data-testid="stBaseButton-primary"]::after { background:#3f7bff; }
.st-key-dock button:focus-visible { outline-color:#111827 !important; }

/* ---------- spotlight tabs: raised glass pill that slides, with a soft light beam ---------- */
.st-key-nav { width:fit-content !important; max-width:100%; position:relative; }
.st-key-nav [role="radiogroup"] { --tw:152px; --i:0; position:relative; display:grid !important; grid-template-columns:repeat(4,var(--tw)); gap:0 !important; padding:4px; border-radius:999px;
  background:rgba(255,255,255,.5); -webkit-backdrop-filter:var(--gblur); backdrop-filter:var(--gblur);
  box-shadow:inset 0 1px 0 #fff, inset 0 0 0 1px rgba(255,255,255,.8), 0 0 0 1px rgba(24,36,64,.07), 0 18px 36px -22px rgba(40,64,120,.4); }
.st-key-nav [role="radiogroup"]:has(> div:nth-child(2) input:checked) { --i:1; }
.st-key-nav [role="radiogroup"]:has(> div:nth-child(3) input:checked) { --i:2; }
.st-key-nav [role="radiogroup"]:has(> div:nth-child(4) input:checked) { --i:3; }
/* the raised glass pill: left and right edges move on their own timing, so it stretches as it travels */
.st-key-nav [role="radiogroup"]::before { content:''; position:absolute; z-index:0; top:4px; bottom:4px; border-radius:999px;
  left:calc(4px + var(--i) * var(--tw)); right:calc(4px + (3 - var(--i)) * var(--tw));
  background:linear-gradient(180deg,#ffffff, rgba(244,248,255,.82));
  box-shadow:inset 0 1px 0 #fff, 0 0 0 1px rgba(24,36,64,.09), 0 10px 20px -10px rgba(60,100,200,.55), 0 0 26px rgba(120,170,255,.38);
  transition:left .42s cubic-bezier(.3,1.2,.4,1), right .56s cubic-bezier(.2,.9,.3,1); }
/* the beam: a cone of light that follows the pill (lagging a little) and breathes */
.st-key-nav [role="radiogroup"]::after { content:''; position:absolute; z-index:0; pointer-events:none; bottom:calc(100% - 6px); height:66px; width:150px;
  left:calc(4px + var(--i) * var(--tw) + var(--tw) / 2 - 75px);
  background:linear-gradient(to top, rgba(255,255,255,.95), rgba(255,255,255,0) 8%) center bottom / 2px 100% no-repeat,
             linear-gradient(to top, rgba(90,150,255,.4), rgba(150,185,255,.16) 55%, rgba(170,200,255,0));
  clip-path:polygon(44% 0, 56% 0, 100% 100%, 0 100%); -webkit-mask-image:linear-gradient(to top,#000 35%,transparent 100%); mask-image:linear-gradient(to top,#000 35%,transparent 100%); filter:blur(3px);
  transition:left .6s cubic-bezier(.2,.9,.3,1); animation:rf-breathe 4.8s ease-in-out infinite; }
@keyframes rf-breathe { 50% { opacity:.62; } }
.st-key-nav label { position:relative; z-index:1; margin:0 !important; padding:0 8px; height:40px; width:100%; display:flex; align-items:center; justify-content:center; border-radius:999px; background:transparent !important; box-shadow:none !important; transition:background-color .2s; }
.st-key-nav label:hover { background:rgba(255,255,255,.45) !important; }
.st-key-nav label:has(input:checked) { background:transparent !important; box-shadow:none !important; }
.st-key-nav label p { font-size:13.5px; font-weight:600; color:var(--faint); transition:color .25s; }
.st-key-nav label:has(input:checked) p { color:var(--text); }
@media (max-width: 760px) {
  .st-key-nav { overflow-x:auto; } .st-key-nav [role="radiogroup"] { --tw:112px; } .st-key-nav [role="radiogroup"]::before { right:auto; width:var(--tw); } .st-key-nav [role="radiogroup"] { width:calc(4 * var(--tw) + 8px); } .st-key-nav [role="radiogroup"]::after { display:none; }
  .st-key-nav label p { font-size:12.5px; }
}
@media (prefers-reduced-motion: reduce) { .st-key-nav [role="radiogroup"]::after { animation:none; } }

/* ---------- case file on glass-on-white ---------- */
.st-key-casefile { background:linear-gradient(160deg, rgba(255,255,255,.72), rgba(196,222,255,.45) 60%, rgba(190,236,226,.4)); }
.cf-cover { background:linear-gradient(135deg, rgba(255,255,255,.8) 0, rgba(255,255,255,.1) 40%), linear-gradient(180deg, rgba(110,190,205,.75), rgba(70,150,172,.7));
  box-shadow:inset 0 0 0 1px rgba(255,255,255,.9), 0 20px 34px -16px rgba(40,90,120,.45); -webkit-backdrop-filter:blur(8px); backdrop-filter:blur(8px); }
.cf-spine { background:linear-gradient(90deg, rgba(255,255,255,.95), rgba(150,215,225,.9)); box-shadow:0 0 0 1px rgba(255,255,255,.7); }
.cf-papers i { background:linear-gradient(180deg,rgba(255,255,255,.95),rgba(232,240,248,.9)); box-shadow:0 10px 20px -12px rgba(40,64,120,.5); }
.cf-papers i:nth-child(3) { background:repeating-linear-gradient(180deg,transparent 0 17px,rgba(60,90,130,.14) 17px 18px),linear-gradient(180deg,#fff,#eef3f8); }
.cf-card { box-shadow:0 1px 0 #fff inset, 0 18px 28px -14px rgba(40,64,120,.5), 0 0 0 1px rgba(24,36,64,.08); }
.cf-img { background:radial-gradient(90% 70% at 50% 15%, #f3fbfd 0, #d6eef3 62%, #bfe0e8 100%); color:#0f3a44; }
.cf-mini { color:rgba(15,58,68,.82); }
.cf-seg i { background:rgba(15,58,68,.14); } .cf-seg i.on { background:#1f8a9c; }
.cf-ids em { background:rgba(31,138,156,.18); color:#0f5766; }
.cf-vs div { color:rgba(15,58,68,.85); } .cf-vs div span { background:rgba(15,58,68,.12); } .cf-vs div span i { background:#1f8a9c; } .cf-vs div.warn span i { background:#e0806c; }
.cf-lcd { border-color:#2b3445; }
.cf-shut .cf-cover { color:#0f3a44; } .cf-shut h4 { color:#0f3a44; }
.cf-shut .cf-cover::before { background:linear-gradient(90deg, rgba(255,255,255,.95), rgba(150,215,225,.9)); }
.st-key-cf_toggle button { color:#36505c !important; } .st-key-cf_toggle button:hover { color:#000 !important; }
.st-key-cf_toggle button::before { background:#3f7bff; box-shadow:0 0 8px #7aa5ff; }
</style>"""
st.markdown(_CSS, unsafe_allow_html=True)


UI_BUILD = "UI build 2026-12-05 glass-ui"


def H(s):
    """Collapse an HTML snippet to one line so markdown never treats indentation as a code block."""
    return " ".join(line.strip() for line in s.strip().splitlines())


_ICONS = {
    "check": '<path d="M4 12l5 5L20 6"/>',
    "alert": '<path d="M12 4l9 16H3z"/><path d="M12 10v4M12 17.5v.01"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8v.01"/>',
    "shield": '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="M9 12l2 2 4-4"/>',
    "circle": '<circle cx="12" cy="12" r="8"/>',
    "message": '<path d="M4 5h16v11H9l-5 4z"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "arrow": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "x": '<path d="M6 6l12 12M18 6L6 18"/>',
}


def icon(name):
    return f'<svg class="af-i" viewBox="0 0 24 24" aria-hidden="true">{_ICONS[name]}</svg>'


def badge(text, kind="sim"):
    dot = '<span class="af-dot"></span>' if kind in ("HIGH", "MEDIUM", "LOW") else ""
    return f'<span class="af-badge af-badge-{kind}">{dot}{html.escape(text)}</span>'


SIGNAL = '<svg viewBox="0 0 14 11" aria-hidden="true"><rect x="0" y="7" width="3" height="4"/><rect x="5" y="4" width="3" height="7"/><rect x="10" y="0" width="3" height="11"/></svg>'
BATTERY = '<svg viewBox="0 0 14 11" aria-hidden="true"><rect x="0.5" y="2.5" width="11" height="6" fill="none" stroke="currentColor"/><rect x="2" y="4" width="6" height="3"/><rect x="12" y="4" width="1.5" height="3"/></svg>'


def go_home():
    st.session_state.view = "home"
    st.rerun()

def spark_svg(values):
    """Sparkline with soft area fill and an end dot, from real numbers."""
    vs = list(values) if len(values) >= 2 else [0, 0]
    lo, hi = min(vs), max(vs)
    span = (hi - lo) or 1
    pts = []
    for i, v in enumerate(vs):
        x = 4 + i * (76 / (len(vs) - 1))
        y = 26 if hi == lo else 34 - ((v - lo) / span) * 26
        pts.append((x, y))
    line = " ".join(f"{'L' if i else 'M'}{x:.1f} {y:.1f}" for i, (x, y) in enumerate(pts))
    ex, ey = pts[-1]
    return (
        '<svg class="spark" viewBox="0 0 84 40" width="84" height="40" style="color:var(--tx);overflow:visible" aria-hidden="true">'
        '<defs><linearGradient id="sg" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="currentColor" stop-opacity=".26"/>'
        '<stop offset="1" stop-color="currentColor" stop-opacity="0"/></linearGradient></defs>'
        f'<path d="{line} L80 40 L4 40 Z" fill="url(#sg)"/>'
        f'<path class="ln" pathLength="1" d="{line}" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>'
        f'<circle cx="{ex:.1f}" cy="{ey:.1f}" r="3.2" fill="var(--tile-b)" stroke="currentColor" stroke-width="2.2"/></svg>'
    )


def ring_svg(share):
    share = max(0.0, min(1.0, share))
    c = 2 * 3.14159 * 18
    return (
        '<svg viewBox="0 0 44 44" width="48" height="48" aria-hidden="true" style="color:var(--tx)">'
        '<circle cx="22" cy="22" r="18" fill="none" stroke="var(--tbar)" stroke-width="4.5"/>'
        f'<circle cx="22" cy="22" r="18" fill="none" stroke="currentColor" stroke-width="4.5" stroke-linecap="round" '
        f'stroke-dasharray="{c * share:.1f} {c:.1f}" transform="rotate(-90 22 22)"/>'
        f'<text x="22" y="25.5" text-anchor="middle" font-size="10" font-weight="700" fill="currentColor">{round(share * 100)}%</text></svg>'
    )


def bars_html(values, tips):
    top = max(max(values), 1)
    out = []
    for i, (v, tip) in enumerate(zip(values, tips)):
        h = max(round(v / top * 100), 8)
        out.append(f'<span title="{html.escape(tip)}"><i style="height:{h}%;animation-delay:{i * .08:.2f}s"></i></span>')
    return '<div class="kp-bars">' + "".join(out) + "</div>"


def eq_html(values, total=10):
    """values: 0..1 shares (days left in the reply window). Missing slots are drawn as faint stubs."""
    out = []
    for i in range(total):
        if i < len(values):
            h = 8 + round(values[i] * 40)
            cls = "k" if i == len(values) - 1 else ""
        else:
            h, cls = 6, "z"
        out.append(f'<i class="{cls}" style="height:{h}px;animation-delay:{i * .05:.2f}s"></i>')
    return '<div class="kp-eq">' + "".join(out) + "</div>"


_INFO = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8v.01"/></svg>'


def kpi_tile(tone, label, tip, value, pill, foot, chart, foot_href=None, warn=False):
    foot_el = (
        f'<a class="kp-more" href="{foot_href}">{html.escape(foot)}</a>'
        if foot_href else f'<span class="kp-more">{html.escape(foot)}</span>'
    )
    return (
        f'<article class="kp kp-{tone}"><h2 class="kp-l">{html.escape(label)}<span title="{html.escape(tip)}">{_INFO}</span></h2>'
        f'<div class="kp-body"><div><div class="kp-val">{value}</div>'
        f'<div class="kp-sub"><span class="kp-pill{" warn" if warn else ""}"><b></b>{html.escape(pill)}</span></div></div>'
        f'<div class="kp-chart" aria-hidden="true">{chart}</div></div>{foot_el}</article>'
    )


CLIP = (
    '<svg class="cf-clip" viewBox="0 0 48 48" aria-hidden="true"><path d="M8 14l16-6 16 24-16 6z" fill="#1a1d1f" stroke="#c9d2d6" stroke-width="1.4"/>'
    '<path d="M10 10c-5 3-4 9 1 11M12 9c4-2 8 2 6 6" fill="none" stroke="#c9d2d6" stroke-width="1.6" stroke-linecap="round"/></svg>'
)


def polaroid(idx, rot, lift, title, sub, body):
    return (
        f'<figure class="cf-card" style="--r:{rot}deg;--y:{lift}px;--d:{idx * .09:.2f}s;margin:0">'
        f'<div class="cf-img">{body}</div>'
        f'<div class="cf-cap"><b>{html.escape(title)}</b><span>File {idx + 1:02d}</span></div>'
        f'<div class="cf-sub">{html.escape(sub)}</div></figure>'
    )


def case_file_html(c, is_open):
    """A dark teal case folder with tilted evidence prints. Every number is read from the case record."""
    cid = c["case_id"]
    if not is_open:
        return (
            f'<div class="cf-shut"><div class="cf-cover"><h4>Case {html.escape(cid)}</h4>'
            f'<p>{html.escape(c["band"])}, score {c["score"]}/100, {html.escape(c["status"].lower())}</p></div></div>'
        )
    t = c["twin"]
    n_rules = len(engine.RULES)
    fired = set(c["hits"])
    seg = "".join(f'<i class="{"on" if r in fired else ""}"></i>' for r in engine.RULES)
    ids = "".join(f"<em>{html.escape(r)}</em>" for r in c["hits"])
    rules_body = (
        f'<div class="cf-big">{len(fired)}<small>/{n_rules}</small></div>'
        f'<div><div class="cf-ids">{ids}</div><div class="cf-seg" style="margin-top:7px">{seg}</div></div>'
    )
    n_same, n_diff = len(t["same"]), len(t["differs"])
    tot = max(n_same + n_diff, 1)
    twin_name = "Savings group" if t["name"] == "SHG collection" else t["name"]
    twin_body = (
        f'<div class="cf-mini">Closest twin</div><div style="font-size:19px;font-weight:600;line-height:1.1;letter-spacing:-0.02em">{html.escape(twin_name)}</div>'
        f'<div class="cf-vs"><div>Matching signals {n_same}<span><i style="width:{n_same / tot * 100:.0f}%"></i></span></div>'
        f'<div class="warn">Differing signals {n_diff}<span><i style="width:{n_diff / tot * 100:.0f}%"></i></span></div></div>'
    )
    rows = c["questions"]["rows"]
    best = max(rows, key=lambda r: r["info_gain_bits"]) if rows else None
    q_text = best["question"] if best else "No question ranked"
    q_body = (
        f'<div class="cf-lcd">{html.escape(q_text)}</div>'
        f'<div class="cf-mini">Keypad options: {best["keys"] if best else 0}. Sent only after an officer approves.</div>'
    )
    if c["evidence"]:
        e = c["evidence"][-1]
        e_body = (
            f'<div class="cf-key">{html.escape(str(e["key"]))}</div>'
            f'<div class="cf-mini">{html.escape(e["answer_en"])}</div>'
        )
    else:
        e_body = '<div class="cf-key">&ndash;</div><div class="cf-mini">No keypad reply yet</div>'
    cards = (
        polaroid(0, -2.6, 8, "Rules fired", f"{c['band'].title()}, score {c['score']}/100", rules_body)
        + polaroid(1, 1.6, 0, "Innocent Twin", f"Feature distance {t['distance']}", twin_body)
        + polaroid(2, -1.1, 10, "SMS question", f"{best['info_gain_bits']} bits of information gain" if best else "No ranking", q_body)
        + polaroid(3, 2.4, 2, "Reply", "Customer keypad, evidence only", e_body)
    )
    return (
        '<div class="cf-scene"><div class="cf-folder"><div class="cf-cover"></div><div class="cf-spine"></div>'
        f'<div class="cf-papers"><i></i><i></i><i></i></div>{CLIP}</div><div class="cf-cards">{cards}</div></div>'
    )


# ------------------------------------------------------------------ live numbers (used by header, tiles, dock)
open_cases = sum(1 for c in S["cases"].values() if c["status"] not in ("CLOSED", "RELEASED", "EXPIRED"))
holds_active = sum(1 for h in S["holds"].values() if h["status"] == "ACTIVE")
wrongly_released = sum(1 for c in S["cases"].values() if c["status"] == "RELEASED")
open_complaints = sum(
    1 for c in S["cases"].values() if c.get("complaint") and c["complaint"]["status"] == "OPEN"
)

LOGO = (
    '<svg viewBox="0 0 28 28" aria-hidden="true"><path d="M5.5 7.5h17v11H13l-5 4v-4H5.5z" fill="none" stroke="#fff" stroke-width="2" stroke-linejoin="round"/>'
    '<path d="M10.5 13l2.5 2.5 4.5-5" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>'
)

# ------------------------------------------------------------------ top header
chips = badge("Synthetic data, simulated systems", "sim")
if not templates.ODIA_CHECKED:
    chips += " " + badge("Odia text: draft, unchecked", "odia")
st.markdown(
    H(
        f"""<div class="rf-head"><div class="rf-brand"><span class="rf-logo">{LOGO}</span>
        <span class="rf-name">Ask First</span>{chips}<span class="rf-build">{UI_BUILD}</span></div>
        <div class="rf-right"><span class="rf-live"><i></i>{open_cases} open now</span>
        <span class="rf-av" title="Officer-01 (synthetic)">OF</span></div></div>"""
    ),
    unsafe_allow_html=True,
)


# ------------------------------------------------------------------ floating dock (real navigation)
def _cb_home():
    st.session_state.view = "home"


def _cb_goto(tab):
    st.session_state.view = "desk"
    st.session_state.nav_tab = tab
    st.session_state["nav"] = tab


def _cb_demo():
    if st.session_state.demo_mode:
        st.session_state.demo_mode = False
    else:
        st.session_state.demo_mode = True
        go_demo_step(0)


def _cb_reset():
    do_reset()


def render_dock():
    on_home = st.session_state.view == "home"
    tab = st.session_state.nav_tab
    items = [
        ("Home", ":material/home:", on_home, _cb_home, ()),
        ("Officer desk", ":material/support_agent:", (not on_home) and tab == "Officer desk + phone", _cb_goto, ("Officer desk + phone",)),
        ("Audit log", ":material/verified_user:", (not on_home) and tab == "Audit log", _cb_goto, ("Audit log",)),
        ("Data and rules", ":material/rule:", (not on_home) and tab == "Data and rules", _cb_goto, ("Data and rules",)),
        ("What is real", ":material/fact_check:", (not on_home) and tab == "What is real", _cb_goto, ("What is real",)),
        ("Guided demo", ":material/stop_circle:" if st.session_state.demo_mode else ":material/play_circle:",
         st.session_state.demo_mode, _cb_demo, ()),
        ("Reset demo", ":material/restart_alt:", False, _cb_reset, ()),
    ]
    with st.container(key="dock", horizontal=True, gap="xsmall"):
        for label, ic, active, cb, args in items:
            st.button(
                label, key=f"dock_{label}", icon=ic, help=label if label != "Guided demo" else (
                    "Exit guided demo" if st.session_state.demo_mode else "Start guided demo"),
                type="primary" if active else "secondary", on_click=cb, args=args,
            )


render_dock()


# ------------------------------------------------------------------ guided demo banner
if st.session_state.demo_mode:
    idx = st.session_state.demo_step
    step = DEMO_STEPS[idx]
    with st.container(border=True, key="demo_banner"):
        d_info, d_prev, d_next = st.columns([5, 0.8, 0.9], vertical_alignment="center")
        with d_info:
            st.markdown(
                H(
                    f"""<div class='af-demo-step'>Guided demo, step {idx + 1} of {len(DEMO_STEPS)}</div>
                    <div class='af-demo-title'>{html.escape(step['title'])}</div>
                    <div class='af-demo-say'>{html.escape(step['say'])}</div>"""
                ),
                unsafe_allow_html=True,
            )
        with d_prev:
            if st.button("Back", disabled=idx == 0, width="stretch"):
                go_demo_step(idx - 1)
                st.rerun()
        with d_next:
            if idx < len(DEMO_STEPS) - 1:
                if st.button("Next step", type="primary", width="stretch"):
                    go_demo_step(idx + 1)
                    st.rerun()
            else:
                if st.button("Finish", type="primary", width="stretch"):
                    st.session_state.demo_mode = False
                    st.rerun()


# ================================================================== HOME SCREEN
if st.session_state.view == "home":
    st.markdown(
        H(
            """<div class="af-hero">
            <h1>Automated freezes block innocent savings-group treasurers before anyone asks.</h1>
            <p>Ask First pairs transparent rules with an Innocent Twin check, so an officer sees the harmless
            explanation before any money is frozen.</p></div>"""
        ),
        unsafe_allow_html=True,
    )
    if not st.session_state.demo_mode:
        st.button("Start guided demo", type="primary", key="hero_demo", on_click=_cb_demo)

    st.markdown(
        H(
            """<div class="fl-row">
            <div class="fl fl-1"><h3><span class="fl-n">1</span>Alert</h3>
              <p>6 transparent rules score burst, pass-through and account age, then find the closest Innocent Twin.</p></div>
            <div class="fl fl-2"><h3><span class="fl-n">2</span>Ask</h3>
              <p>For medium-risk alerts, the agent picks one keypad SMS question by information gain. No hold is placed.</p></div>
            <div class="fl fl-3"><h3><span class="fl-n">3</span>Officer decides</h3>
              <p>Nothing is sent or held without an officer's reason. A customer reply is evidence only.</p></div>
            </div>"""
        ),
        unsafe_allow_html=True,
    )

    st.markdown("<div class='af-sec-title'>Two cases to walk through</div>", unsafe_allow_html=True)
    j1, j2 = st.columns(2, gap="large")
    with j1:
        with st.container(key="walk1"):
            st.markdown(
                H(
                    f"""<div class='af-walk'>{badge('MEDIUM, score 60', 'MEDIUM')}
                    <span class='af-walk-meta'>AF-1007, closest twin: savings group</span>
                    <div class='af-walk-title'>Sabitri: ask before hold</div>
                    <p>9 credits in 40 min trigger 3 rules. The officer sends one SMS question, Sabitri replies
                    “savings group”, and her money is never blocked.</p></div>"""
                ),
                unsafe_allow_html=True,
            )
            if st.button("Open Sabitri, AF-1007", type="primary", width="stretch", key="go_sabitri"):
                st.session_state.case_sel = "AF-1007"
                st.session_state.view = "desk"
                st.session_state.nav_tab = "Officer desk + phone"
                st.session_state["nav"] = "Officer desk + phone"
                st.rerun()
    with j2:
        with st.container(key="walk2"):
            st.markdown(
                H(
                    f"""<div class='af-walk'>{badge('HIGH, score 95', 'HIGH')}
                    <span class='af-walk-meta'>AF-1008, closest twin: savings group</span>
                    <div class='af-walk-title'>Kuni: wrong hold, released</div>
                    <p>A new SHG treasurer scores HIGH. The officer places a scoped 7-day hold, Kuni contests on her
                    phone, jumps to Urgent, and the hold is released.</p></div>"""
                ),
                unsafe_allow_html=True,
            )
            if st.button("Open Kuni, AF-1008", type="primary", width="stretch", key="go_kuni"):
                st.session_state.case_sel = "AF-1008"
                st.session_state.view = "desk"
                st.session_state.nav_tab = "Officer desk + phone"
                st.session_state["nav"] = "Officer desk + phone"
                st.rerun()

    st.markdown(
        "<div class='af-footnote'>All 30 accounts are invented. The bank hold API, SMS and keypad are simulated on screen. "
        "No real bank, NPCI or telecom system is connected.</div>",
        unsafe_allow_html=True,
    )
    st.stop()


# ================================================================== DESK VIEW
TABS = ["Officer desk + phone", "Audit log", "Data and rules", "What is real"]
TITLES = {"Officer desk + phone": "Officer desk", "Audit log": "Audit log", "Data and rules": "Data and rules", "What is real": "What is real"}
st.markdown(
    f"<h1 class='rf-title'>{TITLES[st.session_state.nav_tab]}</h1>"
    f"<div class='rf-sub'>{icon('clock')}<span>{store.now(S).strftime('%a %d %b %Y, %I:%M %p')}, simulated clock</span></div>",
    unsafe_allow_html=True,
)

# Toolbar: pill tabs (section switcher) on the left, clock controls on the right
if "nav" not in st.session_state:
    st.session_state["nav"] = st.session_state.nav_tab
t_tabs, t_btns = st.columns([3.2, 1.8], vertical_alignment="center")
with t_tabs:
    nav = st.radio("Section", TABS, horizontal=True, label_visibility="collapsed", key="nav")
with t_btns:
    c6, c24, c7 = st.columns(3)
    if c6.button("+6 h", width="stretch", key="clk6", help="Advance the simulated clock by 6 hours"):
        store.advance(S, 6)
        commit()
    if c24.button("+24 h", width="stretch", key="clk24", help="Advance the simulated clock by 24 hours"):
        store.advance(S, 24)
        commit()
    if c7.button("+7 days", type="primary", width="stretch", key="clk7", help="Advance the simulated clock by 7 days"):
        store.advance(S, 24 * 7)
        commit()
if nav != st.session_state.nav_tab:
    st.session_state.nav_tab = nav
    st.rerun()


# KPI tiles: one black hero tile, one white, two grey (dashboard reference). Every chart is drawn from the live case data.
_open = [c for c in S["cases"].values() if c["status"] not in ("CLOSED", "RELEASED", "EXPIRED")]
n_prop = sum(1 for c in _open if c["status"] == "PROPOSED")
n_ask = sum(1 for c in _open if c["status"] == "ASKED")
n_held = sum(1 for c in _open if c["status"] in ("HELD", "ESCALATED"))
_series, _cur, _placed = [0], 0, 0
for _e in S["audit"]:
    if _e["action"] == "MOCK_HOLD_PLACED":
        _cur += 1
        _placed += 1
        _series.append(_cur)
    elif _e["action"] in ("MOCK_HOLD_RELEASED", "MOCK_HOLD_EXPIRED"):
        _cur = max(0, _cur - 1)
        _series.append(_cur)
if _series[-1] != holds_active:
    _series.append(holds_active)
_clock = pd.Timestamp(S["clock"])
_win = []
for _c in S["cases"].values():
    if _c.get("reply_deadline") and _c["status"] in ("HELD", "ASKED"):
        _left = (pd.Timestamp(_c["reply_deadline"]) - _clock).total_seconds() / 86400
        _win.append(max(0.0, min(1.0, _left / store.REPLY_DAYS)))
_win = _win[:10]
st.markdown(
    H(
        "<div class='kp-row'>"
        + kpi_tile("a", "Open cases", "Cases not yet closed, released or expired.", open_cases,
                   f"{n_prop} awaiting officer", "See alert queue",
                   bars_html([n_prop, n_ask, n_held], [f"Proposed: {n_prop}", f"Asked: {n_ask}", f"Held or escalated: {n_held}"]),
                   foot_href="#alert-queue")
        + kpi_tile("b", "Active holds", "Holds in the simulated bank hold API that are still active.", holds_active,
                   f"{_placed} placed so far", "Simulated bank hold API", spark_svg(_series))
        + kpi_tile("c", "Wrongly held, released", "Holds an officer later lifted, out of all holds placed.", wrongly_released,
                   "of holds placed" if _placed else "no holds placed yet", "Holds an officer later lifted",
                   ring_svg(wrongly_released / _placed if _placed else 0))
        + kpi_tile("d", "Reply / complaint window", "Customer reply window and complaint resolution clock, in days. Bars show days left per running reply window.",
                   f"{store.REPLY_DAYS}<small>d</small>/<small>{store.COMPLAINT_DAYS}d</small>",
                   f"{len(_win)} window{'' if len(_win) == 1 else 's'} running",
                   f"{open_complaints} open complaint(s)" if open_complaints else "No open complaints",
                   eq_html(_win), warn=bool(open_complaints))
        + "</div>"
    ),
    unsafe_allow_html=True,
)


def case_timeline(st_dict, case_obj):
    cid_ = case_obj["case_id"]
    events = [e for e in st_dict["audit"] if e["case_id"] == cid_]
    by_act = {}
    for e in events:
        by_act.setdefault(e["action"], e["ts"][5:16].replace("T", " "))

    sms_sent = by_act.get("SMS_SENT")
    reply_ts = case_obj["evidence"][-1]["ts"][5:16].replace("T", " ") if case_obj["evidence"] else None
    if case_obj["contested"] and not reply_ts:
        reply_ts = by_act.get("CUSTOMER_CONTEST")
    dec_ts = case_obj["decisions"][-1]["ts"][5:16].replace("T", " ") if case_obj["decisions"] else None
    hold_ts = by_act.get("MOCK_HOLD_PLACED")
    rel_ts = by_act.get("MOCK_HOLD_RELEASED") or by_act.get("MOCK_HOLD_EXPIRED")

    milestones = [
        ("Alert", by_act.get("ALERT")),
        ("Question sent", sms_sent if case_obj["status"] != "PROPOSED" else None),
        ("Reply", reply_ts),
        ("Officer decision", dec_ts),
        ("Hold", hold_ts),
        ("Release", rel_ts),
    ]
    nodes_html = []
    for label, ts in milestones:
        cls = "af-tl-node af-tl-done" if ts else "af-tl-node"
        t_str = html.escape(ts) if ts else "Pending"
        nodes_html.append(
            f"<div class='{cls}'><div class='af-tl-label'>{icon('check' if ts else 'circle')}{label}</div>"
            f"<div class='af-tl-time'>{t_str}</div></div>"
        )
    st.markdown(f"<div class='af-timeline'>{''.join(nodes_html)}</div>", unsafe_allow_html=True)


def band_cell(v):
    return {
        "HIGH": "background-color:#f8e1da;color:#8f3220;font-weight:600",
        "MEDIUM": "background-color:#f5ead2;color:#85580a;font-weight:600",
        "LOW": "background-color:#d5eee4;color:#1b5e4a;font-weight:600",
    }.get(v, "")


# ------------------------------------------------------------------ TAB 1: DESK + PHONE
if nav == "Officer desk + phone":
    rows = []
    for c in S["cases"].values():
        rank, label, reasons = store.priority(S, c)
        rows.append(
            {
                "rank": rank,
                "Priority": label,
                "Case": c["case_id"],
                "Account": c["masked"],
                "Band": c["band"],
                "Score": c["score"],
                "Status": c["status"],
                "Why in this position": "; ".join(reasons) or "Closed",
            }
        )
    queue_all = pd.DataFrame(rows).sort_values(["rank", "Score"], ascending=[True, False])

    left, right = st.columns([2.7, 1.3], gap="large")
    with left:
        st.subheader("Alert queue")
        f1, f2 = st.columns([1.2, 2])
        band_filter = f1.selectbox("Filter band", ["All", "HIGH", "MEDIUM"], key="q_band")
        q_search = f2.text_input("Search case or account", placeholder="e.g. AF-1007 or 0007", key="q_search")

        queue = queue_all.copy()
        if band_filter != "All":
            queue = queue[queue["Band"] == band_filter]
        if q_search.strip():
            term = q_search.strip().lower()
            queue = queue[
                queue["Case"].str.lower().str.contains(term)
                | queue["Account"].str.lower().str.contains(term)
            ]

        if queue.empty:
            st.info("No cases match this filter. Clear the search or set the band to All.")
            if st.button("Clear filters"):
                st.session_state.q_band = "All"
                st.session_state.q_search = ""
                st.rerun()
            ids = list(queue_all["Case"])
        else:
            shown = queue.drop(columns="rank")
            st.dataframe(
                shown.style.map(band_cell, subset=["Band"]),
                hide_index=True,
                width="stretch",
                height=min(36 * (len(queue) + 1) + 3, 260),
            )
            ids = list(queue["Case"])

        default_cid = st.session_state.get("case_sel", ids[0])
        cid = st.selectbox(
            "Open case",
            ids,
            index=ids.index(default_cid) if default_cid in ids else 0,
            format_func=lambda x: f"{x}   {S['cases'][x]['masked']}   {S['cases'][x]['band']}   {S['cases'][x]['status']}",
        )
        st.session_state.case_sel = cid
        c = S["cases"][cid]
        f = c["features"]
        hold = S["holds"].get(cid)

        # Case header + risk badge
        hold_lbl = f"Rs {hold['amount']:,} ({hold['status'].lower()})" if hold else "none"
        st.markdown(
            H(
                f"""<div class='af-case-head'><h2>Case {html.escape(cid)}</h2>
                {badge(c['band'] + ', score ' + str(c['score']) + '/100', c['band'])}
                <span class='af-case-meta'>Account <b>{html.escape(c['masked'])}</b></span>
                <span class='af-case-meta'>Status <b>{html.escape(c['status'])}</b></span>
                <span class='af-case-meta'>Simulated hold <b>{html.escape(hold_lbl)}</b></span></div>"""
            ),
            unsafe_allow_html=True,
        )
        st.caption(
            f"{f['n']} credits from {f['d']} senders within {f['span']} minutes (Rs {f['inbound']:,} total); "
            f"{f['out_pct']}% sent out within 3 hours. Account age {f['age']} days."
        )

        case_timeline(S, c)

        # Case file: dark teal folder with tilted evidence prints (the officer sees these before any decision)
        def _toggle_file():
            st.session_state.file_open = not st.session_state.file_open

        with st.container(key="casefile"):
            st.markdown(case_file_html(c, st.session_state.file_open), unsafe_allow_html=True)
            st.button("Close file" if st.session_state.file_open else "Open file", key="cf_toggle", on_click=_toggle_file)

        # Innocent Twin comparison: two columns, the most visible element of the case card
        t = c["twin"]
        twin_label = "a savings group (SHG)" if t["name"] == "SHG collection" else t["name"].lower()
        same_html = "".join(
            f"<div class='af-sig af-sig-match'>{html.escape(s)}</div>" for s in t["same"]
        ) or "<div class='af-sig af-sig-match'>No close matching signals</div>"
        diff_html = "".join(
            f"<div class='af-sig af-sig-diff'>{html.escape(s)}</div>" for s in t["differs"]
        ) or "<div class='af-sig af-sig-diff'>No major differing signals</div>"
        rules_summary = "".join(
            f"<li><strong>{html.escape(engine.RULES[r]['name'])}</strong> (+{engine.RULES[r]['weight']}): "
            f"{html.escape(c['reasons'][r])}</li>"
            for r in c["hits"]
        )
        st.markdown(
            H(
                f"""<div class="af-twin">
                <div class="af-twin-title">Innocent Twin: why we ask before we hold</div>
                <div class="af-twin-sub">The same account read two ways. The officer sees both before deciding.</div>
                <div class="af-twin-grid">
                  <div class="af-pane af-pane-mule"><h4>Looks like a mule</h4><ul>{rules_summary}</ul></div>
                  <div class="af-pane af-pane-safe"><h4>Looks like {html.escape(twin_label)}</h4>
                    <p>{html.escape(t['story'])}</p>
                    <div class="af-twin-dist">Feature distance: {t['distance']}</div></div>
                </div>
                <div class="af-twin-grid">
                  <div><div class="af-sig-h">Matching signals</div>{same_html}</div>
                  <div><div class="af-sig-h">Differing signals</div>{diff_html}</div>
                </div></div>"""
            ),
            unsafe_allow_html=True,
        )

        # "Why" panel with weight bars + "What this agent cannot do"
        w_left, w_right = st.columns([1.25, 1])
        with w_left:
            st.markdown("**Why this alert fired (rule weights)**")
            for r in c["hits"]:
                wt = engine.RULES[r]["weight"]
                pct = min(round(wt / 25 * 100), 100)
                st.markdown(
                    H(
                        f"""<div class='af-rule'><strong>{r} · {html.escape(engine.RULES[r]['name'])}</strong>
                        (+{wt} pts): {html.escape(c['reasons'][r])}</div>
                        <div class='af-bar-wrap'><div class='af-bar-fill' style='width:{pct}%;'></div></div>"""
                    ),
                    unsafe_allow_html=True,
                )
            st.caption("Checked, did not fire: " + ", ".join(f"{r} ({engine.RULES[r]['name']})" for r in c["not_fired"]))
        with w_right:
            st.markdown(
                H(
                    f"""<div class="af-guardrail"><div class="af-guardrail-h">{icon('shield')}What this agent cannot do</div><ul>
                    <li><strong>Never holds by itself:</strong> only an officer approval places a hold.</li>
                    <li><strong>Never releases by itself:</strong> a customer reply is evidence only.</li>
                    <li><strong>Never invents numbers:</strong> the SMS validator blocks unsupported figures.</li>
                    </ul></div>"""
                ),
                unsafe_allow_html=True,
            )
            st.markdown("**What we do not know**")
            for u in c["unknowns"]:
                st.markdown(f"- {u}")

        # Question ranking
        st.markdown(
            f"**Which question best separates mule from {t['name']}?** "
            f"(prior from rule score: P(mule) = {c['questions']['prior_mule']}; hand-written assumptions)"
        )
        qdf = pd.DataFrame(c["questions"]["rows"]).rename(
            columns={
                "id": "ID",
                "question": "Question",
                "keys": "Keypad options",
                "info_gain_bits": "Info gain (bits)",
                "most_telling_answer": "Most telling answer",
                "tip_off_risk": "Tip-off risk",
            }
        )
        st.dataframe(qdf, hide_index=True, width="stretch")

        # Customer evidence & clocks
        st.markdown("**Customer evidence & deadlines**")
        st.info("A customer's reply is evidence only. It never clears or holds an account; only an officer decision does.")
        if c["evidence"]:
            for e in c["evidence"]:
                st.markdown(
                    f"- {e['ts'][:16].replace('T', ' ')}: answered `{e['question']}` with key **{e['key']}**: **{e['answer_en']}**"
                )
        else:
            st.caption("No reply yet. The customer has not pressed a key on the phone.")
        if c["contested"]:
            st.error("Customer pressed 1: she says this hold is wrong.")
        comp = c.get("complaint")
        if comp:
            left_days = (pd.Timestamp(comp["resolve_by"]) - pd.Timestamp(S["clock"])).total_seconds() / 86400
            msg_ = (
                f"Complaint clock ({store.COMPLAINT_DAYS} days): opened {comp['opened'][:16].replace('T', ' ')}, "
                f"resolve by {comp['resolve_by'][:16].replace('T', ' ')}, "
            )
            if comp["status"] == "OPEN":
                (st.error if left_days <= 5 else st.warning)(msg_ + f"{left_days:.1f} days left.")
            else:
                st.success(msg_ + f"resolved {comp['resolved_at'][:16].replace('T', ' ')}.")
        if c.get("reply_deadline") and c["status"] in ("HELD", "ASKED"):
            st.caption(f"Customer's reply window ({store.REPLY_DAYS} days) ends {c['reply_deadline'][:16].replace('T', ' ')}.")
        for fl in c["flags"]:
            st.warning(fl)
        if hold:
            st.caption(
                f"Mock core-banking hold: Rs {hold['amount']:,}, scope: {hold['scope']}, "
                f"placed {hold['placed_at'][:16].replace('T', ' ')}, expires {hold['expires_at'][:16].replace('T', ' ')} (review date), "
                f"status {hold['status']}. "
                + (
                    f"Direction on record: {hold['direction']['reference']}."
                    if hold.get("direction")
                    else f"Day-31 limit: {hold['limit_at'][:10]}."
                )
            )

        # Officer decision gate
        st.divider()
        st.markdown("### Officer decision")
        if c["status"] == "PROPOSED":
            labels_ = {
                "HOLD": f"Scoped hold on the suspicious amount (until review, at most {store.REPLY_DAYS} days)",
                "ASK": "Ask before hold: send one keypad question, no hold",
                "WATCH": "Watch only, nothing sent",
            }
            opts = ["HOLD", "ASK", "WATCH"]
            st.markdown(f"Agent proposes: **{labels_[c['proposed']]}**. Nothing is sent or held before you approve.")
            act = st.radio(
                "Action (edit if you disagree)",
                opts,
                index=opts.index(c["proposed"]),
                format_func=lambda x: labels_[x],
                key=f"act_{cid}",
            )
            pv = store.preview_sms(S, c, act)
            if pv:
                with st.expander("Exact message the customer will get", expanded=True):
                    st.code(pv["en"], language=None)
                    if not templates.ODIA_CHECKED:
                        st.markdown(badge("Odia draft (unchecked)", "odia"), unsafe_allow_html=True)
                    st.code(pv["or"], language=None)
                    st.caption(
                        "Validator: every number in this message comes from the case record."
                        if pv["valid"]
                        else f"Validator would block: {pv['unsupported']}"
                    )
            reason = st.text_input("One-line reason (required, 5+ characters)", key=f"r1_{cid}")
            if reason and len(reason.strip()) < 5:
                st.caption("Reason is too short (enter at least 5 characters).")
            b1, b2 = st.columns(2)
            try:
                if b1.button("Approve", type="primary", key=f"ap_{cid}", width="stretch"):
                    store.officer_review(S, cid, "APPROVE", reason, action=act)
                    commit()
                if b2.button("Reject (no action)", key=f"rj_{cid}", width="stretch"):
                    store.officer_review(S, cid, "REJECT", reason)
                    commit()
            except store.NeedsReason as ex:
                st.error(str(ex))
        elif c["status"] in ("HELD", "ESCALATED", "ASKED"):
            if c["status"] == "ASKED":
                outs = {
                    "CLOSE": "Close, no action (tell customer)",
                    "HOLD_NOW": "Place a scoped hold now",
                    "ESCALATE": "Escalate to senior officer",
                }
            else:
                outs = {
                    "RELEASE": "Release the hold",
                    "EXTEND": f"Extend the hold by {store.EXTEND_DAYS} days (stops at the day-31 limit)",
                    "DIRECTION": "Record a police / competent-authority direction (put reference in reason)",
                    "ESCALATE": "Escalate to senior officer",
                }
            out = st.radio("Outcome", list(outs), format_func=lambda x: outs[x], key=f"o_{cid}")
            reason = st.text_input("One-line reason (required, 5+ characters)", key=f"r2_{cid}")
            if reason and len(reason.strip()) < 5:
                st.caption("Reason is too short (enter at least 5 characters).")
            if st.button("Confirm decision", type="primary", key=f"cf_{cid}"):
                try:
                    store.officer_outcome(S, cid, out, reason)
                    commit()
                except store.NeedsReason as ex:
                    st.error(str(ex))
        else:
            st.success(
                f"Case is {c['status'].lower()}. Decisions: "
                + " | ".join(f"{d['decision']} ({d['reason']})" for d in c["decisions"])
            )

    # ------------------------------------------------------- phone simulator (right, stays in view)
    with right:
        with st.container(key="controls"):
            st.markdown(
                H(
                    f"""<div class='ctl-h'><span>Controls</span></div>
                    <div class='ctl-row'><span>Simulated clock</span><b>{store.now(S).strftime('%a %d %b, %I:%M %p')}</b></div>
                    <div class='ctl-row'><span>Data</span><b>Synthetic</b></div>
                    <div class='ctl-row'><span>Odia text</span><b>{'Checked' if templates.ODIA_CHECKED else 'Draft, unchecked'}</b></div>"""
                ),
                unsafe_allow_html=True,
            )
            lang_choice = st.radio(
                "Phone language",
                ["English", "Odia (ଓଡ଼ିଆ)"],
                horizontal=True,
                key="phone_lang",
            )
            lang = "or" if lang_choice.startswith("Odia") else "en"
            if lang == "or" and not templates.ODIA_CHECKED:
                st.warning("Odia text is a draft and has NOT been checked by a native speaker yet.")
            if st.button("Reset all", key="ctl_reset", width="stretch"):
                reset_all()
        st.subheader("Customer phone")
        st.caption(f"Simulated SMS and keypad for {c['phone']}. Not a real number.")

        msgs = S["sms"].get(cid, [])
        if msgs:
            body = "".join(
                f"<div class='af-lcd-msg'>{html.escape(m[lang]).replace(chr(10), '<br>')}</div>" for m in msgs[-3:]
            )
        else:
            body = (
                "<div class='af-lcd-empty'>No messages.<br><br>"
                "When an officer approves a message, it appears here.</div>"
            )

        can_press = c["status"] in ("HELD", "ASKED", "ESCALATED") and bool(msgs)
        menu = c["phone_menu"]
        with st.container(key="phone"):
            st.markdown(
                H(
                    f"""<div class="af-ph-top"><span class="af-ph-cam"></span><span class="af-ph-speaker"></span></div>
                    <div class="af-ph-brand">Basic phone, {html.escape(c['phone'])}</div>
                    <div class="af-lcd"><div class="af-lcd-bar"><span>{SIGNAL} 2G</span><span>Inbox ({len(msgs)})</span><span>{BATTERY}</span></div>
                    <div class="af-lcd-body">{body}</div></div>
                    <div class="af-ph-soft"><span>Select</span><span>Back</span></div>"""
                ),
                unsafe_allow_html=True,
            )
            for row in [["1", "2", "3"], ["4", "5", "6"]]:
                cols = st.columns(3)
                for col, k in zip(cols, row):
                    if col.button(k, key=f"k{k}_{cid}", disabled=not can_press, width="stretch"):
                        store.customer_press(S, cid, k)
                        commit()
        st.caption(
            "Keypad: "
            + {
                "idle": "1 = answer / contest, 2 = hear why",
                "reason": "1 = answer / contest",
                "question": "press the number of your answer",
            }[menu]
        )
        if not can_press:
            st.caption("The keypad stays idle until the officer approves a message.")


# ------------------------------------------------------------------ TAB 2: AUDIT LOG
elif nav == "Audit log":
    st.subheader("Hash-chained audit log (tamper-evident)")
    st.caption(
        "Each record stores the SHA-256 hash of the record before it. Verify recomputes every hash from the start; "
        "the first mismatch turns red."
    )
    ok, bad, note = store.verify(S)

    if ok:
        st.markdown(
            f"<div class='af-chain-status af-chain-ok'>{icon('check')}Chain intact, {len(S['audit'])} records</div>",
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f"<div class='af-chain-status af-chain-bad'>{icon('alert')}Chain broken at record #{bad}</div>",
            unsafe_allow_html=True,
        )

    chain = S["audit"]
    if chain:
        # Show the last 8 records, or the window around the tampered record so the red box is visible
        if not ok and bad is not None:
            start = max(0, bad - 5)
            slice_chain = chain[start : start + 8]
        else:
            slice_chain = chain[-8:]
        boxes = []
        if slice_chain[0]["i"] > 0:
            boxes.append("<span class='af-chain-arrow'>…</span>")
        for idx_pos, e in enumerate(slice_chain):
            broken = (not ok) and (bad is not None) and (e["i"] >= bad)
            cls = "af-chain-box af-chain-bad" if broken else "af-chain-box af-chain-ok"
            status_lbl = "TAMPERED" if (not ok and e["i"] == bad) else ("BROKEN" if broken else "OK")
            boxes.append(
                f"<div class='{cls}'>"
                f"<strong>#{e['i']} {html.escape(e['action'][:14])}</strong><br>"
                f"{html.escape(e['case_id'])} {status_lbl}<br>"
                f"<span>{e['hash'][:8]}</span>"
                f"</div>"
            )
            if idx_pos < len(slice_chain) - 1:
                arrow = icon("x") if ((not ok) and (bad is not None) and (e["i"] == bad or e["i"] + 1 == bad)) else icon("arrow")
                boxes.append(f"<span class='af-chain-arrow'>{arrow}</span>")
        st.markdown(f"<div class='af-chain-row'>{''.join(boxes)}</div>", unsafe_allow_html=True)
    else:
        st.info("No audit records yet. Every alert, message and officer decision is recorded here.")

    v1, v2 = st.columns([1, 3], vertical_alignment="center")
    if v1.button("Verify chain", type="primary", width="stretch"):
        if ok:
            st.success(f"Chain intact: {len(S['audit'])} records, {note}.")
        else:
            st.error(f"Chain BROKEN at record #{bad}: {note}.")
    v2.code(f"Latest hash: {S['audit'][-1]['hash'] if S['audit'] else '-'}", language=None)

    with st.expander("Demo: quietly edit one record (shows the chain break)"):
        officer_rows = [e["i"] for e in S["audit"] if e["actor"].startswith("officer")]
        idx = st.number_input(
            "Record number to edit (defaults to latest officer decision)",
            0,
            max(len(S["audit"]) - 1, 0),
            value=officer_rows[-1] if officer_rows else 0,
        )
        st.caption("Changes the record's 'reason' field without recomputing its hash.")
        if st.button("Edit record without re-hashing"):
            store.tamper(S, int(idx), "approved after phone call")
            commit()

    adf = pd.DataFrame(
        [
            {
                "#": e["i"],
                "time (sim)": e["ts"][5:16].replace("T", " "),
                "actor": e["actor"],
                "action": e["action"],
                "case": e["case_id"],
                "details": str(e["details"])[:120],
                "prev hash": e["prev_hash"][:10],
                "hash": e["hash"][:10],
            }
            for e in S["audit"]
        ][::-1]
    )
    if not ok:
        st.warning(f"Record #{bad} no longer matches its hash.")
    st.dataframe(adf, hide_index=True, width="stretch", height=440)


# ------------------------------------------------------------------ TAB 3: DATA AND RULES
elif nav == "Data and rules":
    st.subheader("The 6 rules")
    st.dataframe(
        pd.DataFrame(
            [
                {"ID": k, "Rule": v["name"], "Weight": v["weight"], "Plain reason template": v["reason"]}
                for k, v in engine.RULES.items()
            ]
        ),
        hide_index=True,
        width="stretch",
    )
    st.markdown(
        "Bands: **HIGH ≥ 65** proposes a scoped, expiring hold. **MEDIUM 35–64** asks before any hold. **LOW < 35** is watch only."
    )
    st.subheader("30 synthetic accounts")
    labels = store.load_labels()
    accts = store.load_accounts()
    recs = []
    for acc in accts:
        r = engine.run_rules(acc)
        recs.append(
            {
                "Account": acc["masked"],
                "Synthetic pattern": acc["pattern"],
                "Ground truth (hidden from rules)": labels[acc["id"]],
                "Score": r["score"],
                "Band": r["band"],
                "Rules": " ".join(r["hits"]),
                "Note": acc["note"],
            }
        )
    df = pd.DataFrame(recs)
    st.dataframe(df.style.map(band_cell, subset=["Band"]), hide_index=True, width="stretch", height=420)
    fr, lg = df[df.iloc[:, 2] == "fraud"], df[df.iloc[:, 2] == "legit"]
    st.markdown(
        f"**Mechanism check on 30 hand-made accounts (not an accuracy claim).** "
        f"Mule-like accounts reaching MEDIUM or HIGH: {sum(fr.Band != 'LOW')} of {len(fr)}. "
        f"Innocent accounts reaching MEDIUM or HIGH: {sum(lg.Band != 'LOW')} of {len(lg)} "
        f"(HIGH: {sum(lg.Band == 'HIGH')})."
    )


# ------------------------------------------------------------------ TAB 4: WHAT IS REAL
else:
    st.markdown(
        """
### What is real in this prototype and what is simulated
**Working code:** the 6 rules and risk bands, Innocent Twin lookup, question ranking by information gain,
the officer approval gate with a required reason, the rule that a customer reply is evidence only (enforced in code),
scoped and expiring holds, the 'customer not informed' flag, templated English and Odia messages with a number validator,
and the hash-chained audit log with verify.

**Simulated:** all 30 accounts and their transactions (invented), the core-banking hold API (a Python dict),
SMS and keypad (on screen, nothing is sent), the IVR call-back, the clock.

**Not built (design only):** language model for wording, Hindi, assisted mode for a Bank Mitra,
voice 'reason receipts', real telephony, any bank or NPCI connection, logins and roles.

**Odia:** drafted without a native speaker; must be checked before it is called correct.
"""
    )
