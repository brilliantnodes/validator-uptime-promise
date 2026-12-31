# Validator Uptime Promise

**They promised to stay online. Did they?** A validator is a computer that helps to run a blockchain. People lend it
their coins and share its rewards. When it goes offline, they lose rewards and nobody pays them back. Here the validator
locks a deposit behind its promise. The chain's own records decide, day by day, whether the stakers are paid.

Brilliant Nodes, December 2026. GenLayer Studio, test GEN only. The chain that is read is Clarke, GenLayer's test network.

| Copy | Address on Studio | What it accepts |
|---|---|---|
| Real | `0x455c93240795b3Ec2797c4E841A288Ab365A04E2` | Only the validator's own operator or owner, only days that have not begun |
| Rehearsal | `0xF249E8a32529cE49BBdB6F8731474E258c3a3386` | Anybody, for any validator, also days that are over. Short waiting times. For showing how it works |

Both copies run the same code. The records are real in both. The deposits are test GEN.

## Try it first

On the rehearsal copy, from any account. These are real days of Clarke in December 2026.

| Call | Answer |
|---|---|
| `read_network_day(18)` | 85 active validators, 8 of them missed duties, not excused |
| `read_validator_day("0x0e2d9d90c18ee5684b49e4d4c9ca808498c83c24", 18)` | SUSPENDED, 3 missed duties |
| `read_validator_day("0x492f7bc85627b710740fae21e717479c4d0896a1", 18)` | MISSED, 1 missed duty |
| `read_validator_day("0x0ff444c2316222e30d1390207e0b40a5a4889637", 18)` | SERVED |
| `get_promise(1)` | A finished rehearsal promise: 4 days, two of them suspended, two parts of 10 test GEN for the stakers |
| `next_step(1)` | An empty call: this promise has ended |

## Why GenLayer

The records are on another chain. An ordinary contract cannot look at another chain, or at a past day of its own chain.
Here each GenLayer validator asks the public address of the chain itself, and agrees only if its whole result equals
the leader's. There is no company in between that reports the answer, no complaint to file and no evidence to judge.
No AI model is used.

## A day and its result

A day is Clarke's own numbered day (an epoch, about 24 hours), not a calendar day. It is read once, after the following
day has finished too. The results are tried in this order:

| Order | Result | What the chain shows | Cost |
|---|---|---|---|
| 1 | EXCUSED | At least one third of the active validators missed duties that day | Nothing |
| 2 | SUSPENDED | Three or more missed duties that day | The agreed part |
| 3 | SUSPENDED | Three or more missed duties the day before: Clarke suspends for the rest of that day and the next one. If the day before was excused, this day is EXCUSED | The agreed part |
| 4 | MISSED | One or two missed duties | Free up to the agreed number of days, then the agreed part |
| 5 | SERVED | No missed duty, at least one vote | Nothing |
| 6 | NO_DUTY | No missed duty, no vote, but active: the network gave it nothing to do | Nothing |
| 7 | ABSENT | No missed duty, no vote, not on the list of active validators when the day began | The agreed part |

- **Active** means on the chain's own list (`selectableValidators`) after the first block of the day.
- Several missed duties of one validator count once towards the third.
- Missed duties are counted by the chain's own counter for that day, read after the first block of the day two days later.
- Votes are counted by the block they are in, also when the duty was given the day before.

## The money

- Every part is a whole percentage of the whole deposit, and never more than what is left of it.
- A part is split by the shares each outside staker held after the first block of the bad day, rounded down. The validator's own
  stake does not count, and neither does what its operator or owner of that day staked with it. If nobody was staked, the part stays in the deposit.
- **A serious penalty** is any penalty for a day that is more than the penalties the chain lists for missed duties. It is
  looked up once, at the end, as the chain shows it when the third day after the last day begins. It costs its own agreed part, on
  top of the day's part, even on an excused day.
- What is left goes back to the validator after that last look.

## The calls

| Call | Who | What it does |
|---|---|---|
| `fund()` with test GEN | Anyone | Adds to the caller's own balance in the contract |
| `withdraw()` | Anyone | Sends the caller its whole balance |
| `open_promise(validator, deposit, first_day, number_of_days, free_missed_days, missed_percent, suspended_percent, penalty_percent)` | Operator or owner | Locks the deposit from the caller's balance. 2 to 30 days, 0 to 5 free missed days, starts within 7 days |
| `read_network_day(day)` | Anyone | Stores when a day began and ended, and how many validators were active and missed duties. A day that was read before is not read again: the call gives back the stored record |
| `read_validator_day(validator, day)` | Anyone | Stores one validator's result for one day, in the same way. The network's records of that day and of the day before must be read first |
| `settle(promise)` | Anyone | Applies the days that were read, in order |
| `check_penalties(promise)` | Anyone | The last look, then gives back the rest |
| `collect(promise, day, staker)` | Anyone | Credits one staker its share of one bad day |
| `give_notice(promise)` | Who made it | Ends the promise early: the seventh day after today becomes the last day |
| `explain(promise, day, start, end, cause)` | Who made it | Adds a note to a bad day: two times and a cause from a list. It is the validator's own data and changes nothing else |
| `take_back(promise)` | Who made it | After 60 days without a settled day, gives back what is locked. 90 days after the end, gives back what no staker collected |

Reads: `next_step` (the call that moves a promise forward), `get_promise`, `recent_promises`, `promises_of`,
`track_record`, `get_network_day`, `get_validator_day`, `balance_of`, `settings`, `rules`.

**Send test GEN only with `fund()`.** Any other call that carries money fails, and Studio then leaves the money in the contract,
where nobody can take it out. We tested this. `fund()` itself never refuses.

## How it reads

All questions of a reading go in one web request to `https://rpc.testnet-chain.genlayer.com`; a network day needs two or
three. The questions, contract addresses and event names are built by code. Every answer is checked: right contract, right
event, right blocks, right size, right day. A call that failed on the chain comes back marked as failed, so it can never
look like "no missed duties". If the chain is busy, silent or answers in another form, nothing is stored and the call can be sent again.

If Clarke changes its rule of three missed duties, the contract stops judging instead of guessing.

## Limits

- The records count duties, not minutes. A short outage can go unseen on a quiet day.
- The records do not show why a duty was missed. If the validator's own internet provider fails, the day still counts.
- The contract cannot know whether another staker belongs to the validator. Such a staker would get part of its own deposit back.
- Everything comes from one public address of the chain. While it is down, nothing is decided.
- If nobody sends the readings, nothing is decided. After 60 days without a settled day the validator can take back what is still locked. Anyone can send the readings.
- No serious penalty has happened on Clarke so far. That path is tested only with made-up records.
- Few validators on Clarke have outside stakers so far.
- Test GEN only. Not reviewed by an outside security firm.

## Tests

```
pip install genlayer-test==0.29.2 pytest
python -m pytest -q
```

The tests run the contract against a pretend chain with its own small machine for the packed questions. `tools/live.py` puts
the copies on Studio and sends single calls. `web/` is the page, built into `docs/`.
