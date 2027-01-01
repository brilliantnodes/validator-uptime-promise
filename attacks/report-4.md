# Attack report v4: Validator Uptime Promise, the redesign

31 December 2026. Independent attack on commit 260cd8a and on the two live copies of the redesign. The code on Studio is the same as the file in the repository, byte for byte (both copies). Times are Dubai time.
My own program for the new rule was written from the README alone at 21:36, before I opened the contract. Plan and battery were saved at 21:50:00. First transaction 21:50:19, last 22:50:46.

## Verdict: NO-GO
**One wrong payment** on the unchanged code (contract fault 1): the contract finds a serious penalty where the records hold only ordinary ones. The brief says that this decides, "whatever the README says".

Two things belong next to that verdict:
- The wrong payment needs Clarke's admin to change the size of the ordinary penalty and change it back within one promise. That has not happened on any day on record. I made it on made-up records.
- Contract fault 2 is not counted as a wrong payment, because no such case exists yet. But it means that the serious-penalty part cannot do its job on today's Clarke, even without fault 1.

Everything else in the contract passed. The fault of attack 3 (penalties that move to the day before) is gone.

## Numbers
- Battery: 88 cases. 85 right, 1 wrong (Q6), 2 could not be checked (S5, S6).
- Transactions: 119, 5 of them deploys. That is more than the "about 100" of the brief. All were ACCEPTED and no node voted against. None was UNDETERMINED or lost.
- Wrong stored results: **0** days. The closed promise Q6 holds one false serious penalty.
- Wrong payments: **1** (Q6): 2 test GEN went to the stakers instead of back to the validator.
- Money lost or created: **0**. On my three copies with promises, the coins held equal balances, locked deposits and uncollected parts to the last unit.
- Abstentions that should have been decided: **0**. The 11 calls that ended in an error were all meant to be refused.
- Easy controls: 77 of 79 right on the first send (97.5%), none wrong. The two others (S5, S6) are the README samples of promise 1. That promise was still RUNNING at my last look at 22:51, so they are open, not wrong. Pass rule 3 also asks for every README sample, so these two still have to be checked once the promise is CLOSED.
- Last looks on real Clarke from Studio over 7 to 19 days: 5 of 5 on the first send. Two more over 30 days on the made-up chain: 2 of 2.
- Time: 72 of 119 transactions took less than a minute, middle value 47 seconds.

## Faults of the contract

### 1. A change of the ordinary penalty that is taken back looks like a serious penalty (wrong payment; certain)
- Input, my copy PA `0x0f4246d99f78acA471f06FD0ea49208D3ee5FC5a` (unchanged code, made-up chain). Clarke's ordinary penalty is 1%, then 2% on day 23, then 1% again. Validator `0x000000000000000000000000000000000000d006` missed two duties on day 23. Both cost the ordinary 2%. No other penalty.
  `open_promise(validator, 2000000000000000000, 22, 2, 2, 10, 30, 100)` (both missed duties are free), `settle(5)`, `check_penalties(5)`.
- Expected: no serious penalty, 2000000000000000000 back.
- Actual: serious penalty on day 23 ("extra": 200). 2000000000000000000 to the stakers, 0 back. Transaction `0x86ab6a70272cb7ff1b48c2d04fea8e22178d3db7b53912c238e94f0c85213208`.
- Run locally with the whole contract: one free missed duty and 100 GEN. The validator gets 0 back instead of 100.
- Why: `read_penalties` reads the size of the ordinary penalty at two moments only, the first block of the first day and the first block of the third day after the last day. If both agree, it uses that size for every day between. A change that stays is refused (S_RULES), as the README says. A change that is taken back is not seen.
- How likely: Clarke's admin can change the size. It has had the same value on every day so far. The longer the promise, the longer the window: up to 33 days.

