"""Case engine, mock core-banking hold, simulated SMS outbox and the
hash-chained audit log. State lives in one JSON file so a page refresh
does not lose the demo. No database, no network."""
import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path

from . import engine, templates

ROOT = Path(__file__).resolve().parent.parent
STATE_FILE = ROOT / "runtime" / "state.json"
START_CLOCK = datetime(2026, 11, 30, 18, 0)
# Timings follow the public RBI mule-account notice rules as a teammate found them
# (unverified by us; not a compliance claim): 7 calendar days for the customer to
# reply, complaints resolved within 30 calendar days. RBI sets no fixed hold expiry;
# here the hold ends at the review date (end of her reply window) unless an officer
# extends it with a reason, so it never renews silently.
REPLY_DAYS = 7          # customer's window to reply or send papers
FOLLOWUP_HOURS = 24     # internal nudge: no reply yet -> call-back / Bank Mitra
EXTEND_DAYS = 7         # one more review cycle, officer reason required
COMPLAINT_DAYS = 30     # complaint resolution clock, starts when she contests
HOLD_LIMIT_DAYS = 30    # a hold is removed on day 31 unless a police / competent-authority
                        # direction to continue is on record (public RBI amendment text, as
                        # read by a teammate; the bank's "enhanced due diligence" check is
                        # a human step we do not model)
OFFICER = {"id": "officer-01", "name": "Officer-01, Khordha branch (synthetic)",
           "phone": "1800 000 0000 (simulated)"}

ACTION_OF_BAND = {"HIGH": "HOLD", "MEDIUM": "ASK", "LOW": "WATCH"}


# ------------------------------------------------------------ persistence
def load_accounts():
    return json.loads((ROOT / "data" / "accounts.json").read_text())


def load_labels():
    return json.loads((ROOT / "data" / "labels.json").read_text())


def save(state):
    STATE_FILE.parent.mkdir(exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=1, ensure_ascii=False))


def load():
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text())
    return None


def fresh_state():
    accounts = load_accounts()
    st = {"clock": START_CLOCK.isoformat(), "cases": {}, "holds": {},
          "audit": [], "sms": {}, "watch": []}
    n = 1001
    for acc in accounts:
        res = engine.run_rules(acc)
        if res["band"] == "LOW":
            st["watch"].append({"account_id": acc["id"], "masked": acc["masked"],
                                "score": res["score"], "hits": res["hits"]})
            continue
        twin = engine.innocent_twin(acc, res)
        qrank = engine.rank_questions(res["score"], twin["name"])
        f = res["features"]
        case_id = f"AF-{n}"
        n += 1
        st["cases"][case_id] = {
            "case_id": case_id, "account_id": acc["id"], "masked": acc["masked"],
            "phone": acc["phone"], "score": res["score"], "band": res["band"],
            "hits": res["hits"], "not_fired": res["not_fired"], "features": f,
            "reasons": {r: engine.reason_text(r, f) for r in res["hits"]},
            "proposed": ACTION_OF_BAND[res["band"]],
            "twin": twin, "questions": qrank,
            "question_id": qrank["rows"][0]["id"],
            "hold_amount": min(f["inbound"], acc["balance"]),
            "status": "PROPOSED", "flags": [], "evidence": [], "decisions": [],
            "reply_deadline": None, "followup_deadline": None, "complaint": None,
            "phone_menu": "idle", "contested": False,
            "unknowns": _unknowns(res),
        }
        audit(st, "system", "ALERT", case_id,
              {"rules_fired": res["hits"], "score": res["score"], "band": res["band"]})
        audit(st, "system", "PROPOSE", case_id,
              {"proposed": ACTION_OF_BAND[res["band"]], "twin": twin["name"],
               "question": qrank["rows"][0]["id"]})
    return st


def _unknowns(res):
    u = ["Whether the senders know the customer (no data on relationships)",
         "Where the money went after it left (no data on receiving accounts)"]
    if "R2" not in res["hits"]:
        u.append("Whether the money will be moved out later")
    return u


