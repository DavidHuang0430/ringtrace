# Walk-through 1: First time the pattern is seen — memory connects two steps

- Event: `evt-0127` at 2026-11-02T01:58:00Z (approval, 0.0 USD)
- Account: `acct_f9f6e14054` / wallet `0xb4b246db17cff231da672932bf3f7f288af93aac`
- Decision: **block**
- Pattern cited: `P-DRAIN-HOPPER`
- Meko conversation id: `evt01270-0000-0000-0000-000000000000`
- Ring `RING-1` (P-DRAIN-HOPPER): shared memory caught_before_takeover at step 4/5 (early 1 steps).
- Baseline (no Meko): caught_at_takeover at step 5/5 (early 0).

## Why this decision

- young account previously made a probe transfer and is now granting an approval

## Signals written by the watcher agents

- **AuthorityAgent** / `unlimited_approval`: [SIGNAL] agent=AuthorityAgent type=unlimited_approval event=evt-0127 account=acct_f9f6e14054 wallet=0xb4b246db17cff231da672932bf3f7f288af93aac device=dev_8f4499a3ed41 amount_usd=0.0 token=USDC counterparty=0xcecb2bb0449a179248b2e1dc44e7bb3f71293bb6 channel=chain funding=fresh-wallet new_account=True new_device=True note=unlimited token approval granted to an unknown spender. token approval observed.

## What Meko returned

### Query on `signals`

`acct_f9f6e14054 0xb4b246db17cff231da672932bf3f7f288af93aac`

- (memory, score 0.7183, agent `ProbeAgent`) `350a568f-1147-41d8-973f-eed1ebb9650a`: [SIGNAL] agent=ProbeAgent type=first_seen event=evt-0108 account=acct_f9f6e14054 wallet=0xb4b246db17cff231da672932bf3f7f288af93aac device=dev_8f4499a3ed41 amount_usd=0.0 token=USDC counterparty= channel=login funding=mixer new_account=True new_device=True note=first login of a...
- (memory, score 0.7163, agent `ProbeAgent`) `f4e8c503-7540-44ed-b1fe-23085c59ca0f`: [SIGNAL] agent=ProbeAgent type=new_device event=evt-0112 account=acct_f9f6e14054 wallet=0xb4b246db17cff231da672932bf3f7f288af93aac device=dev_8f4499a3ed41 amount_usd=0.0 token=USDC counterparty= channel=login funding=fresh-wallet new_account=True new_device=True note=new devic...
- (memory, score 0.703, agent `ProbeAgent`) `cfbf8b04-3c1c-4bfe-9287-b60454261c84`: [SIGNAL] agent=ProbeAgent type=probe_transfer event=evt-0119 account=acct_f9f6e14054 wallet=0xb4b246db17cff231da672932bf3f7f288af93aac device=dev_8f4499a3ed41 amount_usd=8.5 token=USDC counterparty=0x798e98091642e46a5ba08e36517db399268f1642 channel=payment funding=mixer new_ac...
- (memory, score 0.6907, agent `ProbeAgent`) `91fec977-bfe4-465e-8aea-69824d08f650`: [SIGNAL] agent=ProbeAgent type=risky_funding event=evt-0108 account=acct_f9f6e14054 wallet=0xb4b246db17cff231da672932bf3f7f288af93aac device=dev_8f4499a3ed41 amount_usd=0.0 token=USDC counterparty= channel=login funding=mixer new_account=True new_device=True note=first login o...

### Query on `patterns`

`Confirmed attack pattern P-DRAIN-HOPPER young wallet probe transfer unlimited approval drain`

No hits passed the score / identifier filter.

### Query on `patterns`

`Confirmed attack pattern P-AUTHORITY-RUG authority change liquidity probe rug pull`

No hits passed the score / identifier filter.

## Memories written after the decision

- signal by `AuthorityAgent` kind=unlimited_approval id=`6e089e8f-58d9-4196-b7a0-155f28946117`
- decision by `DeciderAgent` kind=— id=`baf00d71-b236-4b2c-a1e4-d7e3c15fdb0d`
- pattern by `None` kind=P-DRAIN-HOPPER id=`7a79ad54-dac6-4c0f-a4ce-f523584cce41`

## Where to inspect this in Meko

- Signals datapack: http://127.0.0.1:7777/datapacks/a90ead19-352c-4b2d-bf2d-da7e8c817994
- Patterns datapack: http://127.0.0.1:7777/datapacks/a15616d4-e620-490f-b250-7bf95b3dd4c7
Open the datapack, search for the account or wallet above, and read the decision trace / call log for the conversation id.

## What a judge should see in two minutes

The action is not a black box: every block or step-up names the earlier signals or the confirmed pattern it reused. The baseline run, which cannot see those earlier signals, either waits until the takeover transfer or misses the early step entirely.
