<!-- Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved. -->
# Chapter 15 — Security & Governance

> **Build step 15 of 15.** Build a **default-deny governance control plane** that *enforces* what an agent may do: a `PolicyEngine` returns ALLOW / DENY / REQUIRE_APPROVAL (anything unlisted is denied; injection payloads are blocked), and an enforcement point runs a tool only when permitted.

## 1. Learn the theory
Read **Chapter 15** of the book. Every code listing in §15.5 is injected from
[`solution/policy_gate.py`](solution/policy_gate.py).

## 2. What you build
`TOOLS` and the rule builders (`deny_tools`, `deny_if_payload_contains`, `require_approval_tools`,
`allow_tools`) are **given**. In [`starter/policy_gate.py`](starter/policy_gate.py) you implement:
- **`build_policy()`** — a **default-DENY** engine: deny dangerous tools + injection payloads, gate
  sensitive tools behind approval, allow the safe ones, deny everything else.
- **`guarded_call(name, payload, …)`** — the enforcement point: deny → block; approval → run iff
  approved; allow → run.

Difficulty: **medium/hard**. Deterministic and offline.

## 3. Set up the environment
**One command** creates an isolated `.venv` and installs this chapter's dependencies.

Linux / macOS:
```bash
cd learn/ch15-security-and-governance
./setup.sh
```
Windows (PowerShell):
```powershell
cd learn/ch15-security-and-governance
.\setup.ps1
```
<details>
<summary>Prefer to set it up by hand?</summary>

```bash
cd learn/ch15-security-and-governance
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```
</details>

## 4. Do the task
Complete the two **TODO**s in `starter/policy_gate.py`, then run the tests:
```bash
pytest tests        # red until build_policy and guarded_call are done
```
The suite checks dangerous tools are denied, sensitive ones require approval, safe ones are allowed,
**anything unlisted is denied by default**, and that enforcement runs an allowed tool, blocks a denied
one, **blocks an injection payload even for a safe tool**, and runs an approval-gated tool only once
approved.

Run it directly:
```bash
python solution/policy_gate.py
```

## 5. If you get stuck
The complete version is [`solution/policy_gate.py`](solution/policy_gate.py):
```bash
ORK_TARGET=solution pytest tests
```

## 6. Going further
See the book's Exercises 15.6–15.7: add a **redacted audit trail** to every call (medium/hard); add a
**kill switch** that denies everything when tripped, checked before the rules (hard).
