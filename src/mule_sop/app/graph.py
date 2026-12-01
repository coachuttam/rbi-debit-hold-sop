"""Money-flow figure for the demo app (ADR-047): no Streamlit import, so it is unit-tested.

Accounts are laid out left to right by hops from the victim, so labels don't overlap and the
canvas stays compact. Red: the victim's payment. Orange: money reaching a held account.
Yellow: innocent accounts held (the same colour in our graph and the naive one). Only the
victim, held mule accounts and innocent accounts are labelled; the rest show on hover.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from mule_sop.app.data import Display
from mule_sop.tracing.hold import inr

RED, ORANGE, YELLOW, GREY = "#d62728", "#ff7f0e", "#e6b800", "#b0b0b0"
SMALL = 8  # graphs this small label every held account


def labelled(
    view: dict[str, Any], which: str, nodes: int, key_accounts: tuple[str, ...]
) -> set[str]:
    """Victim, the mule that received the victim's payment, innocent accounts held and the
    case's own account; in small graphs every held account."""
    v = view["victim_edge"]
    shown = {v["src"], v["dst"], *key_accounts}
    shown |= {h["account_id"] for h in view[which] if h["innocent"] or nodes <= SMALL}
    return shown


def flow_edges(view: dict[str, Any], which: str) -> list[tuple[str, str, float, float]]:
    """(sender, receiver, traced, sent): the victim's payment, then our trace (traced money,
    and everything sent on that transfer pair) or the naive reach (transfer amounts)."""
    v = view["victim_edge"]
    edges = {(v["src"], v["dst"]): (float(v["amount"]), float(v["amount"]))}
    rest = view["ours_edges"] if which == "ours" else view["naive_edges"]
    for e in rest:
        amount = float(e.get("amount", 0.0))
        edges.setdefault((e["src"], e["dst"]), (amount, float(e.get("sent", amount))))
    return [(a, b, amt, sent) for (a, b), (amt, sent) in edges.items()]


def edge_label(traced: float, sent: float) -> str:
    """'₹X traced (of ₹Y sent)' when other money was mixed into the transfers."""
    return f"{inr(traced)} traced (of {inr(sent)} sent)" if sent > traced + 0.5 else inr(traced)


def layers(edges: list[tuple[str, str, float, float]], root: str) -> dict[str, int]:
    """Fewest hops from the victim (breadth first)."""
    out = defaultdict(list)
    for a, b, _, _ in edges:
        out[a].append(b)
    depth, frontier = {root: 0}, [root]
    while frontier:
        nxt = []
        for a in frontier:
            for b in out[a]:
                if b not in depth:
                    depth[b] = depth[a] + 1
                    nxt.append(b)
        frontier = nxt
    return depth


def positions(
    depth: dict[str, int], held: dict[str, dict[str, Any]]
) -> dict[str, tuple[float, float]]:
    by_layer: dict[int, list[str]] = defaultdict(list)
    for acc, d in depth.items():
        by_layer[d].append(acc)
    pos = {}
    for d, accs in by_layer.items():
        accs.sort(key=lambda a: (a not in held, not held.get(a, {}).get("innocent"), a))
        stagger = 0.5 if d % 2 and len(accs) > 1 else 0.0  # labels of neighbouring columns
        for i, acc in enumerate(accs):
            pos[acc] = (float(d), (len(accs) - 1) / 2 - i + stagger)
    return pos


def node_style(
    acc: str,
    victim: str,
    held: dict[str, dict[str, Any]],
    display: Display,
    shown: set[str],
    review_step: bool = True,
) -> tuple[str, str, str]:
    """(colour, label, hover); an empty label means hover only. With a review step (ours), a
    proposal flagged likely innocent is sent to review, never called held."""
    name = display.short(acc)
    if acc == victim:
        return RED, f"victim<br>{name}", f"{name} (victim)"
    h = held.get(acc)
    if h is None:
        return GREY, name if acc in shown else "", f"{name}: not held"
    colour = YELLOW if h["innocent"] else ORANGE
    what = "to review (not held)" if h["likely_innocent"] and review_step else "held"
    return (
        colour,
        f"{name}<br>{inr(h['amount'])} {what}" if acc in shown else "",
        (f"{name}: {inr(h['amount'])} {what}"),
    )