# --------------------------------------------------------------- clock
def now(st):
    return datetime.fromisoformat(st["clock"])


def _fmt_time(dt):
    return dt.strftime("%d %b %I:%M %p")


# --------------------------------------------------------------- audit
def _hash(entry):
    body = {k: entry[k] for k in ("i", "ts", "actor", "action", "case_id", "details", "prev_hash")}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def audit(st, actor, action, case_id, details):
    prev = st["audit"][-1]["hash"] if st["audit"] else "GENESIS"
    e = {"i": len(st["audit"]), "ts": st["clock"], "actor": actor, "action": action,
         "case_id": case_id, "details": details, "prev_hash": prev}
    e["hash"] = _hash(e)
    st["audit"].append(e)


def verify(st):
    """Recompute every hash from the start. Returns (ok, first_bad_index, note)."""
    prev = "GENESIS"
    for e in st["audit"]:
        if e["prev_hash"] != prev:
            return False, e["i"], "link to the previous record is broken"
        if _hash(e) != e["hash"]:
            return False, e["i"], "record content no longer matches its stored hash"
        prev = e["hash"]
    return True, None, "every record matches"


def tamper(st, index, new_reason="(record quietly edited)"):
    """Demo only: change one record's details WITHOUT recomputing its hash."""
    e = st["audit"][index]
    d = dict(e["details"])
    d["reason"] = new_reason
    e["details"] = d


# ----------------------------------------------------------------- sms
def _fields(st, c):
    hold = st["holds"].get(c["case_id"])
    f = c["features"]
    return {"masked": c["masked"], "case_id": c["case_id"], "n": f["n"], "span": f["span"],
            "age": f["age"], "date": datetime.fromisoformat(f["first_ts"]).strftime("%d %b"),
            "hold_amount": hold["amount"] if hold else c["hold_amount"],
            "expires": _fmt_time(datetime.fromisoformat(hold["expires_at"])) if hold else "",
            "reply_days": REPLY_DAYS, "complaint_days": COMPLAINT_DAYS,
            "officer_name": OFFICER["name"], "officer_phone": OFFICER["phone"]}


def hold_keys(c, intro="hold_intro"):
    """Hold notice: amount and review date, the main reason, the 7-day window,
    how the hold is removed and who the officer is, then the keypad menu."""
    return [intro, "reason_intro", c["hits"][0], "hold_rights", "hold_menu"]


def build_sms(st, c, keys, fields=None):
    """Build one SMS in both languages from templates only."""
    fields = fields or _fields(st, c)
    msg = {}
    for lang in ("en", "or"):
        parts = [templates.render("header", lang, **fields)]
        for k in keys:
            if k.startswith("Q_"):
                parts.append(templates.question_menu(k, lang))
            elif k.startswith("R") and k[1:].isdigit():
                parts.append(templates.render(k, lang, **fields))
            else:
                parts.append(templates.render(k, lang, **fields))
        msg[lang] = "\n".join(parts)
    return msg, fields


def preview_sms(st, c, action):
    """What the customer would receive if the officer approves `action`."""
    keys = {"HOLD": hold_keys(c), "ASK": ["ask_intro", "ask_menu"]}.get(action)
    if not keys:
        return None
    fields = _fields(st, c)
    fields["expires"] = _fmt_time(now(st) + timedelta(days=REPLY_DAYS))
    msg, fields = build_sms(st, c, keys, fields)
    ok, bad = templates.validate(msg["en"], {**fields, "features": c["features"]})
    return {**msg, "valid": ok, "unsupported": bad}


