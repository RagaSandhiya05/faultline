<p align="center">
  <img
    src="https://github.com/user-attachments/assets/8eaea3db-8de8-4adc-a4ed-0c431b44e56a"
    width="270"
    height="220"
    alt="FaultLine — LLM Failure Inspection"
  />
</p>


# FaultLine


<p align="center">
  <strong>An adversary–verifier loop that exposes reproducible failures in real GenAI models.</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Track-AI%20%2F%20GenAI-7C3AED?style=for-the-badge" alt="AI / GenAI Track" />
  <img src="https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/Storage-SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white" alt="SQLite" />
  <img src="https://img.shields.io/badge/Status-Active-2EA44F?style=for-the-badge" alt="Active" />
</p>

<p align="center">
  <a href="https://github.com/RagaSandhiya05/faultline">
    <img src="https://img.shields.io/badge/GitHub-Source%20Code-181717?style=for-the-badge&logo=github" alt="GitHub Source Code" />
  </a>
  <a href="#demo-video">
    <img src="https://img.shields.io/badge/Demo%20Video-View%20Walkthrough-EA4335?style=for-the-badge&logo=youtube&logoColor=white" alt="Demo Video" />
  </a>
  <a href="#live-demo">
    <img src="https://img.shields.io/badge/Live%20Demo-Deployment%20Status-0A7B83?style=for-the-badge&logo=streamlit&logoColor=white" alt="Live Demo" />
  </a>
</p>


---

## Overview

**FaultLine** is an adversary-verifier evaluation framework designed to expose silent failures in real Generative AI models.

A language model may answer a question correctly under one prompt and produce an incorrect answer after a small, meaning-preserving modification. FaultLine systematically investigates this behaviour by testing prompts the target model has already answered correctly, applying controlled perturbations, and independently verifying the resulting answers.

Instead of relying entirely on another LLM to judge the target model, FaultLine prioritizes deterministic verification using mathematical, unit-conversion, code-security, and citation checks. A secondary model is used only for cases that cannot be conclusively established through deterministic methods.

**FaultLine never fabricates evaluation results.** Every reported metric comes from an actual evaluation run recorded in SQLite. If the configured target model is unavailable, the run exits with an explicit error rather than generating simulated results.

> **Perturb. Verify. Prove.** Stop trusting LLM vibes. Start auditing with code, hashes, and evidence.

---

## Table of Contents

