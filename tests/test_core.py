"""Run:  python -m pytest -q tests"""
import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from askfirst import store  # noqa: E402


def _case_for(st, account_id):
    return next(c for c in st["cases"].values() if c["account_id"] == account_id)


@pytest.fixture
def st():
    return store.fresh_state()


def test_bands(st):
    assert _case_for(st, "ACC-0007")["band"] == "MEDIUM"   # Sabitri
    assert _case_for(st, "ACC-0008")["band"] == "HIGH"     # Kuni, innocent
    assert _case_for(st, "ACC-0001")["band"] == "HIGH"     # mule


def test_nothing_happens_before_officer(st):
    assert st["holds"] == {} and st["sms"] == {}


def test_reason_required(st):
    c = _case_for(st, "ACC-0008")
    with pytest.raises(store.NeedsReason):
        store.officer_review(st, c["case_id"], "APPROVE", "")


def test_reply_never_changes_hold(st):
    c = _case_for(st, "ACC-0008")
    store.officer_review(st, c["case_id"], "APPROVE", "high score, scoped hold")
    before = copy.deepcopy(st["holds"][c["case_id"]])
    store.customer_press(st, c["case_id"], "1")   # contest
    store.customer_press(st, c["case_id"], "3")   # savings group
    assert st["holds"][c["case_id"]] == before
    assert c["status"] == "HELD" and c["contested"]
    assert c["evidence"][0]["answer_en"] == "Savings group (SHG)"


def test_failure_path_wrong_hold_released(st):
    c = _case_for(st, "ACC-0008")
    cid = c["case_id"]
    store.officer_review(st, cid, "APPROVE", "high score, scoped hold")
    store.customer_press(st, cid, "1")
    store.customer_press(st, cid, "3")
    assert store.priority(st, c)[0] == 1          # contest goes to the top
    store.officer_outcome(st, cid, "RELEASE", "SHG dues, members match passbook")
    assert st["holds"][cid]["status"] == "RELEASED"
    assert store.verify(st)[0]


def test_hold_ends_at_review_not_48h_and_flags_not_informed(st):
    c = _case_for(st, "ACC-0001")
    store.officer_review(st, c["case_id"], "APPROVE", "mule pattern, hold")
    store.advance(st, 24)
    assert any("not informed" in f for f in c["flags"])
    store.advance(st, 24)                      # 48 h: no fixed auto-expiry any more
    assert st["holds"][c["case_id"]]["status"] == "ACTIVE"
    store.advance(st, 24 * 5)                  # day 7: review date reached, no renewal
    assert st["holds"][c["case_id"]]["status"] == "EXPIRED" and c["status"] == "EXPIRED"
    assert any("reply window ended" in f for f in c["flags"])


# --- 5 Dec 2026: one test per change made to match the public RBI notice rules

def test_reply_window_is_7_days(st):
    for acc, act in (("ACC-0001", "HOLD"), ("ACC-0007", "ASK")):
        c = _case_for(st, acc)
        store.officer_review(st, c["case_id"], "APPROVE", "test reason", action=act)
        dl = store.datetime.fromisoformat(c["reply_deadline"])
        assert dl - store.now(st) == store.timedelta(days=7)


def test_hold_end_is_tied_to_review_date(st):
    c = _case_for(st, "ACC-0001")
    store.officer_review(st, c["case_id"], "APPROVE", "mule pattern, hold")
    h = st["holds"][c["case_id"]]
    assert h["expires_at"] == c["reply_deadline"]       # visible end = review date
    store.officer_outcome(st, c["case_id"], "EXTEND", "documents still awaited")
    new_end = store.datetime.fromisoformat(h["expires_at"])
    assert new_end - store.datetime.fromisoformat(c["reply_deadline"]) == store.timedelta(days=7)


def test_hold_sms_has_reason_officer_contact_and_7_days(st):
    c = _case_for(st, "ACC-0008")
    store.officer_review(st, c["case_id"], "APPROVE", "high score, scoped hold")
    sms = st["sms"][c["case_id"]][0]["en"]
    assert "Why:" in sms and c["reasons"][c["hits"][0]].split()[0] in sms
    assert store.OFFICER["name"] in sms and store.OFFICER["phone"] in sms
    assert "7 days" in sms and "officer removes it" in sms


def test_contest_starts_30_day_complaint_clock(st):
    c = _case_for(st, "ACC-0008")
    cid = c["case_id"]
    store.officer_review(st, cid, "APPROVE", "high score, scoped hold")
    store.customer_press(st, cid, "1")                 # contest = complaint
    comp = c["complaint"]
    assert comp["status"] == "OPEN"
    opened = store.datetime.fromisoformat(comp["opened"])
    assert store.datetime.fromisoformat(comp["resolve_by"]) - opened == store.timedelta(days=30)
    assert "30 days" in st["sms"][cid][-2]["en"]       # acknowledged on receipt
    assert any("Complaint:" in r for r in store.priority(st, c)[2])
    store.officer_outcome(st, cid, "RELEASE", "SHG dues, members match passbook")
    assert comp["status"] == "RESOLVED"


def test_tamper_detected(st):
    c = _case_for(st, "ACC-0007")
    store.officer_review(st, c["case_id"], "APPROVE", "ask first")
    assert store.verify(st)[0]
    store.tamper(st, 3)
    ok, bad, _ = store.verify(st)
    assert not ok and bad == 3


def test_all_messages_pass_validator(st):
    for c in st["cases"].values():
        for act in ("HOLD", "ASK"):
            assert store.preview_sms(st, c, act)["valid"]


def test_day_31_limit_unless_direction_recorded(st):
    c = _case_for(st, "ACC-0001")
    cid = c["case_id"]
    store.officer_review(st, cid, "APPROVE", "mule pattern, hold")
    h = st["holds"][cid]
    for _ in range(5):                                   # keep extending: capped at the limit
        store.officer_outcome(st, cid, "EXTEND", "documents still awaited")
    assert h["expires_at"] == h["limit_at"]
    store.advance(st, 24 * 30)                           # day 30 from placement: reaches the limit
    assert h["status"] == "EXPIRED"
    expired = [e for e in st["audit"] if e["action"] == "MOCK_HOLD_EXPIRED"]
    assert expired and "day-31 limit" in expired[0]["details"]["note"]


def test_recorded_direction_lifts_day_31_limit(st):
    c = _case_for(st, "ACC-0001")
    cid = c["case_id"]
    store.officer_review(st, cid, "APPROVE", "mule pattern, hold")
    for _ in range(5):
        store.officer_outcome(st, cid, "EXTEND", "documents still awaited")
    store.officer_outcome(st, cid, "DIRECTION", "State Police letter ref TEST/123")
    h = st["holds"][cid]
    assert h["direction"]["reference"] == "State Police letter ref TEST/123"
    assert store.datetime.fromisoformat(h["expires_at"]) > store.datetime.fromisoformat(h["limit_at"])
    store.advance(st, 24 * 30)
    assert h["status"] == "ACTIVE"