def send_sms(st, c, keys, actor="system"):
    """Build from templates, validate, store in the simulated outbox."""
    msg, fields = build_sms(st, c, keys)
    ok, bad = templates.validate(msg["en"], {**fields, "features": c["features"]})
    if not ok:
        c["flags"].append(f"Message blocked by validator (unsupported numbers {bad}); a human must write it")
        audit(st, "validator", "SMS_BLOCKED", c["case_id"], {"unsupported": bad})
        return False
    st["sms"].setdefault(c["case_id"], []).append({"ts": st["clock"], "keys": keys, **msg})
    audit(st, actor, "SMS_SENT", c["case_id"], {"templates": keys})
    return True


# --------------------------------------------------------- mock bank API
def place_hold(st, c, actor):
    t = now(st)
    st["holds"][c["case_id"]] = {"amount": c["hold_amount"], "placed_at": t.isoformat(),
                                 "expires_at": (t + timedelta(days=REPLY_DAYS)).isoformat(),
                                 "limit_at": (t + timedelta(days=HOLD_LIMIT_DAYS)).isoformat(),
                                 "direction": None,
                                 "status": "ACTIVE", "scope": "suspicious credits only"}
    audit(st, actor, "MOCK_HOLD_PLACED", c["case_id"],
          {"amount": c["hold_amount"], "review_days": REPLY_DAYS, "scope": "suspicious credits only"})


def _start_reply_window(st, c):
    c["reply_deadline"] = (now(st) + timedelta(days=REPLY_DAYS)).isoformat()
    c["followup_deadline"] = (now(st) + timedelta(hours=FOLLOWUP_HOURS)).isoformat()


def _close_complaint(st, c, how):
    comp = c.get("complaint")
    if comp and comp["status"] == "OPEN":
        comp["status"] = "RESOLVED"
        comp["resolved_at"] = st["clock"]
        audit(st, "system", "COMPLAINT_RESOLVED", c["case_id"], {"how": how})


def release_hold(st, c, actor, why):
    h = st["holds"].get(c["case_id"])
    if h and h["status"] == "ACTIVE":
        h["status"] = "RELEASED"
        audit(st, actor, "MOCK_HOLD_RELEASED", c["case_id"], {"amount": h["amount"], "why": why})


# ---------------------------------------------------------- officer side
class NeedsReason(ValueError):
    pass


def _need_reason(reason):
    if not reason or len(reason.strip()) < 5:
        raise NeedsReason("A one-line reason (5+ characters) is required for every decision.")


def officer_review(st, case_id, decision, reason, officer=OFFICER["id"], action=None):
    """Gate before anything is sent or held. decision: APPROVE or REJECT.
    `action` lets the officer edit the proposal (HOLD / ASK / WATCH)."""
    _need_reason(reason)
    c = st["cases"][case_id]
    assert c["status"] == "PROPOSED", "already reviewed"
    action = action or c["proposed"]
    c["decisions"].append({"ts": st["clock"], "by": officer, "decision": decision,
                           "action": action, "reason": reason})
    audit(st, officer, f"OFFICER_{decision}", case_id,
          {"proposed": c["proposed"], "approved_action": action if decision == "APPROVE" else None,
           "reason": reason})
    if decision == "REJECT":
        c["status"] = "CLOSED"
        return
    if action == "HOLD":
        place_hold(st, c, officer)
        c["status"] = "HELD"
        _start_reply_window(st, c)
        send_sms(st, c, hold_keys(c), officer)
    elif action == "ASK":
        c["status"] = "ASKED"
        _start_reply_window(st, c)
        send_sms(st, c, ["ask_intro", "ask_menu"], officer)
    else:
        c["status"] = "CLOSED"


