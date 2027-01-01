# Validator Uptime Promise

**They promised to stay online. Did they?** A validator is a computer that helps to run a blockchain. People lend it
their coins and share its rewards. When it goes offline, they lose rewards and nobody pays them back. Here the validator
locks a deposit behind its promise. The chain's own records decide, day by day, whether the stakers are paid.

Brilliant Nodes, December 2026. GenLayer Studio, test GEN only. The chain that is read is Clarke, GenLayer's test network.

| Copy | Address on Studio | What it accepts |
|---|---|---|
| Real | `0x4fdb2C685c7D7869405b61795a9CECd7FdB7e5BE` | Only the validator's own operator or owner, only days that have not begun |
| Rehearsal | `0x4282bF4fEA1BAB0737ADfc42af2cB149621c9c1E` | Anybody, for any validator, also days that are over. Short waiting times. For showing how it works |

Both copies run the same code. The records are real in both. The deposits are test GEN.

**Page:** https://brilliantnodes.github.io/validator-uptime-promise/

**Tests before publishing:** five independent live attacks. The first two designs failed and were replaced. The third passed: 122 transactions,
no wrong result. The whole story is in [ATTACKS.md](ATTACKS.md).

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
the leader's. There is no complaint to file and no evidence to judge.
No AI model is used.

## A day and its result

A day is Clarke's own numbered day (an epoch, about 24 hours), not a calendar day. It is read once, after the following
day has finished too. The results are tried in this order:

| Order | Result | What the chain shows | Cost |
|---|---|---|---|
| 1 | EXCUSED | At least one third of the active validators missed duties that day | Nothing |
| 2 | SUSPENDED | Three or more missed duties that day | `suspended_percent` |
| 3 | SUSPENDED | Three or more missed duties the day before: Clarke suspends for the rest of that day and the next one. If the day before was excused, this day is EXCUSED | `suspended_percent` |
| 4 | MISSED | One or two missed duties | Free up to the agreed number of days, then `missed_percent` |
| 5 | SERVED | No missed duty, and on the list of active validators when the day began | Nothing |
| 6 | ABSENT | No missed duty, and not on the list of active validators when the day began | `suspended_percent`, the same as a suspended day |

- **Active** means on the chain's own list (`selectableValidators`) after the first block of the day.
- Several missed duties of one validator count once towards the third. Only active validators count.
- Missed duties are counted by the chain's own counter for that day, read after the first block of the day two days later.
- SERVED means that the chain's counter shows no missed duty for that day. On a quiet day the network may give a validator little to do.
- Only addresses that Clarke itself called a validator when the day began get a record.

## The money

- Every part is a whole percentage of the whole deposit, and never more than what is left of it.
- A part is split by the shares each outside staker held after the first block of the bad day, rounded down. The validator's own
  stake does not count, and neither does what its operator or owner of that day staked with it. If nobody was staked, the part stays in the deposit.
- Only these results cost anything. Clarke's appeal tribunal can also punish a validator for other reasons. This contract does not look at that.
- When the last day is settled, what is left goes back to the validator at once.

## The calls

| Call | Who | What it does |
|---|---|---|
| `fund()` with test GEN | Anyone | Adds to the caller's own balance in the contract |
| `withdraw()` | Anyone | Sends the caller its whole balance |
| `open_promise(validator, deposit, first_day, number_of_days, free_missed_days, missed_percent, suspended_percent)` | Operator or owner | Locks the deposit from the caller's balance. 2 to 30 days, 0 to 5 free missed days, starts at most 7 days ahead |
| `read_network_day(day)` | Anyone | Stores when a day began and ended, and how many validators were active and missed duties. A day that was read before is not read again: the call gives back the stored record |
| `read_validator_day(validator, day)` | Anyone | Stores one validator's result for one day, in the same way. The network's records of that day and of the day before must be read first |
| `settle(promise)` | Anyone | Applies the days that were read, in order. After the last day it gives back the rest |
| `collect(promise, day, staker)` | Anyone | Credits one staker its share of one bad day |
| `give_notice(promise)` | Who made it | Ends the promise early: the seventh day after today becomes the last day |
| `explain(promise, day, start, end, cause)` | Who made it | Adds a note to a bad day: two times and a cause from a list. It is the validator's own data and changes nothing else |
| `take_back(promise)` | Who made it | After 60 days without a settled day, gives back what is locked. 90 days after the end, gives back what no staker collected |

Reads: `next_step` (the call that moves a promise forward), `get_promise`, `recent_promises`, `promises_of`,
`track_record`, `get_network_day`, `get_validator_day`, `balance_of`, `settings`, `rules`.

Send test GEN only with `fund()`. Any other call that carries money fails; in our tests Studio gave the money back within
about two minutes.

A promise is refused unless the deposit is at least 1 GEN, every percentage is from 1 to 100, and a suspended day costs at least
as much as a missed day. The first day is at most 7 days ahead.

## How it reads

The contract asks `https://rpc.testnet-chain.genlayer.com`, the public address of the chain. It puts many questions in one web
request, because the address limits quick requests. A validator's day is usually one
request, and two when the day was missed, suspended or absent. A network day takes a few. A question that is turned away as
too quick is asked again after a pause that gets longer, 12 times in all at most.

The questions and contract addresses are built by code. Every answer is checked: right size, right day, and for the list
of day starts also right contract, right event and right blocks.

- **Missed duties, shares and the list of active validators** come straight from the chain's own contracts, as they stood
  after a fixed past block. A question that failed on the chain comes back marked as failed, so it can never look like a zero.
- **The start of a day** comes from the chain's list of day starts. If the day or one of the two days after it is missing from
  the answer, nothing is stored.

If the chain is busy, silent or answers in another form, nothing is stored and the call can be sent again.

For every validator day the contract also asks for Clarke's rule: three missed duties, and suspended for that day and the next. It asks
twice, as the chain stood at the start of the day and at the start of the day two days later. If either answer is different, nothing is
stored. The contract asks at no other moment. A change that was taken back between the two is not seen, and neither is another rule on the day before.

## Limits

- The records count duties, not minutes. A short outage can go unseen on a quiet day.
- The records do not show why a duty was missed. If the validator's own internet provider fails, the day still counts.
- The contract cannot know whether another staker belongs to the validator. Such a staker would get part of its own deposit back.
- Everything comes from one public address of the chain. While it is down, nothing is decided. If it gave
  every GenLayer validator the same wrong number, the contract could not know.
- Clarke's own team can change Clarke: exchange its programs, or set a validator's counter of missed duties back to zero. The contract
  believes what the chain then shows.
- Days are settled in order. One day that cannot be judged stops the whole promise there. Later bad days are then not paid, and after 60
  days the validator can take back what is still locked.
- If nobody sends the readings, nothing is decided. After 60 days without a settled day the validator can take back what is still locked. Anyone can send the readings.
- Few validators on Clarke have outside stakers so far.
- Test GEN only. Not reviewed by an outside security firm.

## Tests

```
pip install genlayer-test==0.29.2 pytest   # tools/live.py also needs genlayer-py==0.19.2, in its own environment
python -m pytest -q
```

The tests run the contract against a pretend chain with its own small machine for the packed questions. `tools/live.py` puts
the copies on Studio and sends single calls. `web/` is the page, built into `docs/`.
