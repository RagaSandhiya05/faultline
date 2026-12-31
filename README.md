# FaultLine

An adversary-verifier loop that exposes reproducible failures in real GenAI models.

FaultLine never fabricates results: every metric comes from an actual run logged to SQLite, and if the target model is unavailable, the run exits loudly with an error.

## Architecture

```text
faultline/
  config.py                 # Env-driven model names, temperature, seed, timeouts, paths
  adversary/
    templates.py            # Meaning-preserving perturbation templates
    perturb.py              # Applies templates to build minimal pairs
    translate.py            # Optional Tamil/Hindi translation helper
  target/
    client.py               # OpenAI-compatible client logging version, temp, seed, timestamp
  verifier/
    base.py                 # Verdict dataclass (pass / fail / flag)
    arithmetic.py           # sympy + pint deterministic numeric/unit verifier
    code_check.py           # Sandboxed pytest subprocess + bandit security scan
    citation_check.py       # Crossref DOI resolution + rapidfuzz span matching
    reasoning.py            # Secondary model family re-derivation (unconfirmed alone)
    router.py               # Cheapest-first routing & disagreement -> 'flag'
  ledger/
    db.py                   # SQLite schema & queries
    cards.py                # Reproducible failure cards (JSON + Markdown)
  eval/
    dataset.py              # Frozen JSONL loader + SHA-256 hash + dev/heldout split
    metrics.py              # Catch rate, false-positive rate, break rate with n
    run.py                  # End-to-end runner: perturb -> query -> verify -> log -> metrics
  api/
    main.py                 # FastAPI: POST /run, GET /runs/{id}, GET /cards, GET /metrics
  dashboard/
    app.py                  # Streamlit: metrics table, failure cards, live example
  data/
    seed_pairs.jsonl        # 40 frozen minimal pairs (20 arithmetic, 20 unit; 20% heldout)
  tests/
    test_templates.py, test_arithmetic.py, test_ledger.py, test_metrics.py
```

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env

# Edit .env and set TARGET_API_KEY
# (and optionally TARGET_BASE_URL, TARGET_MODEL, SECONDARY_*)
```

No keys are ever hardcoded. Any OpenAI-compatible endpoint works (OpenAI, Groq, Together, OpenRouter, Ollama, etc.).

## Usage

### 1. Run unit tests

```bash
pytest -q
```

### 2. Run end-to-end evaluation against a real LLM

```bash
python -m eval.run --dataset data/seed_pairs.jsonl
```

Run on the held-out split with a single intervention:

```bash
python -m eval.run --dataset data/seed_pairs.jsonl --split heldout --intervention self_check
```

### 3. Start the FastAPI server

```bash
uvicorn api.main:app --reload
```

**Endpoints:**

- `GET /health`
- `POST /run`
- `GET /runs`
- `GET /runs/{run_id}`
- `GET /cards`
- `GET /metrics`

### 4. Launch the Streamlit dashboard

```bash
streamlit run dashboard/app.py
```

## Metrics & Reproducibility

- **Break rate** = `confirmed_breaks / base_correct` (only items the target answered correctly on the base prompt are perturbed).
- **Catch rate** = `planted errors caught / planted errors total`.
- **False-positive rate** = `clean outputs wrongly flagged / clean outputs total`.
- Counts (`n`) are reported next to every percentage, and metrics with `n < 20` are explicitly labeled `insufficient sample`.
- Every run records `model_name`, `model_version`, `temperature`, `seed`, UTC `timestamp`, and the SHA-256 hash of the frozen dataset file.
- Confirmed failure cards are written as both JSON and Markdown under `data/cards/<run_id>/`.