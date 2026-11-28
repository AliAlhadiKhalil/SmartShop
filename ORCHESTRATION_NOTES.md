# SmartShop orchestration changes and defense notes

## Problem and architecture

The existing system has a main coordinator and six role-scoped specialists in `core.py`. Specialists are tool/evidence branches, not six independent model processes. This implementation preserves that architecture, SQLite storage, semantic RAG, dashboard, deployment snapshots, human resolution, ownership checks and Twilio signature checks. No new dependencies are required.

Previously the coordinator requested an array of agent names. Selecting `refund` immediately opened a review ticket, even for an information request. Conversation rows also used `body` where Ollama expects `content`. Unrestricted backward scanning could implicitly select an old order. Service failures automatically opened tickets.

## New decision pipeline

1. Consent, pause, emergency and explicit-human checks still run first. Approved public-policy shortcuts remain available without authentication.
2. `intent.py` requests an object with `mode`, `agents` and `confidence`. The real Ollama call supplies a JSON Schema through its `format` parameter. Application validation independently rejects unknown agents, extra fields, malformed JSON, invalid modes and invalid confidence values.
3. Recognizable domain signals constrain the model proposal. Delivery/date questions select Delivery, payment/status select Order, policy/eligibility select Knowledge, catalog selects Product. Compound requests can select several specialists.
4. `refund_authorized` separately checks the current request for explicit submission wording. Negation, hypothetical wording, information/eligibility questions and quoted examples cannot authorize a refund. Neither model confidence nor conversation history grants permission. Conservative wording checks can reject unusual valid phrasing; the customer can restate an explicit request.
5. Private specialists use the existing ownership-checked lookup. A verified record is reused within the request; each new turn rechecks ownership. Multiple order IDs require clarification rather than silently choosing the last one.
6. Specialists contribute role-filtered evidence to one plan. Delivery plus Knowledge can return actual dates and the approved policy; Delivery plus an explicit Refund request can return a delay calculation and a review-ticket acknowledgment. This is sequential evidence collaboration, not autonomous agent-to-agent negotiation.
7. Historical delivery answers are rendered from Python-computed facts. Other open-ended answers still use the LLM with evidence restrictions. Refund eligibility is informational and requires review, not an automatic entitlement or payment.

## Dates and historical boundaries

`delivery.calendar_delay` parses ISO dates/timestamps, subtracts calendar dates and clamps early delivery to zero days late. Missing or invalid dates yield `None`, never a fabricated delay. Calendar-day subtraction intentionally differs from counting elapsed 24-hour periods or business days. Tests include same-day timestamps, leap day and year boundaries.

`database.owned_order` preserves the read-only query and ownership predicate, then sets `days_late` using this Python function. The original historical dataset is not rewritten. Missing actual delivery dates do not mean an order is currently overdue. Reasons for delays and live stock/shipment data remain unavailable.

## Memory and human resolution

Messages now use a session key suffixed with a hash of the resolved customer identity. This prevents the same session from carrying private model context across a customer switch. The model receives the most recent 12 messages in valid Ollama role/content format. An order is inherited only for reference wording such as “it”, “that”, or “my order”; an explicit new ID takes precedence. Ambiguous prior multiple-order requests trigger clarification. History is bounded, so sufficiently old orders must be supplied again.

Human tickets use the same scoped session key, so the existing resolution screen writes into the correct conversation. The local demo chat displays scoped demo messages. Old unscoped messages and tickets remain in SQLite, but are not injected into new scoped model context; this is an intentional privacy boundary, not a data deletion. The dashboard remains a local demo/admin interface, not production authentication.

## Monitoring and recovery

Per-answer events include a request ID to correlate routing, retry, fallback, retrieval, tool outcomes, specialist completion, collaboration and latency. Valid classifications log the original model proposal and whether guardrails changed it. Confidence is model-reported metadata, not a calibrated authorization score. The existing Monitor page displays these events without a database migration.

Routing receives at most two attempts. On invalid output or transport failure, deterministic intent rules provide a conservative plan. Historical delivery can still complete without a working model. If response generation fails, the customer receives an explicit temporary-unavailability response; an AI outage no longer creates a human ticket. Explicit human requests and emergencies retain their existing handoff behavior. Generic damaged-item information no longer creates a ticket merely because Support was selected; customers can explicitly request a human. Refund tickets remain simulated human review, never payments.

