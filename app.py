"""Ask First: thin prototype (Code Relay 5.0, AI for Bharat, PS 03).

ALL DATA IS SYNTHETIC. The bank hold API, SMS and keypad are simulated.
Run:  streamlit run app.py
"""
import html
from datetime import datetime

import pandas as pd
import streamlit as st

from askfirst import engine, store, templates

st.set_page_config(page_title="Ask First prototype", layout="wide")

if "state" not in st.session_state:
    st.session_state.state = store.load() or store.fresh_state()
    store.save(st.session_state.state)
S = st.session_state.state


def commit():
    store.save(S)
    st.rerun()


# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.markdown("### Ask First · prototype")
    st.warning("All data is synthetic. Bank hold API, SMS and keypad are simulated. "
               "No language model is used.")
    st.markdown(f"**Simulated clock:** {store.now(S).strftime('%a %d %b %Y, %I:%M %p')}")
    c1, c2, c3 = st.columns(3)
    if c1.button("+6 h"):
        store.advance(S, 6); commit()
    if c2.button("+24 h"):
        store.advance(S, 24); commit()
    if c3.button("+7 days"):
        store.advance(S, 24 * 7); commit()
    lang = st.radio("Customer phone language", ["English", "Odia (ଓଡ଼ିଆ)"], horizontal=False)
    lang = "or" if lang.startswith("Odia") else "en"
    st.divider()
    if st.button("Reset demo (fresh data, empty log)"):
        S.clear(); S.update(store.fresh_state()); commit()

tab_desk, tab_audit, tab_data, tab_about = st.tabs(
    ["Officer desk + customer phone", "Audit log", "Data and rules", "What is real"])

# ---------------------------------------------------------------- queue
rows = []
for c in S["cases"].values():
    rank, label, reasons = store.priority(S, c)
    rows.append({"rank": rank, "Priority": label, "Case": c["case_id"], "Account": c["masked"],
                 "Band": c["band"], "Score": c["score"], "Status": c["status"],
                 "Why in this position": "; ".join(reasons)})
queue = pd.DataFrame(rows).sort_values(["rank", "Score"], ascending=[True, False])

