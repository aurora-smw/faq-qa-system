# FAQ QA System · Campus Knowledge Assistant

A lightweight, retrieval-based FAQ question-answering system for campus services.
It runs locally without a GPU and ships with a multi-view web demo, an explainable
Top-3 candidate panel, offline evaluation tooling and PWA support.

## Features

- 95 standard FAQs + 282 alias questions (377 retrieval samples)
- Character-level TF-IDF retrieval with FAQ de-duplication and a low-confidence fallback
- Web demo with five views: **Ask / Knowledge Base / Evaluation / Feedback / About**
- Explainable Top-3 candidates, SSE streaming answers with stop, multi-turn memory
- Lightweight guardrails (privacy, prompt injection, out-of-scope requests)
- Admin page for CSV import, review and audit; optional LLM polish via any OpenAI-compatible API
- 30 unit tests, offline leave-one-out evaluation (Top-1 81.17% / Top-3 94.69% / MRR 0.8714)

## Quick start

```powershell
py -3 -m pip install -r requirements.txt
py -3 web_demo.py
```

Open <http://127.0.0.1:7860/>; the knowledge base is at `#/kb` and the evaluation
page at `#/eval`.

Optional AI polish (off by default):

```powershell
.\configure_ai.ps1
```

## Project layout

```
data/        FAQ CSV, alias map, evaluation dashboard data
src/         loader, retriever, normalizer, guardrails, LLM client
web_static/  CSS / JS / PWA manifest and icons
web_demo.py  FastAPI app and page templates
tests/       unittest suite (30 tests)
tools/       evaluation dashboard builder
docs/        report, defense deck notes, screenshots, handover guide
```

## Docs

- [Project report](docs/final-project-report.md)
- [Defense Q&A](docs/defense-qa.md)
- [Handover guide](docs/delivery-handover.md)

## License

MIT
