# SmartShop - Local Intelligent Multi-Agent Factory

SmartShop is an academic customer-support application running on one computer. It uses local Ollama models, SQLite, the historical Olist dataset, and a Streamlit dashboard. No public deployment or communication channel is required.

## Fresh clone setup

The repository contains source code, tests and documentation. Your databases, dataset CSVs, virtual environment, credentials, backups and generated conversation reports stay local and are excluded by `.gitignore`.

On a new computer with Python 3.12 installed, open PowerShell in the cloned project folder:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-local.txt
```

Install/start Ollama and obtain the `qwen2.5:3b` and `nomic-embed-text` models. Follow [dataset setup](data/README.md) for the historical demo. Without the dataset, local chat can run with the synthetic demo. Automated tests do not require the real dataset or Ollama. Generated evaluation reports are created by the evaluation commands and are not included in Git.

## Run the existing project (Windows PowerShell)

From the SmartShop directory, with Ollama running and `qwen2.5:3b` and `nomic-embed-text` already installed:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```

Open the localhost URL printed by Streamlit. Keep the dashboard on localhost: it is a local administrator/demo interface, not a production customer-login system.

The existing dataset, databases and virtual environment should be reused. Do not rerun the importer for ordinary startup. If setting up another machine, install [local dependencies](requirements-local.txt) into its environment. The full [requirements list](requirements.txt) also contains optional channel dependencies; those are not imported by the local dashboard.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-local.txt
```

The models must already be available locally for offline operation. Model/package installation initially needs a download, but routine chat does not require online services. SQLite is included with Python.

## Verify

```powershell
# Deterministic automated suite; temporary test databases, no model service required
.\.venv\Scripts\python.exe -m pytest -q

# Broader actual-Qwen/embedding evaluation, with fault injection and temporary runtime data
.\.venv\Scripts\python.exe evaluate_local.py

# Original four-question historical smoke test
.\.venv\Scripts\python.exe verify_local.py
```

The broader evaluation writes [local_evaluation.json](local_evaluation.json). It does not create tickets or messages in the working runtime database. Ollama evaluation can take several minutes on CPU. Its new prompts are separate from the original benchmark, but once a discovered defect is fixed they become regression cases, not a blind accuracy benchmark.

## Documentation

- [Complete architecture, implementation and file guide](LOCAL_PROJECT_GUIDE.md)
- [Professor demonstration guide](DEMO_GUIDE.md)
- [Earlier orchestration design and regression notes](ORCHESTRATION_NOTES.md)
- [Original live smoke results](local_verification.json)

## Dashboard

- **Customer chat:** isolated conversation context, historical demo identity and optional one-attempt routing fault simulation.
- **New Conversation:** creates a new conversation ID; saves all previous messages, tickets, logs and business data. Existing opt-out is carried forward.
- **Build:** six specialist descriptions and role-filtered approved policies. Changes affect the working configuration immediately.
- **Test:** lightweight checks and commands for full automated/live verification.
- **Snapshots:** local configuration snapshots, not online deployment or source-code rollback.
- **Monitor:** retry recovery/fallback counts, latency, pending tickets, request/event filtering and JSON export.
- **Human handoff:** local review and resolution tied to the originating conversation.

## Data and boundaries

[olist.db](olist.db) is opened read-only by the runtime. [smartshop_v2.db](smartshop_v2.db) stores policies, conversations, events, tickets and settings. The [CSV directory](data/) remains the original import source. Olist facts are historical; delay reasons, current stock and live shipment location are unknown. Company policies are fictional academic rules, not Olist policies. Refund requests create review tickets only; no payments are executed.

If DB Browser holds an unfinished write transaction, save or revert its changes and close the database. The dashboard shows a retry action for startup locks. Do not delete the database or its journal to fix a lock.

The old [gateway](gateway.py) remains optional and is not started by any local execution command. No channel, tunnel, or online deployment setup is part of this project scope.
