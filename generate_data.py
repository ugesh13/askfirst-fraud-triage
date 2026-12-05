"""Generate the 30 synthetic accounts used by the Ask First prototype.

Everything here is invented. Names are made up, phone numbers are not real
(they use a fake "TEST" range), and no real bank, customer or transaction
data is used. Ground-truth labels go to a separate file so the rules never
see them.

Run:  python generate_data.py
"""
import json
import random
from datetime import datetime, timedelta
from pathlib import Path

random.seed(42)
OUT = Path(__file__).parent / "data"
ALERT_DAY = datetime(2026, 11, 30)

ACCOUNTS = []
LABELS = {}


def _senders(prefix, n):
    return [f"{prefix}-{i:02d}" for i in range(1, n + 1)]


def add(idx, name, pattern, label, age_days, balance, credits, debits,
        known_senders, prior_max_day, note):
    acc_id = f"ACC-{idx:04d}"
    ACCOUNTS.append({
        "id": acc_id,
        "masked": f"XXXX-XX{idx:02d}",
        "name": name,
        "phone": f"TEST-PHONE-{idx:02d}",
        "district": random.choice(["Khordha", "Cuttack", "Puri", "Ganjam"]),
        "pattern": pattern,           # shown to judges in the data tab only
        "age_days": age_days,
        "balance": balance,
        "known_senders": known_senders,   # senders seen in the prior 90 days
        "prior_max_day_inbound": prior_max_day,
        "credits": credits,
        "debits": debits,
        "note": note,
    })
    LABELS[acc_id] = label


def burst(start, senders, amounts, minutes):
    """Credits spread across `minutes` starting at `start` (HH:MM)."""
    h, m = map(int, start.split(":"))
    t0 = ALERT_DAY.replace(hour=h, minute=m)
    n = len(senders)
    step = minutes / max(n - 1, 1)
    out = []
    for i, (s, a) in enumerate(zip(senders, amounts)):
        out.append({"ts": (t0 + timedelta(minutes=round(i * step))).isoformat(),
                    "amount": a, "sender": s})
    return out


def debit(at, amount, channel):
    h, m = map(int, at.split(":"))
    return [{"ts": ALERT_DAY.replace(hour=h, minute=m).isoformat(),
             "amount": amount, "channel": channel}]


# ---------------- mule-like accounts (label: fraud) ----------------
s = _senders("NEW-A", 10)
add(1, "Synthetic Mule A", "mule_new_account", "fraud", 12, 900,
    burst("14:05", s, [1900, 2400, 1500, 2800, 2100, 1750, 2600, 1999, 2200, 2450], 35),
    debit("14:55", 20500, "UPI to unknown"), [], 1500,
    "New account, 10 unknown senders in 35 min, 95% sent out in 15 min.")

s = _senders("NEW-B", 8)
add(2, "Synthetic Mule B", "mule_rented_account", "fraud", 410, 1200,
    burst("11:10", s, [3000, 2500, 2800, 3200, 2950, 2700, 3100, 2600], 50),
    debit("12:20", 20500, "UPI to unknown"), ["FAMILY-01"], 2000,
    "Old, quiet account suddenly used as a pass-through (rented account).")

s = _senders("NEW-C", 9)
add(3, "Synthetic Mule C", "mule_slow_cashout", "fraud", 200, 23400,
    burst("16:00", s, [2500, 2400, 2600, 2550, 2450, 2500, 2650, 2350, 2500], 45),
    [], [], 3000,
    "Unknown senders, money not yet moved out. Lands in the medium band.")

s = _senders("NEW-D", 12)
add(4, "Synthetic Mule D", "mule_night", "fraud", 25, 700,
    burst("01:10", s, [1800] * 12, 40),
    debit("02:05", 18500, "ATM cash"), [], 1000,
    "Night burst on a young account, cash withdrawn within an hour.")

