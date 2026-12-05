# 3-minute demo video script

**Before recording:** click **Reset demo** in the sidebar. Browser at 1440 px wide or more so the phone
sits beside the case card. Do one silent dry run first. Read the narration slowly; it is about 380 words.

| Time | On screen | Say |
|---|---|---|
| 0:00–0:15 | Sidebar banner, then the alert queue | "This is Ask First, a fraud triage agent for a small bank. Everything here is synthetic: 30 invented accounts, a mock bank hold, and a simulated phone. No real data, no language model." |
| **Journey 1: ask before hold** | | |
| 0:15–0:40 | Open **AF-1007** (Sabitri, MEDIUM, 60). Point at rules fired, then Innocent Twin | "Sabitri's account got nine payments in 40 minutes, then sent most of it out. Three of our six rules fired. But the agent also finds the closest innocent explanation: a savings-group treasurer collecting dues. Same shape, very different story." |
| 0:40–0:55 | Question ranking table | "So instead of freezing her money, it picks the one question that best separates the two. 'Where did this money come from?' wins on information gain." |
| 0:55–1:15 | Leave action as *Ask before hold*, show the message preview, type reason, **Approve** | "Nothing is sent until an officer approves, with a one-line reason. The officer sees the exact message first, and a validator checks every number in it against the case." |
| 1:15–1:35 | Phone: press **1**, then **3**. Switch sidebar to **Odia**, then back | "On her basic phone she presses 1, then 3, savings group. The same message in Odia. Our Odia is still a draft awaiting a native speaker's check." |
| 1:35–1:50 | Evidence box, choose *Close, no action*, reason, **Confirm** | "Her answer is evidence only. It cannot release or hold anything. The officer closes the case, and she gets a status SMS. Her money was never blocked." |
| **Journey 2: failure path, a wrong hold** | | |
| 1:50–2:10 | Open **AF-1008** (Kuni, HIGH, 95). Approve the proposed hold with a reason | "Now the failure we designed for. Kuni is a new SHG treasurer with a new account, so every sender is new and she scores HIGH. The officer approves a hold. It covers only the suspicious Rs 4,500. The SMS gives her the reason, the officer's name and number, and 7 days to reply. The hold ends at the review date unless the officer extends it with a reason." |
| 2:10–2:30 | Phone: press **1** (contest), then **3**. Queue now shows AF-1008 at the top as *Urgent* | "She presses 1 to say it is wrong and answers savings group. Contests jump to the top of the officer's queue." |
| 2:30–2:42 | *Release the hold*, reason, **Confirm**. Phone shows release SMS | "The officer checks, releases the hold, and she is told in her language." |
| **Audit** | | |
| 2:42–2:55 | Audit tab, **Verify chain** (green). Open the demo expander, **Edit record without re-hashing**, **Verify** again (red, record number) | "Every step is in a hash-chained log. If anyone quietly edits a decision, Verify shows exactly which record changed. Tamper-evident, not tamper-proof." |
| 2:55–3:00 | Back to the queue | "Ask First: ask before you hold, and a human decides." |

## Backup lines if something breaks while recording
- Keypad does nothing: the officer has not approved a message yet for that case.
- Wrong case open: use the **Open case** box; Sabitri is AF-1007, Kuni is AF-1008 after a reset.
- Odd state: **Reset demo** and start again; the data is the same every time.

## Optional extra (only if you have time, not in the 3 minutes)
Approve the hold on **AF-1001**, then press **+24 h**: the case is flagged *Customer not informed* (her
7-day window stays open). Press **+7 days**: the reply window ends and the hold ends at the review date
rather than renewing silently. On AF-1008, pressing 1 opens a complaint with a 30-day clock in the officer view.
