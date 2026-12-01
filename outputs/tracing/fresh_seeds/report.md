# Fund tracing + hold calculator evaluation (simulated track, synthetic data)

**Naive: 41.3 innocent accounts, ₹101.4L held; Proportional: 2.8 innocent accounts, ₹38.1L held, 79.8% of stolen money still in system captured.**

Seeds [100, 101, 102, 103, 104, 105, 106, 107, 108, 109]; mean ± sd over seeds; sums over every police request (about 141 per seed). Default rule `proportional`, decay 0.85 per hop, min_confidence 0.5.

## Rules vs naive baseline (traced when the bank receives the request, 2-72 h)

| | proportional | fifo | lifo | lowest_intermediate_balance | naive_baseline |
|---|---|---|---|---|---|
| stolen money held ÷ still in system | 79.8% ± 2.1% | 78.2% ± 3.1% | 77.0% ± 3.1% | 60.9% ± 5.3% | 100.0% ± 0.0% |
| tainted funds still in system (sum over requests) | ₹38.5L ± 2.7L | ₹38.5L ± 2.7L | ₹38.5L ± 2.7L | ₹38.5L ± 2.7L | ₹38.5L ± 2.7L |
| tainted funds held | ₹30.7L ± 2.2L | ₹30.1L ± 2.5L | ₹29.7L ± 2.7L | ₹23.5L ± 3.2L | ₹38.5L ± 2.7L |
| innocent ₹ held | ₹0.0L ± 0.0L | ₹0.0L ± 0.0L | ₹0.0L ± 0.0L | ₹0.3L ± 0.1L | ₹10.9L ± 4.3L |
| total ₹ held | ₹38.1L ± 2.7L | ₹37.8L ± 2.8L | ₹38.5L ± 2.7L | ₹38.5L ± 2.7L | ₹101.4L ± 13.7L |
| accounts held | 346.8 ± 31.8 | 155.4 ± 11.2 | 149.6 ± 7.2 | 173.1 ± 9.6 | 396.8 ± 51.5 |
| innocent accounts held | 2.8 ± 2.6 | 6.9 ± 4.6 | 0.0 ± 0.0 | 0.0 ± 0.0 | 41.3 ± 17.7 |
| ... of which flagged likely innocent (review) | 2.8 ± 2.6 | 6.6 ± 4.2 | 0.0 ± 0.0 | 0.0 ± 0.0 | 39.8 ± 16.4 |
| mule accounts wrongly flagged likely innocent | 0.2 ± 0.4 | 0.1 ± 0.3 | 0.0 ± 0.0 | 0.2 ± 0.4 | 0.2 ± 0.4 |
| deep merchants reached by the trace | 2.8 ± 2.6 | 6.9 ± 4.6 | 0.0 ± 0.0 | 0.0 ± 0.0 | 41.1 ± 17.5 |
| deep merchants held | 2.8 ± 2.6 | 6.9 ± 4.6 | 0.0 ± 0.0 | 0.0 ± 0.0 | 41.1 ± 17.5 |

## Merged across complaints (per account, ledger total <= balance; ADR-046)

Complaints in receipt order; each account's lines are summed and capped at its balance, as the SOP engine's ledger does. Innocent ₹ = merged hold beyond the account's true taint from all complaints. Accounts are counted once.