s = _senders("NEW-E", 6)
add(5, "Synthetic Mule E", "mule_under_threshold", "fraud", 60, 400,
    burst("13:00", s, [4000, 3900, 4100, 3950, 4050, 4000], 30),
    debit("13:50", 24000, "UPI to unknown"), [], 2500,
    "Stays under the 8-credit trigger on purpose. Medium band.")

s = _senders("WARM-F", 9)
add(6, "Synthetic Mule F", "mule_warmed_senders", "fraud", 300, 19800,
    burst("10:00", s, [2200] * 9, 40),
    [], s[:], 2500,
    "Ring 'warmed' the account with small test payments earlier, so senders "
    "look known. The hardest case: it looks like a savings group.")

# ---------------- innocent look-alikes (label: legit) ----------------
members = _senders("SHG-MAA-TARINI", 9)
add(7, "Sabitri (composite persona)", "shg_collection", "legit", 1400, 5200,
    burst("10:20", members, [500] * 9, 40),
    debit("11:30", 4050, "UPI to SHG loan account"), members, 600,
    "Collects monthly SHG dues at the meeting, then pays the group loan by UPI.")

members = _senders("SHG-NEW-JAGA", 9)
add(8, "Kuni (synthetic)", "shg_collection_new_account", "legit", 20, 6200,
    burst("09:30", members, [500] * 9, 35),
    debit("10:40", 4000, "UPI to SHG loan account"), [], 300,
    "New treasurer opened a fresh account for the group. Every sender is new "
    "to this account, so it scores HIGH. This is the wrong-hold failure case.")

members = _senders("SHG-BHAIRABI", 10)
add(9, "Synthetic SHG C", "shg_collection", "legit", 900, 7800,
    burst("15:00", members, [300] * 10, 50),
    [], members, 400,
    "SHG dues collected, money kept for next week's group loan.")

members = _senders("SHG-REGULAR", 10)
add(10, "Synthetic SHG D", "shg_collection_regular", "legit", 1200, 9100,
    burst("11:00", members, [400] * 10, 45),
    [], members, 4000,
    "Same collection every month, so the volume is normal for this account.")

for i, (nm, amt, age) in enumerate([("Synthetic Wage A", 9800, 700),
                                    ("Synthetic Wage B", 7200, 1500),
                                    ("Synthetic Wage C", 11200, 300)], start=11):
    add(i, nm, "wage_credit", "legit", age, 1200 + amt // 5,
        [{"ts": ALERT_DAY.replace(hour=9, minute=5).isoformat(),
          "amount": amt, "sender": "EMPLOYER-CONTRACTOR"}],
        debit("10:30", int(amt * 0.85), "ATM cash"), ["EMPLOYER-CONTRACTOR"], amt,
        "Monthly wage, mostly withdrawn as cash the same morning.")

crew = _senders("CREW", 8)
add(14, "Synthetic Crew Leader", "wage_crew_payout", "legit", 950, 2100,
    [{"ts": ALERT_DAY.replace(hour=9, minute=0).isoformat(),
      "amount": 36000, "sender": "EMPLOYER-ROADWORKS"}],
    [{"ts": ALERT_DAY.replace(hour=9, minute=30 + k).isoformat(),
      "amount": 4300, "channel": "UPI to crew member"} for k in range(8)],
    ["EMPLOYER-ROADWORKS"], 36000,
    "Contractor pays the whole crew to the leader, who pays each worker by UPI.")

relatives = _senders("FAM-DAS", 8)
add(15, "Synthetic Family A", "festival_remittance", "legit", 2000, 14500,
    burst("18:00", relatives, [1000, 1500, 500, 2000, 1000, 1000, 500, 1500], 55),
    [], relatives[:5], 1500,
    "Nuakhai gifts from eight relatives in one evening; three are first-time senders.")

for i, n in enumerate([5, 6, 4], start=16):
    rel = _senders(f"FAM-{i}", n)
    add(i, f"Synthetic Family {chr(66 + i - 16)}", "festival_remittance", "legit",
        800 + i * 30, 6000, burst("19:00", rel, [1000] * n, 120),
        [], rel, 1200, "Festival money from known relatives over two hours.")

