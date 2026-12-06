"""Run the event stream with or without Meko shared memory."""

from __future__ import annotations

import json
import sys
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .agents import (
    DECIDER_AGENT,
    Decision,
    Signal,
    build_queries,
    conversation_id_for,
    decide,
    decision_memory,
    extract_signals,
    interesting,
    pattern_memory,
)
from .events import Event
from .meko_client import MekoClient, MekoError

SIGNALS_NAME = "ringtrace-signals"
PATTERNS_NAME = "ringtrace-patterns"


@dataclass
class RunResult:
    mode: str
    decisions: list[dict]
    seconds: float
    datapack_signals: str | None = None
    datapack_patterns: str | None = None
    memory_adds: int = 0
    searches: int = 0
    errors: list[str] = field(default_factory=list)


class Simulator:
    def __init__(
        self,
        events: list[Event],
        *,
        use_memory: bool,
        client: MekoClient | None = None,
        signals_id: str | None = None,
        patterns_id: str | None = None,
        confirmed_patterns: set[str] | None = None,
    ) -> None:
        self.events = events
        self.use_memory = use_memory
        self.client = client
        self.signals_id = signals_id
        self.patterns_id = patterns_id
        self.confirmed_patterns: set[str] = set(confirmed_patterns or ())
        self.memory_adds = 0
        self.searches = 0
        # account -> whether this ring already promoted a pattern (shared mode)
        self._promoted: set[str] = set()

    def run(self, progress: bool = True) -> RunResult:
        t0 = time.time()
        decisions: list[dict] = []
        errors: list[str] = []
        n = len(self.events)
        for i, event in enumerate(self.events, start=1):
            try:
                decision = self._step(event)
            except MekoError as exc:
                errors.append(f"{event.id}: {exc}")
                raise
            decisions.append(_decision_record(event, decision))
            if progress and (i % 100 == 0 or i == n):
                print(f"  [{self.mode}] {i}/{n} events", file=sys.stderr)
        return RunResult(
            mode=self.mode,
            decisions=decisions,
            seconds=round(time.time() - t0, 3),
            datapack_signals=self.signals_id,
            datapack_patterns=self.patterns_id,
            memory_adds=self.memory_adds,
            searches=self.searches,
            errors=errors,
        )

    @property
    def mode(self) -> str:
        return "shared" if self.use_memory else "baseline"

    def _step(self, event: Event) -> Decision:
        signals = extract_signals(event)
        conv = conversation_id_for(event.id)
        retrievals: list[dict] = []
        retrieved_texts: list[str] = []
        writes: list[dict] = []

        if self.use_memory and self.client:
            if interesting(event, signals):
                for pack_key, query in build_queries(event):
                    pack_id = self.signals_id if pack_key == "signals" else self.patterns_id
                    if not pack_id:
                        continue
                    raw = self.client.search(
                        pack_id,
                        query,
                        agent_id=DECIDER_AGENT,
                        limit=8,
                        conversation_id=conv,
                    )
                    self.searches += 1
                    hits = self.client.parse_hits(raw, query)
                    usable = [h for h in hits if _usable_memory(h.text, event, pack_key)]
                    retrievals.append(
                        {
                            "query": query,
                            "datapack": pack_key,
                            "raw_hit_count": len(hits),
                            "hits": [
                                {
                                    "id": h.id,
                                    "score": round(h.score, 4),
                                    "agent_id": h.agent_id,
                                    "source": h.source,
                                    "text": h.text,
                                }
                                for h in usable
                            ],
                        }
                    )
                    retrieved_texts.extend(h.text for h in usable)

            for sig in signals:
                added = self.client.memory_add(
                    self.signals_id,  # type: ignore[arg-type]
                    sig.text,
                    agent_id=sig.agent_id,
                    conversation_id=conv,
                )
                self.memory_adds += 1
                mid = _memory_id(added)
                writes.append({"role": "signal", "agent_id": sig.agent_id, "kind": sig.kind, "memory_id": mid})

        action, reasons, pattern_hit = decide(
            event,
            signals,
            retrieved_texts,
            self.confirmed_patterns,
        )

        if self.use_memory and self.client and action in {"block", "step_up"}:
            text = decision_memory(event, action, reasons, pattern_hit)
            added = self.client.memory_add(
                self.signals_id,  # type: ignore[arg-type]
                text,
                agent_id=DECIDER_AGENT,
                conversation_id=conv,
            )
            self.memory_adds += 1
            writes.append({"role": "decision", "agent_id": DECIDER_AGENT, "memory_id": _memory_id(added)})

            if action == "block" and pattern_hit and event.account not in self._promoted:
                ptext = pattern_memory(pattern_hit, event)
                added = self.client.memory_add(
                    self.patterns_id,  # type: ignore[arg-type]
                    ptext,
                    agent_id=DECIDER_AGENT,
                    conversation_id=conv,
                )
                self.memory_adds += 1
                writes.append({"role": "pattern", "pattern": pattern_hit, "memory_id": _memory_id(added)})
                self.confirmed_patterns.add(pattern_hit)
                self._promoted.add(event.account)

        return Decision(
            event_id=event.id,
            action=action,
            reasons=reasons,
            signals=signals,
            retrievals=retrievals,  # type: ignore[arg-type]
            memory_writes=writes,
            pattern_hit=pattern_hit,
            conversation_id=conv if self.use_memory else None,
        )


def _memory_id(added: Any) -> str | None:
    if not added:
        return None
    results = added.get("results") if isinstance(added, dict) else None
    if results:
        return results[0].get("id")
    return None


def _decision_record(event: Event, decision: Decision) -> dict:
    return {
        "event_id": event.id,
        "ts": event.ts,
        "type": event.type,
        "account": event.account,
        "wallet": event.wallet,
        "amount_usd": event.amount_usd,
        "action": decision.action,
        "reasons": decision.reasons,
        "pattern_hit": decision.pattern_hit,
        "signals": [asdict(s) for s in decision.signals],
        "retrievals": decision.retrievals,
        "memory_writes": decision.memory_writes,
        "conversation_id": decision.conversation_id,
        # Ground truth travels with the record for scoring, never into Meko or the rules.
        "label": event.label,
        "ring_id": event.ring_id,
        "ring_pattern": event.ring_pattern,
        "attack_step": event.attack_step,
        "steps_in_ring": event.steps_in_ring,
        "is_takeover": event.is_takeover,
    }


def prepare_datapacks(client: MekoClient, playbook: Path, reset: bool = True) -> tuple[str, str]:
    signals = client.ensure_datapack(
        SIGNALS_NAME,
        "RingTrace raw risk signals and decisions (not full raw events).",
        reset=reset,
    )
    patterns = client.ensure_datapack(
        PATTERNS_NAME,
        "RingTrace confirmed attack patterns and fraud playbooks.",
        reset=reset,
    )
    if playbook.exists():
        try:
            client.upload_knowledge(PATTERNS_NAME, str(playbook))
        except Exception as exc:  # noqa: BLE001
            print(f"warning: knowledge upload failed ({exc}); continuing without a playbook", file=sys.stderr)
    return signals, patterns


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def _usable_memory(text: str, event: Event, pack_key: str) -> bool:
    """Keep only memories that belong to this account, or confirmed [PATTERN] rows.

    The playbook lives in the patterns datapack and will often match a pattern
    query. Treating it as a confirmed incident would block every young approval.
    """
    lower = text.lower()
    if pack_key == "patterns":
        return "[pattern]" in lower
    return event.account.lower() in lower or event.wallet.lower() in lower

