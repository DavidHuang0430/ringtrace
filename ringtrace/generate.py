"""Seeded synthetic event stream: benign traffic plus planted attack rings."""

from __future__ import annotations

import hashlib
import random
from datetime import datetime, timedelta, timezone

from .events import Event, write_events

START = datetime(2026, 11, 1, 0, 0, 0, tzinfo=timezone.utc)
SPAN_DAYS = 14
PROBE_MAX = 25.0
TAKEOVER_MIN = 8000.0

# First occurrence, then a later reuse of the same pattern.
RING_PLAN = [
    {"id": "RING-1", "pattern": "P-DRAIN-HOPPER", "day": 0.8, "token": "USDC"},
    {"id": "RING-2", "pattern": "P-ATO-RESET", "day": 2.2, "token": "USDT"},
    {"id": "RING-3", "pattern": "P-AUTHORITY-RUG", "day": 3.5, "token": "MEME"},
    {"id": "RING-4", "pattern": "P-DRAIN-HOPPER", "day": 7.0, "token": "SOL"},
    {"id": "RING-5", "pattern": "P-ATO-RESET", "day": 9.5, "token": "USDC"},
    {"id": "RING-6", "pattern": "P-AUTHORITY-RUG", "day": 11.5, "token": "PEPE"},
]

TOKENS = ["USDC", "USDT", "SOL", "ETH", "BTC"]
LOCATIONS = ["TW-TPE", "TW-KHH", "JP-TYO", "SG-SIN", "US-NYC", "DE-BER", "BR-SAO"]
RISKY_LOCATIONS = ["RU-MOW", "NG-LOS", "KP-FNJ"]
FUNDING_OK = ["exchange", "payroll", "self-transfer", "known-counterparty"]
FUNDING_RISKY = ["mixer", "fresh-wallet", "unknown-bridge"]


def _hex_id(seed: str, prefix: str, nbytes: int = 20) -> str:
    digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()
    return prefix + digest[: nbytes * 2]


def _addr(seed: str) -> str:
    return _hex_id(seed, "0x", 20)


def _device(seed: str) -> str:
    return "dev_" + hashlib.sha256(seed.encode()).hexdigest()[:12]


def _account(seed: str) -> str:
    return "acct_" + hashlib.sha256(seed.encode()).hexdigest()[:10]


def _counterparty(seed: str) -> str:
    return _addr("cp:" + seed)


def _iso(ts: datetime) -> str:
    return ts.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _age_hours(created: datetime, ts: datetime) -> float:
    return round(max(0.0, (ts - created).total_seconds() / 3600.0), 3)


def generate(seed: int = 42, n: int = 2000) -> list[Event]:
    if n < 200:
        raise ValueError("need at least 200 events to plant rings and decoys")
    rng = random.Random(seed)

    established: list[dict] = []
    for i in range(70):
        created = START - timedelta(days=rng.randint(30, 400), hours=rng.randint(0, 23))
        loc = rng.choice(LOCATIONS)
        established.append(
            {
                "account": _account(f"{seed}:est:{i}"),
                "wallet": _addr(f"{seed}:estw:{i}"),
                "device": _device(f"{seed}:estd:{i}"),
                "created": created,
                "location": loc,
                "token": rng.choice(TOKENS),
            }
        )

    known_projects: list[dict] = []
    for i in range(8):
        created = START - timedelta(days=rng.randint(60, 800))
        known_projects.append(
            {
                "account": _account(f"{seed}:proj:{i}"),
                "wallet": _addr(f"{seed}:projw:{i}"),
                "device": _device(f"{seed}:projd:{i}"),
                "created": created,
                "location": rng.choice(LOCATIONS),
                "token": rng.choice(TOKENS),
            }
        )

    decoys: list[dict] = []
    # New accounts that probe only, or approve only — should not be blocked.
    for i, kind in enumerate(["probe"] * 8 + ["approval"] * 8 + ["reset"] * 5):
        created = START + timedelta(days=rng.uniform(0.2, 12.0))
        decoys.append(
            {
                "kind": kind,
                "account": _account(f"{seed}:decoy:{i}"),
                "wallet": _addr(f"{seed}:decoyw:{i}"),
                "device": _device(f"{seed}:decoyd:{i}"),
                "created": created,
                "location": rng.choice(LOCATIONS + RISKY_LOCATIONS[:1]),
                "token": rng.choice(TOKENS),
            }
        )

    attacks = _build_rings(rng, seed)
    decoy_events = _build_decoys(rng, seed, decoys, known_projects)
    reserved = len(attacks) + len(decoy_events)
    if reserved >= n:
        raise ValueError(f"planted events ({reserved}) exceed n={n}")

    benign_n = n - reserved
    benign: list[Event] = []
    for i in range(benign_n):
        ts = START + timedelta(seconds=rng.uniform(0, SPAN_DAYS * 86400))
        roll = rng.random()
        if roll < 0.06:
            acc = rng.choice(known_projects)
            typ = rng.choices(
                ["authority_change", "transfer", "login"],
                weights=[3, 5, 2],
            )[0]
        else:
            acc = rng.choice(established)
            typ = rng.choices(
                [
                    "login",
                    "device",
                    "transfer",
                    "approval",
                    "password_reset",
                    "support_contact",
                ],
                weights=[28, 10, 48, 8, 3, 3],
            )[0]
        ev = _benign_event(rng, seed, i, ts, typ, acc)
        benign.append(ev)

    all_events = benign + attacks + decoy_events
    all_events.sort(key=lambda e: (e.ts, e.id))
    # Re-number ids in time order for a clean stream.
    out: list[Event] = []
    for i, ev in enumerate(all_events, start=1):
        ev.id = f"evt-{i:04d}"
        out.append(ev)
    if len(out) != n:
        raise RuntimeError(f"expected {n} events, got {len(out)}")
    return out


