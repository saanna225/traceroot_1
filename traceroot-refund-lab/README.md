# Refund agent lab

A small customer-support refund service built from three agents (OpenAI Agents SDK),
traced with TraceRoot. All payments are mock: `issue_refund` writes to an in-memory ledger.

```
customer message
  -> Support agent   (tool: list_customer_orders)            -> RefundRequest
  -> handoff_to_policy()                                     -> order ID, type, SKUs
  -> Policy agent    (tool: check_eligibility)               -> approve / deny
  -> Payment agent   (tools: calculate_refund, issue_refund, check_refund_status)  [MOCK]
```

Refund policy: 30 days from purchase (as of 2026-12-01), final-sale items are not refundable,
partial refunds pay only the listed items.

## Setup

```powershell
pip install -r requirements.txt
copy .env.example .env      # then fill in the keys
python selftest.py          # offline, no keys, no cost
```

## Run

```powershell
python run_experiments.py --variants baseline
python run_experiments.py --variants baseline v1 --repeats 3
python run_experiments.py --variants v4 --cases C03 C08
```

`LAB_VARIANT` / `--variants` picks a build of the service: `baseline`, `v1` … `v5`.

Output in `results/`:

- `runs.csv` — every run with its trace ID and the ground truth (what the mock ledger actually did
  compared with the expected answer in `data/cases.json`).
- `detections.csv` — the same runs with empty columns to fill in from TraceRoot.

## Score

```powershell
python score.py                 # detection accuracy, precision, recall, false-positive rate
python compare_runs.py v4 v5    # per-case before/after: FIXED / REGRESSED
```

## Files

| Path | What it is |
|---|---|
| `refund_lab/agents_setup.py` | The three agents, their tools and output types |
| `refund_lab/prompts.py` | Agent instructions |
| `refund_lab/logic.py` | Tool logic (eligibility, amount, mock payment) |
| `refund_lab/pipeline.py` | Runs one request through the three agents |
| `refund_lab/grading.py` | Ground truth check |
| `data/orders.json`, `data/cases.json` | Mock orders and 10 test cases with expected answers |