with tab_desk:
    left, right = st.columns([3, 1.25], gap="large")
    with left:
        st.subheader("Alert queue")
        st.caption("Contested holds and complaints near their 30-day limit first, then holds near "
                   "their review date, then customers not informed, "
                   "then risk. Low-band accounts are on the watch list only (Data tab).")
        st.dataframe(queue.drop(columns="rank"), hide_index=True, use_container_width=True,
                     height=min(38 * (len(queue) + 1), 330))
        ids = list(queue["Case"])
        default = st.session_state.get("case_sel", ids[0])
        cid = st.selectbox("Open case", ids, index=ids.index(default) if default in ids else 0,
                           format_func=lambda x: f"{x} · {S['cases'][x]['masked']} · "
                                                 f"{S['cases'][x]['band']} · {S['cases'][x]['status']}")
        st.session_state.case_sel = cid
        c = S["cases"][cid]
        f = c["features"]
        hold = S["holds"].get(cid)

        st.markdown(f"## Case {cid} · account {c['masked']}")
        m1, m2, m3, m4 = st.columns([1, 1, 1.5, 1.6])
        m1.metric("Risk band", c["band"])
        m2.metric("Rule score", f"{c['score']} / 100")
        m3.metric("Status", c["status"])
        m4.metric(f"Hold (mock){', ' + hold['status'].lower() if hold else ''}",
                  f"Rs {hold['amount']:,}" if hold else "none")

        st.markdown(f"**What happened.** {f['n']} credits from {f['d']} senders within "
                    f"{f['span']} minutes, Rs {f['inbound']:,} in total; {f['out_pct']}% sent out "
                    f"within 3 hours. Account age {f['age']} days.")

        a, b = st.columns(2)
        with a:
            st.markdown("**Rules that fired**")
            for r in c["hits"]:
                st.markdown(f"- `{r}` {engine.RULES[r]['name']} (+{engine.RULES[r]['weight']}): "
                            f"{c['reasons'][r]}")
            st.markdown("**Checked, did not fire:** " +
                        ", ".join(f"`{r}` {engine.RULES[r]['name']}" for r in c["not_fired"]))
            st.markdown("**What we do not know**")
            for u in c["unknowns"]:
                st.markdown(f"- {u}")
        with b:
            t = c["twin"]
            st.markdown(f"**Innocent Twin: {t['name']}**")
            st.caption(t["story"])
            st.markdown("Looks the same: " + ("; ".join(t["same"]) or "nothing close"))
            st.markdown("Differs: " + ("; ".join(t["differs"]) or "nothing"))

        st.markdown(f"**Which question best separates mule from {c['twin']['name'].lower()}?** "
                    f"(prior from rule score: P(mule) = {c['questions']['prior_mule']}; "
                    "likelihoods are hand-written assumptions)")
        qdf = pd.DataFrame(c["questions"]["rows"]).rename(columns={
            "id": "ID", "question": "Question", "keys": "Keypad options",
            "info_gain_bits": "Info gain (bits)", "most_telling_answer": "Most telling answer",
            "tip_off_risk": "Tip-off risk"})
        st.dataframe(qdf, hide_index=True, use_container_width=True)

        st.markdown("**Customer evidence**")
        st.info("A customer's reply is evidence only. It never clears or holds an account; "
                "only an officer decision does.")
        if c["evidence"]:
            for e in c["evidence"]:
                st.markdown(f"- {e['ts'][:16].replace('T', ' ')}: answered `{e['question']}` "
                            f"with key {e['key']} → **{e['answer_en']}**")
        else:
            st.caption("No reply yet.")
        if c["contested"]:
            st.error("Customer pressed 1: she says this hold is wrong.")
        comp = c.get("complaint")
        if comp:
            left = (pd.Timestamp(comp["resolve_by"]) - pd.Timestamp(S["clock"])).total_seconds() / 86400
            msg_ = (f"Complaint clock ({store.COMPLAINT_DAYS} days): opened "
                    f"{comp['opened'][:16].replace('T', ' ')}, resolve by "
                    f"{comp['resolve_by'][:16].replace('T', ' ')}, ")
            if comp["status"] == "OPEN":
                (st.error if left <= 5 else st.warning)(msg_ + f"{left:.1f} days left.")
            else:
                st.success(msg_ + f"resolved {comp['resolved_at'][:16].replace('T', ' ')}.")
        if c.get("reply_deadline") and c["status"] in ("HELD", "ASKED"):
            st.caption(f"Customer's reply window ({store.REPLY_DAYS} days) ends "
                       f"{c['reply_deadline'][:16].replace('T', ' ')}.")
        for fl in c["flags"]:
            st.warning(fl)
        if hold:
            st.caption(f"Mock core-banking hold: Rs {hold['amount']:,}, scope: {hold['scope']}, "
                       f"placed {hold['placed_at'][:16].replace('T', ' ')}, expires "
                       f"{hold['expires_at'][:16].replace('T', ' ')} (review date), status {hold['status']}. "
                       "It ends at the review date unless an officer extends it with a reason. "
                       + (f"Police / competent-authority direction on record: {hold['direction']['reference']}."
                          if hold.get("direction") else
                          f"Day-31 limit: {hold['limit_at'][:10]}; without a recorded direction it is "
                          "removed then (our reading of the public RBI text, not bank-reviewed)."))

        st.divider()
        st.markdown("### Officer decision")
        if c["status"] == "PROPOSED":
            labels_ = {"HOLD": f"Scoped hold on the suspicious amount (until review, at most {store.REPLY_DAYS} days)",
                       "ASK": "Ask before hold: send one keypad question, no hold",
                       "WATCH": "Watch only, nothing sent"}
            opts = ["HOLD", "ASK", "WATCH"]
            st.markdown(f"Agent proposes: **{labels_[c['proposed']]}**. Nothing is sent or held "
                        "before you approve.")
            act = st.radio("Action (edit if you disagree)", opts, index=opts.index(c["proposed"]),
                           format_func=lambda x: labels_[x], key=f"act_{cid}")
            pv = store.preview_sms(S, c, act)
            if pv:
                with st.expander("Exact message the customer will get", expanded=True):
                    st.code(pv["en"], language=None)
                    st.code(pv["or"], language=None)
                    st.caption("Validator: every number in this message comes from the case record."
                               if pv["valid"] else f"Validator would block: {pv['unsupported']}")
            reason = st.text_input("One-line reason (required)", key=f"r1_{cid}")
            b1, b2 = st.columns(2)
            try:
                if b1.button("Approve", type="primary", key=f"ap_{cid}"):
                    store.officer_review(S, cid, "APPROVE", reason, action=act); commit()
                if b2.button("Reject (no action)", key=f"rj_{cid}"):
                    store.officer_review(S, cid, "REJECT", reason); commit()
            except store.NeedsReason as ex:
                st.error(str(ex))
        elif c["status"] in ("HELD", "ESCALATED", "ASKED"):
            if c["status"] == "ASKED":
                outs = {"CLOSE": "Close, no action (tell customer)",
                        "HOLD_NOW": "Place a scoped hold now",
                        "ESCALATE": "Escalate to senior officer"}
            else:
                outs = {"RELEASE": "Release the hold",
                        "EXTEND": f"Extend the hold by {store.EXTEND_DAYS} days (stops at the day-31 limit)",
                        "DIRECTION": "Record a police / competent-authority direction to continue "
                                     "(put the reference in the reason)",
                        "ESCALATE": "Escalate to senior officer"}
            out = st.radio("Outcome", list(outs), format_func=lambda x: outs[x], key=f"o_{cid}")
            reason = st.text_input("One-line reason (required)", key=f"r2_{cid}")
            if st.button("Confirm decision", type="primary", key=f"cf_{cid}"):
                try:
                    store.officer_outcome(S, cid, out, reason); commit()
                except store.NeedsReason as ex:
                    st.error(str(ex))
        else:
            st.success(f"Case is {c['status'].lower()}. Decisions: " +
                       " | ".join(f"{d['decision']} ({d['reason']})" for d in c["decisions"]))

    # ------------------------------------------------------- phone simulator
    with right:
        st.subheader("Customer's basic phone")
        st.caption(f"Simulated SMS + keypad for {c['phone']} (not a real number).")
        if lang == "or" and not templates.ODIA_CHECKED:
            st.warning("Odia text is a draft and has NOT been checked by a native speaker yet.")
        msgs = S["sms"].get(cid, [])
        body = "<br><hr style='border-color:#3a5;margin:6px 0'>".join(
            html.escape(m[lang]).replace("\n", "<br>") for m in msgs[-3:]) or "(no messages yet)"
        st.markdown(
            f"""<div style="background:#1d2b1d;color:#b8f5b0;font-family:monospace;
            border:10px solid #333;border-radius:22px;padding:14px;min-height:300px;
            font-size:15px;line-height:1.35">
            <div style="font-size:11px;color:#7c7">SMS · {len(msgs)} message(s)</div>{body}</div>""",
            unsafe_allow_html=True)
        can_press = c["status"] in ("HELD", "ASKED", "ESCALATED") and msgs
        menu = c["phone_menu"]
        st.caption("Keypad: " + {"idle": "1 = answer / contest, 2 = hear why",
                                 "reason": "1 = answer / contest",
                                 "question": "press the number of your answer"}[menu])
        keys = [["1", "2", "3"], ["4", "5", "6"]]
        for row in keys:
            cols = st.columns(3)
            for col, k in zip(cols, row):
                if col.button(k, key=f"k{k}_{cid}", disabled=not can_press, use_container_width=True):
                    store.customer_press(S, cid, k); commit()
        if not can_press:
            st.caption("Keypad is idle until the officer approves a message.")

