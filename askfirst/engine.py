"""Triage logic: 6 transparent rules, 3 risk bands, the Innocent Twin lookup
and the question ranking. Plain Python, no trained model, no network calls."""
import math
from datetime import datetime, timedelta

# ---------------------------------------------------------------- rules
RULES = {
    "R1": {"name": "Fan-in burst", "weight": 25,
           "reason": "{n} payments came from {d} different senders within {span} minutes."},
    "R2": {"name": "Rapid pass-through", "weight": 25,
           "reason": "{out_pct}% of this money was sent out within 3 hours of arriving."},
    "R3": {"name": "Young account", "weight": 20,
           "reason": "The account is new (opened {age} days ago)."},
    "R4": {"name": "Unfamiliar senders", "weight": 15,
           "reason": "{new_pct}% of senders had never paid this account in the last 90 days."},
    "R5": {"name": "Volume spike", "weight": 10,
           "reason": "Rs {inbound} arrived, more than 3 times the biggest day in the last 90 days (Rs {prior_max})."},
    "R6": {"name": "Night activity", "weight": 5,
           "reason": "Payments arrived between midnight and 5 am."},
}
BANDS = [(65, "HIGH", "Propose a scoped, expiring hold"),
         (35, "MEDIUM", "Ask before hold: one keypad question"),
         (0, "LOW", "Watch only")]


def features(acc):
    credits = acc["credits"]
    ts = [datetime.fromisoformat(c["ts"]) for c in credits]
    senders = {c["sender"] for c in credits}
    inbound = sum(c["amount"] for c in credits)
    last = max(ts) if ts else None
    out = sum(d["amount"] for d in acc["debits"]
              if last and datetime.fromisoformat(d["ts"]) <= last + timedelta(hours=3))
    known = set(acc["known_senders"])
    return {
        "n": len(credits),
        "d": len(senders),
        "span": round((max(ts) - min(ts)).total_seconds() / 60) if ts else 0,
        "inbound": inbound,
        "out": out,
        "out_pct": round(100 * out / inbound) if inbound else 0,
        "age": acc["age_days"],
        "new_pct": round(100 * len(senders - known) / len(senders)) if senders else 0,
        "prior_max": acc["prior_max_day_inbound"],
        "night": any(t.hour < 5 for t in ts),
        "first_ts": min(ts).isoformat() if ts else None,
    }


def run_rules(acc):
    f = features(acc)
    fired = {
        "R1": f["n"] >= 8 and f["d"] >= 6 and f["span"] <= 60,
        "R2": f["out_pct"] >= 80,
        "R3": f["age"] < 30,
        "R4": f["d"] >= 3 and f["new_pct"] >= 70,
        "R5": f["inbound"] > 3 * max(f["prior_max"], 1),
        "R6": f["night"],
    }
    hits = [r for r, ok in fired.items() if ok]
    score = sum(RULES[r]["weight"] for r in hits)
    band, action = next((b, a) for cut, b, a in BANDS if score >= cut)
    checked_not_fired = [r for r, ok in fired.items() if not ok]
    return {"features": f, "hits": hits, "not_fired": checked_not_fired,
            "score": score, "band": band, "proposed_action": action}


def reason_text(rule_id, f):
    return RULES[rule_id]["reason"].format(**f)


# ------------------------------------------------------- innocent twin
# Legitimate look-alike patterns, written as typical feature values.
# These are our assumptions about what normal looks like, not measured data.
TWINS = {
    "SHG collection": {"n": 10, "d": 10, "known": 0.9, "out": 0.5, "span": 45,
                       "same_amount": 1.0,
                       "story": "A savings-group treasurer collecting monthly dues at the meeting, "
                                "often paying the group loan straight after."},
    "Small shop sales": {"n": 10, "d": 10, "known": 0.3, "out": 0.0, "span": 55,
                         "same_amount": 0.1,
                         "story": "A shop or haat stall taking many small UPI payments from customers."},
    "Festival family gifts": {"n": 6, "d": 6, "known": 0.8, "out": 0.0, "span": 60,
                              "same_amount": 0.4,
                              "story": "Relatives sending festival money on the same evening."},
    "Wage or crew payout": {"n": 1, "d": 1, "known": 1.0, "out": 0.9, "span": 0,
                            "same_amount": 1.0,
                            "story": "One employer credit, withdrawn or paid on to workers the same day."},
}


def _same_amount_share(acc):
    amts = [c["amount"] for c in acc["credits"]]
    if not amts:
        return 0
    return max(amts.count(a) for a in set(amts)) / len(amts)


