# Professor demonstration guide (approximately 12-15 minutes)

## Preparation

1. Start Ollama with the already-installed qwen2.5:3b and nomic-embed-text models.
2. Close DB Browser transactions after saving/reverting any edits. Keep original databases and CSVs.
3. Run from the project directory:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```

The actual-model evaluation is best run before the presentation, because CPU inference can take several minutes:

```powershell
.\.venv\Scripts\python.exe evaluate_local.py
```

Show [local_evaluation.json](local_evaluation.json) as evidence. Check its `passed` field; do not describe a failing run as passed. Do not import the CSVs again or clear any database for the demonstration. If the workflow is paused, resume it on Monitor. If consent was explicitly revoked, use the intended administrator process rather than treating New Conversation as a consent reset.

## 1. Introduce the design (one minute)

Say: "This is a local academic agent factory. One coordinator uses structured Qwen intent classification and Python rules to select six specialist roles. The roles share verified evidence. Olist is historical, so live stock and delay reasons are unavailable."

Open Build. Show the six specialists and allowed knowledge roles. Explain that policies are fictional. Do not claim that Build trains Qwen or creates arbitrary executable agents.

## 2. Order, delivery and memory (two minutes)

Open Customer chat and choose New Conversation. Use the historical example ID displayed on screen; the normal dataset example is:

```text
Was my order 000e906b789b55f64edcb1f84030f90d late?
```

Expected: delivered December 9, 2017, estimated December 7, two calendar days late. Explain that Python performs the calculation.

Then ask:

```text
How much did I pay?
```

Expected: 33.84 BRL for the same example order. Explain exact-session history, reference resolution and a fresh ownership check.

## 3. Collaboration and policy/action separation (two minutes)

```text
Was my order 000e906b789b55f64edcb1f84030f90d late and what are the refund rules?
```

Expected: dates/delay plus an approved refund-policy citation. No review ticket should be created merely by asking for rules.

```text
Can I get a refund for order 000e906b789b55f64edcb1f84030f90d?
```

Expected: information/review requirements, no submitted refund. Explain that historical records do not establish present-day eligibility.

## 4. Product and general support (one minute)

```text
Which product categories appear in your historical catalog?
```

Expected: historical categories/prices, not a claim of live availability. Then try:

```text
Hello, what can you help me with today?
```

Explain that the generic support summary is controlled text. Other free-form questions can use Qwen and remain subject to model limitations; the evaluation report contains examples to review.

## 5. Successful automatic routing recovery (two minutes)

Expand the examples/recovery panel and enable Simulate temporary routing timeout. Ask the example delivery question with its order ID again.

Expected: a successful answer despite the first injected routing failure. Open Monitor and filter `minor_retry` and `routing_recovered`. Use the shared request ID to show that the retry belongs to the same request. Turn the checkbox off before continuing.

Explain: this simulates a temporary routing failure, not a restarted Ollama service. The automated recovery tests separately demonstrate embedding fallback and return to semantic retrieval. The live evaluation checks actual embeddings after an injected failure.

## 6. Human-in-the-loop and Refund (two minutes)

```text
Please submit a refund for order 000e906b789b55f64edcb1f84030f90d for review.
```

Expected: a pending review ticket, no payment. This example is 33.84 BRL, below the above-50 manager-review threshold.

Open Human handoff. Select the ticket and click **Open conversation**. Read the original chat, then enter this in the Human support reply box:

```text
Reviewed the historical record. This academic demonstration does not issue a payment.
```

Send the reply to resolve the ticket. Return to Customer chat: the human response appears in the original conversation. Use the resolved ticket filter to show its status. Explain duplicate-resolution prevention.

An explicit "Please connect me to a human" also demonstrates escalation without requiring a refund request.

## 7. Fresh conversation without data deletion (one minute)

Note the pending/resolved ticket counts in Monitor. Choose New Conversation, then ask:

```text
How much did I pay?
```

Expected: request for an order ID/verified access, because the previous conversation is no longer active context. Show that previous logs and tickets still exist. The historical records remain unchanged. Old human resolutions are tied to their original conversation and are not injected into the new one.

## 8. Tests and configuration lifecycle (one minute)

Open Test and run the lightweight checks. Explain that the full pytest suite is a separate command and the live report uses actual models.

Open Snapshots. Explain that these are local policy/role configuration versions, not public deployment or source-code checkpoints. Saving a snapshot is optional during the presentation and creates a runtime configuration record.

## Questions the professor may ask

- **Is this six independent models?** No. Six specialist roles/tool paths share Qwen and a coordinator.
- **Why not trust the LLM to issue refunds?** Intent suggestions are not authorization; explicit-request checks and ownership constraints control ticket creation.
- **Where is RAG?** Role-filtered policies are ranked with nomic embeddings and cosine similarity; some simple questions use direct policy lookup.
- **Where is training?** There is no model training or fine-tuning. The project uses inference, retrieval and workflow rules.
- **How is lateness reliable?** Python subtracts calendar dates from the owned historical record.
- **What is automatic recovery?** Bounded routing retries, deterministic routing fallback, lexical embedding fallback and later semantic recovery. Not service restart or database repair.
- **Is customer identity real authentication?** No. The local demonstration uses a fixed historical persona, with ownership filtering in the data tools.
- **What does a test pass prove?** The asserted scenarios passed. It does not establish general language-model factual accuracy, security certification or universal paraphrase support.
- **Does New Conversation erase data?** No. It creates a new context ID; records are retained.
- **Does resolution send money or a message externally?** No. It records a local human response and ticket status.