### 2. The contract looks for heavier penalties in a counter where Clarke does not write them (design; not seen in practice yet)
- The contract reads one penalty counter only, `slashPerValidator` (line 41). In Clarke's deployed penalty program (`0x06aa...8f03`) I found one place that adds to this counter: the function that the missed-duty contract calls, always with the ordinary penalty.
- A heavier penalty comes from Clarke's appeal tribunal by another function (`2f7c7bd8`). It is written in another table.
- Shown with Clarke's own program at block 1272629, by read-only calls with a stand-in answer of the tribunal ("the validator lost the case"). For `0x05c4e87d6db48a1a80fed26dff83e5a0c6ec94bc`, day 17: Clarke's own record of the validator then shows 500 (5%). The counter was 400 before and 400 after. For `0xa452b558b1c4c41239660ecd073839c9fe4d4b12`: 500 in the record, counter 100 before and 100 after.
- What it means: after a real serious penalty the contract would find nothing, and the validator would get back the part that it promised to the stakers. On today's Clarke, the only way to a "serious penalty" that I found is fault 1, which is false.
- Limits of this proof: I read Clarke's machine code, not its source, and the tribunal's answer was mine. No tribunal penalty exists among the 2,155 events of that program, so there is no real case to compare. Clarke's admin can also exchange its programs.
- The design gate assumed that the counter holds every penalty (v1, line 33).

## Faults of the texts

1. **README, "How it reads":** "If Clarke changes ... the size of the ordinary penalty during a promise, the contract stops judging instead of guessing". Not true when the change is taken back (contract fault 1).
2. **README, "The money" and Limits, and `rules()`:** "it adds up the chain's penalties for all days of the promise" and "A serious penalty can go unseen. This happens when it is no larger than ...". On Clarke a tribunal penalty of any size goes unseen (contract fault 2). The page's "a last look for a heavier penalty" has the same cause.
3. **README, Limits:** "the part for the serious penalty can go to the stakers of a neighbouring day". It can be further away. In Q3 on Studio the penalty was booked on day 14 and the part went to the stakers of day 12. In random histories it was sometimes 4 days away or more. The amount was right each time.
4. **README samples `get_promise(1)` ("A finished rehearsal promise") and `next_step(1)` ("An empty call"):** not true yet at 22:51. All 4 days were settled, but the last look was missing: `next_step(1)` gave `read_network_day(20)`, unchanged since 22:06. The example box on the page shows the same unfinished promise. Finish the promise and look again.

## What passed
- **The new rule against my own program:** 300,000 random histories: no false serious penalty, no difference. 1,560 runs of the whole contract with coin sums, and 150 full promises of 30 days: no difference, no coin lost. In all of these the ordinary penalty stayed the same.
- **P2 of attack 3, same inputs: now right.** So are the failed cases of attacks 1 and 2 that I sent again, with the refusals and the long last looks.
- **Real Clarke:** all 306 missed duties since the start have a penalty of 1% in the same block. 304 were booked on the same day, 2 on the day before (227 and 46 seconds after the day began). All 10,857 possible promises of 47 validators: none looks serious.
- **Can Clarke book a penalty somewhere else than on the day or the day before?** No, as far as I could read its program. A new day can only start when the day two before it is final.
- **Live rehearsal copy:** the reading samples of the README, ABSENT on real records, and a promise from start to end with a real staker: 2.900000000000000003 GEN back, 1.05 GEN collected.
- **Edges of the new rule on Studio:** Q0, Q1, Q3, Q4 and Q7 as expected, also a serious penalty on an excused day (Q4).
- **The limits that the README names** behave as it says: a serious 1% hidden by one duty of the day after, and two equal serious penalties that cost the part once.
- **Spoiled answers (local):** 1,481. Only a counter changed to zero got through. The README names this limit.
- **Money sent with a wrong call** came back within 48 seconds, except about 0.00008 GEN.
- **Repository tests:** 69 passed. They do not contain a change of the ordinary penalty that is taken back.
- **Page:** the served page equals `docs/index.html`. It works at phone width.

## Not covered
- A real serious penalty, a real change of Clarke's penalty size, and a 30-day promise on real days: Clarke has had none of them.
- The waits of 60 and 90 days on the real copy: tested with a local clock only.
- An opening by a real operator on the real copy.
- MetaMask.
- README samples S5 and S6, see text fault 4. As the brief says, I sent no call for promise 1.
