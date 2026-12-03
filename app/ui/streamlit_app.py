from __future__ import annotations

import os

import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")

st.title("Fieldnote multimodal RAG")

question = st.text_input("Technical question", value="Why does unit 7 keep tripping on high pressure?")
equipment_model = st.text_input("Equipment model filter (optional)", value="")

if st.button("Query"):
    payload = {"question": question, "equipment_model": equipment_model or None}
    try:
        response = requests.post(f"{API_URL}/query", json=payload, timeout=30)
        response.raise_for_status()
        data = response.json()
        st.subheader("Answer")
        st.write(data.get("answer", "No answer"))
        st.write(f"Uncertainty: {data.get('uncertainty', 'medium')}")
        st.subheader("Citations")
        for citation in data.get("citations", []):
            st.markdown(f"- {citation.get('source_id')} | {citation.get('title')} | page {citation.get('page_number')} | {citation.get('path')}")
        st.subheader("Evidence")
        for candidate in data.get("candidates", [])[:10]:
            st.markdown(f"- {candidate.get('source_id')} [{candidate.get('modality')}] score={candidate.get('score'):.3f}: {candidate.get('content')[:220]}")
    except Exception as exc:  # pragma: no cover
        st.error(f"Query failed: {exc}")
