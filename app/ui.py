"""EduMesh AI design system: tokens, global CSS, layout components and chart theme.

Components only format values that a service has already computed. They never
calculate a decision score, a metric or a budget line.
"""

from __future__ import annotations

from decimal import Decimal
from html import escape

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

# --------------------------------------------------------------------------- tokens
PRIMARY = "#0F766E"
PRIMARY_HOVER = "#115E59"
ACCENT = "#14B8A6"
INK = "#12324A"
MUTED = "#475569"
CANVAS = "#F7FAFC"
BORDER = "#D9E2EC"
CHART = ["#0F766E", "#2563EB", "#7C3AED", "#D97706", "#2E8B57", "#DC2626", "#64748B", "#14B8A6"]
BUDGET_COLORS = {
    "Protected salary": "#64748B",
    "Other protected costs": "#94A3B8",
    "Existing commitments": "#A3B1C2",
    "Reserve": "#D97706",
    "Selected projects": "#0F766E",
    "Unallocated balance": "#CBD5E1",
}
LEVEL_ORDER = ("primary", "secondary", "college", "tvet", "higher")
LEVEL_LABEL = {
    "primary": "Primary",
    "secondary": "Secondary",
    "college": "College",
    "tvet": "TVET",
    "higher": "Higher education",
}

LOGO = """<svg width="34" height="34" viewBox="0 0 40 40" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
<defs><linearGradient id="emg" x1="0" y1="0" x2="40" y2="40" gradientUnits="userSpaceOnUse">
<stop stop-color="#14B8A6"/><stop offset="1" stop-color="#0F766E"/></linearGradient></defs>
<rect width="40" height="40" rx="11" fill="url(#emg)"/>
<path d="M11 14.5 20 9.5l9 5v11l-9 5-9-5v-11Z" stroke="#fff" stroke-width="2" stroke-linejoin="round" fill="none" opacity=".95"/>
<path d="M20 9.5v21M11 14.5l18 11M29 14.5l-18 11" stroke="#fff" stroke-width="1.4" opacity=".55"/>
<circle cx="20" cy="20" r="3.2" fill="#fff"/></svg>"""

# --------------------------------------------------------------------------- CSS
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
:root{
  --em-primary:#0F766E; --em-primary-hover:#115E59; --em-accent:#14B8A6;
  --em-ink:#12324A; --em-muted:#475569; --em-soft:#64748B;
  --em-canvas:#F7FAFC; --em-surface:#FFFFFF; --em-border:#D9E2EC; --em-focus:#2563EB;
  --em-ok:#166534; --em-ok-bg:#DCFCE7;
  --em-warn:#92400E; --em-warn-bg:#FEF3C7;
  --em-err:#B42318; --em-err-bg:#FEE4E2;
  --em-info:#1D4ED8; --em-info-bg:#DBEAFE;
  --em-radius:14px;
  --em-shadow:0 1px 2px rgba(18,50,74,.04),0 6px 18px rgba(18,50,74,.055);
}
html,body,.stApp,[class*="css"],button,input,textarea,select{
  font-family:'Inter',system-ui,-apple-system,'Segoe UI',sans-serif;
}
.stApp{
  background:radial-gradient(1100px 440px at 88% -8%,rgba(20,184,166,.09),transparent 62%),
             radial-gradient(800px 380px at 10% -5%,rgba(37,99,235,.05),transparent 58%),
             var(--em-canvas);
  color:var(--em-ink);
}
header[data-testid="stHeader"]{background:transparent;height:0;visibility:hidden;}
header[data-testid="stHeader"] [data-testid="stStatusWidget"]{visibility:visible;}
[data-testid="stToolbar"],[data-testid="stDecoration"],#MainMenu,footer{display:none!important;}
[data-testid="stSidebar"],[data-testid="stSidebarCollapsedControl"]{display:none!important;}
.block-container,[data-testid="stMainBlockContainer"]{max-width:1360px;padding:0 2.25rem 3.25rem;}
h1,h2,h3,h4{color:var(--em-ink);letter-spacing:-.022em;font-weight:750;}
p,li,label{line-height:1.6;}
a{color:var(--em-primary);}
:focus-visible{outline:3px solid var(--em-focus)!important;outline-offset:2px;}

