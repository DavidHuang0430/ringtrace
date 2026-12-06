"""Deterministic detection agents. Labels on events are never read."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from .events import Event, PATTERNS
from .generate import PROBE_MAX, TAKEOVER_MIN

PROBE_AGENT = "ProbeAgent"
AUTHORITY_AGENT = "AuthorityAgent"
FLOW_AGENT = "FlowAgent"
DECIDER_AGENT = "DeciderAgent"

ACTIONS = ("allow", "step_up", "block")


@dataclass
class Signal:
    agent_id: str
    kind: str
    text: str
    event_id: str


@dataclass
class Retrieval:
    query: str
    datapack: str
    hits: list[dict] = field(default_factory=list)


@dataclass
class Decision:
    event_id: str
    action: str
    reasons: list[str]
    signals: list[Signal]
    retrievals: list[Retrieval]
    memory_writes: list[dict]
    pattern_hit: str | None = None
    conversation_id: str | None = None


def extract_signals(event: Event) -> list[Signal]:
    signals: list[Signal] = []
    young = event.is_new_account or event.account_age_hours < 48
    risky_funding = event.funding_source in {"mixer", "fresh-wallet", "unknown-bridge"}

    if event.type == "login" and (event.is_new_account or event.is_new_device):
        kind = "first_seen" if event.is_new_account else "new_device_login"
        signals.append(_sig(PROBE_AGENT, kind, event, "new login footprint on this account"))
    if event.type == "device" and event.is_new_device and young:
        signals.append(_sig(PROBE_AGENT, "new_device", event, "new device on a young account"))
    if event.type == "transfer" and event.amount_usd > 0 and event.amount_usd <= PROBE_MAX and young:
        signals.append(_sig(PROBE_AGENT, "probe_transfer", event, "small transfer from a young account"))
    if event.type == "login" and young and risky_funding:
        signals.append(_sig(PROBE_AGENT, "risky_funding", event, "young account funded from a risky source"))

    if event.type == "approval":
        kind = "unlimited_approval" if event.is_unlimited_approval else "approval"
        if young or event.is_unlimited_approval:
            signals.append(_sig(AUTHORITY_AGENT, kind, event, "token approval observed"))
    if event.type == "password_reset":
        signals.append(_sig(AUTHORITY_AGENT, "password_reset", event, "password reset requested"))
    if event.type == "authority_change":
        signals.append(_sig(AUTHORITY_AGENT, "authority_change", event, "mint/freeze authority change"))
    if event.type == "support_contact":
        # Always recorded as a weak signal; the decider only acts when other signals exist.
        signals.append(_sig(AUTHORITY_AGENT, "support_contact", event, "support channel contact"))

    if event.type == "transfer" and event.amount_usd >= TAKEOVER_MIN:
        signals.append(_sig(FLOW_AGENT, "large_outflow", event, "large outflow"))
    if event.type == "transfer" and event.amount_usd >= TAKEOVER_MIN and young:
        signals.append(_sig(FLOW_AGENT, "young_large_outflow", event, "large outflow from a young account"))
    return signals


def _sig(agent_id: str, kind: str, event: Event, summary: str) -> Signal:
    text = (
        f"[SIGNAL] agent={agent_id} type={kind} event={event.id} account={event.account} "
        f"wallet={event.wallet} device={event.device_id} amount_usd={event.amount_usd} "
        f"token={event.token} counterparty={event.counterparty} channel={event.channel} "
        f"funding={event.funding_source} new_account={event.is_new_account} "
        f"new_device={event.is_new_device} note={event.note}. {summary}."
    )
    return Signal(agent_id=agent_id, kind=kind, text=text, event_id=event.id)


def conversation_id_for(event_id: str) -> str:
    # Valid UUID form; digits only after stripping hyphens, stable per event.
    digits = "".join(ch for ch in event_id if ch.isalnum()).ljust(32, "0")[:32]
    return f"{digits[0:8]}-{digits[8:12]}-{digits[12:16]}-{digits[16:20]}-{digits[20:32]}"


def build_queries(event: Event) -> list[tuple[str, str]]:
    """(datapack_key, query) pairs. datapack_key is 'signals' or 'patterns'."""
    queries: list[tuple[str, str]] = []
    # Query with the unique ids only. A long shared template ("prior risk signals for
    # account=...") makes MiniLM retrieve other accounts' identical signal rows first.
    queries.append(("signals", f"{event.account} {event.wallet}"))
    # Pattern library: what attack family does this event resemble?
    if event.type in {"approval", "transfer", "authority_change", "password_reset", "support_contact"} or (
        event.type == "login" and (event.is_new_account or event.is_new_device)
    ):
        if event.type == "approval" or (event.type == "transfer" and event.amount_usd <= PROBE_MAX):
            queries.append(
                (
                    "patterns",
                    "Confirmed attack pattern P-DRAIN-HOPPER young wallet probe transfer unlimited approval drain",
                )
            )
        if event.type in {"password_reset", "support_contact"} or (
            event.type == "transfer" and event.amount_usd <= PROBE_MAX
        ) or (event.type == "login" and event.is_new_device):
            queries.append(
                (
                    "patterns",
                    "Confirmed attack pattern P-ATO-RESET new device password reset test withdrawal takeover",
                )
            )
        if event.type in {"authority_change", "approval"} or (
            event.type == "transfer" and event.amount_usd <= PROBE_MAX
        ):
            queries.append(
                (
                    "patterns",
                    "Confirmed attack pattern P-AUTHORITY-RUG authority change liquidity probe rug pull",
                )
            )
    return queries


def interesting(event: Event, signals: list[Signal]) -> bool:
    if signals:
        return True
    return event.type in {"approval", "authority_change", "password_reset", "support_contact"} or (
        event.type == "transfer" and event.amount_usd >= TAKEOVER_MIN
    )


def decide(
    event: Event,
    current_signals: list[Signal],
    retrieved_texts: Iterable[str],
    known_patterns: Iterable[str],
) -> tuple[str, list[str], str | None]:
    """Return (action, reasons, pattern_hit). Pure function, no I/O, no labels."""
    prior = " ".join(retrieved_texts).lower()
    kinds_now = {s.kind for s in current_signals}
    had_probe = "probe_transfer" in prior or "type=probe_transfer" in prior
    had_new_device = "type=new_device" in prior or "type=new_device_login" in prior or "type=first_seen" in prior
    had_reset = "type=password_reset" in prior
    had_approval = "type=approval" in prior or "type=unlimited_approval" in prior
    had_authority = "type=authority_change" in prior
    had_support = "type=support_contact" in prior
    had_risky_funding = "type=risky_funding" in prior or "funding=mixer" in prior

    patterns = set(known_patterns)
    confirmed = "\n".join(
        t for t in retrieved_texts
        if "[PATTERN]" in t or t.strip().startswith("[PATTERN]")
    )
    confirmed_l = confirmed.lower()
    if "p-drain-hopper" in confirmed_l:
        patterns.add("P-DRAIN-HOPPER")
    if "p-ato-reset" in confirmed_l:
        patterns.add("P-ATO-RESET")
    if "p-authority-rug" in confirmed_l:
        patterns.add("P-AUTHORITY-RUG")

    young = event.is_new_account or event.account_age_hours < 48
    reasons: list[str] = []
    pattern_hit: str | None = None
    action = "allow"

    # --- Reused confirmed patterns can fire earlier than the first incident. ---
    if "P-DRAIN-HOPPER" in patterns and young:
        if (event.type == "approval" or "unlimited_approval" in kinds_now or "approval" in kinds_now) and had_probe:
            action = "block"
            pattern_hit = "P-DRAIN-HOPPER"
            reasons.append("known hopper-drain pattern: young account with a prior probe is granting an approval")
        elif "probe_transfer" in kinds_now and (
            event.funding_source in {"mixer", "fresh-wallet", "unknown-bridge"} or had_risky_funding
        ):
            action = "step_up"
            pattern_hit = "P-DRAIN-HOPPER"
            reasons.append("known hopper-drain pattern: probe-sized transfer from a risky funding source")

    if "P-ATO-RESET" in patterns:
        if event.type == "password_reset" and (event.is_new_device or had_new_device or "new_device_login" in kinds_now):
            action = "block"
            pattern_hit = "P-ATO-RESET"
            reasons.append("known ATO pattern: password reset from a new device")
        elif event.type == "support_contact" and (event.is_new_device or had_new_device) and (had_reset or had_new_device):
            if action == "allow":
                action = "step_up"
            pattern_hit = pattern_hit or "P-ATO-RESET"
            reasons.append("known ATO pattern: support contact from a new device after a reset or new-device login")
        elif "probe_transfer" in kinds_now and (had_reset or had_new_device):
            action = "block"
            pattern_hit = "P-ATO-RESET"
            reasons.append("known ATO pattern: test withdrawal after reset or new-device login")

    if "P-AUTHORITY-RUG" in patterns:
        if event.type == "authority_change" and young:
            action = "block"
            pattern_hit = "P-AUTHORITY-RUG"
            reasons.append("known rug pattern: authority change on a young project/account")
        elif "probe_transfer" in kinds_now and had_authority:
            action = "block"
            pattern_hit = "P-AUTHORITY-RUG"
            reasons.append("known rug pattern: liquidity probe after an authority change")

    # --- First-occurrence rules: need cross-event memory, not a single field. ---
    if event.type == "approval" and young and had_probe:
        action = "block"
        reasons.append("young account previously made a probe transfer and is now granting an approval")
        pattern_hit = pattern_hit or "P-DRAIN-HOPPER"

    if "probe_transfer" in kinds_now and had_authority:
        action = "block"
        reasons.append("small transfer after an authority change looks like a liquidity probe")
        pattern_hit = pattern_hit or "P-AUTHORITY-RUG"

    if "probe_transfer" in kinds_now and (had_reset or (had_new_device and had_support) or (had_reset and had_new_device)):
        action = "block"
        reasons.append("test withdrawal after a new-device login and/or password reset")
        pattern_hit = pattern_hit or "P-ATO-RESET"

    if event.type == "support_contact" and had_reset and (had_new_device or event.is_new_device):
        if action == "allow":
            action = "step_up"
        reasons.append("support contact after a password reset from a new device")

    if "large_outflow" in kinds_now or "young_large_outflow" in kinds_now:
        if had_probe or had_approval or had_reset or had_authority:
            action = "block"
            reasons.append("large outflow that follows earlier probe, approval, reset, or authority signals")
        elif young:
            # Current-event only fallback (also used by the no-memory baseline).
            action = "block"
            reasons.append("large outflow from a young account, blocked at the transfer itself")

    if not reasons:
        reasons.append("no combination of current and remembered signals met a block or step-up rule")
    return action, reasons, pattern_hit


def pattern_memory(pattern: str, event: Event, ring_hint: str | None = None) -> str:
    blurb = PATTERNS.get(pattern, "")
    src = ring_hint or event.account
    return (
        f"[PATTERN] pattern={pattern} confirmed_from={src} account_example={event.account} "
        f"wallet_example={event.wallet} event={event.id}. {blurb} "
        f"Reuse this pattern when later young accounts show the same step sequence."
    )


def decision_memory(event: Event, action: str, reasons: list[str], pattern: str | None) -> str:
    return (
        f"[DECISION] action={action} event={event.id} account={event.account} wallet={event.wallet} "
        f"type={event.type} amount_usd={event.amount_usd} pattern={pattern or 'none'} "
        f"reasons={'; '.join(reasons)}"
    )
