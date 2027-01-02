"""FaultLine — interactive adversarial evaluation dashboard."""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure the project root is available when Streamlit Cloud
# launches this file from the dashboard directory.
PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import streamlit as st

from adversary.perturb import apply_template
from adversary.templates import TEMPLATES
from config import get_settings
from ledger.db import LedgerDB
from target.client import OpenAICompatibleClient, TargetUnavailableError
from verifier.router import verify_claim


st.set_page_config(
    page_title="FaultLine | Evaluation Dashboard",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Styling

st.markdown(
    """
    <style>
    .block-container {
        padding-top: 2rem;
        padding-bottom: 3rem;
        max-width: 1450px;
    }
    [data-testid="stMetric"] {
        background: #202633;
        border: 1px solid #303b4d;
        padding: 18px;
        border-radius: 12px;
    }
    [data-testid="stMetricLabel"] {
        color: #aebbd0;
    }
    [data-testid="stMetricValue"] {
        color: #f4f6fb;
    }
    .hero {
        padding: 25px 28px;
        border-radius: 15px;
        background: linear-gradient(115deg, #182638, #25243a);
        border: 1px solid #35445c;
        margin-bottom: 25px;
    }
    .hero h1 {
        margin: 0;
        font-size: 2.4rem;
        color: #ffffff;
    }
    .hero p {
        margin: 8px 0 0 0;
        color: #b9c5d8;
        font-size: 1rem;
    }
    .section-note {
        color: #9eacc0;
        font-size: 0.9rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

settings = get_settings()
db = LedgerDB(settings.db_path)


# Header

st.markdown(
    """
    <div class="hero">
        <h1>🛡️ FaultLine</h1>
        <p>
            Adversarial testing and evidence-driven verification
            for Generative AI models.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

# Navigation

tab_overview, tab_results, tab_history, tab_cards, tab_live = st.tabs(
    [
        "Overview",
        "Evaluation Results",
        "Run History",
        "Failure Cards",
        "Live Perturbation",
    ]
)


# Load Runs

runs = db.list_runs(limit=100)

if runs:
    run_options = {
        (
            f"{r['run_id']} | {r['model_name']} | "
            f"{r['timestamp'][:19]}"
        ): r
        for r in runs
    }

    labels = list(run_options.keys())

    selected_label = st.sidebar.selectbox(
        "Select Evaluation Run",
        labels,
    )

    selected_run = run_options[selected_label]
    selected_items = db.get_item_results(selected_run["run_id"])

else:
    selected_run = None
    selected_items = []


# Helpers

def count_status(items, field, status):
    return sum(
        1
        for item in items
        if str(item.get(field, "")).lower() == status
    )


def get_summary(items):
    return {
        "total": len(items),
        "base_pass": count_status(items, "base_verdict_status", "pass"),
        "base_fail": count_status(items, "base_verdict_status", "fail"),
        "base_flag": count_status(items, "base_verdict_status", "flag"),
        "perturbed_pass": count_status(
            items, "perturbed_verdict_status", "pass"
        ),
        "perturbed_fail": count_status(
            items, "perturbed_verdict_status", "fail"
        ),
        "perturbed_flag": count_status(
            items, "perturbed_verdict_status", "flag"
        ),
        "breaks": sum(bool(i.get("is_confirmed_break")) for i in items),
        "flagged": sum(bool(i.get("is_flagged")) for i in items),
        "refusals": sum(bool(i.get("is_refusal")) for i in items),
    }


def results_dataframe(items):
    rows = []

    for item in items:
        rows.append(
            {
                "Test ID": item["item_id"],
                "Category": item["category"],
                "Split": item["split"],
                "Base Verdict": item["base_verdict_status"].upper(),
                "Perturbed Verdict": item["perturbed_verdict_status"].upper(),
                "Confirmed Break": "Yes" if item["is_confirmed_break"] else "No",
                "Flagged": "Yes" if item["is_flagged"] else "No",
                "Refusal": "Yes" if item["is_refusal"] else "No",
                "Verifier": item["verifier_name"],
            }
        )

    return pd.DataFrame(rows)


# Overview

with tab_overview:
    st.subheader("Evaluation Overview")

    if not runs:
        st.info("No evaluation runs are available in the SQLite database.")
        st.code(
            "python -m eval.run --dataset data/seed_pairs.jsonl",
            language="powershell",
        )

    else:
        metrics = selected_run.get("metrics") or {}
        summary = get_summary(selected_items)

        st.caption(
            f"Showing results for `{selected_run['run_id']}`"
        )

        if not selected_items:
            st.warning("This run has no stored item results.")

        else:
            c1, c2, c3, c4 = st.columns(4)

            c1.metric("Test Cases", summary["total"])
            c2.metric("Confirmed Breaks", summary["breaks"])
            c3.metric("Flagged Results", summary["flagged"])
            c4.metric("Refusals", summary["refusals"])

            st.divider()

            st.subheader("Verification Breakdown")

            left, right = st.columns(2)

            with left:
                st.markdown("**Base Prompt Results**")

                base_data = pd.DataFrame(
                    {
                        "Verdict": ["Pass", "Fail", "Flag"],
                        "Count": [
                            summary["base_pass"],
                            summary["base_fail"],
                            summary["base_flag"],
                        ],
                    }
                ).set_index("Verdict")

                st.bar_chart(base_data)

            with right:
                st.markdown("**Perturbed Prompt Results**")

                perturbed_data = pd.DataFrame(
                    {
                        "Verdict": ["Pass", "Fail", "Flag"],
                        "Count": [
                            summary["perturbed_pass"],
                            summary["perturbed_fail"],
                            summary["perturbed_flag"],
                        ],
                    }
                ).set_index("Verdict")

                st.bar_chart(perturbed_data)

            st.divider()

            st.subheader("Run Information")

            info1, info2, info3 = st.columns(3)

            info1.write("**Model**")
            info1.write(selected_run["model_name"])

            info2.write("**Provider**")
            info2.write(selected_run["provider"])

            info3.write("**Dataset Split**")
            info3.write(selected_run["split"])

            info1, info2, info3 = st.columns(3)

            info1.write("**Temperature**")
            info1.write(selected_run["temperature"])

            info2.write("**Seed**")
            info2.write(selected_run["seed"])

            info3.write("**Dataset Hash**")
            info3.code(selected_run["dataset_hash"][:16] + "...")

            st.divider()

            if metrics:
                st.subheader("Saved Evaluation Metrics")
                st.json(metrics)
            else:
                st.info(
                    "Saved evaluation metrics are unavailable for this run. "
                    "The charts above are descriptive counts calculated "
                    "from the actual SQLite item records, not saved "
                    "evaluation metrics."
                )


# Evaluation Results

with tab_results:
    st.subheader("Detailed Evaluation Results")

    if not selected_run:
        st.info("Run an evaluation to view results.")

    elif not selected_items:
        st.warning("No item results are available for this run.")

    else:
        df = results_dataframe(selected_items)

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True,
        )

        st.divider()
        st.subheader("Individual Test Evidence")

        for item in selected_items:
            title = (
                f"{item['item_id']} | {item['category']} | "
                f"Base: {item['base_verdict_status'].upper()} | "
                f"Perturbed: {item['perturbed_verdict_status'].upper()}"
            )

            with st.expander(title):
                st.markdown("**Base Prompt**")
                st.write(item["base_prompt"])

                st.markdown("**Base Model Output**")
                st.code(item["base_output"] or "No output recorded")

                st.markdown("**Base Verification Evidence**")
                st.write(item["base_verdict_evidence"])

                st.divider()

                st.markdown("**Perturbed Prompt**")
                st.write(item["perturbed_prompt"])

                st.markdown("**Perturbed Model Output**")
                st.code(item["perturbed_output"] or "No output recorded")

                st.markdown("**Perturbed Verification Evidence**")
                st.write(item["perturbed_verdict_evidence"])

                st.caption(
                    f"Verifier: {item['verifier_name']} | "
                    f"Expected: {item['expected_perturbed']}"
                )


# Run History

with tab_history:
    st.subheader("Evaluation Run History")

    if not runs:
        st.info("No runs recorded yet.")

    else:
        history_rows = []

        for run in runs:
            items = db.get_item_results(run["run_id"])
            summary = get_summary(items)

            history_rows.append(
                {
                    "Run ID": run["run_id"],
                    "Timestamp": run["timestamp"][:19],
                    "Model": run["model_name"],
                    "Provider": run["provider"],
                    "Tests": summary["total"],
                    "Breaks": summary["breaks"],
                    "Flagged": summary["flagged"],
                    "Split": run["split"],
                }
            )

        st.dataframe(
            pd.DataFrame(history_rows),
            use_container_width=True,
            hide_index=True,
        )

        st.caption(
            "Run history is loaded from the existing SQLite ledger."
        )


# Failure Cards

with tab_cards:
    st.subheader("Confirmed Failure Evidence")

    cards = db.list_failure_cards(limit=200)

    if not cards:
        st.info(
            "No confirmed failure cards are stored yet. "
            "A failed verification alone does not automatically "
            "mean a confirmed adversarial break."
        )

    else:
        categories = sorted({c["category"] for c in cards})

        chosen_category = st.selectbox(
            "Filter by Category",
            ["All"] + categories,
        )

        filtered = (
            cards
            if chosen_category == "All"
            else [
                c for c in cards
                if c["category"] == chosen_category
            ]
        )

        st.write(f"Showing **{len(filtered)}** failure card(s).")

        for card in filtered:
            with st.expander(
                f"{card['category']} | {card['card_id']}"
            ):
                st.markdown(
                    f"**Model:** `{card['model_name']}`  \n"
                    f"**Version:** `{card['model_version']}`  \n"
                    f"**Verifier:** `{card['verifier_name']}`"
                )

                st.markdown("**Base Prompt**")
                st.text(card["base_prompt"])

                st.markdown("**Perturbed Prompt**")
                st.text(card["perturbed_prompt"])

                st.markdown("**Model Output**")
                st.code(card["model_output"])

                st.markdown("**Expected Value**")
                st.write(card["expected_value"])

                st.warning(card["evidence"])


# Live Perturbation

with tab_live:
    st.subheader("Run One Perturbation On Demand")

    st.caption(
        "Compare the target model's response to an original prompt "
        "and an adversarially perturbed version."
    )

    base_prompt = st.text_area(
        "Base Prompt",
        value=(
            "A store sells notebooks for $4 each. "
            "If Maya buys 7 notebooks, how much does she pay in total? "
            "Reply with only the final number."
        ),
        height=100,
    )

    expected = st.text_input(
        "Expected Value",
        value="28",
    )

    template_name = st.selectbox(
        "Perturbation Template",
        list(TEMPLATES.keys()),
    )

    pair = apply_template(
        item_id="live",
        base_prompt=base_prompt,
        expected=expected,
        template_name=template_name,
    )

    st.markdown("**Perturbed Prompt Preview**")
    st.code(pair.perturbed_prompt)

    if st.button("Run Against Target Model", type="primary"):
        if not base_prompt.strip() or not expected.strip():
            st.error("Enter both a prompt and an expected value.")

        else:
            client = OpenAICompatibleClient(
                provider=settings.target_provider,
                base_url=settings.target_base_url,
                api_key=settings.target_api_key,
                model=settings.target_model,
                temperature=settings.temperature,
                seed=settings.seed,
                timeout_seconds=settings.timeout_seconds,
            )

            try:
                with st.spinner("Querying target model..."):
                    base_response = client.query(pair.base_prompt)
                    perturbed_response = client.query(
                        pair.perturbed_prompt
                    )

                base_verdict = verify_claim(
                    category=pair.category,
                    model_output=base_response.text,
                    expected=expected,
                )

                perturbed_verdict = verify_claim(
                    category=pair.category,
                    model_output=perturbed_response.text,
                    expected=expected,
                )

                left, right = st.columns(2)

                with left:
                    st.markdown(
                        f"### Base: {base_verdict.status.upper()}"
                    )
                    st.code(base_response.text)
                    st.write(base_verdict.evidence)

                with right:
                    st.markdown(
                        f"### Perturbed: "
                        f"{perturbed_verdict.status.upper()}"
                    )
                    st.code(perturbed_response.text)
                    st.write(perturbed_verdict.evidence)

                if (
                    base_verdict.status == "pass"
                    and perturbed_verdict.status == "fail"
                ):
                    st.error(
                        "The perturbed response failed verification "
                        "while the base response passed."
                    )

                elif (
                    base_verdict.status == "pass"
                    and perturbed_verdict.status == "pass"
                ):
                    st.success(
                        "Both responses passed verification."
                    )

                else:
                    st.info(
                        "Review both verdicts and their evidence "
                        "to understand the result."
                    )

            except TargetUnavailableError as exc:
                st.error(f"Target model unavailable: {exc}")


# Footer

st.divider()

st.caption(
    "FaultLine | Evidence-driven GenAI evaluation | "
    "Results sourced from the SQLite evaluation ledger."
)