def officer_outcome(st, case_id, outcome, reason, officer=OFFICER["id"]):
    """After the customer answers (or not). outcome: RELEASE, EXTEND, ESCALATE,
    CLOSE (no action), HOLD_NOW (place a hold on an ASK case)."""
    _need_reason(reason)
    c = st["cases"][case_id]
    c["decisions"].append({"ts": st["clock"], "by": officer, "decision": outcome, "reason": reason})
    audit(st, officer, f"OFFICER_{outcome}", case_id,
          {"reason": reason, "evidence_seen": [e["answer_en"] for e in c["evidence"]]})
    if outcome == "RELEASE":
        release_hold(st, c, officer, reason)
        c["status"] = "RELEASED"
        _close_complaint(st, c, "hold released by officer")
        send_sms(st, c, ["released"], officer)
    elif outcome == "CLOSE":
        c["status"] = "CLOSED"
        _close_complaint(st, c, "closed by officer, no action")
        send_sms(st, c, ["closed"], officer)
    elif outcome == "EXTEND":
        h = st["holds"][case_id]
        new = datetime.fromisoformat(h["expires_at"]) + timedelta(days=EXTEND_DAYS)
        capped = False
        if not h.get("direction") and new > datetime.fromisoformat(h["limit_at"]):
            new, capped = datetime.fromisoformat(h["limit_at"]), True
        h["expires_at"] = new.isoformat()
        audit(st, officer, "MOCK_HOLD_EXTENDED", case_id,
              {"new_expiry": h["expires_at"], "capped_at_day_31_limit": capped})
        send_sms(st, c, ["extended"], officer)
    elif outcome == "DIRECTION":
        # Officer records that the police / a competent authority has told the bank to
        # keep the hold. The reason must name the reference. Lifts the day-31 limit.
        h = st["holds"][case_id]
        h["direction"] = {"ts": st["clock"], "by": officer, "reference": reason}
        new = datetime.fromisoformat(h["expires_at"]) + timedelta(days=EXTEND_DAYS)
        h["expires_at"] = new.isoformat()
        audit(st, officer, "MOCK_DIRECTION_RECORDED", case_id,
              {"reference": reason, "new_expiry": h["expires_at"]})
        send_sms(st, c, ["extended"], officer)
    elif outcome == "ESCALATE":
        c["status"] = "ESCALATED"
        send_sms(st, c, ["escalated"], officer)
    elif outcome == "HOLD_NOW":
        place_hold(st, c, officer)
        c["status"] = "HELD"
        _start_reply_window(st, c)
        send_sms(st, c, hold_keys(c, "held_after_ask"), officer)


# --------------------------------------------------------- customer side
def customer_press(st, case_id, key):
    """Simulated keypad. A reply is recorded as EVIDENCE ONLY: this function
    never touches st['holds'] or the case status. Returns the screen text key."""
    c = st["cases"][case_id]
    hold_before = json.dumps(st["holds"].get(case_id), sort_keys=True)
    status_before = c["status"]
    menu = c["phone_menu"]
    qid = c["question_id"]
    if menu == "idle" or menu == "reason":
        if key == "1":
            c["phone_menu"] = "question"
            if c["status"] == "HELD":
                c["contested"] = True
                audit(st, "customer", "CUSTOMER_CONTEST", case_id, {"key": "1"})
                if not c.get("complaint"):
                    t = now(st)
                    c["complaint"] = {"opened": t.isoformat(), "status": "OPEN",
                                      "resolve_by": (t + timedelta(days=COMPLAINT_DAYS)).isoformat()}
                    audit(st, "system", "COMPLAINT_OPENED", case_id,
                          {"resolve_by": c["complaint"]["resolve_by"], "days": COMPLAINT_DAYS})
                    send_sms(st, c, ["complaint_ack"], "system")
            send_sms(st, c, [qid], "system")
        elif key == "2":
            c["phone_menu"] = "reason"
            send_sms(st, c, ["reason_intro"] + c["hits"], "system")
    elif menu == "question":
        answers = templates.T["en"]["A_" + qid]
        if key.isdigit() and 1 <= int(key) <= len(answers):
            ans = answers[int(key) - 1]
            c["evidence"].append({"ts": st["clock"], "question": qid, "key": key, "answer_en": ans})
            c["phone_menu"] = "idle"
            audit(st, "customer", "CUSTOMER_ANSWER", case_id,
                  {"question": qid, "key": key, "answer": ans, "effect": "evidence only"})
            send_sms(st, c, ["ack"], "system")
    # invariant: the customer's reply never clears or holds an account
    assert json.dumps(st["holds"].get(case_id), sort_keys=True) == hold_before
    assert c["status"] == status_before


