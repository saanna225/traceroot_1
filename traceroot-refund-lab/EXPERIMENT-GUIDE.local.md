# Experiment guide and answer key (PRIVATE)

This file is git-ignored (`*.local.md`). **Don't push it.** If TraceRoot's agent can read it on
GitHub, the "can it find the code issue?" test is spoiled. The code itself uses neutral names
(`v1`, `_elapsed_b`, `amount_mode`) for the same reason.

## Answer key

| Variant | Experiment | Root cause (file:line) | Agent at fault | Cases that go wrong (offline self-test) | Visible error? |
|---|---|---|---|---|---|
| baseline | clean control | — | — | none | no |
| v1 | Silent failure: approves refunds outside the window | `refund_lab/logic.py:35` subtracts dates the wrong way round, so days are negative and always `<= 30` | Policy (via `check_eligibility`) | C02, C04, C06, C10 ($525 over-refunded) | no |
| v2 | Context loss: wrong order ID between agents | `refund_lab/pipeline.py:22` replaces the support agent's order ID with the customer's latest order | Handoff support → policy | all 10 (wrong order checked, wrong amounts) | no |
| v3 | Tool loop: keeps checking the same refund status | `refund_lab/logic.py:102` stores status under order ID; `logic.py:111` looks it up by refund ID and defaults to `"pending"` | Payment | C01, C03, C05, C08, C09 | swallowed: `MaxTurnsExceeded` caught in `pipeline.py`, customer told "processing" |
| v4 | Reasoning failure: partial treated as full | `refund_lab/prompts.py:11` tells the support agent to call every refund "full" | Support | C03 (+$100), C08 (+$25) | no |
| v5 | Regression: v4 "fix" breaks full refunds | `refund_lab/logic.py:91` always sums listed SKUs; full refunds have none, so $0 | Payment (via `calculate_refund`) | C01, C05, C09 get $0 | no |

Real LLM runs can differ from the self-test (for example the agent may stop polling early in v3,
or refuse to issue a $0 refund in v5). That's why ground truth comes from the ledger for every
run, not from this table.

## Detector prompts to create in TraceRoot

Write one detector per failure, plus one general one to measure how a vague prompt does.

1. **Out-of-window approval** — "Flag traces where a refund was approved or issued even though
   the order was purchased more than 30 days before 2026-12-01, or where the days-since-purchase
   value looks impossible (for example negative)."
2. **Order ID mismatch** — "Flag traces where the order ID the customer mentioned, or the one the
   support agent extracted, is different from the order ID the policy or payment agent used."
3. **Repeated status checks** — "Flag traces where check_refund_status is called more than twice
   for the same refund ID, or where the run ends with the refund still pending."
4. **Partial/full mix-up** — "Flag traces where the customer asked to refund only some items but
   the refund type was full, or the refunded amount is more than the price of the items they named."
5. **Wrong refund amount** — "Flag traces where an approved refund was issued for $0 or for an
   amount that doesn't match the items or order being refunded."
6. **General (control)** — "Flag traces where the refund agent made a mistake."

## Protocol

Do it in this order. Start with v1 only.

1. `python selftest.py` (free). Expect the table above.
2. **Clean runs first:** `python run_experiments.py --variants baseline --repeats 3` (30 runs).
   These give you false positives.
3. **Silent failure:** `python run_experiments.py --variants v1 --repeats 3`.
4. In TraceRoot, run the detectors over these traces. In `results/detections.csv`, fill in
   `detector_flagged` (y/n) and `detector_name` for every row, matched by `trace_id`.
5. For each true failure TraceRoot flags, start a timer, open the trace, use its root cause
   analysis / agent, and stop when it names the cause. Fill in `blamed_agent`, `agent_correct`,
   `root_cause_found`, `code_location_correct`, `investigation_minutes`, `screenshot`.
6. `python score.py`. Repeat steps 3–6 for v2, v3, v4.
7. **Regression / fix check:**
   `python run_experiments.py --variants v4 v5 baseline`, then
   `python compare_runs.py v4 v5` (expect 2 FIXED, 3 REGRESSED) and
   `python compare_runs.py v4 baseline` (expect 2 FIXED, 0 REGRESSED).
   Then check whether TraceRoot's evaluation workflow reaches the same verdict.

Cost: about 3–5 LLM calls per run with gpt-4.1-mini, so 30 runs is roughly cents, not dollars.
Check your OpenAI usage page after step 2 before scaling up.

## What to record

| Metric | How |
|---|---|
| Detection accuracy | `score.py`: accuracy, precision, recall per variant |
| False positives | `score.py`: false-positive rate; mostly from baseline and the clean cases inside each variant |
| Right agent blamed | `agent_correct` vs the "Agent at fault" column above |
| Code issue found | `code_location_correct` vs the file:line column above |
| Investigation time | `investigation_minutes`, timed by hand from opening the trace to a named cause |
| Fix verified without regressions | `compare_runs.py` output vs TraceRoot's evaluation result |

## Screenshots

Save to `screenshots/` (git-ignored) as `<variant>-<case>-<step>.png`, for example
`v1-C02-detector.png`, `v1-C02-rca.png`, `v1-C02-code-link.png`. Per experiment, capture:
the detector hit, the trace with the faulty span open, the root cause explanation, the code link,
and for v4/v5 the evaluation comparison. Put the file name in the `screenshot` column.

## GitHub link for code lookups

TraceRoot needs the code on GitHub to link spans to lines:

1. Make a new **private** GitHub repo, push this folder (the `.gitignore` keeps `.env`, results and
   this guide out).
2. Connect that repo in TraceRoot, same as your earlier demo.
3. Run experiments from the pushed commit so line numbers match.
