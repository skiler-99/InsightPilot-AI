"""Run locally with python -m streamlit run app.py."""

import streamlit as st

from insightpilot.dashboard.ui import main

st.set_page_config(page_title="InsightPilot AI", layout="wide")
main()
