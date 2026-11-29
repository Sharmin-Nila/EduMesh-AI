"""Shared visual language for the planning journey."""

from html import escape

import streamlit as st


CSS = """
<style>
:root { --ink:#153047; --muted:#586575; --teal:#087D78; --line:#DDE4EA; --paper:#FFFFFF; --canvas:#F4F7FA; }
.stApp { background:var(--canvas); color:var(--ink); }
.main .block-container { max-width:1180px; padding-top:2rem; padding-bottom:3.5rem; }
h1, h2, h3 { color:var(--ink); letter-spacing:-.025em; }
h1 { font-size:clamp(2rem,3vw,2.8rem); line-height:1.13; }
h2 { font-size:clamp(1.5rem,2vw,2rem); }
p, li, label { line-height:1.55; }
div[data-testid="stMetric"] { background:var(--paper); border:1px solid var(--line); border-radius:12px; padding:1rem 1.2rem; min-height:116px; }
div[data-testid="stMetric"] label { color:var(--muted); font-weight:600; }
div[data-testid="stMetricValue"] { color:var(--ink); }
section[data-testid="stSidebar"] { background:#EAF3F6; border-right:1px solid var(--line); }
section[data-testid="stSidebar"] .stButton button { min-height:42px; justify-content:flex-start; border-radius:8px; font-weight:600; }
.stButton button, .stDownloadButton button, .stFormSubmitButton button { min-height:44px; border-radius:8px; font-weight:600; }
.stTabs [data-baseweb="tab-list"] { gap:.6rem; }
.stTabs [data-baseweb="tab"] { min-height:44px; }
div[data-testid="stExpander"] { border:1px solid var(--line); background:var(--paper); border-radius:10px; }
.edumesh-hero { background:var(--paper); border:1px solid var(--line); border-left:5px solid var(--teal); border-radius:12px; padding:clamp(1.25rem,3vw,2rem); margin:.45rem 0 1.25rem; }
.edumesh-eyebrow { color:var(--teal); font-size:.82rem; font-weight:800; text-transform:uppercase; letter-spacing:.09em; margin-bottom:.5rem; }
.edumesh-hero h1 { margin:.15rem 0 .65rem; }
.edumesh-hero p { color:var(--muted); max-width:62ch; font-size:1.06rem; margin:0; }
.edumesh-intro { color:var(--muted); max-width:72ch; margin:.15rem 0 1.25rem; }
.edumesh-step { display:inline-block; color:var(--teal); font-size:.83rem; font-weight:750; text-transform:uppercase; letter-spacing:.05em; margin-bottom:.3rem; }
.edumesh-small { color:var(--muted); font-size:.9rem; }
@media (max-width: 640px) {
 .main .block-container { padding:1rem .85rem 2rem; }
 .edumesh-hero { padding:1.15rem; }
 div[data-testid="stMetric"] { min-height:0; }
}
</style>
"""


def apply_theme():
    st.markdown(CSS, unsafe_allow_html=True)


def hero(eyebrow, title, description):
    st.markdown(
        f'<div class="edumesh-hero"><div class="edumesh-eyebrow">{escape(eyebrow)}</div>'
        f"<h1>{escape(title)}</h1><p>{escape(description)}</p></div>",
        unsafe_allow_html=True,
    )


def intro(step, title, description):
    st.markdown(f'<div class="edumesh-step">{escape(step)}</div>', unsafe_allow_html=True)
    st.header(title)
    st.markdown(f'<p class="edumesh-intro">{escape(description)}</p>', unsafe_allow_html=True)
