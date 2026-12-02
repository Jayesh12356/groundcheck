"""Optional Streamlit presentation layer for GroundCheck."""

from html import escape
import json
from pathlib import Path

import streamlit as st

from groundcheck import evaluate

ROOT = Path(__file__).resolve().parent
EXAMPLES = ROOT / "examples"
CASES = {
    "Blank inputs": None,
    "Fully supported": "fully_supported.txt",
    "Unsupported": "unsupported.txt",
    "Mixed verdicts": "mixed.txt",
    "Explicit contradiction": "contradiction.txt",
    "Off-topic": "off_topic.txt",
}
VERDICTS = {
    "supported": "✓",
    "unsupported": "–",
    "contradicted": "×",
}


def clear_report() -> None:
    st.session_state.pop("report", None)


def load_example() -> None:
    filename = CASES[st.session_state.example]
    st.session_state.reference = (
        (EXAMPLES / "policy.txt").read_text(encoding="utf-8") if filename else ""
    )
    st.session_state.answer = (EXAMPLES / filename).read_text(encoding="utf-8") if filename else ""
    clear_report()


def show_report(report: dict) -> None:
    summary = report["summary"]
    counts = summary["verdict_counts"]
    total = summary["total_claims"]

    with st.container(key="gc_report_header", horizontal=True, horizontal_alignment="distribute"):
        st.subheader("Evaluation results", anchor=False)
        st.download_button(
            "Download JSON",
            data=json.dumps(report, indent=2, ensure_ascii=False),
            file_name="groundcheck-report.json",
            mime="application/json",
            on_click="ignore",
        )

    verdict_metrics = "".join(
        f'<div class="gc-metric {verdict}"><span class="gc-dot" aria-hidden="true"></span>'
        f"<dt>{verdict.title()}</dt><dd>{counts[verdict]}</dd></div>"
        for verdict in VERDICTS
    )
    st.html(
        '<dl class="gc-metrics" aria-label="Evaluation summary">'
        '<div class="gc-metric gc-score"><dt>Groundedness</dt>'
        f"<dd>{summary['groundedness_percentage']:.1f}%</dd></div>"
        f'<div class="gc-metric"><dt>Total claims</dt><dd>{total}</dd></div>'
        f"{verdict_metrics}</dl>"
    )

    if not total:
        st.info("No factual claims were extracted from this answer.")
        return

    segments = "".join(
        f'<span class="{verdict}" style="flex-grow:{counts[verdict]}"></span>'
        for verdict in VERDICTS
        if counts[verdict]
    )
    label = ", ".join(f"{counts[verdict]} {verdict}" for verdict in VERDICTS)
    st.html(
        '<div class="gc-distribution"><p>Verdict distribution</p>'
        f'<div class="gc-bar" role="img" aria-label="{label}">{segments}</div></div>'
    )

    st.subheader("Claim details", anchor=False)
    for result in report["claims"]:
        verdict = result["verdict"]
        evidence_html = "".join(
            f'<div class="gc-evidence"><p>Reference passage {item["passage"]}</p>'
            f'<blockquote>{escape(item["text"])}</blockquote></div>'
            for item in result["evidence"]
        )
        if not evidence_html:
            evidence_html = '<p class="gc-note">No relevant reference passage found.</p>'
        st.html(
            f'<article class="gc-claim {verdict}"><span class="gc-verdict">'
            f'<span aria-hidden="true">{VERDICTS[verdict]}</span> {verdict.title()}</span>'
            f'<h3>{escape(result["claim"])}</h3>'
            f'<p class="gc-explanation">{escape(result["explanation"])}</p>'
            f"{evidence_html}</article>"
        )


def main() -> None:
    st.set_page_config(page_title="GroundCheck", layout="wide")
    st.html(ROOT / ".streamlit" / "groundcheck.css")
    st.html(
        '<header class="gc-brand"><span aria-hidden="true">✓</span>GroundCheck</header>'
        '<section class="gc-hero"><h1>AI Answer<br><strong>Groundedness Evaluator</strong></h1>'
        '<p>See which claims your reference supports, with evidence for each verdict. '
        'Groundedness measures support from the supplied reference and does not establish general factual accuracy.</p>'
        "</section>"
    )

    if "example" not in st.session_state:
        st.session_state.example = "Mixed verdicts"
        load_example()

    with st.container(key="gc_workspace"):
        with st.container(key="gc_workspace_header", horizontal=True, horizontal_alignment="distribute"):
            st.subheader("Evaluation workspace", anchor=False)
            st.selectbox("Load an example", list(CASES), key="example", on_change=load_example, width=248)
        reference_column, answer_column = st.columns(2, gap="medium")
        with reference_column:
            st.text_area(
                "Reference document", key="reference", height=208,
                placeholder="Paste the reference text…", on_change=clear_report,
            )
        with answer_column:
            st.text_area(
                "AI-generated answer", key="answer", height=208,
                placeholder="Paste the answer to check…", on_change=clear_report,
            )

        if st.button("Evaluate", type="primary"):
            reference, answer = st.session_state.reference, st.session_state.answer
            if not reference.strip() or not answer.strip():
                st.warning("Enter both a reference document and an AI-generated answer.")
            else:
                st.session_state.report = evaluate(reference, answer)

    if "report" in st.session_state:
        show_report(st.session_state.report)

    with st.expander("How GroundCheck evaluates claims"):
        st.markdown(
            "GroundCheck splits the answer into claims, ranks reference passages by shared terms, "
            "and uses deterministic rules to check wording, negation, and comparable quantities. "
            "Overlap helps locate evidence. A verdict depends on the verification rules.\n\n"
            "The rules can miss paraphrases, unit conversions, implicit conditions, and facts "
            "spread across multiple passages."
        )


if __name__ == "__main__":
    main()
