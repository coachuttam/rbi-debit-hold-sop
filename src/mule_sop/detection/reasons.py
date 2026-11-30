"""Account-level SHAP reasons as plain sentences (ADR-022, ADR-025).

Every model feature has account wording here; aml-pipeline's transaction wording
("The sender's ...") is not used, because these values describe one account. Reused
per-transaction features are read at the account's latest payment or credit before
the score date, and the sentence says so. Every sentence ends like aml-pipeline's
`plain_reason`: "(raises the score by 1.2)."
"""

from __future__ import annotations

import re

METRICS = {
    "credit_count": "{v:.0f} incoming payments",
    "debit_count": "{v:.0f} outgoing payments",
    "credit_sum": "{v:,.0f} received",
    "debit_sum": "{v:,.0f} sent out",
    "unique_senders": "{v:.0f} different senders",
    "unique_receivers": "{v:.0f} different receivers",
    "pass_through_ratio": "{v:.0%} of the money received was sent on",
    "round_credit_share": "{v:.0%} of credits were round amounts",
    "night_share": "{v:.0%} of payments were at night",
}
SINGLE = {
    "days_to_first_credit": "The first credit came {v:.1f} days after opening",
    "days_to_first_big_credit": "The first big credit came {v:.1f} days after opening",
    "account_age_days": "The account is {v:.0f} days old",
    "hub_payers": "{v:.0f} different accounts paid in over the last few days",
    "hub_payees": "The account paid {v:.0f} different accounts over the last few days",
}
PAY, CREDIT = "up to its latest payment", "up to its latest credit"
SPANS = {"1h": "hour", "24h": "24 hours", "7d": "7 days"}
# Reused aml-pipeline features, read at the account's latest payment (sender_*) or
# latest credit (receiver_*) before the score date.
SINGLE |= {
    f"sender_sent_{k}": f"The account made {{v:.0f}} payments in the {w} {PAY}"
    for k, w in SPANS.items()
}
SINGLE |= {
    f"receiver_received_{k}": f"The account got {{v:.0f}} credits in the {w} {CREDIT}"
    for k, w in SPANS.items()
}
SINGLE |= {
    f"sender_new_partners_{k}": f"The account paid {{v:.0f}} new accounts in the {SPANS[k]} {PAY}"
    for k in ("24h", "7d")
}
SINGLE |= {
    f"receiver_new_senders_{k}": f"{{v:.0f}} new senders paid in the {SPANS[k]} {CREDIT}"
    for k in ("24h", "7d")
}
SINGLE |= {
    "sender_out_degree": "The account has paid {v:.0f} different accounts so far",
    "sender_in_degree": "The account has been paid by {v:.0f} different accounts so far",
    "sender_in_out_ratio": "The account has {v:.2f} payers for every account it pays",
    "receiver_in_degree": "The account has been paid by {v:.0f} different accounts so far",
    "receiver_out_degree": "The account has paid {v:.0f} different accounts so far",
}
WINDOW = re.compile(r"^(?P<metric>[a-z_]+)_(?P<days>\d+)d(?P<asof>_asof)?$")


def reason_text(feature: str, value: float) -> str:
    """The reason in plain words, without its push."""
    if feature in SINGLE:
        return SINGLE[feature].format(v=value)
    if feature == "is_hub":
        return "The account {} money from many payers and pays it on to several".format(
            "gathers" if value else "does not gather"
        )
    match = WINDOW.match(feature)
    if match and match["metric"] in METRICS:
        what = METRICS[match["metric"]].format(v=value)
        days = int(match["days"])
        when = (
            f"in the last {days} days"
            if match["asof"]
            else f"in the first {days} days after opening"
        )
        return f"{what[0].upper()}{what[1:]} {when}"
    return f"{feature.replace('_', ' ').capitalize()} is {value:.3g}"  # unmapped: plain name


def plain_reason(feature: str, value: float, push: float) -> str:
    """One sentence for one SHAP reason; push is the change in the model's log-odds."""
    direction = "raises" if push >= 0 else "lowers"
    return f"{reason_text(feature, value)} ({direction} the score by {abs(push):.1f})."
