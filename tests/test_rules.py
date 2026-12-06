import unittest

from ringtrace.agents import decide, extract_signals
from ringtrace.events import Event


def ev(**kwargs) -> Event:
    base = dict(
        id="evt-0001",
        ts="2026-11-01T00:00:00Z",
        type="transfer",
        account="acct_aaa",
        wallet="0xaaa",
        device_id="dev_1",
        channel="payment",
        amount_usd=8.0,
        token="USDC",
        counterparty="0xbbb",
        location="TW-TPE",
        account_age_hours=2.0,
        is_new_account=True,
        is_new_device=True,
        is_unlimited_approval=False,
        funding_source="mixer",
        note="test",
        label="attack",
    )
    base.update(kwargs)
    return Event(**base)


class RuleTests(unittest.TestCase):
    def test_probe_alone_is_allowed(self):
        event = ev()
        signals = extract_signals(event)
        self.assertTrue(any(s.kind == "probe_transfer" for s in signals))
        action, _, _ = decide(event, signals, [], [])
        self.assertEqual(action, "allow")

    def test_approval_after_probe_is_blocked_with_memory(self):
        event = ev(type="approval", amount_usd=0.0, is_unlimited_approval=True, id="evt-0002")
        signals = extract_signals(event)
        prior = "[SIGNAL] type=probe_transfer account=acct_aaa wallet=0xaaa"
        action, reasons, pattern = decide(event, signals, [prior], [])
        self.assertEqual(action, "block")
        self.assertTrue(reasons)
        self.assertEqual(pattern, "P-DRAIN-HOPPER")

    def test_approval_without_memory_is_allowed(self):
        event = ev(type="approval", amount_usd=0.0, is_unlimited_approval=True)
        signals = extract_signals(event)
        action, _, _ = decide(event, signals, [], [])
        self.assertEqual(action, "allow")

    def test_known_pattern_blocks_reuse_earlier(self):
        event = ev(type="approval", amount_usd=0.0, is_unlimited_approval=True)
        signals = extract_signals(event)
        prior = "[SIGNAL] type=probe_transfer account=acct_aaa wallet=0xaaa"
        action, _, pattern = decide(event, signals, [prior], ["P-DRAIN-HOPPER"])
        self.assertEqual(action, "block")
        self.assertEqual(pattern, "P-DRAIN-HOPPER")

    def test_baseline_blocks_young_large_outflow_at_takeover(self):
        event = ev(amount_usd=12400, is_takeover=True)
        signals = extract_signals(event)
        action, _, _ = decide(event, signals, [], [])
        self.assertEqual(action, "block")

    def test_decider_ignores_label(self):
        # Even if a caller accidentally passed a labelled event, rules only use public fields.
        event = ev(label="benign", type="approval", amount_usd=0.0, is_unlimited_approval=True)
        signals = extract_signals(event)
        action, _, _ = decide(event, signals, ["[SIGNAL] type=probe_transfer account=acct_aaa"], [])
        self.assertEqual(action, "block")

    def test_benign_established_large_transfer_allowed(self):
        event = ev(
            label="benign",
            amount_usd=12400,
            is_new_account=False,
            account_age_hours=2000,
            is_new_device=False,
            funding_source="payroll",
        )
        signals = extract_signals(event)
        action, _, _ = decide(event, signals, [], [])
        self.assertEqual(action, "allow")


    def test_known_ato_does_not_flag_routine_support(self):
        event = ev(
            type="support_contact",
            amount_usd=0.0,
            is_new_account=False,
            is_new_device=False,
            account_age_hours=2000,
            funding_source="self-transfer",
            label="benign",
        )
        signals = extract_signals(event)
        prior = "[SIGNAL] type=password_reset account=acct_aaa wallet=0xaaa"
        action, _, _ = decide(event, signals, [prior], ["P-ATO-RESET"])
        self.assertEqual(action, "allow")



    def test_known_hopper_ignores_clean_funding_probe(self):
        event = ev(funding_source="exchange", label="benign")
        signals = extract_signals(event)
        action, _, _ = decide(event, signals, [], ["P-DRAIN-HOPPER"])
        self.assertEqual(action, "allow")

    def test_known_hopper_steps_up_mixer_probe(self):
        event = ev(funding_source="mixer")
        signals = extract_signals(event)
        action, _, pattern = decide(event, signals, [], ["P-DRAIN-HOPPER"])
        self.assertEqual(action, "step_up")
        self.assertEqual(pattern, "P-DRAIN-HOPPER")

    def test_known_hopper_does_not_block_approval_without_probe(self):
        event = ev(type="approval", amount_usd=0.0, is_unlimited_approval=True, funding_source="exchange")
        signals = extract_signals(event)
        action, _, _ = decide(event, signals, [], ["P-DRAIN-HOPPER"])
        self.assertEqual(action, "allow")


if __name__ == "__main__":
    unittest.main()
