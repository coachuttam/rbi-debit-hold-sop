"""Evaluation metrics and the rules baseline on a hand-made test panel."""

import pandas as pd

from mule_sop.detection.evaluate import RuleSettings, evaluate, flag, rules_score, subsample_mules

D1, D2 = pd.Timestamp("2022-09-08"), pd.Timestamp("2022-09-09")
OPEN = pd.Timestamp("2022-09-01")


def panel() -> pd.DataFrame:
    """Day 1: M1 top, L1 second. Day 2: M2 top. 100 normals per day score 0."""
    rows = [
        ("M1", D1, 0.9, "mule", "fast", "student", 5),
        ("L1", D1, 0.8, "genuine_lookalike", None, "student", 10),
        ("L2", D1, 0.1, "genuine_lookalike", None, "salaried", 900),
        ("M2", D2, 0.95, "mule", "slow_drain", "homemaker", 20),
        ("M3", D2, 0.05, "mule", "fast", "student", 20),
    ]
    for day in (D1, D2):
        rows += [(f"N{i}", day, 0.0, "normal", None, "salaried", 999) for i in range(100)]
    cols = ["account_id", "score_date", "s", "label", "variant", "occupation", "account_age_days"]
    p = pd.DataFrame(rows, columns=cols)
    p = p.assign(role="x", open_date=OPEN)
    p.loc[p["account_id"] == "L2", "open_date"] = D1 - pd.Timedelta(days=900)  # old account
    return p


def test_flag_takes_budget_share_per_day_at_least_one() -> None:
    p = panel()
    assert set(flag(p, "s", 0.001)["account_id"]) == {"M1", "M2"}  # 1 per day
    # 2% of 102 active accounts = 3 flags a day: M1, L1, L2; then M2, M3 and one normal
    flagged = flag(p, "s", 0.02)
    assert len(flagged) == 6 and {"M1", "L1", "L2", "M2", "M3"} <= set(flagged["account_id"])


def test_metrics() -> None:
    first_credit = pd.Series({"M1": pd.Timestamp("2022-09-06"), "M2": pd.Timestamp("2022-09-07")})
    m = evaluate(panel(), "s", 0.001, first_credit)
    assert m["recall"] == 2 / 3 and m["recall_fast"] == 0.5 and m["recall_slow_drain"] == 1.0
    assert m["median_days_open_to_flag"] == 7.5  # 7 and 8 days
    assert m["median_days_first_credit_to_flag"] == 2.0
    assert m["fp_rate_lookalike"] == 0.0 and m["fp_rate_normal"] == 0.0
    assert m["flagged_accounts"] == 2 and m["precision"] == 1.0 and m["flags_per_day"] == 1.0
    assert m["flagged_synthetic_fast"] == 1 and m["accounts_synthetic_fast"] == 2
    assert m["flagged_synthetic_slow_drain"] == 1 and m["accounts_normal_synthetic"] == 100
    assert m["active_mules_per_day"] == 1.5  # M1 on day 1; M2, M3 on day 2
    m = evaluate(panel(), "s", 0.01, first_credit)  # 2 flags on day 1 (102 active)
    assert m["fp_rate_lookalike"] == 0.5 and m["fp_lookalike_student"] == 1.0
    assert m["fp_lookalike_salaried"] == 0.0 and m["fp_lookalike_new"] == 1.0


def test_rules_score_counts_hits() -> None:
    p = pd.DataFrame(
        {
            "receiver_new_senders_7d": [9, 0],
            "pass_through_ratio_3d_asof": [0.95, 0.1],
            "credit_sum_3d_asof": [50_000, 100],
            "is_hub": [1.0, 0.0],
            "profile_excess": [5.0, 0.2],
        }
    )
    s = RuleSettings(
        min_new_senders_7d=5, min_pass_through_3d=0.8, min_credit_3d=10_000, min_profile_excess=3
    )
    score = rules_score(p, s)
    assert 4 <= score[0] < 5 and 0 <= score[1] < 1


def test_subsample_keeps_share_per_variant_and_all_genuine_rows() -> None:
    rows = [(f"F{i}", "mule", "fast") for i in range(50)] + [
        (f"S{i}", "mule", "slow_drain") for i in range(50)
    ]
    rows += [(f"N{i}", "normal", None) for i in range(9_900)]
    test = pd.DataFrame(rows, columns=["account_id", "label", "variant"])
    out = subsample_mules(test, 0.002, seed=0)
    mules = out[out["label"] == "mule"]
    assert (out["label"] == "normal").sum() == 9_900
    assert 15 <= len(mules) <= 25  # ~0.2% of ~9,920 rows
    assert set(mules["variant"]) == {"fast", "slow_drain"}
