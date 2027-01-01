# Attack report v5: Validator Uptime Promise, without serious penalties

31 December 2026. Independent attack on commit fd24b57 and on its two live copies. The code on Studio is the same as the file in the repository, byte for byte (both copies). Times are Dubai time.
My own program for the rules was saved from the README alone at 23:42:22, before I opened the contract. Plan and battery were saved at 23:53:47. First transaction 23:54:36, last 01:04:50 on 1 January.

## Verdict: GO
No wrong stored result, no wrong payment, no missing decision, on easy or hard cases.
The README needs small corrections first (texts 1 to 5). None of them needs a change of the contract.

## Numbers
- Battery: 126 cases. 118 done, 8 not sent. I chose those 8 before the first transaction, to stay near the limit; they are in the first line of `attack5-run.jsonl`.
- Transactions: 122. That is more than the "about 100" of the brief. 3 of them are deploys and 3 are an extra promise made through the page itself.
- Wrong stored results: **0**. Wrong payments: **0**. Money lost or created: **0**. On all five copies the coins held equal balances, locked deposits and uncollected parts to the last unit.
- Abstentions: **0**. Every call was ACCEPTED on its first send. No node voted against.
- Easy controls: **112 of 112** right. All six README samples are true, also `get_promise(1)` and `next_step(1)`, which I read after promise 1 was CLOSED.
- Time: 99 of the 119 timed transactions took less than a minute, middle value 22 seconds, longest 132.

## What was tried on the changed code
- **Closing in `settle`:** seven days with four of the five results in one call; the same in three calls with collecting in between; last day free, bad, bad with the deposit running out, bad without stakers; closing after a notice. All right to the last unit.
- **`collect` with several bad days:** later day first, twice, while the promise is running, after closing, after `take_back`; by a staker who left exactly when the day began, one who joined one block later, and one who became the operator that day.
- **`take_back`:** after the real hour of waiting on Studio: a promise that had not begun (all back), a promise stuck on a day that cannot be judged (0.830000000000000003 GEN back, the part of its bad day still collected afterwards), and a closed promise (uncollected parts back, a late collect refused). Too early was refused.
- **P2 of attack 3 and Q6 of attack 4** (the two wrong payments), same validator, days, deposit and percentages: now right (1.780000000000000007 and 2 GEN back). The contract no longer asks Clarke's penalty program at all. In all local random runs it asked only the staking program, the missed-duty program and the validator itself. On four real validators the shares did not change after a penalty.
- **All other failed cases** of attacks 1 to 4 that still make sense: right. One of them (P6 of attack 1, a missed day at 0%) is among the 8 not sent. Its rule was tested live with P2 of attack 1, and with 0% only locally: refused, as it should be.

## What Clarke can change between two readings
| Change | What the contract does | By the README |
|---|---|---|
| Its rule is different when the day begins, or two days later | Nothing is stored | Right |
| Its rule changes inside the day and back | The day is judged | Right, the README says it is not seen |
| Its rule was different only on the day before | The day is judged SUSPENDED | Fits the table, but text 2 |
| Operator or owner changes | The accounts at the start of that day count | Right |
| Stakes or the active list change inside the day | The start of the day counts | Right |
| Missed-duty counter still moving | Cannot happen: Clarke books a missed duty only on the running day (313 of 313), and the contract reads later | Right |
| Clarke's admin sets a counter back to zero | Read as zero | Text 3 |
| Clarke exchanges a program | Not possible at another address: its address list has been locked since block 714814, before day 1 (its owner is refused in a read-only trial). At the same address it is possible | Text 4 |

## Faults of the contract
None by the pass rules.

## Faults of the texts
1. **README and `rules()` do not say which percentage an ABSENT day costs.** Both say "the agreed part". The contract takes `suspended_percent`. Only the page says so ("Suspended or absent day costs, %"). Fix: say it in the table of results.
2. **README, "How it reads": "A change that is taken back between these two moments is not seen."** A change on the day *before* that is taken back before the day begins is not seen either. Local test: Clarke's rule is five missed duties on day 12 only, and the validator misses three on day 12. Clarke does not suspend it. Day 12 is refused, but day 13 is stored as SUSPENDED and costs the validator that part if the promise starts on day 13.
   I did not count this as a wrong stored result. The README's table says "three or more missed duties the day before", and its text names exactly the two moments that are asked. It is the case that comes closest to a contract fault. Clarke's admin can change the rule today (read-only trial). It was 3 and 2 at the start of every day so far, and the program has written no event of a change since its set-up.
3. **README: "SERVED means that nothing was missed."** Clarke's admin can set a validator's counter of the running day back to zero (`resetStrikesForValidator(address)`, and the same for a list; read in the machine code, and its admin is let through in a read-only trial). Three missed duties and a counter set back give SERVED (V7 D16, made-up chain). This fits the README's sentence about the chain's own counter, but not the one above. It has not happened: on days 2 to 21 the counters equal the events.
4. **README, Limits: Clarke can exchange its programs.** Its admin exchanged the staking program on day 12 (block 1175133), at the same address. The results before and after are right. A new missed-duty program that counts in another way, with the same rule numbers, would not be noticed. One sentence in the Limits is enough.
5. **README, Limits: one day that cannot be judged stops the whole promise.** Days are settled in order, so later bad days are not paid either, and after 60 days the validator takes back the rest. Seen on Studio (M5). It follows from the README but is not said.
6. Small: "two when stakers have to be paid". A free MISSED day also needs two requests, although nobody is paid.

## What passed
- **Real Clarke:** the contract's own reading code against my own reading: 20 of 20 network days, and 715 validator days of all kinds (every day with a missed duty on it or on the day before among them), no difference. 88 of the 715 were rightly refused, because the validator did not exist yet.
- **Random histories of the whole contract against my own program:** about 4,950 with one promise (450 of them over 30 days) and 1,200 with up to five promises at once: no difference, no coin lost. They include partial settling, notice, changed rules, changed operators, taking back and withdrawing. The test with one promise noticed all five mistakes that I planted in private copies.
- **Day results alone:** 200,000 random days, no difference.
- **Spoiled answers (local):** 1,462. Only a number changed to zero got through. The README names this limit.
- **Real copy, local with a moved clock:** 60 and 90 days right to the second; opening by operator and by owner; the edges of 7 days ahead and of the notice.
- **Money sent with a wrong call** came back 38 seconds after the answer, except about 0.00008 GEN.
- **Page:** a promise from account to FINISHED through the page's own buttons, as expected (0.3 and 2.7 GEN). Its sentences are true. It works at phone width.
- **Repository tests:** 61 passed.

## Not covered
- An opening by a real operator on the live real copy (I have no such key). A stranger with a balance was refused there.
- The real waits of 60 and 90 days, and `take_back` of the uncollected parts after an UNFINISHED promise: only locally.
- A 30-day promise on real days, an excused day and a changed rule on the real Clarke: it has had none.
- MetaMask.
- A disagreement between GenLayer's validators did not happen.

## My own slips
- My lane left out one case (M5 c24s1). I sent it last, once.
- My local random test had two mistakes of its own (a share worth 0, and a clock already an hour ahead). Both were in my test, not in the contract. After correction the same histories passed.