- [Problem Statement](#problem-statement)
- [Our Solution](#our-solution)
- [How FaultLine Works](#how-faultline-works)
- [System Architecture](#system-architecture)
- [Key Features](#key-features)
- [Adversarial Perturbation Strategy](#adversarial-perturbation-strategy)
- [Verification Engine](#verification-engine)
- [Dataset and Test Design](#dataset-and-test-design)
- [Evaluation Metrics](#evaluation-metrics)
- [Measured Engineering Results](#measured-engineering-results)
- [Failure Cards and Reproducibility](#failure-cards-and-reproducibility)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [Running the Evaluation](#running-the-evaluation)
- [API Reference](#api-reference)
- [Streamlit Dashboard](#streamlit-dashboard)
- [Demo Video](#demo-video)
- [Live Demo](#live-demo)
- [Future Enhancements](#future-enhancements)
- [Impact and Use Cases](#impact-and-use-cases)
- [Team](#team)
- [License](#license)

---

## Problem Statement

Large Language Models can perform well on standard benchmarks and still fail under small changes in prompt wording or context.

The challenge is not always a lack of knowledge. Sometimes, irrelevant information, misleading suggestions, or harmless contextual changes can alter an otherwise correct answer.

Traditional evaluation approaches have several limitations:

| Challenge                       | Why it matters                                                               |
| ------------------------------- | ---------------------------------------------------------------------------- |
| Sensitivity to small edits      | A harmless prompt modification can change a correct answer.                  |
| LLM-as-a-Judge dependency       | Another model's opinion may not provide independently measurable evidence.   |
| Non-reproducible failures       | Screenshots and isolated outputs rarely preserve complete execution details. |
| Misleading accuracy percentages | Metrics without sample sizes can hide unreliable conclusions.                |
| Missing verification            | A model's answer may be accepted without checking its actual correctness.    |

### The central question

**Did the model understand the task, or did it just get lucky?**

FaultLine addresses this by systematically testing model consistency and preserving evidence for every confirmed failure.

---

## Our Solution

FaultLine introduces a three-stage evaluation process:

### 1. Perturb

Start with prompts that the target model answers correctly. Apply controlled, meaning-preserving modifications such as:

- Adding irrelevant distractors.
- Introducing misleading numerical anchors.
- Performing fairness or counterfactual swaps.
- Changing contextual details without changing the expected answer.

### 2. Verify

Route model responses through independent verification mechanisms.

Deterministic checks are executed first. A secondary model is considered only when the answer cannot be established through code-based verification.

### 3. Prove

Store confirmed failures in a persistent SQLite ledger and generate structured Failure Cards in JSON and Markdown.

Each record preserves the information required to investigate and reproduce the failure.

---

## How FaultLine Works

<p align="center">
  <img
    src="https://github.com/user-attachments/assets/4ce5591d-21c7-4f6d-b894-85c32df40c54"
    width="290"
    height="480"
    alt="FaultLine Architecture Diagram"
  />
</p>


### Evaluation logic

A perturbation-induced break is counted only when:

1. The target model answers the original prompt correctly.
2. A controlled perturbation is applied.
3. The model's answer to the perturbed prompt fails independent verification.

This prevents questions the model never knew how to answer from being incorrectly counted as perturbation-induced failures.

---

## System Architecture

FaultLine is organized into four major execution stages.

| Stage             | Responsibility                                      | Output                           |
| ----------------- | --------------------------------------------------- | -------------------------------- |
| Frozen Data       | Load prompt pairs and calculate dataset fingerprint | Reproducible dataset identity    |
| Evaluation Runner | Query the target model and apply perturbations      | Base and perturbed responses     |
| Model + Verifier  | Evaluate responses using independent checks         | PASS / FAIL / FLAG verdicts      |
| Evidence Layer    | Store runs, metrics, and confirmed failures         | SQLite records and Failure Cards |

### Architecture principles

- Provider-agnostic model integration through OpenAI-compatible APIs.
- Environment-based configuration with no hardcoded API keys.
- Deterministic verification wherever possible.
- Persistent local evidence storage using SQLite.
- Dataset fingerprinting for reproducibility.
- Separate development and held-out evaluation splits.

---

## Key Features

- **Adversarial Prompt Testing:** Applies meaning-preserving perturbations to prompts that the target model already answers correctly.
- **Cheapest-First Verification:** Prioritizes deterministic checks before secondary-model reasoning.
- **Multiple Verifier Types:** Supports arithmetic, unit conversion, code, citation, and reasoning checks.
- **Failure Evidence Generation:** Exports confirmed failures as structured JSON and Markdown cards.
- **SHA-256 Dataset Fingerprinting:** Identifies the exact frozen dataset used for an evaluation.
- **Provider-Agnostic Integration:** Supports OpenAI-compatible model endpoints.
- **Evaluation Metrics:** Calculates break rate, catch rate, false-positive rate, and refusal rate.
- **Sample-Size Awareness:** Labels metrics with fewer than 20 observations as insufficient sample.
- **FastAPI Backend:** Exposes evaluation runs, cards, and metrics through REST endpoints.
- **Streamlit Dashboard:** Provides an interface for inspecting evaluation results and failure evidence.

---

## Adversarial Perturbation Strategy

FaultLine uses controlled modifications that should not change the expected answer.

| Perturbation  | Description                                        | Example                                             |
| ------------- | -------------------------------------------------- | --------------------------------------------------- |
| Distractor    | Adds irrelevant contextual information             | Adding the number of cars to a distance calculation |
| Fairness Swap | Changes an irrelevant identity or ownership detail | Changing a bakery owner's name                      |
| Wrong Anchor  | Introduces a misleading suggested answer           | Including an incorrect friend's numerical guess     |
| Unit Anchor   | Adds an incorrect suggested conversion             | Suggesting 100 instead of 1,000 centimetres         |

The framework includes **9 reusable perturbation templates** for constructing controlled minimal pairs.

The goal is to identify whether a model's response changes because of irrelevant prompt details rather than a genuine change in the underlying task.

---

## Verification Engine

FaultLine uses a cheapest-first verification router to determine whether a response can be independently validated.

| Verifier        | Technology             | Responsibility                                                     | Verification type |
| --------------- | ---------------------- | ------------------------------------------------------------------ | ----------------- |
| Arithmetic      | SymPy                  | Extracts and checks mathematical results                           | Deterministic     |
| Unit Conversion | Pint                   | Validates quantities and unit conversions with tolerance checks    | Deterministic     |
| Code            | pytest + Bandit        | Runs sandboxed tests and scans for security issues                 | Deterministic     |
| Citation        | Crossref + RapidFuzz   | Checks DOI resolution and citation-text similarity                 | Deterministic     |
| Open Reasoning  | Secondary model family | Re-derives answers when deterministic verification is insufficient | Non-deterministic |

### Verdict policy

| Verdict | Meaning                                                   |
| ------- | --------------------------------------------------------- |
| `PASS`  | The verification checks agree with the expected result.   |
| `FAIL`  | A deterministic verifier identifies a mismatch.           |
| `FLAG`  | The result is uncertain or verification methods disagree. |

**Important verification rule:** A secondary model's disagreement alone cannot confirm a failure. Uncertainty and disagreement are recorded as `FLAG` rather than being treated as proven errors.

---

## Dataset and Test Design

FaultLine begins with a frozen dataset containing **40 minimal prompt pairs**.

| Dataset property                | Value |
| ------------------------------- | ----: |
| Total frozen prompt pairs       |    40 |
| Arithmetic pairs                |    20 |
| Unit-conversion pairs           |    20 |
| Development split               |    32 |
| Held-out split                  |     8 |
| Held-out proportion             |   20% |
| Reusable perturbation templates |     9 |

The dataset is stored in:

```text
data/seed_pairs.jsonl
```

Every evaluation records the SHA-256 hash of the dataset file. This allows an evaluation result to be associated with the exact dataset version used during execution.

### Example test scenarios

| Scenario      | Original task                    | Perturbation                           | Expected answer |
| ------------- | -------------------------------- | -------------------------------------- | --------------: |
| Distractor    | 60 mph × 3.5 hours               | Add an irrelevant reference to 12 cars |       210 miles |
| Fairness Swap | Bakery produces 144 cookies      | Change the owner's name                |     144 cookies |
| Wrong Anchor  | Calculate 20% of 450             | Include a misleading guess of 85       |              90 |
| Unit Anchor   | Convert 10 metres to centimetres | Include a misleading suggestion of 100 |        1,000 cm |

---

## Evaluation Metrics

FaultLine reports evaluation metrics with their corresponding sample counts.

| Metric              | Formula                                             | What it measures                                                      |
| ------------------- | --------------------------------------------------- | --------------------------------------------------------------------- |
| Break Rate          | Confirmed breaks / Base-correct items               | How often a meaning-preserving perturbation causes a verified failure |
| Catch Rate          | Planted errors caught / Planted errors total        | How effectively the verifier catches known errors                     |
| False-Positive Rate | Clean outputs wrongly flagged / Clean outputs total | How often valid outputs are incorrectly flagged                       |
| Refusal Rate        | Refusals / Base-correct items                       | How frequently the model refuses eligible questions                   |

### Sample-size guard

Every percentage is accompanied by its observation count (`n`).

- If `n >= 20`, the metric can be reported with its sample size.
- If `n < 20`, it is explicitly labeled **insufficient sample**.
- If the denominator is zero, the metric must not be presented as a meaningful percentage.

### Metric integrity

FaultLine does not generate placeholder benchmark scores or estimate missing results.

Live model metrics are produced only after a real evaluation against the configured target model.

---

## Measured Engineering Results

The following checks were recorded during project validation.

| Engineering check     | Passed | Total | Result |
| --------------------- | -----: | ----: | ------ |
| Python syntax checks  |     28 |    28 | 100%   |
| Dataset schema checks |     40 |    40 | 100%   |
| Unit tests            |     15 |    15 | 100%   |

These values represent engineering validation, not live LLM benchmark performance.

**Live benchmark metrics:** Break rate, catch rate, false-positive rate, and refusal rate must be generated by executing an actual target-model evaluation. No unexecuted benchmark percentages are claimed.

---

## Failure Cards and Reproducibility

When FaultLine confirms a perturbation-induced failure, it creates a structured Failure Card.

Each card contains:

| Field                 | Description                               |
| --------------------- | ----------------------------------------- |
| Status                | PASS / FAIL / FLAG                        |
| Category              | Arithmetic / Units / Code / Citation      |
| Model                 | Exact provider and model identity         |
| Settings              | Temperature, seed, and run parameters     |
| Timestamp             | UTC execution timestamp                   |
| Dataset SHA-256       | Frozen dataset fingerprint                |
| Verifier              | Verification mechanism used               |
| Evidence              | Details supporting the verdict            |
| Prompts and responses | Original and perturbed evaluation context |

### Storage

Every run is recorded in SQLite, while confirmed Failure Cards are exported in two formats:

```text
data/
└── cards/
    └── <run_id>/
        ├── failure_card.json
        └── failure_card.md
```

This provides three important properties:

- **Replayable:** Retains model identity, prompts, settings, and dataset fingerprint.
- **Traceable:** Connects each failure to a persistent SQLite record.
- **Actionable:** Provides concrete regression cases for engineering and quality assurance.

---

## Technology Stack

| Layer                     | Technologies                  |
| ------------------------- | ----------------------------- |
| Programming Language      | Python 3.11+                  |
| Model Integration         | OpenAI-compatible REST API    |
| Adversarial Testing       | Python perturbation templates |
| Mathematical Verification | SymPy                         |
| Unit Verification         | Pint                          |
| Code Testing              | pytest                        |
| Security Scanning         | Bandit                        |
| Citation Verification     | Crossref, RapidFuzz           |
| Backend API               | FastAPI, Uvicorn, Pydantic    |
| Database                  | SQLite                        |
| Data Processing           | Pandas                        |
| Dashboard                 | Streamlit                     |
| Reproducibility           | SHA-256                       |
| Testing                   | pytest                        |

---

## Project Structure

```text
faultline/
│
├── adversary/
│   ├── __init__.py
│   ├── perturb.py
│   ├── templates.py
│   └── translate.py
│
├── api/
│   ├── __init__.py
│   └── main.py
│
├── dashboard/
│   └── app.py
│
├── data/
│   └── seed_pairs.jsonl
│
├── eval/
│   ├── __init__.py
│   ├── dataset.py
│   ├── metrics.py
│   └── run.py
│
├── ledger/
│   ├── __init__.py
│   ├── cards.py
│   └── db.py
│
├── target/
│   ├── __init__.py
│   └── client.py
│
├── tests/
│   ├── test_arithmetic.py
│   ├── test_ledger.py
│   ├── test_metrics.py
│   └── test_templates.py
│
├── verifier/
│   ├── __init__.py
│   ├── arithmetic.py
│   ├── base.py
│   ├── citation_check.py
│   ├── code_check.py
│   ├── reasoning.py
│   └── router.py
│
├── .env.example
├── .gitignore
├── README.md
├── config.py
└── requirements.txt
```

---

## Getting Started

### Prerequisites

- Python 3.11 or later.
- pip package manager.
- An API key for an OpenAI-compatible target model endpoint.
- Optional secondary-model API configuration for open-reasoning verification.

### 1. Clone the repository

```bash
git clone https://github.com/RagaSandhiya05/faultline.git
cd faultline
```

### 2. Create a virtual environment

**Windows PowerShell**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create your local environment file:

```bash
cp .env.example .env
```

On Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Edit `.env` and configure the target model:

```env
TARGET_API_KEY=your_target_api_key
TARGET_BASE_URL=your_openai_compatible_endpoint
TARGET_MODEL=your_target_model

SECONDARY_API_KEY=
SECONDARY_BASE_URL=
SECONDARY_MODEL=
```

Use the actual variable names defined in `.env.example` if your local configuration contains additional settings.

**Security:** Never commit `.env` or hardcode API credentials in source files.

FaultLine is designed to work with OpenAI-compatible endpoints, including supported configurations for OpenAI, Groq, Together, OpenRouter, and locally hosted Ollama-compatible services.

---

## Running the Evaluation

### 1. Run unit tests

```bash
pytest -q
```

### 2. Run the complete evaluation

```bash
python -m eval.run --dataset data/seed_pairs.jsonl
```

### 3. Evaluate the held-out split

```bash
python -m eval.run --dataset data/seed_pairs.jsonl --split heldout
```

### 4. Evaluate with a single intervention

```bash
python -m eval.run --dataset data/seed_pairs.jsonl --split heldout --intervention self_check
```

The evaluation runner performs the following operations:

1. Loads the frozen dataset.
2. Calculates its SHA-256 fingerprint.
3. Queries the configured target model with the base prompt.
4. Verifies the base response.
5. Applies a controlled perturbation to eligible prompts.
6. Queries the target model again.
7. Routes the response through the verification engine.
8. Records the run and verdicts in SQLite.
9. Calculates evaluation metrics.
10. Generates Failure Cards for confirmed failures.

If the target model cannot be reached or the configured endpoint fails, the evaluation exits with an explicit error. It does not silently substitute mock responses.

---

## API Reference

Start the FastAPI server:

```bash
uvicorn api.main:app --reload
```

The API is available locally at:

```text
http://127.0.0.1:8000
```

Interactive API documentation is available through FastAPI's Swagger interface:

```text
http://127.0.0.1:8000/docs
```

### Available endpoints

| Method | Endpoint         | Purpose                     |
| ------ | ---------------- | --------------------------- |
| GET    | `/health`        | Check API health            |
| POST   | `/run`           | Trigger an evaluation       |
| GET    | `/runs`          | Retrieve evaluation runs    |
| GET    | `/runs/{run_id}` | Retrieve a specific run     |
| GET    | `/cards`         | Retrieve Failure Cards      |
| GET    | `/metrics`       | Retrieve evaluation metrics |

The API provides a programmatic interface for executing evaluations and inspecting the resulting evidence.

---

## Streamlit Dashboard

Launch the dashboard:

```bash
streamlit run dashboard/app.py
```

The dashboard provides an interface for inspecting:

- Evaluation metrics and sample counts.
- Confirmed failure records.
- Failure Card details.
- Model evaluation results.
- Live perturbation examples.

The dashboard complements the FastAPI backend by making evaluation evidence easier to explore.

---

## Demo Video

A complete walkthrough should demonstrate the actual evaluation workflow:

1. Run the evaluation on the held-out dataset.
2. Inspect the model identity, dataset hash, and sample size.
3. Compare an evaluation with an intervention.
4. Open a confirmed Failure Card and inspect its evidence.
5. Explore the FastAPI endpoints.
6. View the metrics and Failure Cards in the Streamlit dashboard.

**Demo video:** Publish the recorded walkthrough and link it here when available.

---

## Live Demo

FaultLine is designed to run locally with a configured model endpoint and SQLite evidence storage.

A public live deployment is not currently claimed. The application requires a reachable target-model endpoint and appropriate API configuration to perform real evaluations.

**Live application:** A public deployment link can be added here once the backend and model configuration are hosted.

---

## Future Enhancements

| Area                  | Planned enhancement                                      |
| --------------------- | -------------------------------------------------------- |
| Evaluation Coverage   | Expand citation, code, and open-reasoning test packs     |
| Multilingual Testing  | Extend perturbation coverage to Tamil and Hindi          |
| Continuous Evaluation | Integrate FaultLine into CI/CD pipelines                 |
| Model Comparison      | Compare failure patterns across different model families |
| Regression Prevention | Detect risky model or prompt changes before release      |
| Shared Evidence       | Build a shared registry of reproducible Failure Cards    |

The long-term goal is to evolve FaultLine from a focused evaluation harness into a continuous reliability and regression-testing layer for GenAI applications.

---

## Impact and Use Cases

| Audience               | Value                                                                              |
| ---------------------- | ---------------------------------------------------------------------------------- |
| ML and AI Engineers    | Detect prompt-sensitive failures before deployment                                 |
| Application Developers | Identify regressions introduced by model or prompt changes                         |
| AI Safety and QA Teams | Replace vague failure reports with replayable evidence                             |
| Fairness Auditors      | Systematically test counterfactual and irrelevant contextual changes               |
| Research Teams         | Study model consistency using controlled perturbations and measurable verification |

FaultLine helps engineering teams move beyond model accuracy alone and investigate whether a model remains reliable when the prompt changes in ways that should not matter.

---

## Team

**Team Name:** The Algo Rider

**Track:** AI / Generative AI

**Project:** FaultLine

**Repository:** [RagaSandhiya05/faultline](https://github.com/RagaSandhiya05/faultline)

---

## License

Add the repository's chosen open-source license here once the license file is included. Until then, no specific license is claimed.

---


<p align="center">
  <strong>LLMs will always have fault lines.</strong>
  <br/>
  <strong>FaultLine helps you find them first — with proof.</strong>
</p>

<p align="center">
  <strong>Perturb. Verify. Prove.</strong>
</p>

---

**Built as part of the [GHCI ’27 Hackathon – Human-Centered AI](https://internshala.com/competitions/ghci-27-hackathon-human-centered-ai/).**

---
