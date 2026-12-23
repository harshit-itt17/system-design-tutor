"""Streamlit entry point: sign-in and page navigation."""

from pathlib import Path

import streamlit as st

from ui.api_client import ApiError
from ui.components.session_state import client, current_learner, is_admin, show_error
from ui.components.theme import account_card, apply_theme
from ui.constants import DISPLAY_NAME_MAX_CHARS, PASSWORD_MIN_CHARS, USERNAME_MAX_CHARS
from ui.views import admin_curriculum, chat, history, learn, library, progress

_ASSETS = Path(__file__).parent / "assets"

st.set_page_config(page_title="System Design Tutor", page_icon=str(_ASSETS / "mark.svg"), layout="wide")
apply_theme()
st.logo(str(_ASSETS / "logo.svg"), icon_image=str(_ASSETS / "mark.svg"), size="large")

_STYLES = {"example_first": "Example first", "theory_first": "Theory first"}
_ROLES = {"admin": ("Admin", "violet"), "learner": ("Learner", "blue")}


def main() -> None:
    with st.sidebar:
        _account_panel()
    if current_learner() is None:
        _sign_in_page()
        return
    pages = [
        st.Page(learn.render, title="Learn", icon=":material/school:", default=True),
        st.Page(chat.render, title="Chat", icon=":material/forum:", url_path="chat"),
        st.Page(progress.render, title="Progress", icon=":material/insights:", url_path="progress"),
        st.Page(history.render, title="History", icon=":material/history:", url_path="history"),
    ]
    sections = {"Learner": pages}
    if is_admin():
        sections["Admin"] = [
            st.Page(
                admin_curriculum.render,
                title="Curriculum review",
                icon=":material/account_tree:",
                url_path="curriculum",
            ),
            st.Page(library.render, title="Library", icon=":material/library_books:", url_path="library"),
        ]
    st.navigation(sections).run()


def _account_panel() -> None:
    learner = current_learner()
    if learner is None:
        return
    role_label, role_tone = _ROLES.get(learner["role"], (learner["role"].title(), "gray"))
    st.markdown(account_card(learner["name"], learner.get("username"), role_label, role_tone), unsafe_allow_html=True)
    if st.button("Sign out", use_container_width=True):
        for key in ("token", "learner", "active_sessions"):
            st.session_state.pop(key, None)
        st.rerun()


def _sign_in_page() -> None:
    st.markdown("## Welcome to the System Design Tutor")
    st.caption("A team of AI agents that finds the real gap behind a wrong answer and teaches it from cited sources.")
    sign_in, register = st.tabs(["Sign in", "Create account"])
    with sign_in, st.form("sign-in"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        if st.form_submit_button("Sign in", type="primary"):
            _authenticate(username, password)
    with register, st.form("register"):
        name = st.text_input("Your name", max_chars=DISPLAY_NAME_MAX_CHARS)
        new_username = st.text_input("Choose a username", max_chars=USERNAME_MAX_CHARS)
        new_password = st.text_input(f"Choose a password ({PASSWORD_MIN_CHARS}+ characters)", type="password")
        style = st.selectbox("How do you like to learn?", list(_STYLES), format_func=_STYLES.__getitem__)
        if st.form_submit_button("Create account", type="primary"):
            try:
                client().register(name, new_username, new_password, style)
            except ApiError as error:
                show_error(error)
                return
            _authenticate(new_username, new_password)


def _authenticate(username: str, password: str) -> None:
    try:
        st.session_state["token"] = client().login(username, password)
        st.session_state["learner"] = client().me()
    except ApiError as error:
        st.session_state.pop("token", None)
        show_error(error)
        return
    st.rerun()


main()
