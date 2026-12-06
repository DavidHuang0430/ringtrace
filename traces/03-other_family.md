# Walk-through 3: A second family, explained from shared signals

- Event: `evt-0327` at 2026-11-03T08:58:00Z (support_contact, 0.0 USD)
- Account: `acct_b2b43a6cf6` / wallet `0x23b0caec72a82bf12ace4b22f44c0a2011ab1e23`
- Decision: **step_up**
- Meko conversation id: `evt03270-0000-0000-0000-000000000000`
- Ring `RING-2` (P-ATO-RESET): shared memory caught_before_takeover at step 3/5 (early 2 steps).
- Baseline (no Meko): caught_at_takeover at step 5/5 (early 0).

## Why this decision

- support contact after a password reset from a new device

## Signals written by the watcher agents

- **AuthorityAgent** / `support_contact`: [SIGNAL] agent=AuthorityAgent type=support_contact event=evt-0327 account=acct_b2b43a6cf6 wallet=0x23b0caec72a82bf12ace4b22f44c0a2011ab1e23 device=dev_6e54031d447d amount_usd=0.0 token=USDT counterparty= channel=support funding=fresh-wallet new_account=True new_device=True note=support chat asks to speed up a withdrawal after a reset. support channel contact.

## What Meko returned

### Query on `signals`

`acct_b2b43a6cf6 0x23b0caec72a82bf12ace4b22f44c0a2011ab1e23`

- (memory, score 0.7509, agent `AuthorityAgent`) `5e39c825-3fef-45ac-ba34-5dd813032441`: [SIGNAL] agent=AuthorityAgent type=password_reset event=evt-0325 account=acct_b2b43a6cf6 wallet=0x23b0caec72a82bf12ace4b22f44c0a2011ab1e23 device=dev_6e54031d447d amount_usd=0.0 token=USDT counterparty= channel=login funding=fresh-wallet new_account=True new_device=True note=p...
- (memory, score 0.7228, agent `ProbeAgent`) `534ceed8-69fa-4c18-b712-50f164ef5042`: [SIGNAL] agent=ProbeAgent type=first_seen event=evt-0317 account=acct_b2b43a6cf6 wallet=0x23b0caec72a82bf12ace4b22f44c0a2011ab1e23 device=dev_6e54031d447d amount_usd=0.0 token=USDT counterparty= channel=login funding=fresh-wallet new_account=True new_device=True note=login fro...
- (memory, score 0.6991, agent `ProbeAgent`) `5f3b66a5-9cb2-464f-bc1c-ade7a2745dc4`: [SIGNAL] agent=ProbeAgent type=risky_funding event=evt-0317 account=acct_b2b43a6cf6 wallet=0x23b0caec72a82bf12ace4b22f44c0a2011ab1e23 device=dev_6e54031d447d amount_usd=0.0 token=USDT counterparty= channel=login funding=fresh-wallet new_account=True new_device=True note=login ...

### Query on `patterns`

`Confirmed attack pattern P-ATO-RESET new device password reset test withdrawal takeover`

- (memory, score 0.7253, agent `DeciderAgent`) `7a79ad54-dac6-4c0f-a4ce-f523584cce41`: [PATTERN] pattern=P-DRAIN-HOPPER confirmed_from=acct_f9f6e14054 account_example=acct_f9f6e14054 wallet_example=0xb4b246db17cff231da672932bf3f7f288af93aac event=evt-0127. Young wallet, tiny probe transfer, unlimited approval, then a large drain. Reuse this pattern when later yo...

## Memories written after the decision

- signal by `AuthorityAgent` kind=support_contact id=`59f4c0d9-2dc6-47a3-82e7-155c5a0ee6dd`
- decision by `DeciderAgent` kind=— id=`5ccf1887-6f56-480b-8678-1abe8644d0b6`

## Where to inspect this in Meko

- Signals datapack: http://127.0.0.1:7777/datapacks/a90ead19-352c-4b2d-bf2d-da7e8c817994
- Patterns datapack: http://127.0.0.1:7777/datapacks/a15616d4-e620-490f-b250-7bf95b3dd4c7
Open the datapack, search for the account or wallet above, and read the decision trace / call log for the conversation id.

## What a judge should see in two minutes

The action is not a black box: every block or step-up names the earlier signals or the confirmed pattern it reused. The baseline run, which cannot see those earlier signals, either waits until the takeover transfer or misses the early step entirely.
