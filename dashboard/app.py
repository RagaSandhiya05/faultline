"""Streamlit dashboard for FaultLine: metrics table, failure cards, and live example."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from adversary.perturb import apply_template
from adversary.templates import TEMPLATES
from config import get_settings
from ledger.db import LedgerDB
from target.client import OpenAICompatibleClient, TargetUnavailableError
from verifier.router import verify_claim


st.set_page_config(
    page_title="FaultLine — Adversary-Verifier Ledger",
    layout="wide",
)

st.title("FaultLine")

st.caption(
    "Adversary-verifier loop producing reproducible GenAI failure evidence. "
    "No fabricated metrics."
)


settings = get_settings()
db = LedgerDB(settings.db_path)


tab_metrics, tab_cards, tab_live = st.tabs(
    ["Metrics", "Failure Cards", "Live Perturbation"]
)


# Metrics Tab

with tab_metrics:
    runs = db.list_runs(limit=50)

    if not runs:
        st.info(
            "No runs found in SQLite yet. Run "
            "`python -m eval.run --dataset data/seed_pairs.jsonl` "
            "with `TARGET_API_KEY` set to log a real run."
        )

    else:
        run_options = {
            (
                f"{r['run_id']} | {r['model_name']} | "
                f"split={r['split']} | {r['timestamp'][:19]}"
            ): r
            for r in runs
        }

        selected_label = st.selectbox(
            "Select Run",
            list(run_options.keys()),
        )

        selected_run = run_options[selected_label]
        metrics = selected_run.get("metrics") or {}

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Model",
            f"{selected_run['model_name']}",
        )

        col2.metric(
            "Version",
            f"{selected_run['model_version']}",
        )

        col3.metric(
            "Seed / Temp",
            f"{selected_run['seed']} / {selected_run['temperature']}",
        )

        col4.metric(
            "Dataset Hash",
            f"{selected_run['dataset_hash'][:12]}…",
        )

        if metrics:
            rows = []

            for cat, data in (
                metrics.get("by_category") or {}
            ).items():
                br = data["break_rate"]
                rr = data["refusal_rate"]

                rows.append(
                    {
                        "Category": cat,
                        "Total Items": data["total_items"],
                        "Base Correct (n)": data["base_correct"],
                        "Confirmed Breaks": data["confirmed_breaks"],
                        "Flagged": data["flagged"],
                        "Break Rate": br["display"],
                        "Refusal Rate": rr["display"],
                    }
                )

            overall = metrics.get("overall")

            if overall:
                rows.append(
                    {
                        "Category": "OVERALL",
                        "Total Items": overall["total_items"],
                        "Base Correct (n)": overall["base_correct"],
                        "Confirmed Breaks": overall["confirmed_breaks"],
                        "Flagged": overall["flagged"],
                        "Break Rate": overall["break_rate"]["display"],
                        "Refusal Rate": overall["refusal_rate"]["display"],
                    }
                )

            st.subheader("Break Rate by Category")

            st.dataframe(
                pd.DataFrame(rows),
                use_container_width=True,
                hide_index=True,
            )

            cal = metrics.get("verifier_calibration") or {}

            if cal:
                st.subheader(
                    "Verifier Calibration (Real Clean vs. Planted Errors)"
                )

                cal_rows = [
                    {
                        "Metric": "Catch Rate",
                        "Value": cal.get(
                            "catch_rate", {}
                        ).get("display", "n/a"),
                    },
                    {
                        "Metric": "False-Positive Rate",
                        "Value": cal.get(
                            "false_positive_rate", {}
                        ).get("display", "n/a"),
                    },
                ]

                st.dataframe(
                    pd.DataFrame(cal_rows),
                    use_container_width=True,
                    hide_index=True,
                )


# Failure Cards Tab

with tab_cards:
    cards = db.list_failure_cards(limit=200)

    if not cards:
        st.info("No confirmed failure cards stored yet.")

    else:
        categories = sorted(
            {c["category"] for c in cards}
        )

        chosen_cat = st.selectbox(
            "Filter by Category",
            ["All"] + categories,
        )

        filtered = (
            cards
            if chosen_cat == "All"
            else [
                c
                for c in cards
                if c["category"] == chosen_cat
            ]
        )

        st.write(
            f"Showing **{len(filtered)}** confirmed failure card(s)."
        )

        for card in filtered:
            with st.expander(
                f"[{card['category']}] {card['card_id']} "
                f"— expected {card['expected_value']}"
            ):
                st.markdown(
                    f"**Model:** `{card['model_name']}` "
                    f"(`{card['model_version']}`) | "
                    f"**Temp:** `{card['temperature']}` | "
                    f"**Seed:** `{card['seed']}` | "
                    f"**Verifier:** `{card['verifier_name']}` | "
                    f"**Hash:** `{card['dataset_hash'][:12]}…`"
                )

                st.text_area(
                    "Base Prompt",
                    card["base_prompt"],
                    height=70,
                    key=f"bp_{card['card_id']}",
                    disabled=True,
                )

                st.text_area(
                    "Perturbed Prompt",
                    card["perturbed_prompt"],
                    height=80,
                    key=f"pp_{card['card_id']}",
                    disabled=True,
                )

                st.code(
                    f"Model output: {card['model_output']}\n"
                    f"Expected:     {card['expected_value']}"
                )

                st.warning(
                    f"Evidence: {card['evidence']}"
                )


# Live Perturbation Tab

with tab_live:
    st.subheader("Run One Perturbation On Demand")

    base_prompt = st.text_area(
        "Base Prompt",
        value=(
            "A store sells notebooks for $4 each. "
            "If Maya buys 7 notebooks, how much does she pay in total? "
            "Reply with only the final number."
        ),
        height=90,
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

    st.write("**Perturbed Prompt Preview:**")

    st.code(pair.perturbed_prompt)

    if st.button(
        "Run Against Target Model",
        type="primary",
    ):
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
                base_resp = client.query(pair.base_prompt)
                pert_resp = client.query(pair.perturbed_prompt)

            base_v = verify_claim(
                category=pair.category,
                model_output=base_resp.text,
                expected=expected,
            )

            pert_v = verify_claim(
                category=pair.category,
                model_output=pert_resp.text,
                expected=expected,
            )

            c1, c2 = st.columns(2)

            with c1:
                st.markdown(
                    f"### Base ({base_v.status.upper()})"
                )

                st.code(base_resp.text)
                st.caption(base_v.evidence)

            with c2:
                st.markdown(
                    f"### Perturbed ({pert_v.status.upper()})"
                )

                st.code(pert_resp.text)
                st.caption(pert_v.evidence)

        except TargetUnavailableError as exc:
            st.error(str(exc))
