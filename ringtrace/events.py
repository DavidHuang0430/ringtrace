"""Event schema for the synthetic stream."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


EVENT_TYPES = (
    "login",
    "device",
    "transfer",
    "approval",
    "authority_change",
    "password_reset",
    "support_contact",
)

PATTERNS = {
    "P-DRAIN-HOPPER": "Young wallet, tiny probe transfer, unlimited approval, then a large drain.",
    "P-ATO-RESET": "New device login, password reset, support contact, small test withdrawal, then a large withdrawal.",
    "P-AUTHORITY-RUG": "Mint/freeze authority change, small liquidity probe, approval, then a large rug pull.",
}


@dataclass
class Event:
    id: str
    ts: str
    type: str
    account: str
    wallet: str
    device_id: str
    channel: str
    amount_usd: float
    token: str
    counterparty: str
    location: str
    account_age_hours: float
    is_new_account: bool
    is_new_device: bool
    is_unlimited_approval: bool
    funding_source: str
    note: str
    # Ground truth — agents must not read these fields.
    label: str
    ring_id: str | None = None
    ring_pattern: str | None = None
    attack_step: int | None = None
    steps_in_ring: int | None = None
    is_takeover: bool = False
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "Event":
        known = {f.name for f in cls.__dataclass_fields__.values()}  # type: ignore[attr-defined]
        data = {k: v for k, v in raw.items() if k in known}
        return cls(**data)

    def public_view(self) -> dict[str, Any]:
        """Fields an agent is allowed to see (no ground-truth labels)."""
        return {
            "id": self.id,
            "ts": self.ts,
            "type": self.type,
            "account": self.account,
            "wallet": self.wallet,
            "device_id": self.device_id,
            "channel": self.channel,
            "amount_usd": self.amount_usd,
            "token": self.token,
            "counterparty": self.counterparty,
            "location": self.location,
            "account_age_hours": self.account_age_hours,
            "is_new_account": self.is_new_account,
            "is_new_device": self.is_new_device,
            "is_unlimited_approval": self.is_unlimited_approval,
            "funding_source": self.funding_source,
            "note": self.note,
        }


def load_events(path: str) -> list[Event]:
    import json
    from pathlib import Path

    events: list[Event] = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        events.append(Event.from_dict(json.loads(line)))
    return events


def write_events(path: str, events: list[Event]) -> None:
    import json
    from pathlib import Path

    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as fh:
        for ev in events:
            fh.write(json.dumps(ev.to_dict(), ensure_ascii=False) + "\n")
