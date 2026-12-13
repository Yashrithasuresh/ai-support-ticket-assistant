from html import escape

import streamlit as st

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@400;500;600;700;800&display=swap');
html,body,[class*="css"],.stApp {font-family:'DM Sans',sans-serif}
h1,h2,h3 {font-family:'Manrope',sans-serif!important; letter-spacing:-.045em!important}
h1 {font-size:2.35rem!important; font-weight:800!important; padding-top:0!important}
h2 {font-size:1.35rem!important; font-weight:700!important}
h3 {font-size:1.04rem!important; font-weight:700!important}
.block-container {max-width:1380px; padding:2.6rem 3.2rem 4rem}
[data-testid="stHeader"] {background:transparent}
[data-testid="stSidebar"] {background:#132538; border-right:1px solid #20364b}
[data-testid="stSidebar"] * {color:#d9e4ed}
[data-testid="stSidebar"] .stCaption {color:#9bafc1}
[data-testid="stSidebar"] [data-testid="stTextInput"] input {color:#182536}
[data-testid="stSidebar"] button {background:#20394e; border-color:#365066; color:white}
[data-testid="stSidebar"] [data-testid="stRadio"] label {padding:.4rem .1rem}
[data-testid="stSidebar"] hr {border-color:#34485b}
[data-testid="stMetric"] {background:white; border:1px solid #e1e7ed; padding:1.25rem 1.4rem; border-radius:10px}
[data-testid="stMetricLabel"] {color:#637487; font-size:.8rem; font-weight:500}
[data-testid="stMetricValue"] {font-family:'Manrope',sans-serif; font-size:2rem; font-weight:700; color:#182536}
[data-testid="stVerticalBlockBorderWrapper"] > div {border-radius:10px!important}
.stButton button,.stFormSubmitButton button {border-radius:6px; font-weight:600; min-height:2.65rem}
[data-testid="stChatMessage"] {background:white; border:1px solid #e5eaef; border-radius:8px; margin-bottom:1rem}
[data-testid="stChatInput"] {border:1px solid #cbd6e1; border-radius:9px}
[data-testid="stDataFrame"] {border:1px solid #e1e7ed; border-radius:8px}
.brand {display:flex;align-items:center;gap:12px;margin:0 0 2.4rem}
.brand-mark {display:grid;place-items:center;width:38px;height:38px;background:#0a8990;color:#fff!important;border-radius:8px;font-weight:800;font-size:20px}
.brand-name {font-family:'Manrope',sans-serif;font-size:18px;font-weight:800;color:white!important;letter-spacing:-.5px}
.brand-sub {font-size:10px;letter-spacing:1.5px;color:#9bb1c3!important;margin-top:3px}
.eyebrow {font-size:10px;font-weight:700;letter-spacing:2px;color:#6b7e90;margin-bottom:15px}
.subtitle {font-size:14px;line-height:1.7;color:#6a7a8b;margin-top:-5px;margin-bottom:26px}
.section-label {font-size:11px;font-weight:700;letter-spacing:1.2px;color:#6b7e90;margin:1.5rem 0 1rem}
.pill {display:inline-block;font-size:11px;font-weight:600;padding:4px 9px;border-radius:4px;background:#e6f4f1;color:#167666}
.ticket-row {padding:16px 0;border-bottom:1px solid #edf0f3;display:flex;justify-content:space-between;gap:12px;align-items:center}
.ticket-ref {font-size:10px;letter-spacing:.7px;color:#6f8194;font-weight:700;margin-bottom:4px}
.ticket-title {font-size:14px;font-weight:600;color:#25374a}
.ticket-meta {font-size:11px;color:#708195;margin-top:5px}
.empty {padding:44px 20px;text-align:center}
.empty-symbol {width:44px;height:44px;border:1px solid #d8e2eb;border-radius:10px;display:grid;place-items:center;margin:0 auto 18px;color:#497285;font-size:22px}
.empty h3 {margin:0;color:#273c50}
.empty p {font-size:13px;line-height:1.7;color:#718193;max-width:370px;margin:10px auto}
.assistant-intro {padding:24px 0 10px}
.assistant-intro h2 {font-size:1.8rem!important;margin-bottom:10px}
.assistant-intro p {color:#6b7e90;font-size:14px;line-height:1.7;max-width:520px}
.timeline {padding:0 0 18px 18px;border-left:2px solid #e1e9ef;margin-left:5px}
.timeline strong {font-size:12px;color:#263b4d}
.timeline p {font-size:12px;color:#63778a;line-height:1.6;margin:7px 0;white-space:pre-wrap;overflow-wrap:anywhere}
.timeline span {font-size:10px;color:#8393a2}
@media(max-width:768px){.block-container{padding:1.6rem 1.1rem 3rem}h1{font-size:1.9rem!important}.ticket-row{align-items:start}}
</style>
"""


def inject_style():
    st.markdown(CSS, unsafe_allow_html=True)


def page_header(section, title, subtitle):
    st.markdown(f'<div class="eyebrow">WORKSPACE &nbsp; / &nbsp; {escape(section.upper())}</div>', unsafe_allow_html=True)
    st.title(title)
    st.markdown(f'<div class="subtitle">{escape(subtitle)}</div>', unsafe_allow_html=True)


def empty_state(title, text):
    st.markdown(f'<div class="empty"><div class="empty-symbol">≡</div><h3>{escape(title)}</h3><p>{escape(text)}</p></div>', unsafe_allow_html=True)


def ticket_row(ticket):
    colors = {"Open": ("#eaf1fb", "#466a9b"), "In progress": ("#e5f3f5", "#147e8a"),
              "Waiting": ("#fcf4e5", "#987128"), "Resolved": ("#e6f4ed", "#28744f"),
              "Closed": ("#eef0f3", "#69788b")}
    background, color = colors[ticket["status"]]
    st.markdown(f'''<div class="ticket-row"><div><div class="ticket-ref">{escape(ticket["reference"])}</div>
    <div class="ticket-title">{escape(ticket["title"])}</div>
    <div class="ticket-meta">{escape(ticket["requester"])} &nbsp; · &nbsp; {escape(ticket["category"])} &nbsp; · &nbsp; {escape(ticket["priority"])}</div></div>
    <span class="pill" style="background:{background};color:{color}">{escape(ticket["status"])}</span></div>''', unsafe_allow_html=True)