# ------------------------------------------------------------------- audit
with tab_audit:
    st.subheader("Hash-chained audit log (tamper-evident)")
    st.caption("Each record stores the hash of the record before it. Verify recomputes every hash "
               "from the start; the first mismatch shows where the log was changed. Tamper-evident, "
               "not tamper-proof: someone with full access could rewrite the whole chain, so the "
               "latest hash is shown here for the officer to note.")
    ok, bad, note = store.verify(S)
    v1, v2 = st.columns([1, 3])
    if v1.button("Verify chain", type="primary"):
        if ok:
            st.success(f"Chain intact: {len(S['audit'])} records, {note}.")
        else:
            st.error(f"Chain BROKEN at record #{bad}: {note}.")
    v2.code(f"Latest hash: {S['audit'][-1]['hash'] if S['audit'] else '-'}", language=None)
    with st.expander("Demo: quietly edit one record (shows the chain break)"):
        officer_rows = [e["i"] for e in S["audit"] if e["actor"].startswith("officer")]
        idx = st.number_input("Record number to edit (defaults to the latest officer decision)",
                              0, max(len(S["audit"]) - 1, 0),
                              value=officer_rows[-1] if officer_rows else 0)
        st.caption("This changes the record's 'reason' field without recomputing its hash, "
                   "like someone editing the database directly.")
        if st.button("Edit record without re-hashing"):
            store.tamper(S, int(idx), "approved after phone call"); commit()
    adf = pd.DataFrame([{"#": e["i"], "time (sim)": e["ts"][5:16].replace("T", " "),
                         "actor": e["actor"], "action": e["action"], "case": e["case_id"],
                         "details": str(e["details"])[:120],
                         "prev hash": e["prev_hash"][:10], "hash": e["hash"][:10]}
                        for e in S["audit"]][::-1])
    if not ok:
        st.warning(f"Row #{bad} no longer matches its hash.")
    st.dataframe(adf, hide_index=True, use_container_width=True, height=480)

