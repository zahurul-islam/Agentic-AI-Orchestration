<!-- Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved. -->
# Chapter 12 — Memory & Context Engineering

> **Build step 12 of 15.** Build **RAG + context engineering**: index a corpus, retrieve the relevant chunks, **pack them into a token budget**, then answer grounded. The packing step — keep the most relevant chunks until the budget is spent — is the engineering the chapter is named for.

## 1. Learn the theory
Read **Chapter 12** of the book. Every code listing in §12.5 is injected from
[`solution/rag_pipeline.py`](solution/rag_pipeline.py).

## 2. What you build
The `RAGRetriever`, `grounded_answer`, and `count_tokens` are **given**. In
[`starter/rag_pipeline.py`](starter/rag_pipeline.py) you implement:
- **`build_retriever(docs)`** — embed and index the corpus into a `RAGRetriever`.
- **`pack_context(chunks, token_budget)`** — keep top chunks until the budget is spent; report drops.
- **`answer(query, …)`** — retrieve top-k, pack to budget, ground the answer.

Difficulty: **medium/hard**. Deterministic and offline.

## 3. Set up the environment
**One command** creates an isolated `.venv` and installs this chapter's dependencies.

Linux / macOS:
```bash
cd learn/ch12-memory-context-engineering
./setup.sh
```
Windows (PowerShell):
```powershell
cd learn/ch12-memory-context-engineering
.\setup.ps1
```
<details>
<summary>Prefer to set it up by hand?</summary>

```bash
cd learn/ch12-memory-context-engineering
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```
</details>

## 4. Do the task
Complete the three **TODO**s in `starter/rag_pipeline.py`, then run the tests:
```bash
pytest tests        # red until build_retriever, pack_context, and answer are done
```
The suite checks the relevant document is retrieved, a grounded answer is produced, and the budget
packer behaves: everything fits under a generous budget, lower-scored chunks drop under a tight one,
and the top chunk is always kept.

Run it directly:
```bash
python solution/rag_pipeline.py "how does retrieval reduce hallucination?"
```

## 5. If you get stuck
The complete version is [`solution/rag_pipeline.py`](solution/rag_pipeline.py):
```bash
ORK_TARGET=solution pytest tests
```

## 6. Going further
See the book's Exercises 12.7–12.8: assemble context from **working memory + retrieved chunks** by
priority (medium/hard); make packing **value-per-token** aware, knapsack-style (hard).
