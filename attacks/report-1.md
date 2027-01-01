# Attack report v1: Validator Uptime Promise

31 December 2026. Independent attack on commit 05174f9 and on both live copies. The code on Studio is the same as the file in the repository, byte for byte (both copies). Times are Dubai time.
Plan and battery were saved at 17:21, before my first transaction (the plan's own text says 17:23; that is my typing error). First transaction 17:26.

## Verdict: FAIL, fix before filing
- **One wrong stored result** on the unchanged code with real Clarke records (fault 1).
- **Two README sentences are not true** (faults 2 and 3).
- **One weakness that pays wrongly** if the chain's address sends an empty list (fault 4). Shown with a spoiled answer, not seen on the real address.
- With honest chain answers, no payment was wrong and no money was lost or made.

## Numbers
- Battery: 119 cases. 102 run live, 5 run locally only, 12 not run (list below).
- Transactions: 183 in all, above the "about 150" of the brief. This includes 5 deploys and the setup calls (fund, reading the days).
- Wrong stored results: **1** with real records (fault 1). With a spoiled chain answer: 1 wrong network day, which made 2 validator days wrong (fault 4).
- Wrong payments: **0** with honest answers. With spoiled answers: 1 promise paid 2 GEN too much to the stakers (fault 4).
- Abstentions with honest answers: 0. With spoiled answers 9 calls stored nothing, as they should.
- Easy controls: 53 of 55 decided (96.4%), all right. The two others (P2, P6) were refused because of a rule on percentages that the README does not mention. With a percentage that is allowed, P2 was right.
- README sentences that are not true: 2 (faults 2 and 3). One sentence in `rules()` does not fit the README (fault 5).

## Faults

### 1. A record is stored for an address that is not a validator (contract; certain)
- Input: `read_validator_day("0x813ced973883bec03d432e3e6e559591cd27310b", 3)` on my own copy of the unchanged code, same settings as the rehearsal copy. Network days 2 and 3 were read first.
- Expected: refused with S_NO_VALIDATOR ("there was no validator with this address when that day began"). Clarke itself answers `isValidator` = 0 for this address at the first block of the day.
- Actual: stored for good as **ABSENT**, 0 missed duties, 0 votes, owner 0x000...000. Day 18 gives the same with the contract's own reading code against Clarke.
- Why: the address is the template program that all validator contracts on Clarke point to. The contract only checks that a program exists at the address, not that it is a validator. Any contract that answers `operator()` and `owner()` passes.
- Money: none can move, because `open_promise` does ask `isValidator`. The public record is wrong.
- Fix idea: ask `isValidator` at the first block of the day. In a sample of nine real addresses over three days it gave the same answer as "a program exists", so real validators should not be affected.

### 2. README: money sent with another call is not lost (README; certain)
- Sentence: "Any other call that carries money fails, and Studio then leaves the money in the contract, where nobody can take it out. We tested this."
- Test: `settle(1)` with 0.5 test GEN from a fresh account, balances read before and after. The call failed. For the first 20 seconds the contract held the 0.5. At 82 seconds, when the call was final, the contract was back to its old balance and the sender had everything back except a tiny fee (0.00008 GEN).
- A second case (0.25 GEN on another copy) fits: the contract does not hold it.
- What is true: the call fails, and Studio gives the money back when the call is final.

### 3. README: not every reading is one web request (README; certain)
- Sentence: "All questions of a reading go in one web request to ...; a network day needs two or three."
- Actual: a validator's day that is MISSED, SUSPENDED or ABSENT needs **two** requests when anybody has staked with it. `check_penalties` needs two or more when a serious penalty is found (three in my test, counted on the pretend chain).

### 4. An empty list from the chain is believed (contract; certain with a spoiled answer, no sign of it on the real address)
The missed duties that decide "one third", and the listed penalties, come from event lists. A list that is empty or cut short, but otherwise well formed, is accepted. The chain's own counter would show the mistake; the contract does not compare the two.
- a) `read_network_day(14)`, true answer 4 of 12 active validators struck (EXCUSED). With an empty list the contract stored 0 struck, not excused, for good. Days 14 and 15 then became SUSPENDED instead of EXCUSED.
- b) `check_penalties(1)` with an empty penalty list: ordinary missed duties were taken for serious penalties.
- Together on one promise of 2 GEN: expected 0 to the stakers and 2 GEN back; **actual 2 GEN to the stakers and 0 back**.
- The brief names this case ("empty ... answer that could look like no missed duties"). My battery case X8 fails.
- The README says a failed call "can never look like 'no missed duties'". That is true for the packed questions, not for the event lists.
- All validators ask the same address, so they would probably agree on the same bad answer.
- Fix idea: also ask the chain's counter for the active validators in the network reading; in the last look, refuse when a day with missed duties has no listed penalty.