# -------------------------------------------------------------------- data
with tab_data:
    st.subheader("The 6 rules")
    st.dataframe(pd.DataFrame([{"ID": k, "Rule": v["name"], "Weight": v["weight"],
                                "Plain reason template": v["reason"]}
                               for k, v in engine.RULES.items()]), hide_index=True,
                 use_container_width=True)
    st.markdown("Bands: **HIGH ≥ 65** → propose scoped, expiring hold · **MEDIUM 35–64** → "
                "ask before hold · **LOW < 35** → watch only. Weights and cut-offs are our "
                "choices, not tuned on real data.")
    st.subheader("30 synthetic accounts")
    labels = store.load_labels()
    accts = store.load_accounts()
    recs = []
    for acc in accts:
        r = engine.run_rules(acc)
        recs.append({"Account": acc["masked"], "Synthetic pattern": acc["pattern"],
                     "Ground truth (hidden from rules)": labels[acc["id"]],
                     "Score": r["score"], "Band": r["band"], "Rules": " ".join(r["hits"]),
                     "Note": acc["note"]})
    df = pd.DataFrame(recs)
    st.dataframe(df, hide_index=True, use_container_width=True, height=420)
    fr, lg = df[df.iloc[:, 2] == "fraud"], df[df.iloc[:, 2] == "legit"]
    st.markdown(
        f"**Mechanism check on 30 hand-made accounts, not an accuracy claim.** "
        f"Mule-like accounts reaching MEDIUM or HIGH: {sum(fr.Band != 'LOW')} of {len(fr)}. "
        f"Innocent accounts reaching MEDIUM or HIGH: {sum(lg.Band != 'LOW')} of {len(lg)} "
        f"(HIGH: {sum(lg.Band == 'HIGH')}). We wrote both the rules and the data, so these "
        "numbers only show the mechanism works as designed; they say nothing about real-world "
        "performance.")

# ------------------------------------------------------------------- about
with tab_about:
    st.markdown("""
### What is real in this prototype and what is simulated
**Working code:** the 6 rules and risk bands, Innocent Twin lookup, question ranking by
information gain, the officer approval gate with a required reason, the rule that a customer
reply is evidence only (enforced in code), scoped and expiring holds, the 'customer not informed'
flag, templated English and Odia messages with a number validator, and the hash-chained audit
log with verify.

**Simulated:** all 30 accounts and their transactions (invented), the core-banking hold API
(a Python dict), SMS and keypad (on screen, nothing is sent), the IVR call-back, the clock.

**Not built (design only):** language model for wording, Hindi, assisted mode for a Bank Mitra,
voice 'reason receipts', real telephony, any bank or NPCI connection, logins and roles.

**Odia:** drafted without a native speaker; must be checked before it is called correct.
""")
