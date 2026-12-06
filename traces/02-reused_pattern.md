# Walk-through 2: The same pattern comes back — confirmed memory fires earlier

- Event: `evt-1051` at 2026-11-08T06:51:00Z (transfer, 8.5 USD)
- Account: `acct_a2bb82d4e3` / wallet `0xc3f559842c5913e64f66aba93170ca1ae1d19efa`
- Decision: **step_up**
- Pattern cited: `P-DRAIN-HOPPER`
- Meko conversation id: `evt10510-0000-0000-0000-000000000000`
- Ring `RING-4` (P-DRAIN-HOPPER): shared memory caught_before_takeover at step 3/5 (early 2 steps).
- Baseline (no Meko): caught_at_takeover at step 5/5 (early 0).

## Why this decision

- known hopper-drain pattern: probe-sized transfer from a risky funding source

## Signals written by the watcher agents

- **ProbeAgent** / `probe_transfer`: [SIGNAL] agent=ProbeAgent type=probe_transfer event=evt-1051 account=acct_a2bb82d4e3 wallet=0xc3f559842c5913e64f66aba93170ca1ae1d19efa device=dev_8615974041e6 amount_usd=8.5 token=SOL counterparty=0x4e5f602714cb5405dcd232da2047517070007daa channel=payment funding=mixer new_account=True new_device=True note=tiny probe transfer to the later drain destination. small transfer from a young account.

## What Meko returned

### Query on `signals`

`acct_a2bb82d4e3 0xc3f559842c5913e64f66aba93170ca1ae1d19efa`

- (memory, score 0.7212, agent `ProbeAgent`) `1fe9cbc4-4b0b-458c-ab54-12b6c808be7b`: [SIGNAL] agent=ProbeAgent type=first_seen event=evt-1034 account=acct_a2bb82d4e3 wallet=0xc3f559842c5913e64f66aba93170ca1ae1d19efa device=dev_8615974041e6 amount_usd=0.0 token=SOL counterparty= channel=login funding=mixer new_account=True new_device=True note=first login of a ...
- (memory, score 0.7154, agent `ProbeAgent`) `c0779def-61ca-4f15-a988-33dae7f6339f`: [SIGNAL] agent=ProbeAgent type=new_device event=evt-1044 account=acct_a2bb82d4e3 wallet=0xc3f559842c5913e64f66aba93170ca1ae1d19efa device=dev_8615974041e6 amount_usd=0.0 token=SOL counterparty= channel=login funding=fresh-wallet new_account=True new_device=True note=new device...
- (memory, score 0.6896, agent `ProbeAgent`) `952f8fd1-1389-44f6-b102-d67ecb59bc47`: [SIGNAL] agent=ProbeAgent type=risky_funding event=evt-1034 account=acct_a2bb82d4e3 wallet=0xc3f559842c5913e64f66aba93170ca1ae1d19efa device=dev_8615974041e6 amount_usd=0.0 token=SOL counterparty= channel=login funding=mixer new_account=True new_device=True note=first login of...

### Query on `patterns`

`Confirmed attack pattern P-DRAIN-HOPPER young wallet probe transfer unlimited approval drain`

- (memory, score 0.8704, agent `DeciderAgent`) `7a79ad54-dac6-4c0f-a4ce-f523584cce41`: [PATTERN] pattern=P-DRAIN-HOPPER confirmed_from=acct_f9f6e14054 account_example=acct_f9f6e14054 wallet_example=0xb4b246db17cff231da672932bf3f7f288af93aac event=evt-0127. Young wallet, tiny probe transfer, unlimited approval, then a large drain. Reuse this pattern when later yo...
- (memory, score 0.8674, agent `DeciderAgent`) `628cb8f6-ec10-4baf-842b-57b8934a03dd`: [PATTERN] pattern=P-DRAIN-HOPPER confirmed_from=acct_e208f4d192 account_example=acct_e208f4d192 wallet_example=0xaf6f3bfedf5c195cadd9eae565da9b4c3671080f event=evt-0549. Young wallet, tiny probe transfer, unlimited approval, then a large drain. Reuse this pattern when later yo...
- (memory, score 0.8576, agent `DeciderAgent`) `4ddfce68-bcdc-4131-9a33-56c117ddb974`: [PATTERN] pattern=P-DRAIN-HOPPER confirmed_from=acct_b2b43a6cf6 account_example=acct_b2b43a6cf6 wallet_example=0x23b0caec72a82bf12ace4b22f44c0a2011ab1e23 event=evt-0336. Young wallet, tiny probe transfer, unlimited approval, then a large drain. Reuse this pattern when later yo...

