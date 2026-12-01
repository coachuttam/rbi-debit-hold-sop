# Sensitivity to simulator assumptions (synthetic data; ADR-046 item 3)

One assumption at a time, seeds [42, 43, 44, 45, 46]; mean ± sd over seeds. Tracing: proportional at min_confidence 0.5, merged per account. SOP: 90-day run, normal staff.

## reply_rates_genuine (`workflow`: responses.genuine)

| | {"genuine": 0.55, "partial": 0.25, "none": 0.2} | {"genuine": 0.75, "partial": 0.15, "none": 0.1} (base) | {"genuine": 0.9, "partial": 0.07, "none": 0.03} |
|---|---|---|---|
| tracing capture | 80.1% ± 2.0% | 80.1% ± 2.0% | 80.1% ± 2.0% |
| tracing innocent ₹ held | ₹0.0L ± 0.0L | ₹0.0L ± 0.0L | ₹0.0L ± 0.0L |
| tracing innocent accounts held | 1.0 ± 1.4 | 1.0 ± 1.4 | 1.0 ± 1.4 |
| genuine-customer ₹ held at day 90 | ₹8.0L ± 5.6L | ₹5.3L ± 5.5L | ₹2.5L ± 2.7L |
| mule ₹ released | ₹19.7L ± 2.2L | ₹19.7L ± 2.2L | ₹19.8L ± 2.2L |
| genuine explained: median days to release | 7.4 ± 0.3 | 7.6 ± 0.7 | 7.2 ± 0.3 |
| tracing innocent accounts caught by the review flag | 1.0 ± 1.4 | 1.0 ± 1.4 | 1.0 ± 1.4 |
| tracing total ₹ held | ₹37.9L ± 2.4L | ₹37.9L ± 2.4L | ₹37.9L ± 2.4L |
| naive: innocent accounts held | 27.4 ± 14.4 | 27.4 ± 14.4 | 27.4 ± 14.4 |
| naive: innocent ₹ held | ₹7.4L ± 5.2L | ₹7.4L ± 5.2L | ₹7.4L ± 5.2L |
| naive: total ₹ held | ₹89.6L ± 11.7L | ₹89.6L ± 11.7L | ₹89.6L ± 11.7L |
| advantage over naive: innocent accounts | 26.4 ± 13.6 | 26.4 ± 13.6 | 26.4 ± 13.6 |
| advantage over naive: innocent ₹ | ₹7.4L ± 5.2L | ₹7.4L ± 5.2L | ₹7.4L ± 5.2L |
| advantage over naive: total ₹ held | ₹51.7L ± 9.8L | ₹51.7L ± 9.8L | ₹51.7L ± 9.8L |

**Assumption-dependent:** genuine-customer ₹ held at day 90: moves up to 53% of its base value

## police_continue_share (`workflow`: police_direction.continue_share)

| | 0.5 | 0.8 (base) | 0.95 |
|---|---|---|---|
| tracing capture | 80.1% ± 2.0% | 80.1% ± 2.0% | 80.1% ± 2.0% |
| tracing innocent ₹ held | ₹0.0L ± 0.0L | ₹0.0L ± 0.0L | ₹0.0L ± 0.0L |
| tracing innocent accounts held | 1.0 ± 1.4 | 1.0 ± 1.4 | 1.0 ± 1.4 |
| genuine-customer ₹ held at day 90 | ₹4.2L ± 5.1L | ₹5.3L ± 5.5L | ₹5.3L ± 5.5L |
| mule ₹ released | ₹24.7L ± 2.2L | ₹19.7L ± 2.2L | ₹16.7L ± 3.3L |
| genuine explained: median days to release | 7.6 ± 0.7 | 7.6 ± 0.7 | 7.6 ± 0.7 |
| tracing innocent accounts caught by the review flag | 1.0 ± 1.4 | 1.0 ± 1.4 | 1.0 ± 1.4 |
| tracing total ₹ held | ₹37.9L ± 2.4L | ₹37.9L ± 2.4L | ₹37.9L ± 2.4L |
| naive: innocent accounts held | 27.4 ± 14.4 | 27.4 ± 14.4 | 27.4 ± 14.4 |
| naive: innocent ₹ held | ₹7.4L ± 5.2L | ₹7.4L ± 5.2L | ₹7.4L ± 5.2L |
| naive: total ₹ held | ₹89.6L ± 11.7L | ₹89.6L ± 11.7L | ₹89.6L ± 11.7L |
| advantage over naive: innocent accounts | 26.4 ± 13.6 | 26.4 ± 13.6 | 26.4 ± 13.6 |
| advantage over naive: innocent ₹ | ₹7.4L ± 5.2L | ₹7.4L ± 5.2L | ₹7.4L ± 5.2L |
| advantage over naive: total ₹ held | ₹51.7L ± 9.8L | ₹51.7L ± 9.8L | ₹51.7L ± 9.8L |

**Assumption-dependent:** none

## victims_per_mule (`simulator`: mules.fan_in_senders)