for i in range(19, 22):
    add(i, f"Synthetic Pensioner {chr(65 + i - 19)}", "pension", "legit", 3000, 4200,
        [{"ts": ALERT_DAY.replace(hour=8, minute=0).isoformat(),
          "amount": 3000, "sender": "STATE-PENSION"}],
        debit("11:00", 2000, "Bank Mitra cash"), ["STATE-PENSION"], 3000,
        "Monthly pension withdrawn through a Bank Mitra.")

cust = _senders("CUST-NEW", 11)
add(22, "Synthetic Shop A", "small_shop", "legit", 500, 8800,
    burst("17:00", cust, [120, 80, 250, 60, 300, 150, 90, 200, 110, 70, 180], 55),
    [], [], 900,
    "Haat-day UPI sales, mostly new customers. Scores MEDIUM (look-alike).")

cust = _senders("CUST-B", 9)
add(23, "Synthetic Shop B", "small_shop", "legit", 650, 6100,
    burst("18:00", cust, [220, 140, 90, 300, 260, 180, 75, 400, 130], 50),
    [], [], 700, "Evening market, new customers.")

cust = _senders("CUST-REG", 10)
add(24, "Synthetic Shop C", "small_shop_regulars", "legit", 1100, 12000,
    burst("08:00", cust, [60, 40, 80, 50, 70, 45, 30, 90, 55, 65], 50),
    [], cust[:8], 1000, "Tea stall, mostly regular customers.")

cust = _senders("CUST-D", 9)
add(25, "Synthetic Shop D", "small_shop_regulars", "legit", 1300, 9900,
    burst("12:00", cust, [100] * 9, 55),
    [], cust, 3000, "Mobile recharge shop; same customers every week.")

add(26, "Synthetic Migrant Wife A", "migrant_remittance", "legit", 1600, 3500,
    [{"ts": ALERT_DAY.replace(hour=20, minute=0).isoformat(),
      "amount": 6000, "sender": "HUSBAND-SURAT"}],
    debit("20:40", 5000, "UPI to grocery"), ["HUSBAND-SURAT"], 6000,
    "Monthly money from husband working in Surat.")

add(27, "Synthetic Migrant Wife B", "migrant_remittance", "legit", 900, 2500,
    [{"ts": ALERT_DAY.replace(hour=21, minute=0).isoformat(),
      "amount": 4000, "sender": "HUSBAND-CHENNAI"}],
    [], ["HUSBAND-CHENNAI"], 4000, "Monthly money from husband.")

add(28, "Synthetic Night Worker", "night_shift_wage", "legit", 700, 5200,
    [{"ts": ALERT_DAY.replace(hour=2, minute=30).isoformat(),
      "amount": 8000, "sender": "EMPLOYER-FACTORY"}],
    [], ["EMPLOYER-FACTORY"], 8000, "Factory pays at shift end, 2:30 am.")

add(29, "Synthetic DBT Beneficiary", "dbt_new_account", "legit", 10, 2000,
    [{"ts": ALERT_DAY.replace(hour=10, minute=0).isoformat(),
      "amount": 2000, "sender": "GOVT-DBT"}],
    [], [], 0, "New Jan Dhan style account; first government benefit credit.")

add(30, "Synthetic Student", "scholarship_new_account", "legit", 15, 12000,
    [{"ts": ALERT_DAY.replace(hour=12, minute=0).isoformat(),
      "amount": 12000, "sender": "SCHOLARSHIP-PORTAL"}],
    [], [], 0, "New account, scholarship credit.")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    (OUT / "accounts.json").write_text(json.dumps(ACCOUNTS, indent=1))
    (OUT / "labels.json").write_text(json.dumps(LABELS, indent=1))
    print(f"Wrote {len(ACCOUNTS)} accounts and labels to {OUT}")