### Query on `patterns`

`Confirmed attack pattern P-ATO-RESET new device password reset test withdrawal takeover`

- (memory, score 0.7191, agent `DeciderAgent`) `7a79ad54-dac6-4c0f-a4ce-f523584cce41`: [PATTERN] pattern=P-DRAIN-HOPPER confirmed_from=acct_f9f6e14054 account_example=acct_f9f6e14054 wallet_example=0xb4b246db17cff231da672932bf3f7f288af93aac event=evt-0127. Young wallet, tiny probe transfer, unlimited approval, then a large drain. Reuse this pattern when later yo...
- (memory, score 0.7178, agent `DeciderAgent`) `4ddfce68-bcdc-4131-9a33-56c117ddb974`: [PATTERN] pattern=P-DRAIN-HOPPER confirmed_from=acct_b2b43a6cf6 account_example=acct_b2b43a6cf6 wallet_example=0x23b0caec72a82bf12ace4b22f44c0a2011ab1e23 event=evt-0336. Young wallet, tiny probe transfer, unlimited approval, then a large drain. Reuse this pattern when later yo...
- (memory, score 0.7095, agent `DeciderAgent`) `628cb8f6-ec10-4baf-842b-57b8934a03dd`: [PATTERN] pattern=P-DRAIN-HOPPER confirmed_from=acct_e208f4d192 account_example=acct_e208f4d192 wallet_example=0xaf6f3bfedf5c195cadd9eae565da9b4c3671080f event=evt-0549. Young wallet, tiny probe transfer, unlimited approval, then a large drain. Reuse this pattern when later yo...

### Query on `patterns`

`Confirmed attack pattern P-AUTHORITY-RUG authority change liquidity probe rug pull`

- (memory, score 0.6765, agent `DeciderAgent`) `7a79ad54-dac6-4c0f-a4ce-f523584cce41`: [PATTERN] pattern=P-DRAIN-HOPPER confirmed_from=acct_f9f6e14054 account_example=acct_f9f6e14054 wallet_example=0xb4b246db17cff231da672932bf3f7f288af93aac event=evt-0127. Young wallet, tiny probe transfer, unlimited approval, then a large drain. Reuse this pattern when later yo...
- (memory, score 0.6709, agent `DeciderAgent`) `628cb8f6-ec10-4baf-842b-57b8934a03dd`: [PATTERN] pattern=P-DRAIN-HOPPER confirmed_from=acct_e208f4d192 account_example=acct_e208f4d192 wallet_example=0xaf6f3bfedf5c195cadd9eae565da9b4c3671080f event=evt-0549. Young wallet, tiny probe transfer, unlimited approval, then a large drain. Reuse this pattern when later yo...
- (memory, score 0.6653, agent `DeciderAgent`) `4ddfce68-bcdc-4131-9a33-56c117ddb974`: [PATTERN] pattern=P-DRAIN-HOPPER confirmed_from=acct_b2b43a6cf6 account_example=acct_b2b43a6cf6 wallet_example=0x23b0caec72a82bf12ace4b22f44c0a2011ab1e23 event=evt-0336. Young wallet, tiny probe transfer, unlimited approval, then a large drain. Reuse this pattern when later yo...

## Memories written after the decision

- signal by `ProbeAgent` kind=probe_transfer id=`f609eab5-5a1e-4fb7-bdde-c09130a6c5e4`
- decision by `DeciderAgent` kind=— id=`f9ad25ed-9f38-4f62-b4de-c53c816aff00`

## Where to inspect this in Meko

- Signals datapack: http://127.0.0.1:7777/datapacks/a90ead19-352c-4b2d-bf2d-da7e8c817994
- Patterns datapack: http://127.0.0.1:7777/datapacks/a15616d4-e620-490f-b250-7bf95b3dd4c7
Open the datapack, search for the account or wallet above, and read the decision trace / call log for the conversation id.

## What a judge should see in two minutes

The action is not a black box: every block or step-up names the earlier signals or the confirmed pattern it reused. The baseline run, which cannot see those earlier signals, either waits until the takeover transfer or misses the early step entirely.