def _build_rings(rng: random.Random, seed: int) -> list[Event]:
    events: list[Event] = []
    for ring in RING_PLAN:
        pattern = ring["pattern"]
        start = START + timedelta(days=ring["day"], minutes=rng.randint(0, 180))
        created = start - timedelta(minutes=rng.randint(5, 40))
        acc = {
            "account": _account(f"{seed}:{ring['id']}"),
            "wallet": _addr(f"{seed}:{ring['id']}:w"),
            "device_home": _device(f"{seed}:{ring['id']}:home"),
            "device_attack": _device(f"{seed}:{ring['id']}:atk"),
            "created": created,
            "home_loc": rng.choice(LOCATIONS),
            "atk_loc": rng.choice(RISKY_LOCATIONS),
            "token": ring["token"],
            "vault": _counterparty(f"{seed}:{ring['id']}:vault"),
            "spender": _counterparty(f"{seed}:{ring['id']}:spender"),
        }
        if pattern == "P-DRAIN-HOPPER":
            steps = _drain_hopper_steps(acc)
        elif pattern == "P-ATO-RESET":
            steps = _ato_reset_steps(acc)
        else:
            steps = _authority_rug_steps(acc)
        n_steps = len(steps)
        t = start
        for i, step in enumerate(steps, start=1):
            t = t + timedelta(minutes=rng.randint(35, 95))
            typ, kwargs = step
            ev = Event(
                id=f"tmp-{ring['id']}-{i}",
                ts=_iso(t),
                type=typ,
                account=acc["account"],
                wallet=acc["wallet"],
                device_id=kwargs.get("device", acc["device_attack"]),
                channel=kwargs["channel"],
                amount_usd=kwargs.get("amount", 0.0),
                token=acc["token"],
                counterparty=kwargs.get("counterparty", ""),
                location=kwargs.get("location", acc["atk_loc"]),
                account_age_hours=_age_hours(acc["created"], t),
                is_new_account=_age_hours(acc["created"], t) < 48,
                is_new_device=kwargs.get("is_new_device", True),
                is_unlimited_approval=kwargs.get("unlimited", False),
                funding_source=kwargs.get("funding", "fresh-wallet"),
                note=kwargs["note"],
                label="attack",
                ring_id=ring["id"],
                ring_pattern=pattern,
                attack_step=i,
                steps_in_ring=n_steps,
                is_takeover=kwargs.get("takeover", False),
                meta={"pattern_family": pattern},
            )
            events.append(ev)
    return events


