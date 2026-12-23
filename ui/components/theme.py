"""Visual language for the UI: one stylesheet and a few HTML building blocks.

Every value interpolated into HTML goes through `escape` first: lesson and chat text is
rendered with st.markdown (which does not run HTML), never inside these templates unescaped.
"""

from html import escape

import streamlit as st

BLUE = "#257de0"
ORANGE = "#f47230"
GREEN = "#008a17"
RED = "#ec4647"
INK = "#191919"
MUTED = "#666666"

_CSS = """
<style>
  .block-container {padding-top: 3.2rem; max-width: 1180px;}
  h1, h2, h3 {letter-spacing: -0.01em;}
  [data-testid="stSidebar"] {background: #ffffff; border-right: 1px solid #eceef3;}
  .hero {background: linear-gradient(120deg, #eef4fd 0%, #f4f0fe 100%); border:1px solid #e3e8f4;
         border-radius:16px; padding:1.3rem 1.5rem; margin-bottom:1.1rem;}
  .hero h2 {margin:0 0 .25rem 0; font-size:1.45rem;}
  .hero p {margin:0; color:#4a4f5c;}
  .card {background:#fff; border:1px solid #e9ecf2; border-radius:14px; padding:1rem 1.15rem; margin-bottom:.8rem;
         box-shadow: 0 1px 2px rgba(16,24,40,.04);}
  .kpi {background:#fff; border:1px solid #e9ecf2; border-radius:14px; padding:.9rem 1.1rem;}
  .kpi .label {color:#666; font-size:.78rem; text-transform:uppercase; letter-spacing:.04em;}
  .kpi .value {font-size:1.7rem; font-weight:700; color:#191919; margin-top:.15rem;}
  .kpi .hint {color:#666; font-size:.8rem;}
  .chip {display:inline-block; padding:.12rem .55rem; border-radius:999px; font-size:.74rem; font-weight:600;
         margin-right:.3rem; border:1px solid transparent;}
  .chip-blue {background:#e8f1fc; color:#1c5fae; border-color:#d3e4f8;}
  .chip-green {background:#e6f4e8; color:#0b6b1c; border-color:#cfe8d3;}
  .chip-orange {background:#fdeee6; color:#a84a17; border-color:#f8dccb;}
  .chip-red {background:#fdeaea; color:#a82a2b; border-color:#f6d2d2;}
  .chip-gray {background:#f1f2f5; color:#4a4f5c; border-color:#e4e6eb;}
  .chip-violet {background:#efebfc; color:#4a33b0; border-color:#e0d9fa;}
  .question {border-left:4px solid #257de0;}
  .diagnosis {background:#fff8f2; border:1px solid #f8dccb; border-left:4px solid #f47230;}
  .cite {font-size:.78rem; color:#4a4f5c;}
  .cite a {color:#1c5fae; text-decoration:none;}
  .muted {color:#666; font-size:.85rem;}
  div[data-testid="stChatMessage"] {background: transparent;}
  [data-testid="stChatMessageAvatarCustom"] {background:#e8f1fc; border:1px solid #d3e4f8; border-radius:10px;}
  [data-testid="stChatMessageAvatarCustom"] [data-testid="stIconMaterial"] {color:#1c5fae;}
  [data-testid="stChatMessage"]:has([aria-label="Chat message from user"]) [data-testid="stChatMessageAvatarCustom"]
    {background:#f1f2f5; border-color:#e4e6eb;}
  [data-testid="stChatMessage"]:has([aria-label="Chat message from user"]) [data-testid="stIconMaterial"]
    {color:#4a4f5c;}
  .stButton>button {border-radius:10px; font-weight:600;}
  [class*="st-key-opt-"] button {justify-content:flex-start; text-align:left; padding:.7rem 1rem;}
  [class*="st-key-opt-"] button > div {justify-content:flex-start; width:100%;}
  [class*="st-key-opt-"] button p {text-align:left;}
  /* Chat page: a history panel on the left, and a centred conversation whose messages scroll between a fixed
     title and a fixed input. Streamlit gives fixed-height containers and their wrappers a flex size, so both
     get an explicit height. */
  .st-key-chat-side {
    background: #eef1f6; border-radius: 10px; padding: .6rem .5rem; gap: .35rem;
    height: calc(100vh - 80px) !important; flex: 0 0 auto !important; overflow-y: auto;
  }
  .st-key-chat-side button {justify-content: flex-start; text-align: left;}
  .st-key-chat-side button > div {justify-content: flex-start; width: 100%; min-width: 0;}
  .st-key-chat-side button p {text-align: left; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;}
  .st-key-chat-side [data-testid="stCaptionContainer"] {padding: .4rem .3rem 0;}
  .st-key-chat-side [class*="st-key-conversation-"] button {padding: .45rem .6rem; min-height: 0;}
  .st-key-chat-side [class*="st-key-conversation-"] button:hover {background: #e2e7ef;}
  div:has(> .st-key-chat-messages), .st-key-chat-messages {
    flex: 0 0 auto !important; height: max(220px, calc(100vh - 265px)) !important; min-height: 0 !important;
  }
  .st-key-chat-header, .st-key-chat-messages > div, .st-key-chat-main [data-testid="stChatInput"] {
    max-width: 780px; width: 100%; margin-left: auto; margin-right: auto;
  }
  .st-key-chat-header h4 {white-space: nowrap; overflow: hidden; text-overflow: ellipsis; padding: 0; margin: 0;}
  .block-container:has(.st-key-chat-main) {
    max-width: 100% !important; padding: 2.6rem 1.5rem 1rem 1.5rem !important;
  }
  [data-testid="stHorizontalBlock"]:has(.st-key-chat-side) {flex-wrap: nowrap !important;}
  [data-testid="stColumn"]:has(.st-key-chat-side) {flex: 0 0 240px !important; min-width: 0 !important;}
  [data-testid="stColumn"]:has(.st-key-chat-main) {flex: 1 1 0 !important; min-width: 0 !important;}
  .st-key-chat-toggle-history, .st-key-chat-new-compact {margin-top: 6px;}
  .st-key-chat-empty {align-items: center; color: #666; padding-top: 18vh;}
  .st-key-chat-empty p {text-align: center;}
  .option-hint {color:#666; font-size:.8rem; margin:.2rem 0 .4rem 0;}
  .account {display:flex; align-items:center; gap:.7rem; background:#f8f9fb; border:1px solid #eceef3;
            border-radius:12px; padding:.6rem .75rem; margin:.4rem 0 .7rem 0;}
  .account .avatar {flex:0 0 2.2rem; height:2.2rem; border-radius:50%; background:#e8f1fc; color:#1c5fae;
                    font-weight:700; font-size:.85rem; display:flex; align-items:center; justify-content:center;}
  .account .who {min-width:0; line-height:1.25;}
  .account .name {font-weight:600; color:#191919; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;}
  .account .handle {color:#666; font-size:.78rem; margin:.05rem 0 .25rem 0;}
</style>
"""


