"""A/B/C ordering policies over a single-worker candidate window."""
from __future__ import annotations

import json
import time
from pathlib import Path

WINDOW = 8


def load_cost_table(path: Path) -> dict:
    return json.load(open(path))["pairs"]


def choose(policy: str, window: list[dict], last_profile: str | None, costs: dict) -> tuple[dict, dict]:
    """Return (chosen request, decision record). Window is already arrival ordered."""
    if not window:
        raise ValueError("empty window")
    start = time.perf_counter()
    reason = ""
    score = None
    if policy == "A" or last_profile is None:
        chosen = window[0]
        reason = "fifo_head" if policy == "A" else "first_request_fifo"
        score = 0.0
    elif policy == "B":
        same = [r for r in window if r["profile_id"] == last_profile]
        chosen = same[0] if same else window[0]
        reason = "same_profile" if same else "no_same_profile_head"
        score = 0.0 if same else 1.0
    elif policy == "C":
        best = None
        for r in window:
            pair = costs.get(f"{last_profile}|{r['profile_id']}")
            cost = float(pair["predicted_ms"]) if pair else float("inf")
            key = (cost, r["arrival_index"])
            if best is None or key < best[0]:
                best = (key, r, cost)
        _, chosen, score = best
        same = chosen["profile_id"] == last_profile
        reason = "cost_min_same_profile" if same else "cost_min_other_profile"
    else:
        raise ValueError(policy)
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    rec = {
        "policy": policy, "chosen_request": chosen["request_id"], "chosen_profile": chosen["profile_id"],
        "last_profile": last_profile, "reason": reason, "score": score,
        "window": [r["request_id"] for r in window], "window_profiles": [r["profile_id"] for r in window],
        "decision_ms": elapsed_ms,
    }
    return chosen, rec
