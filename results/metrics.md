# RingTrace results

Same seeded stream, two modes: **baseline** (current event only, no Meko) and **shared** (agents read and write Meko memory).

## Headline metrics

| Metric | Baseline (no shared memory) | Shared memory (Meko) | Delta |
| --- | ---: | ---: | ---: |
| Events | 2000 | 2000 | |
| Planted attack rings | 6 | 6 | |
| Blocks | 6 | 13 | +7 |
| Step-ups | 0 | 4 | +4 |
| Caught before takeover | 0 | 6 | +6 |
| Caught at takeover (early_steps = 0) | 6 | 0 | -6 |
| Missed rings | 0 | 0 | +0 |
| Ring recall | 100.00% | 100.00% | |
| False-positive events | 0 | 0 | +0 |
| False-positive accounts | 0 | 0 | +0 |
| Mean early steps (all caught rings) | 0.000 | 1.833 | +1.833 |
| Mean early steps (only before takeover) | — | 1.833 | — |

## Per-ring early detection

| Ring | Pattern | Baseline status | Baseline step / early | Shared status | Shared step / early |
| --- | --- | --- | --- | --- | --- |
| RING-1 | P-DRAIN-HOPPER | caught_at_takeover | step 5/5 (early 0, block) | caught_before_takeover | step 4/5 (early 1, block) |
| RING-2 | P-ATO-RESET | caught_at_takeover | step 5/5 (early 0, block) | caught_before_takeover | step 3/5 (early 2, step_up) |
| RING-3 | P-AUTHORITY-RUG | caught_at_takeover | step 4/4 (early 0, block) | caught_before_takeover | step 2/4 (early 2, step_up) |
| RING-4 | P-DRAIN-HOPPER | caught_at_takeover | step 5/5 (early 0, block) | caught_before_takeover | step 3/5 (early 2, step_up) |
| RING-5 | P-ATO-RESET | caught_at_takeover | step 5/5 (early 0, block) | caught_before_takeover | step 3/5 (early 2, step_up) |
| RING-6 | P-AUTHORITY-RUG | caught_at_takeover | step 4/4 (early 0, block) | caught_before_takeover | step 2/4 (early 2, block) |

Early steps = takeover step minus the first block or step-up step. Larger is earlier.
