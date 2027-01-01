# How we attacked it before publishing

Before anything was published, an independent attacker tried to break the live contract five times. The attacker was an Artificial
Intelligence Agent that had not written the contract. It saved its cases and expected answers before its first transaction, and sent each case once (the few slips are named in the reports).
One wrong record or one wrong payment was a fail.

| Attack | Design | Live cases | Transactions | Verdict | What was found |
|---|---|---|---|---|---|
| 1 | First | 102 | 183 | Fail | A record was stored for an address that is not a validator. An empty list from the chain was believed |
| 2 | First, corrected | 84 | 129 | Fail | No wrong record or payment, but the last look at a long promise often did not finish |
| 3 | First, corrected again | 84 | 106 | Fail | One wrong payment: two ordinary penalties that Clarke had booked on the day before looked like a serious one |
| 4 | Second | 88 | 119 | Fail | One wrong payment: a change in the size of the ordinary penalty that was taken back looked like a serious one |
| 5 | Third, the one you see here | 118 | 122 | **Pass** | No wrong record, no wrong payment. Some README sentences were incomplete |

The wrong payments came up on made-up records, in our own test copies. They never happened on Clarke's real records.

## What we learned

The first two designs also charged the validator for a "serious penalty", a penalty of the chain that missed duties do not explain. Attacks 3
and 4 both broke that part, in different ways. The fourth attack also showed that the contract probably could not see the chain's
heavier penalties at all. So we took that part out instead of patching it a third time. What is left is what the chain's records can prove:
which days were served and which were not.

## The last attack

- 126 cases were planned. 8 were left out before the start, to limit the number of transactions. All 118 others ended as expected.
- All 112 easy cases were decided and right.
- On real records of Clarke, the contract's reading and the attacker's own program gave the same result for 20 network days and 715 validator days.
- About 6,150 random promises on a pretend chain gave the same payments as the attacker's own program, to the last unit.
- Not tested: an opening by a real operator, real waits of 60 and 90 days, a 30-day promise on real days, and a real wallet.

After that attack only the README, this file and the attack records changed. The contract is the same, byte for byte.

The reports, cases and transactions are in [`attacks/`](attacks). Addresses in the older files belong to copies that are no longer used.
