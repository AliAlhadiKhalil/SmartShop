# Local final validation

## Results

- Full automated suite: **158 passed** (`python -m pytest -q`).
- Actual local models: **18/18 additional specialist questions passed** (three per specialist).
- Actual chat model: **qwen2.5:3b**.
- Actual embedding model: **nomic-embed-text**.
- End-to-end checks below: all passed.
- Historical database inspected read-only: **99,441 orders**; nine original CSVs and the existing virtual environment remain present.

- all six specialists cases: PASS
- memory payment: PASS
- new context requires order: PASS
- ownership denied: PASS
- collaboration: PASS
- temporary routing recovered: PASS
- embedding failure fallback: PASS
- actual semantic recovery: PASS
- human resolution: PASS
- no resolution in new chat: PASS

## What was verified

Automated tests exercise all six dashboard pages, New Conversation without deletion, context isolation and retained consent, ownership, policy permissions, calendar arithmetic, explicit action authorization, atomic/nonduplicate human resolution, monitoring filters, invalid embeddings, retry/fallback paths and database lock recovery. The live evaluator uses actual Ollama classification and semantic retrieval, with temporary runtime storage. No working chat history or tickets are created by evaluation. No external channel or online deployment was configured.

[Detailed live evidence](local_evaluation.json) includes questions, answers, routes, ticket deltas, elapsed time and diagnostic events. [Evaluation code](evaluate_local.py) and [cases](evaluation_cases.py) make the run reproducible. [Professor guide](DEMO_GUIDE.md) describes a presentation sequence.

## Findings and fixes during validation

1. A payment-information paraphrase routed correctly but Qwen incorrectly said the amount was unavailable. Recognized payment-information/details questions now format the verified amount directly.
2. A general greeting could be routed to a private lookup. Recognized general-help requests now constrain the route to Support.
3. Generated warranty, catalog and general-support answers could expand policy scope or confuse returns and refunds. Supported simple cases now use approved text, exact catalog values or a factual capability summary.

## Interpretation and limitations

These are workflow/regression results, not an unbiased model accuracy estimate. New prompts were separate from the original 60-question benchmark, but any prompt used to discover and fix an issue is no longer unseen afterward. Assertions check routes, ticket side effects, deterministic facts and the specified workflows; they do not certify every possible free-form answer. The live failure checks inject temporary failures and verify fallback/return to healthy calls; they do not restart Ollama or simulate all machine failures. The system is a local demo with a fixed historical persona, not production authentication. Model-dependent answers can still be wrong, the policy corpus is small, and role collaboration is sequential within one coordinator.
