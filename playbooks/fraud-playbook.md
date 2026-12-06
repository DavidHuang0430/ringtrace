# RingTrace fraud playbook

This knowledge file is uploaded into the `ringtrace-patterns` Meko datapack. Agents search it when they score an event.

## Pattern P-DRAIN-HOPPER

A brand-new or very young wallet is funded from a mixer or a fresh source. It first makes a tiny probe transfer (typically under 25 USD) to a later destination, then grants an unlimited token approval to an unknown spender, then drains a large balance to the probed destination. Single steps look harmless. The combination is the attack. When this pattern has been confirmed once, later young wallets that probe and then approve should be blocked before the drain.

## Pattern P-ATO-RESET

Account takeover rarely happens in one step. The attacker signs in from a new device and an unusual location, requests a password reset, sometimes messages support to hurry a withdrawal, sends a small test withdrawal, then withdraws the rest. A password reset alone on a long-lived account from its usual device is usually benign. A reset from a new device followed by a test withdrawal is not.

## Pattern P-AUTHORITY-RUG

Mint or freeze authority moves to a fresh key. A small liquidity probe follows, then an approval, then a large rug pull. A scheduled authority rotation on a known, long-lived project with no probe and no drain is usually benign.

## What to store in memory

Store risk signals and confirmed patterns, not every raw event. A signal should name the account, wallet, device, amount, counterparty, and the signal type (`probe_transfer`, `unlimited_approval`, `password_reset`, `authority_change`, `new_device_login`, `large_outflow`).

## Explaining a decision

Every block or step-up must point at the memories or playbook rules that justified it, so an analyst can answer "why?" in two minutes.