| | proportional | fifo | lifo | lowest_intermediate_balance | naive_baseline |
|---|---|---|---|---|---|
| stolen money held ÷ still in system | 79.8% ± 2.1% | 78.2% ± 3.1% | 77.0% ± 3.1% | 60.7% ± 5.3% | 99.6% ± 0.5% |
| tainted funds held | ₹30.7L ± 2.2L | ₹30.1L ± 2.5L | ₹29.7L ± 2.7L | ₹23.4L ± 3.1L | ₹38.4L ± 2.6L |
| innocent ₹ held | ₹0.0L ± 0.0L | ₹0.0L ± 0.0L | ₹0.0L ± 0.0L | ₹0.3L ± 0.0L | ₹11.0L ± 4.4L |
| total ₹ held | ₹38.1L ± 2.7L | ₹37.7L ± 2.8L | ₹38.4L ± 2.6L | ₹37.0L ± 2.6L | ₹98.9L ± 13.2L |
| accounts held | 280.0 ± 27.8 | 139.0 ± 10.1 | 132.9 ± 6.6 | 146.4 ± 7.4 | 326.0 ± 45.4 |
| innocent accounts held | 2.4 ± 2.1 | 6.6 ± 4.2 | 0.0 ± 0.0 | 0.0 ± 0.0 | 37.9 ± 15.1 |
| accounts with 2+ complaints | 56.4 ± 9.1 | 15.1 ± 2.9 | 15.6 ± 3.0 | 20.6 ± 4.6 | 57.3 ± 11.7 |
| ₹ proposed but cut by the ledger cap | ₹0.0L ± 0.0L | ₹0.1L ± 0.2L | ₹0.1L ± 0.2L | ₹1.5L ± 0.4L | ₹2.5L ± 0.9L |

## Confidence floor trade-off (proportional, decay 0.85 per hop)

| | min_confidence 0.5 | min_confidence 0.3 | min_confidence 0.2 | min_confidence 0.05 |
|---|---|---|---|---|
| stolen money held ÷ still in system | 79.8% ± 2.1% | 80.0% ± 2.1% | 80.0% ± 2.1% | 80.0% ± 2.1% |
| tainted funds held | ₹30.7L ± 2.2L | ₹30.8L ± 2.2L | ₹30.8L ± 2.2L | ₹30.8L ± 2.2L |
| innocent ₹ held | ₹0.0L ± 0.0L | ₹0.0L ± 0.0L | ₹0.0L ± 0.0L | ₹0.0L ± 0.0L |
| total ₹ held | ₹38.1L ± 2.7L | ₹38.5L ± 2.7L | ₹38.5L ± 2.7L | ₹38.5L ± 2.7L |
| accounts held | 346.8 ± 31.8 | 357.4 ± 36.5 | 357.4 ± 36.5 | 357.4 ± 36.5 |
| innocent accounts held | 2.8 ± 2.6 | 4.3 ± 3.5 | 4.3 ± 3.5 | 4.3 ± 3.5 |
| deep merchants reached by the trace | 2.8 ± 2.6 | 4.3 ± 3.5 | 4.3 ± 3.5 | 4.3 ± 3.5 |

## Request delay after the victim credit

| | proportional @ day 0 | naive_baseline @ day 0 | proportional @ day 3 | naive_baseline @ day 3 | proportional @ day 7 | naive_baseline @ day 7 |
|---|---|---|---|---|---|---|
| stolen money held ÷ still in system | 100.0% ± 0.0% | 100.0% ± 0.0% | 59.2% ± 2.1% | 100.0% ± 0.0% | 34.5% ± 2.2% | 100.0% ± 0.0% |
| innocent ₹ held | ₹0.0L ± 0.0L | ₹0.0L ± 0.0L | ₹0.0L ± 0.0L | ₹38.1L ± 11.2L | ₹0.0L ± 0.0L | ₹164.4L ± 25.2L |
| total ₹ held | ₹38.5L ± 2.7L | ₹38.5L ± 2.7L | ₹37.2L ± 2.7L | ₹192.4L ± 23.4L | ₹33.5L ± 2.7L | ₹454.4L ± 49.2L |
| accounts held | 141.4 ± 6.8 | 141.4 ± 6.8 | 568.2 ± 38.7 | 753.4 ± 81.1 | 930.1 ± 69.1 | 1,753.9 ± 139.0 |
| innocent accounts held | 0.0 ± 0.0 | 0.0 ± 0.0 | 5.8 ± 3.6 | 153.1 ± 41.0 | 20.4 ± 7.6 | 681.1 ± 65.7 |
| ... of which flagged likely innocent (review) | 0.0 ± 0.0 | 0.0 ± 0.0 | 5.8 ± 3.6 | 147.1 ± 39.9 | 20.1 ± 7.5 | 645.7 ± 68.5 |
| mule accounts wrongly flagged likely innocent | 0.2 ± 0.4 | 0.2 ± 0.4 | 0.2 ± 0.4 | 0.2 ± 0.4 | 0.2 ± 0.4 | 0.2 ± 0.4 |
| deep merchants reached by the trace | 0.0 ± 0.0 | 0.0 ± 0.0 | 5.8 ± 3.6 | 151.6 ± 41.4 | 20.4 ± 7.6 | 662.1 ± 67.7 |

