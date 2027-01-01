# Attack report v2: Validator Uptime Promise

31 December 2026. Independent attack on commit e65f683 and on the two new live copies. The code on Studio is the same as the file in the repository, byte for byte (both copies). Times are Dubai time.
Plan and battery were saved at 18:58, before my first transaction (about 19:00). Last transaction 20:24.

## Verdict: FAIL, fix before filing
- **No wrong stored result and no wrong payment.** The five faults of attack 1 do not come back.
- **One new fault in the changed code:** the last look (`check_penalties`) often cannot finish for a long promise on the real chain. Until it finishes, the deposit stays locked (fault 1).
- **One README row is not true** (fault 2).
- One weakness that made easy readings fail (fault 3), and one wrong comment in the code (fault 4).

## Numbers
- Battery: 84 cases, all run live, including the 12 that attack 1 did not run. 18 extra calls, named EX in the run file.
- Transactions: 129, a little above the "about 120". 5 of them are deploys.
- Wrong stored results: **0**. Wrong payments: **0**. On my two copies with promises, the coins held equal balances, locked deposits and uncollected parts to the last unit.
- Abstentions: 1 battery reading that should have been stored was not (U5). U1 and U2 had to be refused; nothing was stored, but the nodes did not agree on the refusal. Of my 5 probes of the last look, 3 gave no result. Six spoiled readings (X1, X3, X4, X5, X8, X9) stored nothing, as they should.
- Easy controls: 46 of 48 decided on the first send (95.8%), all right. U5 was not decided, and U6 (the promise that needs U5) could not close. After one more send of U5 both were right.
- Sentences that are not true: README 1 (fault 2), `rules()` 0.

## Faults

### 1. The last look for a long promise often does not finish (contract; seen from Studio)
- Input: my copy with the unchanged code plus one extra method that runs only the contract's own `agreed(read_penalties, ...)`. Real chain, validator `0x920f7892a4dfd1c4b8fdbce43b0ce43f9e3bfdc9`. Each line is one transaction:

| Days | Result |
|---|---|
| 18 to 20 (3 days) | Right, after one change of leader |
| 14 to 20 (7 days) | **UNDETERMINED**, 4 leaders tried |
| 9 to 20 (12 days) | Right |
| 3 to 20 (18 days) | **S_BUSY** |
| 3 to 20 again | **UNDETERMINED**, 4 leaders tried |

- The two real last looks of my promises (2 and 3 days long) both finished at the first leader.
- Why: every event list is now asked three times, over 8 days at a time. The public address cuts a request off after about 10 seconds (HTTP 504). It also answered at most 7 list questions in one request in these long looks and turned the others away.
- Measured from my own address: the 18-day look in the new form was complete in one request in 0 of 7 tries (3 times HTTP 504, 4 times partly refused). In the form of version 1 it was complete in 6 of 7.
- With the contract's own repeats, from my address: the first run of 18 days ended in S_BUSY. In a later series 16 and 18 days finished 6 of 6 times, but needed 2 to 9 requests and up to 83 seconds. A list as long as a 30-day promise finished 2 of 3 times; once it ended in S_BUSY after 12 requests and 121 seconds. Clarke has no 30 finished days yet, so I used older blocks to fill the length.
- Effect: the call can be sent again, so this is not a certain lock. But it can fail again and again. After 60 days `take_back` gives the validator everything that is left, **without the look for a serious penalty**, so stakers can lose that part.
- Fix idea: ask fewer blocks at a time, never more than about 6 lists in one request, and split a long look into several requests or several calls. Then test 30 days from Studio.

### 2. README: number of requests for the last look (README; certain)
- Sentence: "The last look for serious penalties | 1, or up to 3 when one is found".
- Counted on the made-up chain, no refusals: 0, 1, 2 and 3 days with a serious penalty need 1, 3, **4** and **5** requests. A long look on the real address also needs at least 2 when none is found (fault 1).
- Small, same table: "1, or 2 when the day costs something". A MISSED day that is free also needs 2.
- Fix idea: "1, plus up to 1 + the number of days with a serious penalty", or no numbers.

### 3. The 12 repeats have no pause and can be used up in about one second (contract; seen from Studio)
- Input: `read_validator_day("0xe1c5c0e96bf0f8de3ec36fdca790701a0362b61f", 4)` on my copy of the unchanged code, real chain. Expected SUSPENDED. Actual: UNDETERMINED after 4 leaders, although every leader read it. Sent again: stored right, but only at the fourth leader.
- The same happened with the refusals U1 (`0x813ced973883bec03d432e3e6e559591cd27310b`, day 3) and U2 (`0x711d111510af2bb35c3929b709677a1e9f8ffce2`, day 3).
- In all, 3 of 10 fresh validator readings of the real chain had no agreement. In attack 1 there were none.
- Likely reason: when the address is busy it refuses at once, and all 12 repeats are gone before it is free again. Two leaders in my probes gave S_BUSY after 1.2 and 1.4 seconds. For the nodes that disagreed I can see the time (often about 2 seconds) but not their own answer, so this part is my conclusion. Five readers at once from my own address had no trouble (4 runs).
- Nothing wrong is stored. README and `rules()` say that the call can be sent again.
- Fix idea: wait between repeats if the platform allows it, or ask fewer questions.

### 4. A comment in the code is not true (small)
- `batch()`: "the address counts requests, not questions". The address also refuses single questions inside one request ("Rate Limit Exceeded"). In the long looks it answered 7 of 9 and 7 of 15.

## The five faults of attack 1
- The template address and another contract that is not a validator are no longer stored. An address that joined later is refused too.
- The README sentences on money sent with other calls and on the rule for percentages now fit what I measured in attack 1. I did not send the money test again.
- An empty or shortened penalty or vote list in one answer stores nothing. Missed duties now come from counters.
- The network day with 130 active validators was right at 43 and 44 of 130 and at 32 and 33 of 99.

## What else I tested
- **Real Clarke records against my own program:** network days 2 to 21 all right. 126 validator days read with the new reading code: 126 right, 0 wrong (14 of them rightly refused, because the validator did not exist yet).
- **Random histories against my own program with the new rules:** 4,260 runs, no difference, no coin lost.
- **Spoiled answers, local:** 2,993. What got through were lies that fit together: a counter set to zero, or a vote list cut the same way in the whole and in both halves. The README limit on "the same wrong records" comes close to saying this, but it speaks of every question; one false counter is enough.
- **Penalty booked the day before, serious penalty next to missed duties, first, middle and last block of a day, validator that left:** all right.
- **README samples on the live copy:** all six right. A promise there from start to end: 0.7 GEN to the staker, 9.3 GEN back, right.
- **Repository tests:** 64 passed.

## Not covered
- A real serious penalty: Clarke has had none. Tested only on made-up records.
- A 30-day promise on real days: Clarke is too young.
- The real waiting times of 60 and 90 days, and an opening by a real operator on the real copy (I have no such key).
- The last look of version 1 from Studio, so I cannot say how much of fault 1 is the new form and how much is a busy hour.
- What the disagreeing nodes answered; Studio does not show it.
- The page in a browser. I compared only its text and the addresses.
