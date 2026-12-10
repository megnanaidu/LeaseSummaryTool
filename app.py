"""Web version of the Apartment Lease Summary Tool.

Run with:  streamlit run app.py
"""
import hashlib
import os
import re
import tempfile

import streamlit as st

from pipeline import LeaseIndex
from topics import TOPICS

SAMPLE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "sample_leases")
DEFAULT_TOPICS = ["Lease dates", "Rent and payment", "Late fees", "Security deposit",
                  "Utilities", "Early termination"]


def md(text):
    """Escape characters Streamlit would treat as formatting ($ starts a math block)."""
    return re.sub(r"([\\`*_{}\[\]<>#|$~])", r"\\\1", text)


@st.cache_resource(show_spinner=False, max_entries=10)
def load_lease(file_bytes, file_name):
    """Index a lease once per unique file. Each lease gets its own folder so
    two people using the app at the same time do not overwrite each other."""
    work_dir = tempfile.mkdtemp(prefix="lease_")
    pdf_path = os.path.join(work_dir, "lease.pdf")
    with open(pdf_path, "wb") as file:
        file.write(file_bytes)
    return LeaseIndex(pdf_path, work_dir=work_dir)


def show_summary(summary, results):
    if not summary:
        st.info("No clear answer found in this lease. Try different wording, or check the lease text below.")
    for sentence in summary:
        location = f"Page {sentence['page']}"
        if sentence["section"]:
            location += f" · {sentence['section']}"
        st.markdown(f"- {md(sentence['text'])}  \n  :gray[{md(location)}]")
    if results:
        with st.expander("Show the lease text these came from"):
            for result in results[:3]:
                label = f"Page {result['page']}"
                if result.get("section"):
                    label += f" · {result['section']}"
                st.caption(f"{md(label)} · match score {result['score']:.2f}")
                st.markdown(md(result["contents"]))


st.set_page_config(page_title="Apartment Lease Summary Tool", page_icon="🏠")
st.title("Apartment Lease Summary Tool")
st.write("Upload an apartment lease (PDF) and pick the topics you care about, or ask a question "
         "in your own words. Every answer shows the page and section it came from.")

source = st.radio("Lease to use", ["Upload my lease", "Try a sample lease"], horizontal=True)
file_bytes, file_name = None, None
if source == "Upload my lease":
    uploaded = st.file_uploader("Lease PDF", type=["pdf"])
    if uploaded is not None:
        file_bytes, file_name = uploaded.getvalue(), uploaded.name
else:
    samples = sorted(f for f in os.listdir(SAMPLE_DIR) if f.lower().endswith(".pdf"))
    choice = st.selectbox("Sample lease", samples)
    if choice:
        with open(os.path.join(SAMPLE_DIR, choice), "rb") as file:
            file_bytes, file_name = file.read(), choice

if file_bytes is None:
    st.stop()

try:
    with st.spinner("Reading and indexing the lease..."):
        lease = load_lease(file_bytes, file_name)
except ValueError as error:
    st.error(str(error))
    st.stop()
except Exception as error:
    st.error(f"Could not process this file: {error}")
    st.stop()

sections = {name for p in lease.passages for name in p["section"].split("; ") if name}
col1, col2, col3 = st.columns(3)
col1.metric("Pages", len(lease.pages))
col2.metric("Passages indexed", len(lease.passages))
col3.metric("Sections found", len(sections))

topic_tab, question_tab = st.tabs(["Summary by topic", "Ask a question"])

with topic_tab:
    chosen = st.multiselect("Topics", list(TOPICS), default=DEFAULT_TOPICS)
    if st.checkbox("Include all topics"):
        chosen = list(TOPICS)
    for topic in chosen:
        summary, results = lease.topic(topic)
        with st.container(border=True):
            st.subheader(topic)
            show_summary(summary, results)

with question_tab:
    with st.form("question_form"):
        question = st.text_input("Your question", placeholder="e.g. Can I have a dog? How much notice do I need before moving out?")
        asked = st.form_submit_button("Ask")
    if asked and question.strip():
        summary, results = lease.ask(question.strip())
        show_summary(summary, results)

st.caption("This tool points you to the relevant parts of your lease. It is not legal advice; "
           "always read the full clause before relying on it.")