def flow_figure(
    view: dict[str, Any], which: str, display: Display, key_accounts: tuple[str, ...] = ()
) -> Any:
    import plotly.graph_objects as go  # type: ignore[import-untyped]

    edges = flow_edges(view, which)
    victim = view["victim_edge"]["src"]
    held = {h["account_id"]: h for h in view[which]}
    depth = layers(edges, victim)
    pos = positions(depth, held)
    shown = labelled(view, which, len(pos), key_accounts)
    review = {a for a, h in held.items() if h["likely_innocent"]} if which == "ours" else set()

    def edge_colour(a: str, b: str) -> str:
        if a == victim:
            return RED
        return YELLOW if b in review else (ORANGE if b in held else GREY)

    fig = go.Figure()
    for a, b, amount, sent in edges:
        if a not in pos or b not in pos:
            continue
        colour = edge_colour(a, b)
        (x0, y0), (x1, y1) = pos[a], pos[b]
        label = edge_label(amount, sent)
        fig.add_trace(go.Scatter(x=[x0, x1], y=[y0, y1], mode="lines", hoverinfo="text",
                                 text=f"{display.short(a)} → {display.short(b)}: {label}",
                                 line={"color": colour, "width": 3 if colour != GREY else 1},
                                 showlegend=False))  # fmt: skip
        if colour != GREY and amount > 0 and b in shown and (a == victim or len(pos) <= SMALL):
            fig.add_annotation(x=(x0 + x1) / 2, y=(y0 + y1) / 2, text=label,
                               showarrow=False, font={"size": 10, "color": colour}, yshift=-11,
                               bgcolor="rgba(255,255,255,0.75)")  # fmt: skip
    names = list(pos)
    styles = [node_style(n, victim, held, display, shown, which == "ours") for n in names]
    fig.add_trace(go.Scatter(
        x=[pos[n][0] for n in names], y=[pos[n][1] for n in names], mode="markers+text",
        marker={"size": 13, "color": [s[0] for s in styles], "line": {"width": 1, "color": "#555"}},
        text=[s[1] for s in styles], textposition="top center", textfont={"size": 10},
        hovertext=[s[2] for s in styles], hoverinfo="text", showlegend=False,
    ))  # fmt: skip
    innocent = "innocent: sent to review" if which == "ours" else "innocent account held"
    legend = [("victim payment", RED, "lines"), ("money to a held account", ORANGE, "lines"),
              ("money to an account sent to review", YELLOW, "lines"),
              ("held account", ORANGE, "markers"), (innocent, YELLOW, "markers"),
              ("not held", GREY, "markers")]  # fmt: skip
    node_colours = {s[0] for s in styles}
    edge_colours = {edge_colour(a, b) for a, b, _, _ in edges}
    present = {"victim payment": True, "money to a held account": ORANGE in edge_colours,
               "money to an account sent to review": YELLOW in edge_colours,
               "held account": ORANGE in node_colours, innocent: YELLOW in node_colours,
               "not held": GREY in node_colours}  # fmt: skip
    for name, colour, mode in [x for x in legend if present[x[0]]]:  # only what is drawn
        fig.add_trace(go.Scatter(x=[None], y=[None], mode=mode, name=name,
                                 line={"color": colour, "width": 3},
                                 marker={"size": 11, "color": colour}))  # fmt: skip
    widest = max((sum(1 for d in depth.values() if d == k) for k in set(depth.values())), default=1)
    fig.update_layout(
        height=int(min(760, max(170, 64 * widest + 110))),
        margin={"l": 0, "r": 0, "t": 6, "b": 0},
        xaxis={"visible": False, "range": [-0.45, max(depth.values(), default=0) + 0.45]},
        yaxis={"visible": False, "range": [-(widest / 2) - 0.3, widest / 2 + 1.0]},
        plot_bgcolor="rgba(0,0,0,0)",
        legend={"orientation": "h", "y": -0.02, "font": {"size": 11}},
    )
    return fig