| | [3, 8] | [8, 25] (base) | [25, 50] |
|---|---|---|---|
| tracing capture | 79.0% ± 3.3% | 80.1% ± 2.0% | 78.9% ± 3.2% |
| tracing innocent ₹ held | ₹0.0L ± 0.0L | ₹0.0L ± 0.0L | ₹0.0L ± 0.0L |
| tracing innocent accounts held | 12.6 ± 2.8 | 1.0 ± 1.4 | 0.0 ± 0.0 |
| genuine-customer ₹ held at day 90 | ₹1.8L ± 2.0L | ₹5.3L ± 5.5L | ₹5.6L ± 2.9L |
| mule ₹ released | ₹13.7L ± 3.5L | ₹19.7L ± 2.2L | ₹52.3L ± 22.6L |
| genuine explained: median days to release | 7.3 ± 0.6 | 7.6 ± 0.7 | 7.6 ± 0.5 |
| tracing innocent accounts caught by the review flag | 11.8 ± 2.5 | 1.0 ± 1.4 | 0.0 ± 0.0 |
| tracing total ₹ held | ₹37.8L ± 0.5L | ₹37.9L ± 2.4L | ₹38.0L ± 1.5L |
| naive: innocent accounts held | 42.0 ± 12.8 | 27.4 ± 14.4 | 31.6 ± 20.9 |
| naive: innocent ₹ held | ₹11.5L ± 3.6L | ₹7.4L ± 5.2L | ₹9.5L ± 6.5L |
| naive: total ₹ held | ₹90.3L ± 7.8L | ₹89.6L ± 11.7L | ₹106.1L ± 22.6L |
| advantage over naive: innocent accounts | 29.4 ± 10.2 | 26.4 ± 13.6 | 31.6 ± 20.9 |
| advantage over naive: innocent ₹ | ₹11.5L ± 3.6L | ₹7.4L ± 5.2L | ₹9.5L ± 6.5L |
| advantage over naive: total ₹ held | ₹52.5L ± 7.8L | ₹51.7L ± 9.8L | ₹68.2L ± 21.5L |

**Assumption-dependent:** tracing innocent ₹ held: moves up to 3318% of its base value; tracing innocent accounts held: moves up to 1160% of its base value; genuine-customer ₹ held at day 90: moves up to 65% of its base value; mule ₹ released: moves up to 165% of its base value

## request_delay_hours (`simulator`: police.report_delay_hours)

| | [2, 24] | [2, 72] (base) | [72, 168] |
|---|---|---|---|
| tracing capture | 96.4% ± 1.2% | 80.1% ± 2.0% | 45.2% ± 2.2% |
| tracing innocent ₹ held | ₹0.0L ± 0.0L | ₹0.0L ± 0.0L | ₹0.0L ± 0.0L |
| tracing innocent accounts held | 0.0 ± 0.0 | 1.0 ± 1.4 | 11.2 ± 3.8 |
| genuine-customer ₹ held at day 90 | ₹3.0L ± 3.6L | ₹5.3L ± 5.5L | ₹4.0L ± 2.4L |
| mule ₹ released | ₹32.2L ± 6.5L | ₹19.7L ± 2.2L | ₹23.0L ± 6.2L |
| genuine explained: median days to release | 7.7 ± 0.4 | 7.6 ± 0.7 | 7.7 ± 0.8 |
| tracing innocent accounts caught by the review flag | 0.0 ± 0.0 | 1.0 ± 1.4 | 11.0 ± 3.7 |
| tracing total ₹ held | ₹38.2L ± 2.3L | ₹37.9L ± 2.4L | ₹35.3L ± 2.5L |
| naive: innocent accounts held | 0.2 ± 0.4 | 27.4 ± 14.4 | 274.8 ± 23.1 |
| naive: innocent ₹ held | ₹0.1L ± 0.0L | ₹7.4L ± 5.2L | ₹107.4L ± 6.6L |
| naive: total ₹ held | ₹45.5L ± 4.5L | ₹89.6L ± 11.7L | ₹313.3L ± 21.7L |
| advantage over naive: innocent accounts | 0.2 ± 0.4 | 26.4 ± 13.6 | 263.6 ± 26.1 |
| advantage over naive: innocent ₹ | ₹0.1L ± 0.0L | ₹7.4L ± 5.2L | ₹107.4L ± 6.6L |
| advantage over naive: total ₹ held | ₹7.3L ± 2.5L | ₹51.7L ± 9.8L | ₹278.0L ± 20.0L |

**Assumption-dependent:** tracing innocent ₹ held: moves up to 372% of its base value; tracing innocent accounts held: moves up to 1020% of its base value; mule ₹ released: moves up to 63% of its base value

## Claims we can make

Synthetic data; each claim holds over every level tested here, one assumption varied at a time, seeds [42, 43, 44, 45, 46].

- **Capture depends on request delay** (hours from the victim's debit to the request at the bank): 96% at [2, 24], 80% at [2, 72] (base), 45% at [72, 168]. Quote capture only with the delay.
- **Innocent ₹ held stays about ₹0 at every level:** at most ₹1,138 in any single run (proportional, merged per account).
- **Innocent accounts held depend on the assumptions:** 0.0 to 12.6 a seed across levels (more with few victims per mule or late requests). The likely-innocent review flag catches 139 of 144 (97%) before a hold.
- **Better than naive tracing at every level:** at the least favourable level it still holds 0.2 fewer innocent accounts, ₹0.1L less innocent money and ₹7.3L less in total a seed.
- **Genuine customers who explain are released in a median of at most 7.7 days** at every level (target 14).
- **Not claimed as fixed numbers** (assumption-dependent): genuine-customer ₹ held at day 90, mule ₹ released, tracing innocent accounts held. Quote them with the assumption they depend on.

## Runs

45 runs, 2001 s.