/* ---------- sticky top header ---------- */
.st-key-em-header{
  position:sticky; top:0; z-index:999;
  background:rgba(255,255,255,.90);
  backdrop-filter:saturate(1.6) blur(14px);
  -webkit-backdrop-filter:saturate(1.6) blur(14px);
  border-bottom:1px solid var(--em-border);
  box-sizing:border-box;
  width:100%; max-width:100%;
  margin-inline:auto;
  padding:.6rem clamp(.75rem,2vw,1.25rem);
  box-shadow:0 1px 0 rgba(18,50,74,.03);
}
.st-key-em-header [data-testid="stHorizontalBlock"]{align-items:center;}
.em-brand{display:flex;align-items:center;gap:.65rem;padding-block:.25rem;text-decoration:none;}
.em-brand-name{font-weight:800;font-size:1.12rem;color:var(--em-ink);letter-spacing:-.025em;line-height:1.1;}
.em-brand-name span{color:var(--em-primary);}
.em-brand-sub{font-size:.69rem;line-height:1.25;color:var(--em-soft);font-weight:650;letter-spacing:.06em;text-transform:uppercase;margin-top:.08rem;}
.st-key-em-nav{gap:.14rem!important;flex-wrap:wrap;justify-content:center;}
.st-key-em-nav button{
  border-radius:999px!important; min-height:36px!important; padding:.28rem .72rem!important;
  color:var(--em-muted)!important; font-weight:600!important; font-size:.85rem!important;
  border:1px solid transparent!important; background:transparent!important;
  white-space:nowrap!important;
}
.st-key-em-nav button:hover{background:#EEF6F5!important;color:var(--em-primary)!important;}
.em-chip{
  display:inline-flex;align-items:center;gap:.4rem;font-size:.76rem;font-weight:650;
  border-radius:999px;padding:.3rem .72rem;border:1px solid var(--em-border);
  background:#fff;color:var(--em-muted);white-space:nowrap;
}
.em-chip i{width:8px;height:8px;border-radius:50%;display:inline-block;background:#94A3B8;}
.em-chip.ok i{background:#16A34A}.em-chip.warn i{background:#D97706}
.em-chip.info i{background:#2563EB}.em-chip.demo i{background:#7C3AED}
.em-header-right{display:flex;justify-content:flex-end;align-items:center;gap:.45rem;flex-wrap:wrap;}

/* ---------- contextual sub-navigation ---------- */
.st-key-em-subnav{
  gap:.35rem!important; flex-wrap:wrap;
  border-bottom:1px solid var(--em-border);
  padding-bottom:.6rem; margin-bottom:.65rem;
}
.st-key-em-subnav button{
  border-radius:10px!important; min-height:38px!important; font-weight:600!important;
  color:var(--em-muted)!important; background:transparent!important;
  border:1px solid transparent!important; padding:.32rem .9rem!important;
}
.st-key-em-subnav button:hover{background:#fff!important;border-color:var(--em-border)!important;color:var(--em-ink)!important;}

/* ---------- buttons ---------- */
.stButton button,.stDownloadButton button,.stFormSubmitButton button{
  min-height:44px; border-radius:10px; font-weight:650; transition:all .15s ease;
}
[data-testid="stBaseButton-primary"],[data-testid="stBaseButton-primaryFormSubmit"]{
  background:linear-gradient(180deg,#12857B,#0F766E)!important;
  border:1px solid #0E6B64!important;
  box-shadow:0 1px 2px rgba(15,118,110,.25),0 6px 14px -6px rgba(15,118,110,.55);
  color:#fff!important;
}
[data-testid="stBaseButton-primary"]:hover,[data-testid="stBaseButton-primaryFormSubmit"]:hover{
  background:var(--em-primary-hover)!important; transform:translateY(-1px);
}
[data-testid="stBaseButton-secondary"],[data-testid="stBaseButton-secondaryFormSubmit"]{
  background:#fff!important; border:1px solid var(--em-border)!important; color:var(--em-ink)!important;
}
[data-testid="stBaseButton-secondary"]:hover{border-color:var(--em-primary)!important;color:var(--em-primary)!important;}
.stDownloadButton button{background:#fff;border:1px solid var(--em-border);color:var(--em-ink);}
.stDownloadButton button:hover{border-color:var(--em-primary);color:var(--em-primary);}

/* ---------- inputs & containers ---------- */
[data-baseweb="input"],[data-baseweb="select"]>div,[data-baseweb="textarea"]{border-radius:10px!important;}
[data-testid="stWidgetLabel"] p{font-weight:600;color:var(--em-ink);font-size:.9rem;}
div[data-testid="stExpander"]{border:1px solid var(--em-border);background:#fff;border-radius:12px;box-shadow:none;}
div[data-testid="stExpander"] summary{font-weight:650;}
[data-testid="stDataFrame"]{border:1px solid var(--em-border);border-radius:12px;overflow:hidden;}
div[data-testid="stMetric"]{background:#fff;border:1px solid var(--em-border);border-radius:12px;padding:.85rem 1rem;}
.stTabs [data-baseweb="tab-list"]{gap:.4rem;}
.stTabs [data-baseweb="tab"]{min-height:42px;font-weight:600;}
[data-testid="stAlert"]{border-radius:12px;}
[data-testid="stForm"]{border:1px solid var(--em-border);border-radius:var(--em-radius);background:#fff;padding:1.25rem 1.35rem;box-shadow:var(--em-shadow);}

/* ---------- cards ---------- */
[class*="st-key-card-"]{
  background:var(--em-surface); border:1px solid var(--em-border);
  border-radius:var(--em-radius); padding:1.15rem 1.25rem; box-shadow:var(--em-shadow);
}
[class*="st-key-soft-"]{
  background:#F0F8F7; border:1px solid #CDE5E2;
  border-radius:var(--em-radius); padding:1.1rem 1.2rem;
}
.em-card-title{font-weight:750;font-size:1.03rem;color:var(--em-ink);margin:0 0 .18rem;letter-spacing:-.01em;}
.em-card-sub{font-size:.86rem;color:var(--em-muted);margin:0 0 .55rem;line-height:1.45;}
.em-source{font-size:.78rem;color:var(--em-soft);margin-top:.38rem;line-height:1.45;}
.em-source b{color:var(--em-muted);font-weight:650;}
.em-meaning{
  font-size:.88rem; color:var(--em-ink); background:#F4F8FB;
  border-left:3px solid var(--em-primary); padding:.58rem .8rem;
  border-radius:0 9px 9px 0; margin-top:.55rem; line-height:1.5;
}

/* ---------- page header & badges ---------- */
.em-page{display:flex;justify-content:space-between;align-items:flex-end;gap:1rem;flex-wrap:wrap;margin:1.35rem 0 .95rem;}
.em-eyebrow{color:var(--em-primary);font-size:.75rem;font-weight:800;letter-spacing:.11em;text-transform:uppercase;margin-bottom:.32rem;}
.em-page h1{font-size:clamp(1.65rem,2.6vw,2.25rem);line-height:1.14;margin:0 0 .35rem;padding:0;}
.em-page p{color:var(--em-muted);max-width:76ch;margin:0;font-size:1rem;}
.em-badges{display:flex;gap:.4rem;flex-wrap:wrap;align-items:center;}
.em-badge{
  display:inline-flex;align-items:center;gap:.32rem;font-size:.73rem;font-weight:700;
  border-radius:999px;padding:.24rem .66rem;letter-spacing:.02em;
  border:1px solid transparent;white-space:nowrap;
}
.em-badge.historical{background:#E0ECFF;color:#1E40AF;border-color:#C7DAFE}
.em-badge.simulated{background:#EDE9FE;color:#5B21B6;border-color:#DDD6FE}
.em-badge.reported{background:#FEF3C7;color:#92400E;border-color:#FDE68A}
.em-badge.optimizer{background:#CCFBF1;color:#115E59;border-color:#99F6E4}
.em-badge.unknown{background:#F1F5F9;color:#475569;border-color:#E2E8F0}
.em-badge.ok{background:var(--em-ok-bg);color:var(--em-ok);border-color:#BBF7D0}
.em-badge.warn{background:var(--em-warn-bg);color:var(--em-warn);border-color:#FDE68A}
.em-badge.err{background:var(--em-err-bg);color:var(--em-err);border-color:#FECACA}
.em-badge.neutral{background:#fff;color:var(--em-muted);border-color:var(--em-border)}

/* ---------- KPI grid ---------- */
.em-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(195px,1fr));gap:.85rem;margin:.35rem 0 1.05rem;}
.em-kpi{
  background:#fff; border:1px solid var(--em-border); border-radius:var(--em-radius);
  padding:1rem 1.15rem; box-shadow:var(--em-shadow); position:relative; overflow:hidden;
}
.em-kpi:before{content:"";position:absolute;inset:0 auto 0 0;width:4px;background:var(--tone,#0F766E);}
.em-kpi-label{font-size:.75rem;font-weight:700;color:var(--em-soft);text-transform:uppercase;letter-spacing:.06em;display:flex;align-items:center;gap:.38rem;}
.em-kpi-value{font-size:1.65rem;font-weight:800;color:var(--em-ink);letter-spacing:-.03em;margin:.32rem 0 .16rem;line-height:1.15;}
.em-kpi-value small{font-size:.82rem;font-weight:650;color:var(--em-muted);letter-spacing:0;margin-left:.22rem;}
.em-kpi-note{font-size:.8rem;color:var(--em-muted);line-height:1.42;}

/* ---------- callouts ---------- */
.em-callout{
  display:flex; gap:.72rem; align-items:flex-start; border-radius:12px;
  padding:.82rem 1rem; margin:.4rem 0 .95rem; border:1px solid; font-size:.91rem; line-height:1.5;
}
.em-callout .ic{font-size:1.05rem;line-height:1.4;flex:none}
.em-callout b{display:block;margin-bottom:.12rem;font-weight:700}
.em-callout.info{background:#EFF6FF;border-color:#BFDBFE;color:#1E3A8A}
.em-callout.ok{background:#F0FDF4;border-color:#BBF7D0;color:#14532D}
.em-callout.warn{background:#FFFBEB;border-color:#FDE68A;color:#78350F}
.em-callout.err{background:#FEF2F2;border-color:#FECACA;color:#7F1D1D}
.em-callout.note{background:#F8FAFC;border-color:var(--em-border);color:var(--em-muted)}

/* ---------- hero ---------- */
.em-hero{
  position:relative; overflow:hidden; border-radius:22px;
  padding:clamp(1.65rem,4vw,2.9rem); margin:1.3rem 0 1.15rem;
  background:linear-gradient(135deg,#0A4B47 0%,#0F766E 48%,#138A80 74%,#1BA697 100%);
  color:#fff; box-shadow:0 22px 52px -26px rgba(15,118,110,.65);
}
.em-hero:after{
  content:""; position:absolute; right:-110px; top:-110px; width:460px; height:460px;
  border-radius:50%; background:radial-gradient(circle,rgba(255,255,255,.17),transparent 65%);
}
.em-hero .em-eyebrow{color:#99F6E4}
.em-hero h1{color:#fff;font-size:clamp(2rem,4.1vw,3.05rem);line-height:1.07;margin:.2rem 0 .78rem;letter-spacing:-.035em;max-width:17ch;}
.em-hero p{color:#D5F5F0;font-size:clamp(.98rem,1.35vw,1.12rem);max-width:56ch;margin:0;line-height:1.58;}
.em-hero-grid{display:grid;grid-template-columns:1.25fr .92fr;gap:2rem;align-items:center;position:relative;z-index:1;}
.em-hero-art{
  background:rgba(255,255,255,.09); border:1px solid rgba(255,255,255,.19);
  border-radius:18px; padding:1rem 1.15rem; backdrop-filter:blur(6px);
}
.em-flow{display:flex;flex-direction:column;gap:.55rem}
.em-flow-row{display:flex;align-items:center;gap:.72rem;background:rgba(255,255,255,.11);border-radius:12px;padding:.58rem .78rem;}
.em-flow-row .n{width:28px;height:28px;border-radius:9px;background:#fff;color:#0F766E;font-weight:800;display:flex;align-items:center;justify-content:center;font-size:.84rem;flex:none}
.em-flow-row .t{font-weight:700;font-size:.91rem;color:#fff}.em-flow-row .d{font-size:.77rem;color:#C9F1EA}
.em-bar{height:10px;border-radius:6px;display:flex;overflow:hidden;margin-top:.72rem;background:rgba(255,255,255,.16)}
.em-bar span{display:block;height:100%}
.em-legend{display:flex;flex-wrap:wrap;gap:.65rem;margin-top:.48rem;font-size:.72rem;color:#C9F1EA}
.em-legend i{display:inline-block;width:8px;height:8px;border-radius:2px;margin-right:.3rem}

/* ---------- step cards ---------- */
.em-steps{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:.85rem;margin:.35rem 0 1.1rem;}
.em-step{background:#fff;border:1px solid var(--em-border);border-radius:var(--em-radius);padding:1.1rem 1.15rem;box-shadow:var(--em-shadow);}
.em-step .num{display:inline-flex;width:30px;height:30px;border-radius:9px;align-items:center;justify-content:center;background:#E6F4F1;color:var(--em-primary);font-weight:800;margin-bottom:.55rem}
.em-step h4{margin:0 0 .28rem;font-size:1rem}.em-step p{margin:0;color:var(--em-muted);font-size:.88rem;line-height:1.5}

/* ---------- wizard stepper ---------- */
.em-stepper{display:flex;gap:.45rem;flex-wrap:wrap;margin:.2rem 0 1rem;padding:0;list-style:none;}
.em-stepper li{
  flex:1 1 140px; display:flex; align-items:center; gap:.55rem; background:#fff;
  border:1px solid var(--em-border); border-radius:12px; padding:.56rem .78rem;
  font-size:.85rem; font-weight:650; color:var(--em-soft);
}
.em-stepper li .d{width:26px;height:26px;border-radius:50%;display:flex;align-items:center;justify-content:center;background:#F1F5F9;color:var(--em-soft);font-weight:800;font-size:.79rem;flex:none}
.em-stepper li.done{color:var(--em-ink);border-color:#BBF7D0;background:#F9FEFA}.em-stepper li.done .d{background:#DCFCE7;color:#166534}
.em-stepper li.current{border-color:var(--em-primary);color:var(--em-primary);box-shadow:0 0 0 3px rgba(15,118,110,.12)}
.em-stepper li.current .d{background:var(--em-primary);color:#fff}

/* ---------- misc ---------- */
.em-section{margin:1.35rem 0 .55rem;}
.em-section h3{font-size:1.16rem;margin:0 0 .15rem;padding:0}
.em-section p{color:var(--em-muted);margin:0;font-size:.91rem}
.em-empty{text-align:center;background:#fff;border:1px dashed #C5D3E0;border-radius:18px;padding:2.3rem 1.2rem;margin:.6rem 0 1rem}
.em-empty .ic{font-size:2.2rem}.em-empty h3{margin:.42rem 0 .3rem}.em-empty p{color:var(--em-muted);max-width:56ch;margin:0 auto;font-size:.95rem}
.em-kv{display:grid;grid-template-columns:auto 1fr;gap:.35rem .9rem;font-size:.87rem;margin:.25rem 0}
.em-kv dt{color:var(--em-soft);font-weight:600}.em-kv dd{margin:0;color:var(--em-ink);font-weight:600}
.em-project-head{display:flex;justify-content:space-between;align-items:flex-start;gap:.65rem;margin-bottom:.35rem}
.em-project-name{font-weight:750;font-size:1rem;color:var(--em-ink);line-height:1.3}
.em-project-cost{font-weight:800;font-size:1.03rem;color:var(--em-primary);white-space:nowrap}
.em-meter{height:8px;background:#EEF2F6;border-radius:6px;overflow:hidden;margin:.45rem 0 .25rem}
.em-meter span{display:block;height:100%;background:linear-gradient(90deg,#14B8A6,#0F766E);border-radius:6px}
.em-small{font-size:.82rem;color:var(--em-muted);line-height:1.48}
.em-chain{display:flex;flex-wrap:wrap;align-items:stretch;gap:.45rem;margin:.3rem 0 .85rem}
.em-chain div{flex:1 1 150px;background:#fff;border:1px solid var(--em-border);border-radius:12px;padding:.65rem .8rem;font-size:.85rem}
.em-chain div b{display:block;font-size:.71rem;letter-spacing:.07em;text-transform:uppercase;color:var(--em-primary);margin-bottom:.16rem}
.em-footer{
  margin-top:2.8rem; padding:1.3rem 0 .4rem; border-top:1px solid var(--em-border);
  display:flex; justify-content:space-between; gap:1rem; flex-wrap:wrap; font-size:.8rem; color:var(--em-soft);
}
.em-footer b{color:var(--em-ink)}
.em-country{display:flex;align-items:baseline;justify-content:space-between;gap:.5rem;margin-bottom:.25rem}
.em-country h3{margin:0;font-size:1.22rem}
.em-mini{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.5rem;margin:.55rem 0}
.em-mini div{background:#F7FAFC;border:1px solid #E5ECF2;border-radius:10px;padding:.52rem .65rem}
.em-mini b{display:block;font-size:.69rem;color:var(--em-soft);text-transform:uppercase;letter-spacing:.05em;font-weight:700}
.em-mini span{font-weight:750;color:var(--em-ink);font-size:.97rem}
.em-mini em{font-style:normal;font-size:.72rem;color:var(--em-soft);margin-left:.25rem}
.em-context-strip{
  display:flex;flex-wrap:wrap;gap:.55rem 1.1rem;align-items:center;
  background:#fff;border:1px solid var(--em-border);border-radius:12px;
  padding:.55rem .95rem;margin-bottom:.85rem;font-size:.83rem;color:var(--em-muted);
}
.em-context-strip b{color:var(--em-ink)}
@media (max-width:960px){.em-hero-grid{grid-template-columns:1fr}.em-hero-art{display:none}}
@media (max-width:640px){
  .block-container,[data-testid="stMainBlockContainer"]{padding:0 .9rem 2.2rem;}
  .st-key-em-header{padding:.5rem .9rem;position:relative;}
  .em-kpi-value{font-size:1.35rem;}
  .em-hero{border-radius:16px;}
  .st-key-em-nav{justify-content:flex-start;}
}
</style>
"""


def apply_theme(active_nav: str | None = None, active_sub: str | None = None):
    st.markdown(CSS, unsafe_allow_html=True)
    dynamic = []
    if active_nav:
        dynamic.append(
            f".st-key-nav-{active_nav} button{{background:#E6F4F1!important;color:{PRIMARY}!important;"
            f"border-color:#BFE3DD!important;}}"
        )
    if active_sub:
        dynamic.append(
            f".st-key-sub-{active_sub} button{{background:#fff!important;color:{PRIMARY}!important;"
            f"border-color:{BORDER}!important;box-shadow:inset 0 -3px 0 {PRIMARY},0 1px 2px rgba(18,50,74,.06);}}"
        )
    if dynamic:
        st.markdown("<style>" + "".join(dynamic) + "</style>", unsafe_allow_html=True)


# --------------------------------------------------------------------------- chart theme
pio.templates["edumesh"] = go.layout.Template(layout=dict(
    font=dict(family="Inter, system-ui, -apple-system, Segoe UI, sans-serif", color=INK, size=13),
    colorway=CHART,
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    xaxis=dict(gridcolor="#EEF2F6", zerolinecolor="#D9E2EC", linecolor="#D9E2EC", automargin=True,
               title=dict(font=dict(size=12, color=MUTED))),
    yaxis=dict(gridcolor="#EEF2F6", zerolinecolor="#D9E2EC", linecolor="#D9E2EC", automargin=True,
               title=dict(font=dict(size=12, color=MUTED))),
    hoverlabel=dict(bgcolor=INK, font=dict(color="#fff", family="Inter, sans-serif"), bordercolor=INK),
    margin=dict(l=8, r=8, t=16, b=8),
    legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, title=None, font=dict(size=12)),
    bargap=0.28,
))

PLOT_CONFIG = {
    "displaylogo": False,
    "responsive": True,
    "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d", "toggleSpikelines"],
}


def plot(fig, *, key=None, height=None, **kwargs):
    fig.update_layout(template="edumesh")
    if height:
        fig.update_layout(height=height)
    return st.plotly_chart(fig, theme=None, config=PLOT_CONFIG, width="stretch", key=key, **kwargs)


# --------------------------------------------------------------------------- html helpers
def html(markup: str):
    st.markdown(markup, unsafe_allow_html=True)


def badge(text: str, tone: str = "neutral") -> str:
    return f'<span class="em-badge {tone}">{escape(text)}</span>'


STATUS_BADGES = {
    "HISTORICAL": ("Historical source extract", "historical"),
    "SIMULATED": ("Simulated sample", "simulated"),
    "DEMO": ("Simulated sample", "simulated"),
    "USER_ENTERED": ("Self-reported scenario", "reported"),
    "OPTIMIZER": ("Optimizer output", "optimizer"),
    "UNKNOWN": ("Unknown / needs verification", "unknown"),
}


def status_badge(key: str) -> str:
    text, tone = STATUS_BADGES.get(key, (key.title(), "neutral"))
    return badge(text, tone)


def page_header(eyebrow: str, title: str, subtitle: str = "", badges: list[str] | None = None):
    right = f'<div class="em-badges">{"".join(badges)}</div>' if badges else ""
    html(
        f'<div class="em-page"><div><div class="em-eyebrow">{escape(eyebrow)}</div>'
        f"<h1>{escape(title)}</h1><p>{escape(subtitle)}</p></div>{right}</div>"
    )


def section(title: str, subtitle: str = ""):
    sub = f"<p>{escape(subtitle)}</p>" if subtitle else ""
    html(f'<div class="em-section"><h3>{escape(title)}</h3>{sub}</div>')


def kpis(items: list[dict]):
    cells = []
    for item in items:
        unit = f"<small>{escape(str(item['unit']))}</small>" if item.get("unit") else ""
        note = f'<div class="em-kpi-note">{escape(str(item["note"]))}</div>' if item.get("note") else ""
        icon = f"{item['icon']} " if item.get("icon") else ""
        tone = item.get("tone", PRIMARY)
        cells.append(
            f'<div class="em-kpi" style="--tone:{tone}">'
            f'<div class="em-kpi-label">{icon}{escape(item["label"])}</div>'
            f'<div class="em-kpi-value">{escape(str(item["value"]))}{unit}</div>{note}</div>'
        )
    html(f'<div class="em-kpis">{"".join(cells)}</div>')


ICONS = {"info": "ℹ️", "ok": "✅", "warn": "⚠️", "err": "⛔", "note": "📝"}


def callout(body: str, kind: str = "info", title: str | None = None, icon: str | None = None):
    heading = f"<b>{escape(title)}</b>" if title else ""
    html(
        f'<div class="em-callout {kind}"><span class="ic">{icon or ICONS.get(kind, "ℹ️")}</span>'
        f"<div>{heading}{escape(body)}</div></div>"
    )


def empty_state(icon: str, title: str, body: str):
    html(f'<div class="em-empty"><div class="ic">{icon}</div><h3>{escape(title)}</h3><p>{escape(body)}</p></div>')


def card(key: str, soft: bool = False):
    return st.container(key=f"{'soft' if soft else 'card'}-{key}")


def card_title(title: str, subtitle: str = ""):
    sub = f'<div class="em-card-sub">{escape(subtitle)}</div>' if subtitle else ""
    html(f'<div class="em-card-title">{escape(title)}</div>{sub}')


def source_note(source: str, period: str = "", meaning: str = ""):
    period_html = f" · <b>Period:</b> {escape(period)}" if period else ""
    html(f'<div class="em-source"><b>Source:</b> {escape(source)}{period_html}</div>')
    if meaning:
        html(f'<div class="em-meaning">{escape(meaning)}</div>')


def chart_card(
    fig,
    *,
    key: str,
    title: str,
    subtitle: str = "",
    source: str = "",
    period: str = "",
    meaning: str = "",
    height: int = 360,
    table=None,
    **plot_kwargs,
):
    with card(key):
        card_title(title, subtitle)
        event = plot(fig, key=f"plot-{key}", height=height, **plot_kwargs)
        if source:
            source_note(source, period, meaning)
        elif meaning:
            html(f'<div class="em-meaning">{escape(meaning)}</div>')
        if table is not None:
            with st.expander("View underlying data table"):
                st.dataframe(table, hide_index=True, width="stretch")
    return event


def stepper(labels: list[str], current: int, completed: set[int]):
    items = []
    for index, label in enumerate(labels):
        state = "current" if index == current else "done" if index in completed else ""
        mark = "✓" if index in completed and index != current else str(index + 1)
        items.append(f'<li class="{state}"><span class="d">{mark}</span>{escape(label)}</li>')
    html(f'<ol class="em-stepper" aria-label="Planning steps">{"".join(items)}</ol>')


def context_strip(pairs: list[tuple[str, str]]):
    parts = [f"<span><b>{escape(k)}:</b> {escape(v)}</span>" for k, v in pairs]
    html(f'<div class="em-context-strip">{"".join(parts)}</div>')


def footer():
    html(
        '<div class="em-footer">'
        "<div><b>EduMesh AI</b> · Explainable education budget intelligence · SDG 4 + SDG 12"
        "<br>Decision support only — recommendations do not approve or disburse funds.</div>"
        "<div>Historical data: supplied challenge extracts, World Bank WDI &amp; HCI+ (observation years shown with every value)."
        "<br>Planning engine: OR-Tools CP-SAT with independent constraint verification · Public Global UI</div>"
        "</div>"
    )


# Backward-compatible helpers kept for legacy modules
def hero(eyebrow: str, title: str, description: str):
    page_header(eyebrow, title, description)


def intro(step: str, title: str, description: str):
    page_header(step, title, description)


# --------------------------------------------------------------------------- money & display units
UNITS = {
    "crore": (10_000_000, "cr", "Crore (10M)"),
    "million": (1_000_000, "M", "Million"),
    "lakh": (100_000, "lakh", "Lakh (100K)"),
    "thousand": (1_000, "K", "Thousand"),
}

CURRENCIES = {
    "BDT": "BDT · Bangladeshi Taka",
    "USD": "USD · US Dollar",
    "EUR": "EUR · Euro",
    "GBP": "GBP · British Pound",
    "INR": "INR · Indian Rupee",
    "KES": "KES · Kenyan Shilling",
    "NGN": "NGN · Nigerian Naira",
    "PHP": "PHP · Philippine Peso",
    "IDR": "IDR · Indonesian Rupiah",
    "BRL": "BRL · Brazilian Real",
    "ZAR": "ZAR · South African Rand",
}


def unit_key(context: dict | None = None) -> str:
    if context and context.get("display_units") in UNITS:
        return context["display_units"]
    return st.session_state.get("em_display_unit", "crore")


def unit_label(context: dict | None = None) -> str:
    return UNITS[unit_key(context)][1]


def currency_code(context: dict | None = None, run: dict | None = None) -> str:
    if run and run.get("problem", {}).get("currency"):
        return run["problem"]["currency"]
    if context and context.get("currency"):
        return context["currency"]
    return "BDT"


def money(
    amount_minor,
    *,
    unit: str | None = None,
    currency: str | None = "BDT",
    decimals: int = 2,
    context: dict | None = None,
) -> str:
    """Format an exact integer monetary amount in the selected display unit (display only)."""
    if amount_minor is None:
        return "UNKNOWN"
    factor, short, _ = UNITS[unit or unit_key(context)]
    text = f"{amount_minor / factor:,.{decimals}f} {short}"
    return f"{currency} {text}" if currency else text


def to_display(amount_minor, context: dict | None = None) -> float:
    return amount_minor / UNITS[unit_key(context)][0]


def crore_from_display(value, context: dict | None = None) -> float:
    """Convert display-unit input to the 1e7-scaled value expected by run_registry_plan, preserving integer units."""
    factor = UNITS[unit_key(context)][0]
    whole = int((Decimal(str(value)) * factor).to_integral_value())
    return whole / 10_000_000


def display_from_crore(crore, context: dict | None = None) -> float:
    factor = UNITS[unit_key(context)][0]
    return round(float(crore) * 10_000_000 / factor, 4)


def fmt_number(value, decimals: int = 1, unit: str = "") -> str:
    if value is None:
        return "No data"
    if abs(value) >= 1_000_000_000:
        text = f"{value / 1_000_000_000:,.2f}B"
    elif abs(value) >= 1_000_000:
        text = f"{value / 1_000_000:,.2f}M"
    else:
        text = f"{value:,.{decimals}f}"
    return f"{text} {unit}".strip()
