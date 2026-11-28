# SmartShop: complete local implementation guide

## 1. What the system is

SmartShop demonstrates a support-agent lifecycle on one Windows computer: configure specialist roles and approved policies, test them, save local configurations, handle messages, monitor runtime events, recover from selected failures, and involve a human. The main coordinator selects among Order, Delivery, Refund, Product, Knowledge and Support.

The specialists are sequential Python tool/evidence branches inside one coordinator. They share Qwen rather than running six separate model processes. This is a lightweight, hybrid multi-agent implementation, with explicit responsibilities and role-scoped knowledge. It is not autonomous inter-agent negotiation.

```mermaid
flowchart TD
 UI[Local Streamlit dashboard] --> Core[Coordinator: core.py]
 Core --> Intent[Structured Qwen intent + deterministic constraints]
 Intent --> Agents[Order / Delivery / Refund / Product / Knowledge / Support]
 Agents --> SQL[Ownership-checked read-only Olist queries]
 Agents --> RAG[Role filter + semantic policy retrieval]
 SQL --> Reply[Python factual answer or Qwen with evidence]
 RAG --> Reply
 Agents --> Human[Authorized local human-review ticket]
 Reply --> Runtime[Save messages and monitoring events]
 Human --> Runtime
 Runtime --> UI
```

## 2. File-by-file map

| File/folder | Purpose |
|---|---|
| [app.py](app.py) | Streamlit pages, session IDs, New Conversation, monitoring filters and human-resolution interface |
| [core.py](core.py) | Initialization, scoped history, coordinator, LLM requests, tool dispatch, ownership delegation, tickets, configuration snapshots |
| [intent.py](intent.py) | JSON schema/validation, agent planning, order-reference recognition, independent refund authorization, deterministic fallback |
| [database.py](database.py) | Read-only Olist SQL access, customer ownership predicate, payment aggregation, historical catalog and reviews |
| [delivery.py](delivery.py) | Calendar-date arithmetic and factual delivery response formatting |
| [knowledge.py](knowledge.py) | Embedding validation/cache, cosine ranking, lexical fallback |
| [monitoring.py](monitoring.py) | Read-only metrics, legacy/new event decoding, recent event list and response latency sample |
| [import_data.py](import_data.py) | Nine-CSV import with indexes and a temporary database before replacing the target; only needed for initial import/rebuild |
| [routing_cases.py](routing_cases.py) | Original 60-question routing benchmark |
| [evaluation_cases.py](evaluation_cases.py) | 18 additional questions: three per specialist, separate from the original benchmark |
| [evaluate_local.py](evaluate_local.py) | Actual-model evaluation, workflow checks, injected failures, temporary runtime DB and JSON report |
| [verify_local.py](verify_local.py) | Original small actual-model smoke test |
| [test_core.py](test_core.py) | Basic behavior, ownership, opt-out, pause, snapshots and handoff |
| [test_olist.py](test_olist.py) | CSV import and owned lookup with tiny temporary dataset |
| [test_orchestration.py](test_orchestration.py) | Benchmark, incorrect-model guardrails, arithmetic, memory, collaboration and payment follow-ups |
| [test_recovery.py](test_recovery.py) | Embedding faults, recovery, malformed data and combined routing/retrieval outage |
| [test_database_lock.py](test_database_lock.py) | Transactions, connection closure and Streamlit startup lock/retry |
| [test_local_app.py](test_local_app.py) | Additional questions, all dashboard pages, reset preservation/isolation, human resolution and monitoring |
| [requirements-local.txt](requirements-local.txt) | Packages needed for the local application and tests |
| [requirements.txt](requirements.txt) | Original full package list, including optional integration packages |
| [gateway.py](gateway.py) | Legacy optional integration entry point; never required or started locally |
| [data/](data/) | Original nine Olist CSVs |
| [olist.db](olist.db) | Historical business records, accessed read-only at runtime |
| [smartshop_v2.db](smartshop_v2.db) | Runtime policy/configuration, conversations, logs and review tickets |
| [knowledge_base/README.md](knowledge_base/README.md) | Explanation of the knowledge source; this folder is not automatically ingested |
| [local_evaluation.json](local_evaluation.json) | Latest broader evaluation results and diagnostic events |
| [local_verification.json](local_verification.json) | Previously saved original smoke-test results |
| [ORCHESTRATION_NOTES.md](ORCHESTRATION_NOTES.md) | Earlier design decisions and incremental regression history |
| [DEMO_GUIDE.md](DEMO_GUIDE.md) | Presentation sequence and expected results |
| [restore_backups/](restore_backups/) | Source backups from the user-requested restoration; not loaded by the application |
| [.venv/](.venv/) | Preserved project Python environment |
| [__pycache__/](__pycache__/) and [.pytest_cache/](.pytest_cache/) | Generated caches; not business records |

