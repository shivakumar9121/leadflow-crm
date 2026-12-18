# Leadflow

A sales inbox for a small technology services team. Paste a synthetic Instagram DM or web enquiry, inspect the evidence behind its priority and see exactly what would go out to the prospect.

[Open live dashboard](https://leadflow-shivakumar.streamlit.app/) | [Narrated demo (3:40)](https://raw.githubusercontent.com/shivakumar9121/leadflow-crm/main/Leadflow-Final.mp4) · [Evaluation](results.md) · [Analysis and reflection](analysis.md) · [Scoring](rubric.md) · [Product brief](product.md)

The walkthrough covers Hot (0:13), Warm (1:10), Cold (1:58) and prompt injection (2:37). Expand a record to see its activity history. Review is a separate flag, so the injection case counts toward both Cold and Review.

## Hosted demo

Use hosted.py as the Streamlit Community Cloud entry point. Each session uses a temporary SQLite database and synthetic contact addresses. The narrated demo in the sidebar uses edited screen captures of the deployed dashboard. The hosted version uses offline rules and simulated delivery. Use dashboard.py locally for Ollama.

## Run locally

Use Python 3.11–3.13 in a virtual environment. Run from the repository root.

~~~sh
python -m pip install -r requirements.txt
python -m streamlit run dashboard.py
python -m unittest -v
python evaluate.py
~~~

Select a sidebar example and click **Process enquiry**. Expand a CRM row to inspect history and messages. Switch source with the same email and message to see duplicate suppression. Use a new synthetic email for a fresh run. Review and opt-out are sticky. To try a booking reply, keep the Hot contact and enter a preferred date and time. Sales takes over to confirm it.

**Live qualification** requires a running Ollama service. Pull gemma3:1b with `ollama pull gemma3:1b`, select it in the sidebar and run `python evaluate.py gemma3:1b` to write live.json and live.md. MODEL changes the sidebar model. OLLAMA_HOST accepts a full URL, default http://127.0.0.1:11434. Check the error count before using results. On exhaustion the workflow routes to review. No keys required.

The default rules mode works without network access. The default evaluation also replays two sets of example LLM extractions. See [scope and limitations](analysis.md) before interpreting these numbers. The older walkthrough.mp4 is a rendered walkthrough from demo.py using real workflow outputs. To regenerate on Windows with Arial installed, install Pillow and opencv-python and run `python demo.py`.

## How an event moves

~~~mermaid
flowchart TD
  I[Instagram sender and message] --> N[Normalize contact and event]
  W[Website form] --> N
  N --> D{Known event or matching text?}
  D -->|yes| R[Return existing ID and suppress resend]
  D -->|no| G{Consent and safety checks}
  G -->|stop| O[Opted out]
  G -->|sensitive or injection| H[Sales review]
  G -->|clear| A[Ollama or rules]
  A --> V{Pydantic and source evidence}
  V -->|repair twice| A
  V -->|exhausted| E[Error queue]
  E --> H
  V -->|valid| C[SQLite identity and qualification]
  C --> S[Score and confidence]
  S -->|uncertain or scheduling reply| H
  S -->|Hot| B[Ask for Google Meet preference]
  S -->|Warm| F[Ask up to two questions]
  S -->|Cold| P[Park]
  B --> L[Check cap and simulate delivery]
  F --> L
  L -->|failure| E
  C -->|write retries exhausted| Q[Local failure fingerprint for source replay]
~~~

## Choices and boundaries

Python keeps adapters, policy and evaluation in one process. Pydantic validates both JSON shape and field limits. Ollama keeps synthetic text local. SQLite transactions make contact matching, event receipts and simulated delivery atomic at demo volume. Streamlit provides a review queue without a second service. Real vendor credentials and calendar access are unnecessary for the simulator.

- See sample.py for both payloads and workflow.run for the entry point. Event IDs must be unique within a source. Shared normalized email, phone or handle links contacts. Matching names alone would merge unrelated people. Conflicting known aliases freeze outreach. A person with no shared identifier requires manual reconciliation.
- One immediate reply per qualifying event, at most two per person for the lifetime of the demo. No timer sends reminders. Missing facts stay missing until the lead replies. No outbound message on weak evidence, safety holds or opt-out.
- Records live in crm.db. Audit entries retain source, hashes, output field presence, decision, model, prompt version and action. The CRM holds extracted values. Keep the database private. The failed.jsonl queue contains only event hashes and times. Recover by replaying the original source payload after restoring storage.
- Use synthetic data only. No authentication, GDPR deletion workflow, live DM listener or real calendar booking is included. Run locally.

## AI assistance

OpenAI Codex drafted the architecture, implementation, tests, synthetic cases, example prompt responses, documents and rendered walkthrough, and ran the local checks. Codex also helped script and edit the hosted demo using my recorded narration. The replay comparison shares context with the labels. It needs independent validation before use in a sales workflow.