## Likely-innocent flag on the naive baseline's holds

- innocent accounts the baseline held: 41.3 ± 17.7; flagged likely innocent: 39.8 ± 16.4 (96% over all seeds)
- mule accounts the flag wrongly marks likely innocent: 0.2 ± 0.4

## Caveats

- Ground truth is the simulator's random-order taint (ADR-035): no allocation rule matches it by construction; real tracing has no ground truth at all.
- The main, floor and delay tables trace and score each request alone; the merged table sums lines per account (ADR-046). Day 0 means the request arrives with the victim credit (money not yet moved).
- Innocent ₹ held counts money beyond the account's true taint from all complaints; other victims' money frozen under a complaint is not counted as innocent.
- Genuine merchants are planted 5-10 hops deep with small tainted amounts (ADR-035); real layering is messier. Data ends 10 days after the start, so day-7 traces of late credits see little onward movement.
- Fresh seeds: the defaults were picked on seeds 42-46, not these (ADR-046).
- Holds are proposals only; a human approves every hold (ADR-003).

## Example proposals (proportional, seed 100, one request)

- `SIM-BEN000119` hold ₹3,898: ₹3,898 of the ₹1.7L balance traced from complaint SIM-REQ000127 via 2 hops; confidence 0.85. Path: SIM-MULE000265 -> SIM-BEN000119.
- `SIM-BEN000120` hold ₹2,751: ₹2,751 of the ₹1.2L balance traced from complaint SIM-REQ000127 via 2 hops; confidence 0.85. Path: SIM-MULE000265 -> SIM-BEN000120.
- `SIM-BEN000118` hold ₹879: ₹879 of the ₹39,410 balance traced from complaint SIM-REQ000127 via 2 hops; confidence 0.85. Path: SIM-MULE000265 -> SIM-BEN000118.
- `SIM-MULE000265` hold ₹29: ₹29 of the ₹1,268 balance traced from complaint SIM-REQ000127 via 1 hop; confidence 1.00. Path: SIM-MULE000265.

## Runs

- seed 100: 127160 rows, 31 s
- seed 101: 127459 rows, 32 s
- seed 102: 127951 rows, 32 s
- seed 103: 128099 rows, 32 s
- seed 104: 127763 rows, 32 s
- seed 105: 127850 rows, 32 s
- seed 106: 127937 rows, 32 s
- seed 107: 127897 rows, 32 s
- seed 108: 127775 rows, 31 s
- seed 109: 127337 rows, 32 s

## Re-validation on fresh seeds (ADR-046)

**Pass rule (pre-registered): defaults re-validated.**

- main: innocent_accounts_held default 2.8 vs naive 41.3: pass
- main: innocent_inr_held default 1.7 vs naive 1,092,150.8: pass
- merged: innocent_accounts_held default 2.4 vs naive 37.9: pass
- merged: innocent_inr_held default 10.3 vs naive 1,101,900.5: pass
- main fifo: capture 78.2% vs 79.8%, innocent accounts 6.9 vs 2.8: does not beat
- main lifo: capture 77.0% vs 79.8%, innocent accounts 0.0 vs 2.8: does not beat
- main lowest_intermediate_balance: capture 60.9% vs 79.8%, innocent accounts 0.0 vs 2.8: does not beat
- floor 0.3 proportional: capture 80.0% vs 79.8%, innocent accounts 4.3 vs 2.8: does not beat
- floor 0.2 proportional: capture 80.0% vs 79.8%, innocent accounts 4.3 vs 2.8: does not beat
- floor 0.05 proportional: capture 80.0% vs 79.8%, innocent accounts 4.3 vs 2.8: does not beat