## 3. Storage and trust boundaries

Olist tables are `orders`, `customers`, `items`, `payments`, `products`, `reviews`, `sellers`, `geolocation` and `categories`. The imported columns are text; queries cast payment values and Python parses dates. Not all imported data is used in chat.

The runtime tables used by the current application are:

- `messages`: session, role and body.
- `logs`: timestamp, channel, event and detail.
- `tickets`: original scoped session, reason, context, status and human reply.
- `knowledge`: source ID, allowed roles and approved text.
- `agents`: six role descriptions.
- `settings`: workflow pause, consent flags and active snapshot number.
- `releases`: saved knowledge/agent configurations.
- `orders` and `products`: synthetic fallback examples, not the Olist dataset.
- `incoming`: unused by local chat; retained for the optional gateway.

Unused account/channel tables from an earlier restored version may remain. They are intentionally not deleted. The local app does not use those later customer-login features.

The demo identity is chosen from a historical customer with a late delivered order. Private lookups require both order ID and customer_unique_id through parameterized SQL. A public policy lookup does not require private order access. The demo interface is local administration, not production authentication. Do not expose it to an untrusted network.

All runtime connections commit on success, roll back on exceptions and close explicitly. Historical connections are read-only and close after each query. Initialization adds missing default records with INSERT OR IGNORE; deleting default seed records does not permanently disable them.

## 4. Request lifecycle

1. Initialize the runtime tables and resolve the trusted demo customer.
2. Load the most recent 12 messages for the conversation/customer key.
3. Handle empty input, opt-out, pause, emergency or explicit human escalation.
4. Use direct approved-policy shortcuts when appropriate; otherwise ask Qwen for structured intent.
5. Validate the JSON object and constrain it with deterministic routing/action rules.
6. Extract an explicit order ID, or resolve a recognized reference from recent user messages. Multiple order IDs require clarification.
7. Execute selected specialists sequentially. Private tools verify ownership; within the request they reuse the verified record.
8. Retrieve only policies allowed for that specialist and collect tool evidence.
9. Create a refund-review ticket only when the current request explicitly authorizes it and ownership has been verified.
10. Render delivery/payment facts in Python, or ask Qwen to answer from the supplied evidence.
11. Save both messages and record diagnostic/timing events.

The structured intent contains mode (`information`, `action` or `clarify`), a list of agent names and confidence. Unknown fields, invalid types, invalid agent names and invalid confidence are rejected. Model confidence is self-reported, not a calibrated correctness probability and never permission to act. Recognized domain signals can override the model proposal, and this override is logged.

## 5. Specialist behavior

| Specialist | Tools/evidence | Limits |
|---|---|---|
| Order | Owned status/dates and sum of recorded payments | No arbitrary customer records; no live payment processing |
| Delivery | Owned actual/estimated dates and Python subtraction | No invented delay reasons or live tracking |
| Refund | Owned order plus explicit action authorization; review ticket | No payment execution; above-50 rule labels manager review, not a separate approval engine |
| Product | Historical top categories, item counts and min/max prices | No current stock; catalog SQL currently returns top categories rather than query-filtered search |
| Knowledge | Approved role-filtered policy sources | Small fictional policy corpus; not Olist legal policy |
| Support | General evidence-grounded response and optional owned reviews; explicit human handoff path | No autonomous complaint resolution or external messaging |

Collaboration means multiple specialists contributing evidence to one request. For delivery plus refund-policy requests, the response combines computed dates with approved rules. It is not parallel agent execution. Broad compound requests outside the supported response paths may still be incomplete; the tested scenarios do not establish universal coverage.

## 6. Memory and New Conversation

Each Streamlit browser session starts with a random conversation ID. The storage key appends a hash of the resolved customer identity. Only exact matching conversation/customer messages enter the model history; the UI also reads that exact key, replacing the earlier broad demo-history query.

New Conversation changes only the active conversation ID. It does not delete history, logs, tickets, business records or policies. The next implicit payment question needs an order ID again. A previous explicit opt-out is copied to the new conversation so reset cannot silently revoke consent. A pause is global and stays in effect.

Human resolutions remain attached to the ticket's original conversation. A new conversation intentionally does not receive an old ticket's response. Old messages remain in SQLite; the Saved conversations selector reopens earlier conversations for the current demo owner. Evaluation transcripts are available read-only on the Test page and do not enter chat memory. A browser session reset may also create fresh active context. The owner hash scopes keys; it is not encryption.

## 7. Reliable factual answers

