"""Sensitivity helpers (ADR-046 item 3)."""

from mule_sop.sensitivity import EXTRA, METRICS, claims, flags, with_value


def test_with_value_sets_a_deep_copy() -> None:
    tree = {"a": {"b": [1, 2]}, "c": 1}
    out = with_value(tree, ["a", "b"], [3, 4])
    assert out["a"]["b"] == [3, 4] and tree["a"]["b"] == [1, 2]


def run(**kw: float) -> dict[str, float]:
    base = {k: 1.0 for k, _, _ in METRICS + EXTRA} | {"genuine_release_days": 7.0}
    return base | kw


def test_flags_large_moves_and_the_release_target() -> None:
    flag = {"relative_move": 0.5, "release_days_target": 14}
    levels = {"low": [run(capture=0.9)], "base": [run()], "high": [run(genuine_release_days=15)]}
    out = flags(levels, "base", flag)
    assert any("crosses the 14-day target" in f for f in out)
    assert not any(f.startswith("tracing capture") for f in out)  # 10% move: not flagged
    levels["high"] = [run(mule_released=2.0)]
    assert any(f.startswith("mule ₹ released") for f in flags(levels, "base", flag))


def test_claims_are_conditional_and_uniform_over_levels() -> None:
    delay = {"[2, 24]": [run(capture=0.96)], "[2, 72] (base)": [run(capture=0.8)]}
    result = {
        "seeds": [1],
        "assumptions": {
            "request_delay_hours": {"levels": delay, "flags": ["mule ₹ released: moves"]},
            "victims": {"levels": {"x": [run(adv_held_inr=-1.0)]}, "flags": []},
        },
    }
    text = "\n".join(claims(result))
    assert "96% at [2, 24], 80% at [2, 72] (base)" in text
    assert "not uniform" in text  # one level where naive is not worse
    assert "mule ₹ released" in text and "Claims we can make" in text
    result["assumptions"]["victims"]["levels"]["[8, 25] (base)"] = [run(innocent_accounts_held=2)]
    result["assumptions"]["request_delay_hours"]["levels"]["[2, 72] (base)"] = [
        run(innocent_accounts_held=2)
    ]
    assert "catches 3 of 4" in "\n".join(claims(result))  # base (2) counted once, + 1 + 1