### 5. Smaller points
- `rules()` says the last look is "after the last day and three more". The contract and the README use the moment when the third day after the last day begins, so only two more days are over. One of the texts should change.
- The README does not say three rules that refuse a promise: at least 1 GEN; every percentage from 1 to 100; a missed day costs no more than a suspended day, and that no more than a serious penalty. My case P2 (5, 60, 50) was refused for this reason.
- "Starts within 7 days" is not checked on the rehearsal copy. A promise from day 1,000,000,000 was accepted (own copy). In a local test `next_step` for such a promise had not answered after 8 seconds, because it counts down day by day. The real copy is not affected.
- `tools/live.py` does not run after the README's install line: it needs genlayer-py 0.19, the line installs an older one. The tests themselves do run as written (58 passed).
- "There is no company in between that reports the answer" can be disputed: the public address answers too many requests with a message from its host, app.conduit.xyz.

## What held
- README samples: 6 of 6 true, word for word. The calls behind them match my own separate reading of Clarke.
- Real days: the contract's own reading code against Clarke, compared with my own reading: 19 network days and 190 validator days (all 117 SUSPENDED, all 28 MISSED, samples of the rest). No difference.
- 4,300 random histories on the pretend chain against my own program (day results, parts, shares, serious penalties, collecting twice, taking back): no difference, no coin lost or made.
- 5,192 spoiled readings (failed, cut, swapped, doubled, zeroed, wrong types): only missing or doubled rows in event lists got through (fault 4). Swapped and reordered answers never did harm.
- Exactly one third and one fewer, struck validators that are not active, first and last block, penalty booked the day before, suspension from an excused day, serious penalty on an excused day, a deposit that runs out: all right to the last coin, live on made-up chains.
- A real promise on real stakers (validator 0x0e2d..., days 17 to 20, 100 GEN): each staker got exactly the amount written in the battery before the start.
- Strangers, operator, owner, late joiners, second collects, wrong types, days past, running or too far ahead: all refused.
- "No serious penalty so far" and "few validators have outside stakers" are true: 8 of 100 validators have outside stakers.
- `take_back` live with the short waiting time: refused before the hour and for a stranger; after the hour the maker got exactly what nobody had collected (0.533333333333333334 GEN), a late collect was refused, a second `take_back` was refused, and the last withdrawal left exactly the other people's money in the contract.
- `withdraw` also pays out when it is sent as a plain call without a special fee allowance.

## Not covered
- Battery cases not sent live because of slow calls and the limit on transactions: C2, C3, C5, C14, Q12, W3, W4, W6, W7, WA2, WA3, WA4, and small parts of C12, C13 and Q8. X9 to X12 and X15 were run locally only. In X9 (the counter says 0 while the event list says 3) the contract stores SERVED; that would need a chain that answers wrongly, not one that fails.
- The real waiting times of 60 and 90 days: only locally with a moved clock, right to the second.
- A disagreement between GenLayer validators did not happen live. MetaMask and the page were read, not clicked.
- My mistakes: my sender program stopped three times on a refused number, so a few readings were sent twice (they gave back the stored record) and Q4 was opened twice; Q9 to Q11 first went to the wrong promise and were sent again. The first deploy of copy Q was cut off and sent again. For some minutes four of my programs waited at the same time instead of three.