Delivery uses max(0, actual.date() - estimated.date()). Missing/invalid dates return unavailable. Calculations are calendar days, not business days or elapsed 24-hour intervals. The example order 000e906b789b55f64edcb1f84030f90d was delivered on December 9, 2017 against December 7: two days late.

Recognized payment questions, including payment information/details, use the verified amount and currency directly. The example payment is 33.84 BRL. An absent amount is reported unavailable. Recognized simple policy, catalog and general-support questions also use controlled text or verified query results. Other free-form answers use Qwen and therefore remain subject to model factual errors despite evidence instructions. Qwen remains the structured intent model in the normal routing path, even when Python formats the final answer.

## 8. Semantic RAG

Role filtering occurs before ranking. `nomic-embed-text` generates query/document vectors. Python validates nonempty finite numeric values, nonzero magnitude and matching dimensions, then computes cosine similarity. Up to three documents are returned. Successful vectors are cached in memory (512 entries); no vector database or model training is involved.

When embeddings fail, lexical ranking uses shared-word counts. Invalid vectors are not cached. A subsequent healthy request can use semantic retrieval again. There is no minimum relevance threshold, so weakly related documents can still rank. Some explicit policy questions bypass embeddings. Neither all responses nor all policy answers are LLM-generated.

## 9. Recovery and monitoring

Routing allows two attempts total. The simulated timeout checkbox fails the first attempt. A successful second attempt emits `routing_recovered`. Exhausted routing attempts emit `routing_fallback` and use conservative Python rules. Open-ended answer-generation failure returns an unavailable message without unsolicited tickets. Historical deterministic answers can still complete when routing falls back.

Embedding recovery is lexical fallback followed by semantic ranking on later successful requests. Database locks at startup show instructions and a retry button; this is user-assisted recovery. The system does not automatically restart Ollama, repair a corrupted database or guarantee recovery from every mid-request database failure.

Monitor reports all-time event counts, successful retries, routing fallbacks and pending tickets. Mean latency uses the latest 100 valid saved latency events. The table and JSON download are limited to the latest 500 events, with event and request-ID filters. A major_failure event can describe a routing attempt that was subsequently handled by fallback, so it is not a count of failed customer outcomes. Most coordinator events have request IDs; older/simple handoff or ticket-resolution events may not.

## 10. Human review and local snapshots

Explicit human requests and emergencies retain their handoff behavior. Authorized refund requests create pending tickets with relevant verified context. The human queue filters pending/resolved/all tickets. Each ticket offers Open conversation: a local operator view reads the ticket's exact original message history and lets the operator reply as Human support. Sending the reply resolves the ticket; resolved conversations remain readable. This view does not change the active customer-chat identity or mix customer histories. Resolution validates nonempty text, rejects missing/already resolved tickets, and atomically updates status, appends the reply to the originating conversation, and logs the resolution. Repeated resolution is rejected to avoid duplicate messages. No payment or external message is sent.

Snapshots save approved knowledge and agent descriptions only after lightweight checks. Saving Build policy text affects the working configuration immediately; snapshots are not a staging/production boundary. Rollback does not restore code, databases or chat history. The executable agent vocabulary remains defined in Python.

## 11. Execution and evaluation

See [README](README.md) for exact commands. Run the dashboard bound to 127.0.0.1 with the existing virtual environment. Local dependencies are requests, Streamlit and pytest; SQLite is standard-library functionality. Ollama serves Qwen and embeddings on localhost:11434 by default. Existing optional environment overrides are OLLAMA_URL, OLLAMA_MODEL, EMBED_MODEL, SMARTSHOP_DB and OLIST_DB. Keep OLLAMA_URL local for this project.

The pytest suite uses temporary databases and mocked services for repeatable checks. The broader real-model evaluator uses the actual read-only Olist records and real chat/embedding requests, but writes conversations/tickets only to a temporary database. It tests 18 additional questions plus memory, ownership, fresh context, collaboration, retry recovery, embedding fallback/recovery and human resolution. It records responses and routes, and checks deterministic date/payment facts. Product/support prose still requires human inspection; passing routes is not proof of every sentence's truth.

The live evaluation exposed a payment paraphrase that selected Order but generated an incorrect unavailable answer. Payment information/details were moved to the deterministic payment response and covered by a regression assertion. The same live review identified a greeting incorrectly routed to private order tools and overly broad warranty/catalog wording. Recognized general-help requests now constrain routing to Support, simple policy answers use approved text, and single-specialist historical catalog responses format the queried values directly, and recognized general-support questions receive a factual capability summary. These new cases are consequently an engineering evaluation, not an unbiased held-out accuracy claim. Fault injection does not stop/restart the real Ollama process.

No optional gateway, tunnel, public channel, voice service or online deployment is configured, started or required by this workflow.
