"""CLI: generate a stream, run baseline + shared-memory detection, write metrics and traces."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .events import load_events, write_events
from .generate import generate
from .meko_client import MekoClient, data_dir, ensure_meko
from .metrics import compare, score, write_metrics
from .simulate import Simulator, prepare_datapacks, write_jsonl
from .traces import select_cases, write_traces

ROOT = Path(__file__).resolve().parents[1]


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ringtrace", description="RingTrace MVP for ContextCon Challenge 03")
    sub = p.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="Write a seeded synthetic event stream")
    g.add_argument("--seed", type=int, default=42)
    g.add_argument("--n", type=int, default=2000)
    g.add_argument("--out", type=Path, default=ROOT / "data" / "events.jsonl")

    r = sub.add_parser("run", help="Run detection (baseline, shared, or both)")
    r.add_argument("--events", type=Path, default=ROOT / "data" / "events.jsonl")
    r.add_argument("--mode", choices=("baseline", "shared", "both"), default="both")
    r.add_argument("--out", type=Path, default=ROOT / "results")
    r.add_argument("--reset", action="store_true", default=True, help="recreate Meko datapacks (default)")
    r.add_argument("--keep-datapacks", action="store_true", help="reuse existing Meko datapacks")

    t = sub.add_parser("traces", help="Rebuild walk-throughs from a results folder")
    t.add_argument("--results", type=Path, default=ROOT / "results")
    t.add_argument("--out", type=Path, default=ROOT / "traces")

    a = sub.add_parser("all", help="Generate, run both modes, score, and write traces")
    a.add_argument("--seed", type=int, default=42)
    a.add_argument("--n", type=int, default=2000)
    a.add_argument("--events", type=Path, default=ROOT / "data" / "events.jsonl")
    a.add_argument("--out", type=Path, default=ROOT / "results")
    a.add_argument("--traces", type=Path, default=ROOT / "traces")
    return p


def cmd_generate(args: argparse.Namespace) -> int:
    events = generate(seed=args.seed, n=args.n)
    write_events(str(args.out), events)
    rings = sorted({e.ring_id for e in events if e.ring_id})
    patterns = sorted({e.ring_pattern for e in events if e.ring_pattern})
    print(f"wrote {len(events)} events to {args.out}")
    print(f"rings ({len(rings)}): {', '.join(rings)}")
    print(f"patterns: {', '.join(patterns)}")
    print(f"attack events: {sum(1 for e in events if e.label=='attack')}")
    print(f"benign events: {sum(1 for e in events if e.label=='benign')}")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    events_path = args.events
    if not events_path.exists():
        print(f"missing {events_path}; run: python3 -m ringtrace generate", file=sys.stderr)
        return 2
    events = load_events(str(events_path))
    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)

    baseline_result = shared_result = None
    if args.mode in {"baseline", "both"}:
        print("running baseline (no Meko)...", file=sys.stderr)
        baseline_result = Simulator(events, use_memory=False).run()
        write_jsonl(out / "decisions-baseline.jsonl", baseline_result.decisions)
        (out / "run-baseline.json").write_text(
            json.dumps(_run_meta(baseline_result), indent=2) + "\n", encoding="utf-8"
        )
        print(f"baseline finished in {baseline_result.seconds}s", file=sys.stderr)

    if args.mode in {"shared", "both"}:
        print(f"starting Meko at MEKO_HOME={data_dir()} ...", file=sys.stderr)
        ensure_meko()
        client = MekoClient()
        playbook = ROOT / "playbooks" / "fraud-playbook.md"
        reset = not getattr(args, "keep_datapacks", False)
        signals_id, patterns_id = prepare_datapacks(client, playbook, reset=reset)
        print(f"datapacks signals={signals_id} patterns={patterns_id}", file=sys.stderr)
        print("running shared-memory mode...", file=sys.stderr)
        shared_result = Simulator(
            events,
            use_memory=True,
            client=client,
            signals_id=signals_id,
            patterns_id=patterns_id,
        ).run()
        write_jsonl(out / "decisions-shared.jsonl", shared_result.decisions)
        (out / "run-shared.json").write_text(
            json.dumps(_run_meta(shared_result), indent=2) + "\n", encoding="utf-8"
        )
        try:
            calls = client.recent_calls(limit=200)
            (out / "meko-calls.json").write_text(
                json.dumps(_sanitize_calls(calls), indent=2) + "\n", encoding="utf-8"
            )
        except Exception as exc:  # noqa: BLE001
            print(f"warning: could not snapshot Meko calls ({exc})", file=sys.stderr)
        print(
            f"shared finished in {shared_result.seconds}s "
            f"(searches={shared_result.searches}, memory_adds={shared_result.memory_adds})",
            file=sys.stderr,
        )

    if baseline_result and shared_result:
        comparison = compare(score(baseline_result.decisions), score(shared_result.decisions))
        write_metrics(out / "metrics.json", comparison)
        print(f"wrote {out / 'metrics.md'}")
        _print_headline(comparison)
    elif baseline_result:
        write_metrics(out / "metrics.json", {"baseline": score(baseline_result.decisions), "shared": {}, "delta": {}})
    elif shared_result:
        write_metrics(out / "metrics.json", {"baseline": {}, "shared": score(shared_result.decisions), "delta": {}})
    return 0


def cmd_traces(args: argparse.Namespace) -> int:
    results: Path = args.results
    shared_path = results / "decisions-shared.jsonl"
    metrics_path = results / "metrics.json"
    if not shared_path.exists() or not metrics_path.exists():
        print("need results/decisions-shared.jsonl and results/metrics.json", file=sys.stderr)
        return 2
    from .traces import load_jsonl

    shared = load_jsonl(shared_path)
    comparison = json.loads(metrics_path.read_text(encoding="utf-8"))
    meta = {}
    run_shared = results / "run-shared.json"
    if run_shared.exists():
        meta = json.loads(run_shared.read_text(encoding="utf-8"))
    calls = []
    calls_path = results / "meko-calls.json"
    if calls_path.exists():
        calls = json.loads(calls_path.read_text(encoding="utf-8"))
        if isinstance(calls, dict):
            calls = calls.get("calls") or []
    cases = select_cases(
        shared,
        comparison.get("shared", {}).get("rings") or [],
        comparison.get("baseline", {}).get("rings") or [],
    )
    paths = write_traces(
        args.out,
        cases,
        signals_id=meta.get("datapack_signals"),
        patterns_id=meta.get("datapack_patterns"),
        meko_calls=calls,
    )
    print(f"wrote {len(paths)} walk-throughs under {args.out}")
    return 0


def cmd_all(args: argparse.Namespace) -> int:
    args.out_events = args.events
    # reuse generate/run/traces
    class G:
        seed = args.seed
        n = args.n
        out = args.events

    rc = cmd_generate(G())
    if rc:
        return rc

    class R:
        events = args.events
        mode = "both"
        out = args.out
        keep_datapacks = False

    rc = cmd_run(R())
    if rc:
        return rc

    class T:
        results = args.out
        out = args.traces

    return cmd_traces(T())


def _run_meta(result) -> dict:
    return {
        "mode": result.mode,
        "seconds": result.seconds,
        "datapack_signals": result.datapack_signals,
        "datapack_patterns": result.datapack_patterns,
        "memory_adds": result.memory_adds,
        "searches": result.searches,
        "errors": result.errors,
        "decisions": len(result.decisions),
    }


def _sanitize_calls(calls: list[dict]) -> list[dict]:
    keep = (
        "id",
        "at",
        "tool",
        "agent_id",
        "ok",
        "error_code",
        "ms",
        "memory_n",
        "kb_n",
        "conversation_n",
        "conversation_id",
        "datapack_id",
        "steps",
        "read_only",
    )
    out = []
    for c in calls:
        out.append({k: c.get(k) for k in keep})
    return out


def _print_headline(comparison: dict) -> None:
    b, s, d = comparison["baseline"], comparison["shared"], comparison["delta"]
    print(
        f"caught before takeover: baseline {b['caught_before_takeover']} -> shared {s['caught_before_takeover']} "
        f"({d['caught_before_takeover']:+d})"
    )
    print(
        f"false-positive events: baseline {b['false_positive_events']} -> shared {s['false_positive_events']} "
        f"({d['false_positive_events']:+d})"
    )
    print(
        f"mean early steps (all caught): baseline {b['mean_early_steps_all_caught']} -> shared {s['mean_early_steps_all_caught']}"
    )


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.cmd == "generate":
        return cmd_generate(args)
    if args.cmd == "run":
        return cmd_run(args)
    if args.cmd == "traces":
        return cmd_traces(args)
    if args.cmd == "all":
        return cmd_all(args)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
