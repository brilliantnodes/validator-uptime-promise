# Attack report v3: Validator Uptime Promise

31 December 2026. Independent attack on commit 5b665db and on the two new live copies. The code on Studio is the same as the file in the repository, byte for byte (both copies). Times are Dubai time.
Plan and battery were saved at 20:45, before I read the changed code. First transaction 20:47, last 21:20.

## Verdict: NO-GO
**One wrong payment** on the unchanged code: the contract finds a serious penalty that does not exist (contract fault 1). By the brief this alone decides. It was made on made-up records. Real Clarke has not had this case so far.
Everything else in the contract passed. The two contract weaknesses of attack 2 are gone.

## Numbers
- Battery: 84 cases, all run live. No extra cases.
- Transactions: 106. 6 of them are deploys.
- Wrong stored results: **0** days. The closed promise P2 holds one false serious penalty.
- Wrong payments: **1** (P2): 0.74 test GEN went to the stakers instead of back to the validator. On my two copies with promises the coins held equal balances, locked deposits and uncollected parts to the last unit.
- Abstentions that should have been decided: **0**. No call was UNDETERMINED and Studio lost none.
- Easy controls: 64 of 66 right on the first send (97.0%). The two others (S5, S6) are the README samples of promise 1, which was not finished (text fault 1). All 64 readings, last looks and promises among them were decided on the first send.
- Last looks of 15 to 18 days on real Clarke from Studio: 7 of 7 on the first send, first leader, no node against.
- Fresh validator readings on real Clarke from Studio, own copies: 12 of 12 on the first send, plus 2 addresses rightly refused.
- Untrue sentences: README 3 places, `rules()` 1, page 2 (below).

## Faults of the contract

### 1. A serious penalty is found where only missed duties exist (wrong payment; certain)
- Input, my copy TB `0x635B28AF3d0D95F2BB0E12c003c1160e4eF1F300` (unchanged code, made-up chain): validator `0x000000000000000000000000000000000000a002` missed one duty at the start of day 19, booked on day 18, and one at the start of day 20, booked on day 19. No other penalty.
  `open_promise(validator, 2000000000000000007, 17, 3, 0, 11, 20, 37)`, `settle(1)`, `check_penalties(1)`.
- Expected: day 19 MISSED costs 220000000000000000, no serious penalty, 1780000000000000007 back.
- Actual: serious penalty on day 18 ("extra": 100). 1040000000000000005 back. The stakers got 740000000000000002 too much.
- Why: `extra_penalty` looks at one following day only. Day 19 lost its own penalty to day 18 but got the one of day 20. Its total fits its missed duties again, so the contract sees no shortfall and calls the 1% on day 18 serious.
- Worst case, run locally with the whole contract: 100 GEN, two free missed days, 100% for a serious penalty, nothing but these two missed duties. The validator should get 100 GEN back. It gets 0.
- Variants with the same error (local): both days after the end of the promise (duties of days 20 and 21, promise 18 to 19); three days running; a second ordinary missed duty on day 19.
- How likely: I found 2 bookings on the day before among about 270 missed duties in 21 days of Clarke, never on two days running for one validator. A day begins at about the same clock time every day (13:05 to 13:17 UTC), so a daily restart at that time could cause it.
- The README says a serious penalty is "a penalty that missed duties do not explain". Here missed duties explain everything. The Limits do not name this case.
- Fix idea, tried on a private copy only: work from the last day backwards and carry what each day borrowed, over the days first to last + 2. With random histories that book on days running very often, about 1 of 4 promises was wrong before (51 of 200) and 2 of 300 after. The rest are chains that run past the last day that can be read. Those need a cautious rule, for example: when the chain does not end, a rest that is no more than the next day's missed duties could explain is not serious.

## Faults of the texts

1. **README samples `get_promise(1)` and `next_step(1)`** ("A finished rehearsal promise: 4 days, two of them suspended ...", "An empty call"). At 21:17 and again at 21:25 promise 1 on the live rehearsal copy was RUNNING, no day settled, and `next_step(1)` gave `read_network_day(15)`. Finish the promise and both are true.
2. **"a duty missed in the first seconds of a day"** (README twice, `rules()` once). The two cases I found on Clarke came 227 seconds (day 3, `0xe1c5c0e96bf0f8de3ec36fdca790701a0362b61f`) and 46 seconds (day 22, `0xfd24f8a2...`) after the day began. "First minutes" would be true.
3. **Page, "An example with real records":** the box shows promise 1, so it shows an unfinished promise without days. Same cause as 1.
4. **Page, "This usually takes less than a minute."** Not today: 35 of my 106 transactions took less than a minute, middle value 104 seconds. Many of mine waited behind my own calls, but of the 7 last looks, sent one at a time to each copy, only 2 were under a minute.

## What passed
- **Real Clarke records, new reading code against my own program:** 20 network days, 35 last looks and 123 validator days, 0 wrong. 12 of the 123 were rightly refused, because the validator did not exist yet.
- **Random histories against my own program:** 2,560 runs without bookings on two days running: no difference, no coin lost.
- **Spoiled answers (local):** 1,702. Only a counter changed to zero got through. The README names this limit.
- **The pause:** a question refused 5 times was answered and stored right (4.8 minutes with the queue). Refused for ever, it ended in S_BUSY; one node needs about 20 seconds for all 12 tries.
- **The search for a day's start:** the first call on a new copy went 19 days ahead and was right.
- **Serious penalties:** next to missed duties, on an excused day, of only 0.01%, after the last look, and one booking from the day after the promise: all right.
- **Live rehearsal copy:** the four reading samples are right. A promise from start to end: 0.433333333333333333 GEN to the real staker, 2.9 GEN back, right.
- **Repository tests:** 64 passed.

## Not covered
- A real serious penalty, and a 30-day promise on real days: Clarke has neither.
- The waits of 60 and 90 days, and an opening by a real operator.
- The test that a stranger cannot promise on the real copy: my call was refused for its empty balance first. In attack 2 the right refusal was seen.
- X4 (a day missing from the list of day starts): my spoiled answer broke the reply itself, so it ended in S_BUSY. Nothing was stored, but the case was only tested properly in the local run.
- Money sent with other calls was not tested again.
- The page in a browser. I read its text and its code.