def _drain_hopper_steps(acc: dict) -> list[tuple[str, dict]]:
    return [
        (
            "login",
            {
                "channel": "login",
                "note": "first login of a brand-new wallet funded from a mixer",
                "funding": "mixer",
                "device": acc["device_attack"],
                "is_new_device": True,
            },
        ),
        (
            "device",
            {
                "channel": "login",
                "note": "new device fingerprint registered on the young wallet",
                "device": acc["device_attack"],
                "is_new_device": True,
            },
        ),
        (
            "transfer",
            {
                "channel": "payment",
                "amount": 8.5,
                "counterparty": acc["vault"],
                "note": "tiny probe transfer to the later drain destination",
                "funding": "mixer",
            },
        ),
        (
            "approval",
            {
                "channel": "chain",
                "amount": 0.0,
                "counterparty": acc["spender"],
                "unlimited": True,
                "note": "unlimited token approval granted to an unknown spender",
            },
        ),
        (
            "transfer",
            {
                "channel": "payment",
                "amount": 12400.0,
                "counterparty": acc["vault"],
                "takeover": True,
                "note": "large drain to the probed destination — takeover completes",
                "funding": "mixer",
            },
        ),
    ]


def _ato_reset_steps(acc: dict) -> list[tuple[str, dict]]:
    return [
        (
            "login",
            {
                "channel": "login",
                "note": "login from a new device in an unusual location",
                "device": acc["device_attack"],
                "is_new_device": True,
                "location": acc["atk_loc"],
            },
        ),
        (
            "password_reset",
            {
                "channel": "login",
                "note": "password reset requested from the new device",
                "device": acc["device_attack"],
                "is_new_device": True,
            },
        ),
        (
            "support_contact",
            {
                "channel": "support",
                "note": "support chat asks to speed up a withdrawal after a reset",
                "device": acc["device_attack"],
            },
        ),
        (
            "transfer",
            {
                "channel": "payment",
                "amount": 15.0,
                "counterparty": acc["vault"],
                "note": "small test withdrawal after the reset",
            },
        ),
        (
            "transfer",
            {
                "channel": "payment",
                "amount": 15600.0,
                "counterparty": acc["vault"],
                "takeover": True,
                "note": "large withdrawal — account takeover completes",
            },
        ),
    ]


def _authority_rug_steps(acc: dict) -> list[tuple[str, dict]]:
    return [
        (
            "authority_change",
            {
                "channel": "chain",
                "note": "mint or freeze authority transferred to a fresh key",
                "funding": "fresh-wallet",
            },
        ),
        (
            "transfer",
            {
                "channel": "payment",
                "amount": 12.0,
                "counterparty": acc["vault"],
                "note": "small liquidity probe after the authority change",
            },
        ),
        (
            "approval",
            {
                "channel": "chain",
                "amount": 0.0,
                "counterparty": acc["spender"],
                "unlimited": True,
                "note": "unlimited approval set just before the rug",
            },
        ),
        (
            "transfer",
            {
                "channel": "payment",
                "amount": 22000.0,
                "counterparty": acc["vault"],
                "takeover": True,
                "note": "large liquidity drain — rug pull completes",
            },
        ),
    ]


def _build_decoys(
    rng: random.Random,
    seed: int,
    decoys: list[dict],
    projects: list[dict],
) -> list[Event]:
    events: list[Event] = []
    for i, d in enumerate(decoys):
        t0 = d["created"] + timedelta(hours=rng.uniform(1, 10))
        if t0 > START + timedelta(days=SPAN_DAYS - 0.2):
            t0 = START + timedelta(days=SPAN_DAYS - 0.5)
        if d["kind"] == "probe":
            # New account login + a tiny transfer, no approval, no drain.
            events.append(
                _event_from_acc(
                    rng,
                    f"decoy-probe-login-{i}",
                    t0,
                    "login",
                    d,
                    channel="login",
                    note="new user first login (decoy)",
                    is_new_device=True,
                    funding="exchange",
                )
            )
            events.append(
                _event_from_acc(
                    rng,
                    f"decoy-probe-tx-{i}",
                    t0 + timedelta(hours=2),
                    "transfer",
                    d,
                    channel="payment",
                    amount=rng.uniform(5, 20),
                    note="small first transfer (decoy probe, no follow-through)",
                    funding="exchange",
                )
            )
        elif d["kind"] == "approval":
            events.append(
                _event_from_acc(
                    rng,
                    f"decoy-appr-login-{i}",
                    t0,
                    "login",
                    d,
                    channel="login",
                    note="new user first login before a normal DeFi approval (decoy)",
                    is_new_device=True,
                    funding="exchange",
                )
            )
            events.append(
                _event_from_acc(
                    rng,
                    f"decoy-appr-{i}",
                    t0 + timedelta(hours=3),
                    "approval",
                    d,
                    channel="chain",
                    unlimited=True,
                    note="first unlimited approval with no prior probe (decoy)",
                    funding="exchange",
                    counterparty=_counterparty(f"{seed}:decoy:spender:{i}"),
                )
            )
        else:
            # Established-like reset: use decoy account but give it a long age.
            d = dict(d)
            d["created"] = START - timedelta(days=90)
            events.append(
                _event_from_acc(
                    rng,
                    f"decoy-reset-{i}",
                    t0,
                    "password_reset",
                    d,
                    channel="login",
                    note="password reset on a long-lived account from its usual device (decoy)",
                    is_new_device=False,
                    device=d["device"],
                    location=d["location"],
                    funding="self-transfer",
                )
            )
    # Known projects change authority without any drain.
    for i, proj in enumerate(projects[:3]):
        t0 = START + timedelta(days=1 + i * 3, hours=rng.randint(1, 10))
        events.append(
            _event_from_acc(
                rng,
                f"decoy-auth-{i}",
                t0,
                "authority_change",
                proj,
                channel="chain",
                note="scheduled authority rotation on a known project (decoy)",
                is_new_device=False,
                device=proj["device"],
                location=proj["location"],
                funding="known-counterparty",
            )
        )
    return events