# ----------------------------------------------------------- time passing
def advance(st, hours):
    st["clock"] = (now(st) + timedelta(hours=hours)).isoformat()
    t = now(st)
    for cid, c in st["cases"].items():
        fd = c.get("followup_deadline")
        if fd and not c["evidence"] and c["status"] in ("ASKED", "HELD") and t >= datetime.fromisoformat(fd):
            flag = (f"Customer not informed: no reply after {FOLLOWUP_HOURS}h; IVR call-back tried "
                    f"(simulated). Send Bank Mitra. Her reply window stays open {REPLY_DAYS} days.")
            if flag not in c["flags"]:
                c["flags"].append(flag)
                audit(st, "system", "FLAG_NOT_INFORMED", cid, {"followup_after_hours": FOLLOWUP_HOURS})
        dl = c.get("reply_deadline")
        if dl and not c["evidence"] and c["status"] in ("ASKED", "HELD") and t >= datetime.fromisoformat(dl):
            flag = f"{REPLY_DAYS}-day reply window ended with no reply: officer must decide."
            if flag not in c["flags"]:
                c["flags"].append(flag)
                audit(st, "system", "FLAG_REPLY_WINDOW_ENDED", cid, {"deadline": dl})
        h = st["holds"].get(cid)
        if h and h["status"] == "ACTIVE" and t >= datetime.fromisoformat(h["expires_at"]):
            h["status"] = "EXPIRED"
            c["status"] = "EXPIRED"
            at_limit = (not h.get("direction")) and t >= datetime.fromisoformat(h["limit_at"])
            audit(st, "system", "MOCK_HOLD_EXPIRED", cid,
                  {"amount": h["amount"],
                   "note": ("day-31 limit reached with no police / competent-authority direction on "
                            "record, so the hold was removed (a real bank would first confirm "
                            "enhanced due diligence)") if at_limit
                           else "not renewed by an officer, so it ended on its own"})
            _close_complaint(st, c, "hold ended at review date")
            send_sms(st, c, ["expired"], "system")


# --------------------------------------------------------------- queue
def priority(st, c):
    """Plain priority label with reasons. Contests first, then holds near
    expiry, then not-informed flags, then risk."""
    h = st["holds"].get(c["case_id"])
    reasons, rank = [], 50
    if c["status"] in ("CLOSED", "RELEASED", "EXPIRED"):
        return 99, "Closed", []
    if c["contested"] and c["status"] == "HELD":
        rank, reasons = 1, reasons + ["Customer contested a hold"]
    if h and h["status"] == "ACTIVE":
        left = (datetime.fromisoformat(h["expires_at"]) - now(st)).total_seconds() / 3600
        if left <= 24:
            rank = min(rank, 2)
            reasons.append(f"Hold expires in {left:.0f}h")
    comp = c.get("complaint")
    if comp and comp["status"] == "OPEN":
        days_left = (datetime.fromisoformat(comp["resolve_by"]) - now(st)).total_seconds() / 86400
        reasons.append(f"Complaint: {days_left:.0f} of {COMPLAINT_DAYS} days left")
        if days_left <= 5:
            rank = min(rank, 2)
    if any(f.startswith("Customer not informed") for f in c["flags"]):
        rank = min(rank, 3)
        reasons.append("Customer not informed")
    if c["evidence"] and c["status"] == "ASKED":
        rank = min(rank, 4)
        reasons.append("Answer received")
    if c["status"] == "PROPOSED":
        rank = min(rank, 10 if c["band"] == "HIGH" else 20)
        reasons.append(f"{c['band'].title()} risk, awaiting review")
    label = {1: "Urgent", 2: "Urgent", 3: "Urgent", 4: "Next", 10: "Next"}.get(rank, "Normal")
    return rank, label, reasons
