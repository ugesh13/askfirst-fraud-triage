# Ask First: thin prototype

Team **Dev Bytes** · Code Relay 5.0 · Web2 AI for Bharat · Sub-track 03 (FinTech and Financial Inclusion)

> **All data is synthetic.** The 30 accounts and their transactions are invented by `generate_data.py`.
> Names and phone numbers are fake. The core-banking hold API, SMS, keypad and IVR call-back are
> **simulated on screen**. There is no connection to any bank, NPCI or telecom system, no API keys,
> and no language model.

Ask First is a fraud triage agent for a small bank. When an account looks like a money mule, it does
not freeze it straight away. It finds the closest *innocent* explanation (the **Innocent Twin**, for
example a savings-group treasurer collecting dues), picks the one keypad question that best separates
the two, and lets a bank officer decide. A customer's reply is evidence only; it never clears or holds
an account by itself.

## Run it

```bash
pip install -r requirements.txt
python generate_data.py        # optional: data/ is already committed
streamlit run app.py           # opens http://localhost:8501
python -m pytest -q tests      # 14 tests
```

Python 3.10+. Tested with Streamlit 1.68 on Linux. State is saved to `runtime/state.json`
(git-ignored); the **Reset demo** button in the sidebar starts fresh.

## What is built vs planned

| Part | Status in this repo |
|---|---|
| 30 synthetic accounts: 6 mule-like, 24 innocent (SHG collections, wages, crew payout, festival gifts, shops, pension, remittance, DBT) | **Built** (`generate_data.py`, labels kept in a separate file the rules never read) |
| 6 transparent rules with weights and plain reasons; bands HIGH ≥ 65 (scoped hold), MEDIUM 35–64 (ask before hold), LOW < 35 (watch) | **Built** (`askfirst/engine.py`) |
| Innocent Twin lookup over 4 legitimate pattern types, showing what looks the same and what differs | **Built** |
| Question ranking by expected information gain (mule vs twin), with tip-off risk | **Built**; likelihoods are hand-written assumptions |
| Officer gate: Approve / Edit (change action) / Reject, one-line reason required; nothing sent or held before it | **Built** |
| Customer basic-phone simulator: SMS + keypad (1 = contest/answer, 2 = hear why, then answer keys) in English and Odia | **Built**; Odia is an unchecked draft (see below) |
| "A reply is evidence only" rule | **Built and enforced in code** (`customer_press` asserts holds and status are unchanged; tested) |
| Mock scoped hold (suspicious amount only; ends at the review date, 7 days after notice, unless an officer extends it with a reason), release, extend, escalate | **Built** as a mock |
| Hold SMS states the main reason, the 7-day reply window, how the hold is removed and the officer's name and phone (synthetic) | **Built** (templates; Odia lines are an unchecked draft) |
| A hold is removed on day 31 unless an officer records a police / competent-authority direction to continue (extensions stop at the limit; the bank's due-diligence check is a human step, not modelled) | **Built** as a mock |
| Contest opens a complaint: acknowledged by SMS, 30-day resolution clock shown in the officer view and queue | **Built** |
| "Customer not informed" follow-up flag after 24 h with no reply (her 7-day window stays open); "reply window ended" flag at 7 days; hold never renews silently | **Built** (IVR call-back is only a label) |
| Message validator: blocks any number not in the case record | **Built** |
| Hash-chained audit log, Verify button, demo button that edits one record to show the break | **Built** (tamper-evident, not tamper-proof) |
| Priority queue: contests and complaints near their 30-day limit first, then holds near review date, then not-informed, then risk | **Built** |
| Language model for wording, Hindi, assisted mode for a Bank Mitra/CSC helper, voice reason receipts, real SMS/IVR, logins and roles, database, real bank APIs | **Not built.** Design only (described in our hackathon submission, not part of this repo) |

## Honest limits

- **No accuracy claim.** We wrote both the rules and the data. The Data tab shows that 6 of 6 mule-like
  accounts and 7 of 24 innocent accounts reach MEDIUM or HIGH (1 innocent reaches HIGH). That only shows
  the mechanism works as designed. It says nothing about real-world fraud.
- **Weights, cut-offs and question likelihoods are our guesses**, not tuned on real data.
- **The prior P(mule) is the rule score divided by 100**, a demo heuristic, not a calibrated probability.
- **Odia text was drafted without a native speaker** and must be checked before it is called correct.
  `ODIA_CHECKED = False` in `askfirst/templates.py`; the app shows a warning while it is false.
  Dates inside Odia messages are still in English ("02 Dec").
- **Timings follow public RBI mule-account rules as a teammate found them, unverified by us:** notice by
  the next working day with reason, removal process and officer contact, 7 calendar days to reply,
  complaints resolved in 30 days. We do not claim the prototype complies with RBI rules, and nobody from a
  bank or fraud-operations team has reviewed it. RBI sets no fixed hold expiry; ending the hold at the
  7-day review date is our own choice.
- **A real mule's hold can expire** if no officer acts by the review date. That is the price of "a hold
  never renews silently". The queue marks holds near their review date as Urgent, but nothing forces the
  officer to act.
- **The audit chain is tamper-evident only.** Someone with full access can rewrite the whole chain; the
  latest hash is shown so it can be noted elsewhere.
- **The hold amount** is the smaller of the suspicious inbound and the balance. A real bank may scope
  holds differently.
- The Innocent Twin library has 4 patterns. A pattern we did not think of will be matched to the
  nearest one, which may be wrong.

## Files

```
app.py                  Streamlit UI (officer desk, phone simulator, audit, data)
generate_data.py        makes data/accounts.json and data/labels.json
askfirst/engine.py      rules, bands, Innocent Twin, question ranking
askfirst/store.py       cases, mock hold API, SMS outbox, audit chain, clock
askfirst/templates.py   English and Odia SMS templates, validator
tests/test_core.py      invariants and both demo journeys
DEMO_SCRIPT.md          3-minute video script
docs/screenshots/       screenshots from a test run
```

## Licence and data

Code: [MIT](LICENSE), copyright 2026 Team Dev Bytes. Data: synthetic, generated by this
repository. No real personal data is included.