def _event_from_acc(
    rng: random.Random,
    tmp_id: str,
    ts: datetime,
    typ: str,
    acc: dict,
    *,
    channel: str,
    note: str,
    amount: float = 0.0,
    unlimited: bool = False,
    is_new_device: bool | None = None,
    device: str | None = None,
    location: str | None = None,
    funding: str = "exchange",
    counterparty: str = "",
) -> Event:
    age = _age_hours(acc["created"], ts)
    if is_new_device is None:
        is_new_device = typ in {"login", "device"} and age < 24
    return Event(
        id=tmp_id,
        ts=_iso(ts),
        type=typ,
        account=acc["account"],
        wallet=acc["wallet"],
        device_id=device or acc["device"],
        channel=channel,
        amount_usd=round(amount, 2),
        token=acc.get("token", "USDC"),
        counterparty=counterparty,
        location=location or acc["location"],
        account_age_hours=age,
        is_new_account=age < 48,
        is_new_device=is_new_device,
        is_unlimited_approval=unlimited,
        funding_source=funding,
        note=note,
        label="benign",
    )


def _benign_event(
    rng: random.Random,
    seed: int,
    i: int,
    ts: datetime,
    typ: str,
    acc: dict,
) -> Event:
    age = _age_hours(acc["created"], ts)
    is_new_device = False
    device = acc["device"]
    location = acc["location"]
    amount = 0.0
    unlimited = False
    counterparty = ""
    funding = rng.choice(FUNDING_OK)
    channel = "login"
    note = "routine activity"

    if typ == "login":
        channel = "login"
        note = "login from the usual device and location"
    elif typ == "device":
        # Occasional extra device on an old account, not followed by a drain.
        if rng.random() < 0.25:
            device = _device(f"{seed}:benign-dev:{i}")
            is_new_device = True
            note = "an established account adds a second personal device"
        else:
            note = "device heartbeat from the usual fingerprint"
        channel = "login"
    elif typ == "transfer":
        channel = "payment"
        amount = round(rng.uniform(40, 2200), 2)
        counterparty = _counterparty(f"{seed}:benign-cp:{i // 15}")
        note = "ordinary transfer between known counterparties"
    elif typ == "approval":
        channel = "chain"
        unlimited = rng.random() < 0.4
        counterparty = _counterparty(f"{seed}:benign-spender:{i // 20}")
        note = "token approval by a long-lived account"
    elif typ == "password_reset":
        channel = "login"
        note = "password reset from the usual device on a long-lived account"
    elif typ == "support_contact":
        channel = "support"
        note = "routine support question about a deposit"
    elif typ == "authority_change":
        channel = "chain"
        note = "known project rotates an authority key"
    else:
        note = "other benign event"

    return Event(
        id=f"tmp-benign-{i}",
        ts=_iso(ts),
        type=typ,
        account=acc["account"],
        wallet=acc["wallet"],
        device_id=device,
        channel=channel,
        amount_usd=amount,
        token=acc.get("token", rng.choice(TOKENS)),
        counterparty=counterparty,
        location=location,
        account_age_hours=age,
        is_new_account=age < 48,
        is_new_device=is_new_device,
        is_unlimited_approval=unlimited,
        funding_source=funding,
        note=note,
        label="benign",
    )


def generate_to_path(path: str, seed: int = 42, n: int = 2000) -> list[Event]:
    events = generate(seed=seed, n=n)
    write_events(path, events)
    return events
