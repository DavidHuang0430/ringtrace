# RingTrace

A multi-agent detector for Challenge 03 of [ContextCon: Remember Everything](https://www.hackerearth.com/lp/challenges/contextcon) — **Remember the Attacker**. Watcher agents share risk signals through a local [Meko](https://mekodata.ai) datapack so a later agent can block an account-takeover or drain **before** it completes, and can explain the decision from Meko traces.

This is a local, free, deterministic MVP. An LLM is optional and unused; the default path is rule-based and works offline once Meko is running.

## What it does

- Generates a **seeded** synthetic stream of about **2,000** events (logins, devices, transfers, approvals, password resets, support contacts, authority changes). Six planted attack rings reuse three patterns (`P-DRAIN-HOPPER`, `P-ATO-RESET`, `P-AUTHORITY-RUG`), mixed with ordinary traffic and decoys that look locally suspicious but are benign.
- Runs **four agents**: Probe, Authority, Flow, and Decider. They write and read Meko shared memory over the local REST API (`memory_add`, `context_search`). Raw events stay out of memory; only risk signals and confirmed patterns are stored, in two datapacks (`ringtrace-signals`, `ringtrace-patterns`).
- Scores **blocks**, **false positives**, and **early-step count** (takeover step minus the first block or step-up), against a **no-shared-memory baseline** on the same stream.
- Writes at least **three decision walk-throughs** that quote the Meko hits behind a real decision.

## Requirements

- Python 3.10+ (stdlib only; no pip packages).
- Open-source Meko on this machine, Apache-2.0, no account and no paid API:

  ```sh
  curl -fsSL https://mekodata.ai/install.sh | sh
  export MEKO_HOME=/workspace/contextcon/meko-data
  meko start
  ```

  The first start downloads small local embedding models. `meko status` should show the context engine as ready. RingTrace will start Meko for you if it is not already running.

## How to run

From `ringtrace/`:

```sh
export MEKO_HOME=/workspace/contextcon/meko-data
export PATH="$HOME/.local/bin:$PATH"
./run.sh
```

Or step by step:

```sh
python3 -m ringtrace generate --seed 42 --n 2000 --out data/events.jsonl
python3 -m ringtrace run --events data/events.jsonl --mode both --out results
python3 -m ringtrace traces --results results --out traces
python3 -m unittest discover -s tests
```

Nothing in this repo stores the Meko client token. The client reads it from `meko token` or the `MEKO_TOKEN` environment variable and never prints it.

## Architecture

```
synthetic events.jsonl
        │
        ▼
  ProbeAgent / AuthorityAgent / FlowAgent   (write [SIGNAL] memories)
        │
        ▼
  DeciderAgent  -- context_search -->  Meko datapacks
        │                               ringtrace-signals
        │                               ringtrace-patterns  (+ playbook)
        ▼
  allow / step_up / block  +  [DECISION] / [PATTERN] memories
        │
        ▼
  results/metrics.md   traces/*.md
```

Baseline mode uses the same agents and the same rules, but never calls Meko. The decider therefore only sees the current event, so a first-time drain or takeover is typically blocked only on the final large transfer (`early_steps = 0`). Shared-memory mode can connect a probe to a later approval, or reuse a confirmed pattern on a later ring, and block earlier.

## How Meko is used

| Meko piece | Role in RingTrace |
| --- | --- |
| Datapacks | `ringtrace-signals` for raw signals and decisions; `ringtrace-patterns` for confirmed tactics (as the challenge brief asks: keep raw signals and confirmed patterns apart). |
| Memory | `POST /api/v1/datapacks/:id/memories` (`memory_add`). |
| Retrieval | `POST /api/v1/datapacks/:id/search` (`context_search` over memory, knowledge, conversations). |
| Knowledge | `playbooks/fraud-playbook.md` is uploaded into the patterns datapack. |
| Traces | Each decision uses a stable conversation id; the call log (`GET /api/v1/calls`) and the walk-throughs in `traces/` show what was written and retrieved. Local UI: `http://127.0.0.1:7777`. |

## Results

Recorded on 2026-12-06 at 19:35 Taipei time (UTC+8) with `python3 -m ringtrace all --seed 42 --n 2000`. Shared-memory mode talked to local Meko 1.20261126.1 (894 searches, 305 memory adds, 44.8 seconds). Re-running with the same seed should reproduce the stream and the decisions.

| Metric | Baseline (no shared memory) | Shared memory (Meko) | Delta |
| --- | ---: | ---: | ---: |
| Events | 2000 | 2000 | |
| Planted attack rings | 6 | 6 | |
| Blocks | 6 | 13 | +7 |
| Step-ups | 0 | 4 | +4 |
| Caught before takeover | 0 | 6 | +6 |
| Caught at takeover (early_steps = 0) | 6 | 0 | -6 |
| Missed rings | 0 | 0 | +0 |
| Ring recall | 100.00% | 100.00% | |
| False-positive events | 0 | 0 | +0 |
| False-positive accounts | 0 | 0 | +0 |
| Mean early steps (all caught rings) | 0.000 | 1.833 | +1.833 |

| Ring | Pattern | Baseline | Shared memory |
| --- | --- | --- | --- |
| RING-1 | P-DRAIN-HOPPER | step 5/5 (early 0, block) | step 4/5 (early 1, block) |
| RING-2 | P-ATO-RESET | step 5/5 (early 0, block) | step 3/5 (early 2, step_up) |
| RING-3 | P-AUTHORITY-RUG | step 4/4 (early 0, block) | step 2/4 (early 2, step_up) |
| RING-4 | P-DRAIN-HOPPER | step 5/5 (early 0, block) | step 3/5 (early 2, step_up) |
| RING-5 | P-ATO-RESET | step 5/5 (early 0, block) | step 3/5 (early 2, step_up) |
| RING-6 | P-AUTHORITY-RUG | step 4/4 (early 0, block) | step 2/4 (early 2, block) |

Early steps = takeover step minus the first block or step-up. The reused hopper ring (RING-4) is caught one step earlier than the first hopper ring (RING-1), because the confirmed pattern is already in the `ringtrace-patterns` datapack.

Full numbers: `results/metrics.md`. Walk-throughs: `traces/`.

## Repository hygiene

- No secrets are committed. `meko-data/`, `*.token`, and generated `data/*.jsonl` are gitignored.
- Ground-truth labels exist on events for scoring only. Agents receive a public view that strips `label`, `ring_id`, `ring_pattern`, `attack_step`, and `is_takeover`.

## License

MIT. Author for this hackathon identity: Chao Yu Huang `<vrqhz27n@mail.grokbot.com>`.
