# FAQ QA System · Campus Knowledge Assistant

A lightweight, retrieval-based FAQ question-answering system for campus services.
It runs locally without a GPU and ships with a multi-view web demo, an explainable
Top-3 candidate panel, offline evaluation tooling and PWA support.

## Features

- 375 standard FAQs + 1122 alias questions (1497 retrieval samples)
- Character-level TF-IDF retrieval with FAQ de-duplication and a low-confidence fallback
- Dark-sidebar workspace with 10 entries: **Ask / Knowledge Base / Evaluation / Feedback / About** plus five training pages
- Training platform: dataset split (70/15/15), model config (LR/RF/KNN sweep), live training with a 5-stage stepper (data → TF-IDF → sweep → topic model → save/reload), elapsed timer, timestamped logs, loss curve and stop, model registry (save/load/download/delete/ONNX), inference with Top-3 confidence
- Explainable Top-3 candidates, SSE streaming answers with stop, multi-turn memory
- Lightweight guardrails (privacy, prompt injection, out-of-scope requests)
- Admin page for CSV import, review and audit; optional LLM polish via any OpenAI-compatible API
- 43 unit tests (5 model + 2 training-inference tests skip without scikit-learn), offline leave-one-out evaluation (Top-1 81.17% / Top-3 94.69% / MRR 0.8714)
- Optional local model: 95-class FAQ + 6-class topic classifiers trained with scikit-learn,
deterministic 747/375/375 train/val/test split, and Top-5 rerank fusion (alpha=0.6)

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
data/        FAQ CSV, alias map, evaluation dashboard data, splits/ and models/
src/         loader, retriever, normalizer, guardrails, LLM client, ml reranker, training_platform
web_static/  CSS / JS / PWA manifest and icons
web_demo.py  FastAPI app and page templates
tests/       unittest suite (68 tests)
train.py     local training: split, classifiers, rerank evaluation
tools/       evaluation dashboard builder
docs/        report, defense deck notes, screenshots (including training pages), handover guide
```

## Docs

- [Project report](docs/final-project-report.md)
- [Defense Q&A](docs/defense-qa.md)
- [Handover guide](docs/delivery-handover.md)

## Training platform screens

![Dataset](./docs/train-data.png)

![Training run](./docs/train-done.png)

## License

MIT