def innocent_twin(acc, result):
    f = result["features"]
    known = 1 - f["new_pct"] / 100
    vec = {"n": f["n"], "d": f["d"], "known": known, "out": f["out_pct"] / 100,
           "span": f["span"], "same_amount": _same_amount_share(acc)}
    scale = {"n": 10, "d": 10, "known": 1, "out": 1, "span": 60, "same_amount": 1}
    best, best_dist = None, 1e9
    for name, t in TWINS.items():
        dist = math.sqrt(sum(((vec[k] - t[k]) / scale[k]) ** 2 for k in scale))
        if dist < best_dist:
            best, best_dist = name, dist
    t = TWINS[best]
    same, diff = [], []
    labels = {"n": "number of credits", "d": "distinct senders", "known": "share of known senders",
              "out": "share sent out quickly", "span": "time span (min)",
              "same_amount": "share of identical amounts"}
    for k in scale:
        close = abs(vec[k] - t[k]) / scale[k] < 0.35
        txt = f"{labels[k]}: this account {_fmt(k, vec[k])}, typical {best.lower()} {_fmt(k, t[k])}"
        (same if close else diff).append(txt)
    return {"name": best, "story": t["story"], "distance": round(best_dist, 2),
            "same": same, "differs": diff}


def _fmt(k, v):
    return f"{round(v * 100)}%" if k in ("known", "out", "same_amount") else str(round(v))


# ---------------------------------------------------- question ranking
# P(answer | hypothesis). These likelihoods are written by hand and are
# assumptions for the demo; a real bank would estimate them from closed cases.
QUESTIONS = {
    "Q_SOURCE": {
        "text": "Where did this money come from?",
        "answers": ["Wages or work", "Family", "Savings group (SHG)", "Shop sales", "Not sure"],
        "lik": {"Mule": [0.35, 0.20, 0.10, 0.05, 0.30],
                "SHG collection": [0.03, 0.05, 0.85, 0.02, 0.05],
                "Small shop sales": [0.05, 0.03, 0.02, 0.85, 0.05],
                "Festival family gifts": [0.05, 0.85, 0.03, 0.02, 0.05],
                "Wage or crew payout": [0.85, 0.05, 0.03, 0.02, 0.05]},
        "tip_off": "Low: asks only about the source, reveals no rule.",
    },
    "Q_KNOW": {
        "text": "Do you know the people who sent this money?",
        "answers": ["Yes, all of them", "Some of them", "No"],
        "lik": {"Mule": [0.30, 0.20, 0.50],
                "SHG collection": [0.90, 0.08, 0.02],
                "Small shop sales": [0.10, 0.60, 0.30],
                "Festival family gifts": [0.90, 0.08, 0.02],
                "Wage or crew payout": [0.80, 0.15, 0.05]},
        "tip_off": "Medium: hints that the senders are being checked.",
    },
    "Q_ASKED": {
        "text": "Did anyone ask you to receive or pass on money for them?",
        "answers": ["Yes", "No"],
        "lik": {"Mule": [0.35, 0.65],
                "SHG collection": [0.15, 0.85],
                "Small shop sales": [0.03, 0.97],
                "Festival family gifts": [0.10, 0.90],
                "Wage or crew payout": [0.30, 0.70]},
        "tip_off": "High: tells a real mule exactly what we suspect.",
    },
    "Q_ONWARD": {
        "text": "Did you yourself send this money on to someone?",
        "answers": ["Yes, I did", "No", "Someone else used my phone"],
        "lik": {"Mule": [0.60, 0.10, 0.30],
                "SHG collection": [0.80, 0.19, 0.01],
                "Small shop sales": [0.10, 0.88, 0.02],
                "Festival family gifts": [0.20, 0.79, 0.01],
                "Wage or crew payout": [0.85, 0.14, 0.01]},
        "tip_off": "Medium.",
    },
}


def _entropy(ps):
    return -sum(p * math.log2(p) for p in ps if p > 0)


def rank_questions(score, twin_name):
    """Expected information gain (bits) about mule vs twin for each question.
    Prior P(mule) comes from the rule score; it is a demo heuristic, not a
    calibrated probability."""
    p_mule = min(max(score / 100, 0.05), 0.95)
    prior = [p_mule, 1 - p_mule]
    rows = []
    for qid, q in QUESTIONS.items():
        lm, lt = q["lik"]["Mule"], q["lik"][twin_name]
        gain = _entropy(prior)
        for a in range(len(q["answers"])):
            pa = prior[0] * lm[a] + prior[1] * lt[a]
            if pa == 0:
                continue
            post = [prior[0] * lm[a] / pa, prior[1] * lt[a] / pa]
            gain -= pa * _entropy(post)
        best_a = max(range(len(q["answers"])), key=lambda a: abs(lm[a] - lt[a]))
        rows.append({"id": qid, "question": q["text"], "keys": len(q["answers"]),
                     "info_gain_bits": round(gain, 3),
                     "most_telling_answer": q["answers"][best_a],
                     "tip_off_risk": q["tip_off"]})
    rows.sort(key=lambda r: r["info_gain_bits"], reverse=True)
    return {"prior_mule": round(p_mule, 2), "rows": rows}
