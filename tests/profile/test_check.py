"""Profile check (B) on made-up accounts."""

import pandas as pd

from mule_sop.profile.check import ProfileSettings, profile_check

S = ProfileSettings(
    window_days=14, allowance={"student": 1.0, "self_employed": 3.0}, default_allowance=1.5
)
ACCOUNTS = pd.DataFrame(
    {
        "account_id": ["STU", "MER", "LOW", "NOINC"],
        "occupation": ["student", "self_employed", "student", "student"],
        "declared_income": [60_000.0, 600_000.0, 60_000.0, 0.0],
    }
)


def run(credits: dict[str, float]) -> pd.DataFrame:
    f = pd.DataFrame({"account_id": list(credits), "credit_sum_14d_asof": list(credits.values())})
    return profile_check(f, ACCOUNTS, S).set_index(f["account_id"])


def test_student_with_large_credits_gets_score_and_sentence() -> None:
    r = run({"STU": 31_000.0})  # monthly income 5,000
    assert r.loc["STU", "profile_score"] > 0.9
    assert r.loc["STU", "profile_reason"] == (
        "Credits of 31,000 in the last 14 days are 6.2 times the declared monthly "
        "income (5,000) for a student."
    )


def test_occupation_allowance_and_no_reason_within_profile() -> None:
    r = run({"MER": 60_000.0, "LOW": 1_000.0, "NOINC": 50_000.0})
    assert r.loc["MER", "profile_score"] == 0 and r.loc["MER", "profile_reason"] is None
    assert r.loc["LOW", "profile_score"] == 0
    assert r.loc["NOINC", "profile_score"] == 0  # no declared income: no claim made