def apply_theme() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)


def hero(title: str, subtitle: str) -> None:
    st.markdown(f'<div class="hero"><h2>{escape(title)}</h2><p>{escape(subtitle)}</p></div>', unsafe_allow_html=True)


def chip(text: str, tone: str = "gray") -> str:
    return f'<span class="chip chip-{tone}">{escape(text)}</span>'


def account_card(name: str, username: str | None, role_label: str, role_tone: str) -> str:
    """Signed-in user: initials avatar, display name, @username and a role chip."""
    initials = "".join(word[0] for word in name.split()[:2]).upper() or "?"
    handle = f'<div class="handle">@{escape(username)}</div>' if username else ""
    return (
        f'<div class="account"><div class="avatar">{escape(initials)}</div>'
        f'<div class="who"><div class="name">{escape(name)}</div>{handle}{chip(role_label, role_tone)}</div></div>'
    )


def kpi(label: str, value: str, hint: str = "") -> None:
    st.markdown(
        f'<div class="kpi"><div class="label">{escape(label)}</div><div class="value">{escape(value)}</div>'
        f'<div class="hint">{escape(hint)}</div></div>',
        unsafe_allow_html=True,
    )


STATUS_TONES = {
    "active": "green",
    "retired": "gray",
    "pending": "blue",
    "approved": "green",
    "rejected": "red",
    "queued": "gray",
    "processing": "blue",
    "ready": "green",
}
DIFFICULTY_TONES = {"easy": "green", "medium": "orange", "hard": "red"}


def difficulty_chip(difficulty: str | None) -> str:
    """EASY / MEDIUM / HARD, coloured; empty for entries saved before questions had a difficulty."""
    return chip(difficulty.upper(), DIFFICULTY_TONES.get(difficulty, "gray")) if difficulty else ""
