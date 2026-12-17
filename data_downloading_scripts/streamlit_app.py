"""Streamlit front end for downloading publisher documents into downloads/<publisher>/."""

from itertools import islice
from pathlib import Path

import requests
import streamlit as st

from document_download import BASE_DIR, PUBLISHER_PAGES, discover_documents, download_file

DOCUMENTS_DIR = BASE_DIR  # data_downloading_scripts/downloads
MAX_COUNT = 100
DEFAULT_COUNT = 15


def folder_for(publisher: str) -> Path:
    return DOCUMENTS_DIR / publisher.replace(" ", "_")


def run_download(publisher: str, count: int, client: requests.Session, status) -> dict[str, int]:
    """Download up to `count` documents for one publisher and report progress."""
    totals = {"Downloaded": 0, "Already saved": 0, "Failed": 0}
    directory = folder_for(publisher)
    status.write(f"**{publisher}** → `{directory}`")
    try:
        for document in islice(discover_documents(publisher, client), count):
            result = download_file(document, client, directory)
            totals[result.status] = totals.get(result.status, 0) + 1
            icon = {"Downloaded": "✅", "Already saved": "⏭️", "Failed": "❌"}.get(result.status, "•")
            status.write(f"{icon} {document.filename} {result.detail}".rstrip())
    except requests.RequestException:
        status.write(f"❌ Could not open the document page for {publisher}.")
        totals["Failed"] += 1
    status.write(
        f"{publisher}: {totals['Downloaded']} downloaded, "
        f"{totals['Already saved']} already saved, {totals['Failed']} failed."
    )
    return totals


def run(publishers: list[str], counts: dict[str, int]) -> None:
    grand = {"Downloaded": 0, "Already saved": 0, "Failed": 0}
    with requests.Session() as client:
        for publisher in publishers:
            with st.status(f"Downloading {publisher}…", expanded=True) as status:
                totals = run_download(publisher, counts[publisher], client, status)
                status.update(
                    label=f"{publisher}: {totals['Downloaded']} new, {totals['Failed']} failed",
                    state="error" if totals["Failed"] else "complete",
                )
            for key, value in totals.items():
                grand[key] += value
    st.success(
        f"Done. {grand['Downloaded']} downloaded, "
        f"{grand['Already saved']} already saved, {grand['Failed']} failed."
    )


st.set_page_config(page_title="EDIS Document Downloader", page_icon="📥")
st.title("📥 EDIS Document Downloader")
st.caption(f"Files are saved to `{DOCUMENTS_DIR}`, one folder per publisher.")

publishers = list(PUBLISHER_PAGES)
counts: dict[str, int] = {}

for publisher, column in zip(publishers, st.columns(len(publishers))):
    with column:
        st.subheader(publisher)
        existing = len(list(folder_for(publisher).glob("*"))) if folder_for(publisher).is_dir() else 0
        st.caption(f"{existing} file(s) saved")
        counts[publisher] = st.number_input(
            "Number of files",
            min_value=1,
            max_value=MAX_COUNT,
            value=DEFAULT_COUNT,
            key=f"count_{publisher}",
        )
        if st.button(f"Download {publisher}", key=f"btn_{publisher}", use_container_width=True):
            run([publisher], counts)

st.divider()
if st.button("⬇️ Download all", type="primary", use_container_width=True):
    run(publishers, counts)
