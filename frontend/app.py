from __future__ import annotations

import os

import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://localhost:8000")

st.set_page_config(page_title="Multilingual RAG Chatbot", page_icon="🌐", layout="wide")
st.title("🌐 Multilingual RAG Chatbot")

# ── Sidebar: document ingestion ──────────────────────────────────────────────
with st.sidebar:
    st.header("📄 Ingest Documents")
    uploaded_files = st.file_uploader(
        "Upload text files (any language)",
        type=["txt", "md"],
        accept_multiple_files=True,
    )

    if st.button("Ingest", disabled=not uploaded_files):
        with st.spinner("Ingesting documents…"):
            try:
                files = [
                    ("files", (f.name, f.read(), "text/plain")) for f in uploaded_files
                ]
                resp = requests.post(f"{API_URL}/ingest", files=files, timeout=120)
                resp.raise_for_status()
                data = resp.json()
                st.success(
                    f"✅ Indexed **{data['chunks_indexed']}** chunks  \n"
                    f"Languages detected: {', '.join(data['languages_detected']) or 'n/a'}"
                )
            except requests.HTTPError as exc:
                st.error(f"Ingestion failed: {exc.response.text}")
            except requests.RequestException as exc:
                st.error(f"Could not reach API: {exc}")

    st.divider()
    st.caption("API: " + API_URL)

# ── Chat history ──────────────────────────────────────────────────────────────
if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg["role"] == "assistant" and "meta" in msg:
            meta = msg["meta"]
            st.caption(
                f"Language: {meta.get('detected_query_language', '?')} | "
                f"{meta.get('latency_ms', 0):.0f} ms"
            )
            if meta.get("sources"):
                with st.expander("Sources"):
                    for src in meta["sources"]:
                        st.markdown(
                            f"**{src['source_file']}** ({src['language']})  \n"
                            f"Relevance: `{src['relevance_score']:.4f}`  \n"
                            f"{src['content'][:300]}…"
                        )

# ── Chat input ────────────────────────────────────────────────────────────────
if prompt := st.chat_input("Ask a question in any language…"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Thinking…"):
            try:
                resp = requests.post(
                    f"{API_URL}/chat",
                    json={"query": prompt, "top_k": 5},
                    timeout=60,
                )
                resp.raise_for_status()
                data = resp.json()
                st.markdown(data["answer"])
                st.caption(
                    f"Language: {data.get('detected_query_language', '?')} | "
                    f"{data.get('latency_ms', 0):.0f} ms"
                )
                if data.get("sources"):
                    with st.expander("Sources"):
                        for src in data["sources"]:
                            st.markdown(
                                f"**{src['source_file']}** ({src['language']})  \n"
                                f"Relevance: `{src['relevance_score']:.4f}`  \n"
                                f"{src['content'][:300]}…"
                            )
                st.session_state.messages.append(
                    {
                        "role": "assistant",
                        "content": data["answer"],
                        "meta": data,
                    }
                )
            except requests.HTTPError as exc:
                error_text = f"API error: {exc.response.text}"
                st.error(error_text)
                st.session_state.messages.append(
                    {"role": "assistant", "content": error_text}
                )
            except requests.RequestException as exc:
                error_text = f"Could not reach API: {exc}"
                st.error(error_text)
                st.session_state.messages.append(
                    {"role": "assistant", "content": error_text}
                )
