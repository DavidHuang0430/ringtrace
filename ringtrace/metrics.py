"""Score a run against ground-truth rings."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any


def score(decisions: list[dict]) -> dict[str, Any]:
    by_ring: dict[str, list[dict]] = defaultdict(list)
    for row in decisions:
        if row.get("ring_id"):
            by_ring[row["ring_id"]].append(row)

    rings: list[dict[str, Any]] = []
    caught_before = 0
    caught_at = 0
    missed = 0
    early_values: list[int] = []

    for ring_id, rows in sorted(by_ring.items()):
        rows = sorted(rows, key=lambda r: r.get("attack_step") or 0)
        takeover = next((r for r in rows if r.get("is_takeover")), rows[-1])
        first = next((r for r in rows if r["action"] in {"block", "step_up"}), None)
        steps_in = takeover.get("steps_in_ring") or len(rows)
        takeover_step = takeover.get("attack_step") or steps_in
        if first is None:
            status = "missed"
            missed += 1
            early = None
            first_step = None
            first_action = None
        else:
            first_step = first.get("attack_step")
            first_action = first["action"]
            early = max(0, int(takeover_step) - int(first_step))
            if first.get("is_takeover"):
                status = "caught_at_takeover"
                caught_at += 1
            else:
                status = "caught_before_takeover"
                caught_before += 1
            early_values.append(early)
        rings.append(
            {
                "ring_id": ring_id,
                "pattern": rows[0].get("ring_pattern"),
                "steps_in_ring": steps_in,
                "takeover_step": takeover_step,
                "first_action": first_action,
                "first_action_step": first_step,
                "early_steps": early,
                "status": status,
                "account": rows[0].get("account"),
                "reasons": (first or {}).get("reasons") or [],
                "event_id": (first or takeover).get("event_id"),
            }
        )

    fp_events = [
        r
        for r in decisions
        if r.get("label") == "benign" and r["action"] in {"block", "step_up"}
    ]
    fp_accounts = sorted({r["account"] for r in fp_events})
    n_attack_events = sum(1 for r in decisions if r.get("label") == "attack")
    n_benign = sum(1 for r in decisions if r.get("label") == "benign")
    tp_events = sum(
        1 for r in decisions if r.get("label") == "attack" and r["action"] in {"block", "step_up"}
    )
    blocks = sum(1 for r in decisions if r["action"] == "block")
    step_ups = sum(1 for r in decisions if r["action"] == "step_up")

    planted = len(by_ring)
    detected = caught_before + caught_at
    precision_events = (tp_events / (tp_events + len(fp_events))) if (tp_events + len(fp_events)) else 1.0
    recall_rings = (detected / planted) if planted else 0.0
    early_before = [r["early_steps"] for r in rings if r["status"] == "caught_before_takeover" and r["early_steps"] is not None]

    return {
        "events": len(decisions),
        "benign_events": n_benign,
        "attack_events": n_attack_events,
        "planted_rings": planted,
        "blocks": blocks,
        "step_ups": step_ups,
        "caught_before_takeover": caught_before,
        "caught_at_takeover": caught_at,
        "missed": missed,
        "recall_rings": round(recall_rings, 4),
        "false_positive_events": len(fp_events),
        "false_positive_accounts": len(fp_accounts),
        "false_positive_account_ids": fp_accounts,
        "false_positive_event_ids": [r["event_id"] for r in fp_events],
        "precision_flagged_events": round(precision_events, 4),
        "mean_early_steps_all_caught": _mean(early_values),
        "mean_early_steps_before_takeover": _mean(early_before),
        "rings": rings,
    }


def compare(baseline: dict, shared: dict) -> dict[str, Any]:
    def delta(key: str) -> float | int | None:
        b, s = baseline.get(key), shared.get(key)
        if b is None or s is None:
            return None
        return s - b

    return {
        "baseline": baseline,
        "shared": shared,
        "delta": {
            "caught_before_takeover": delta("caught_before_takeover"),
            "caught_at_takeover": delta("caught_at_takeover"),
            "missed": delta("missed"),
            "false_positive_events": delta("false_positive_events"),
            "mean_early_steps_all_caught": _sub(
                shared.get("mean_early_steps_all_caught"),
                baseline.get("mean_early_steps_all_caught"),
            ),
            "mean_early_steps_before_takeover": _sub(
                shared.get("mean_early_steps_before_takeover"),
                baseline.get("mean_early_steps_before_takeover"),
            ),
        },
    }


def render_tables(comparison: dict) -> str:
    b, s = comparison["baseline"], comparison["shared"]
    d = comparison["delta"]
    lines = [
        "# RingTrace results",
        "",
        "Same seeded stream, two modes: **baseline** (current event only, no Meko) and **shared** (agents read and write Meko memory).",
        "",
        "## Headline metrics",
        "",
        "| Metric | Baseline (no shared memory) | Shared memory (Meko) | Delta |",
        "| --- | ---: | ---: | ---: |",
        f"| Events | {b['events']} | {s['events']} | |",
        f"| Planted attack rings | {b['planted_rings']} | {s['planted_rings']} | |",
        f"| Blocks | {b['blocks']} | {s['blocks']} | {s['blocks']-b['blocks']:+d} |",
        f"| Step-ups | {b['step_ups']} | {s['step_ups']} | {s['step_ups']-b['step_ups']:+d} |",
        f"| Caught before takeover | {b['caught_before_takeover']} | {s['caught_before_takeover']} | {d['caught_before_takeover']:+d} |",
        f"| Caught at takeover (early_steps = 0) | {b['caught_at_takeover']} | {s['caught_at_takeover']} | {d['caught_at_takeover']:+d} |",
        f"| Missed rings | {b['missed']} | {s['missed']} | {d['missed']:+d} |",
        f"| Ring recall | {b['recall_rings']:.2%} | {s['recall_rings']:.2%} | |",
        f"| False-positive events | {b['false_positive_events']} | {s['false_positive_events']} | {d['false_positive_events']:+d} |",
        f"| False-positive accounts | {b['false_positive_accounts']} | {s['false_positive_accounts']} | {s['false_positive_accounts']-b['false_positive_accounts']:+d} |",
        f"| Mean early steps (all caught rings) | {_fmt(b['mean_early_steps_all_caught'])} | {_fmt(s['mean_early_steps_all_caught'])} | {_fmt(d['mean_early_steps_all_caught'], signed=True)} |",
        f"| Mean early steps (only before takeover) | {_fmt(b['mean_early_steps_before_takeover'])} | {_fmt(s['mean_early_steps_before_takeover'])} | {_fmt(d['mean_early_steps_before_takeover'], signed=True)} |",
        "",
        "## Per-ring early detection",
        "",
        "| Ring | Pattern | Baseline status | Baseline step / early | Shared status | Shared step / early |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    b_rings = {r["ring_id"]: r for r in b["rings"]}
    for sr in s["rings"]:
        br = b_rings[sr["ring_id"]]
        lines.append(
            f"| {sr['ring_id']} | {sr['pattern']} | {br['status']} | "
            f"{_step(br)} | {sr['status']} | {_step(sr)} |"
        )
    lines += ["", "Early steps = takeover step minus the first block or step-up step. Larger is earlier."]
    return "\n".join(lines) + "\n"


def _step(row: dict) -> str:
    if row["first_action_step"] is None:
        return "—"
    return f"step {row['first_action_step']}/{row['steps_in_ring']} (early {row['early_steps']}, {row['first_action']})"


def _mean(values: list[int] | list[float]) -> float | None:
    if not values:
        return None
    return round(sum(values) / len(values), 3)


def _sub(a: Any, b: Any) -> float | None:
    if a is None or b is None:
        return None
    return round(a - b, 3)


def _fmt(value: Any, signed: bool = False) -> str:
    if value is None:
        return "—"
    if signed:
        return f"{value:+.3f}" if isinstance(value, float) else f"{value:+d}"
    return f"{value:.3f}" if isinstance(value, float) else str(value)


def write_metrics(path: Path, comparison: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(comparison, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    path.with_suffix(".md").write_text(render_tables(comparison), encoding="utf-8")