## Verification

Run from the project folder using the preserved virtual environment:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe verify_local.py
```

`routing_cases.py` contains 60 readable benchmark questions covering delivery, orders, policy/eligibility, negation, hypothetical requests, catalog, explicit refund actions, compound requests and unrelated conversation. `test_orchestration.py` deliberately uses a model that incorrectly selects Refund to verify that application controls prevent unintended actions. Additional tests cover invalid schemas, timeouts, calendar arithmetic, customer isolation, order switching and collaboration. Existing core/import tests remain, with the model stub updated to the new schema and the outage expectation changed to no automatic ticket.

The local smoke script uses the real Olist database read-only and an automatically removed temporary runtime database. It calls the actual local Ollama service, checks the reported order and its follow-up, tests refund policy/eligibility, and asserts zero tickets. It writes a reviewable `local_verification.json` report. This small live sample is not a statistical estimate of model routing accuracy; the offline benchmark tests the guarded system with a deliberately wrong classifier.

The real order `000e906b789b55f64edcb1f84030f90d` was delivered December 9, 2017 against a December 7 estimate: two calendar days late. No live Twilio channels were connected or changed.

## Limits to explain in a defense

This is a hybrid coordinator: the LLM proposes structured intent, while deterministic rules protect business actions and factual calculations. It trades some paraphrase flexibility for predictable behavior on the academic benchmark. English lexical coverage is finite. It supports one order per request and sequential specialist cooperation. It does not claim autonomous recovery from database corruption, production identity verification, exactly-once refund submission across separate customer messages, live inventory, or real payments. Existing deployment snapshots cover configuration, not source-code rollback. Larger labeled live-model evaluation and multilingual coverage would be suitable next experiments.

## Additional recovery verification

The suite now includes `test_recovery.py`, which exercises the actual retrieval function under injected timeouts, connection/HTTP failures, malformed payloads, empty/zero/nonfinite vectors and dimension mismatches. Invalid embeddings are rejected before caching. Retrieval falls back lexically and resumes semantic ranking on a subsequent healthy request. A combined routing/embedding outage test verifies bounded retries, customer/session memory isolation, shared verified order evidence, policy collaboration and zero unsolicited tickets.

This verification also found and fixed a public-policy shortcut that skipped the order reference in a compound follow-up such as “Was it late and what are the refund rules?” The full suite passes 118 tests. A separate live local embedding smoke check returned semantic retrieval with the refund document ranked first for a refund-approval question. Outage/recovery transitions are fault-injection tests, not a claim that the real Ollama process was stopped or restarted. Response-generation outages still degrade to an unavailable message; automatic service restart and database repair are outside the current recovery scope.

## Payment follow-up correction

Implicit payment questions such as “how much did I pay” now count as order references and route to Order even when routing falls back after a timeout. They reuse the most recent explicit order in the bounded, customer-scoped history and recheck ownership. A payment-only response is rendered directly from the verified amount/currency, with an explicit unavailable response for a missing amount. Ten regression cases cover phrasing, the simulated timeout, absent context, customer/session isolation and a switch to an unauthorized order. The full suite passes 128 tests.

## Final local-only application

The current scope requires no public deployment or communication channel. The Streamlit dashboard uses an exact conversation/customer history key and provides New Conversation without deleting saved records. Existing opt-out is retained across that reset. Human resolution is validated and saved atomically to the originating conversation. Monitoring adds request/event filtering, JSON export, latency samples and successful-routing-retry counts. The former Deploy page is now explicitly named Snapshots.

See [the complete local guide](LOCAL_PROJECT_GUIDE.md) and [professor demonstration guide](DEMO_GUIDE.md) for the current architecture and execution commands. The automated suite now passes 158 tests. The actual-model evaluation and its recorded results are described in [evaluate_local.py](evaluate_local.py) and [local_evaluation.json](local_evaluation.json). New evaluation cases are separate from the original benchmark, but become regressions once used to discover/fix a failure; they are not a blind accuracy estimate. A live review exposed payment-information paraphrases, a misrouted greeting, and overly broad generated catalog/policy wording. Targeted deterministic handling and assertions cover those cases.
