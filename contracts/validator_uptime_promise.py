# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

"""Validator Uptime Promise: a validator locks a deposit behind a promise to stay online.

Brilliant Nodes, December 2026. Test GEN only. Not financial advice.

People stake with a validator that promises to stay online. Here the validator locks a deposit behind that promise.
GenLayer's validators read the public records of the Clarke chain, and code gives the stakers the agreed part of the
deposit for every bad day. Code decides every result. No AI model is asked, and no text is read.

- fund, withdraw: put test GEN in, take your own test GEN out.
- open_promise: the operator or the owner of a Clarke validator locks a deposit for 2 to 30 coming network days.
- read_network_day: reads when a finished day began and ended, and how many validators missed duties on it.
- read_validator_day: reads one validator's finished day and gives it one of six results.
- settle: walks through the days that were read, in order, and sets the agreed part aside for each bad day.
- check_penalties: after the last day, reads the penalties that are more than missed duties, and closes the promise.
- collect: gives one staker its share of one bad day. Anyone may call it; the money goes to the staker only.
- give_notice, explain, take_back: leave early, add the validator's own words to a bad day, get back what is left over.

Rules in full: README.md and rules().
"""

from genlayer import *

# ==== engine: begin (pure Python, no GenLayer imports; the tests execute this block directly) ====
import json

RPC = "https://rpc.testnet-chain.genlayer.com"  # the public address of the chain that Clarke runs on
STAKING = "0x711d111510af2bb35c3929b709677a1e9f8ffce2"
IDLENESS = "0x86e53f1775bdc173468d4fa2d87154dbbb0889f2"
SLASH = "0x06aa1ca3cffdf648a4f4fa8a32db0304e9d98f03"
CONSENSUS = "0xa44222e0bedab12329557499ae6e555b1c9d02ee"

# the first four bytes of a function's fingerprint, and the full fingerprint of an event (tests check them)
F_EPOCH = "900cf0cf"  # epoch()
F_IS_VALIDATOR = "facd743b"  # isValidator(address)
F_OPERATOR = "570ca735"  # operator()
F_OWNER = "8da5cb5b"  # owner()
F_STRIKES_MAX = "85b835b2"  # strikesMax()
F_BAN_PERIOD = "3cd58c76"  # banPeriod()
F_STRIKES = "d8a4f66f"  # strikesPerEpoch(address,uint256)
F_PENALTY = "b81aa850"  # slashPerValidator(address,uint256)
F_VALIDATOR = "b83f5b39"  # validatorView(address)
F_ACTIVE = "2d2f135d"  # selectableValidators()
F_SHARES = "0a7292f5"  # sharesOf(address,address)
E_DAY = "0x98f021e0ecab7c38e92fb55a25d5d8d422d82e26b170cee83568d7d6221353af"  # EpochAdvance(uint256)
E_STRIKE = "0x011db660736422079063bdb3ac138f72b65c93af71a43f774eb2ab9dc9b69adc"  # ValidatorReceivedStrike(bytes32,address,uint256)
E_VOTE = "0x14d4bda97d7d28622aa0ad6e4d069bb9215b9e2346ecbdf2313b04121da0b68a"  # VoteRevealed(bytes32,address,uint8,bool,uint8)
E_IDLE = "0x8bff456eb52695ca4babf087dfbced7da0eb81279f28380481066de4f2ebd4e1"  # SlashedFromIdleness(address,bytes32,uint256,uint256,uint8)

HEX = "0123456789abcdef"
DAY_SECONDS = 86400
STRIKES_MAX = 3  # Clarke's own rule: three missed duties in one day suspend a validator
BAN_PERIOD = 2  # for the rest of that day and the whole next day
SCAN = 100000  # blocks searched for the start of a day in one request
PENALTY_CHUNK = 8  # days of penalties asked for in one request
GROUP = 100  # active validators asked about in one question
TRIES = 12  # the public address limits quick requests; a refused request is asked again this many times
MIN_DAYS, MAX_DAYS = 2, 30
MAX_AHEAD = 7  # a promise starts at most this many days ahead
NOTICE_DAYS = 7
MAX_FREE = 5
MIN_DEPOSIT = 10 ** 18
MAX_NOTES = 3
MAX_PAGE = 10
MAX_ACTIVE = 5000

RESULTS = ("SERVED", "NO_DUTY", "MISSED", "SUSPENDED", "ABSENT", "EXCUSED")
CAUSES = ("NETWORK_PROVIDER", "SERVER", "SOFTWARE", "PLANNED_WORK", "OTHER")

# Why a reading stored nothing. The words are returned to the caller; nothing is ever guessed.
PROBLEMS = {
    "S_BUSY": "the chain's public address did not answer or was too busy; send the call again in a minute",
    "S_ANSWER": "the chain's answer is not in the form this contract knows",
    "S_RULES": "Clarke's own rules for missed duties have changed, so this contract does not judge the day",
    "S_NO_VALIDATOR": "there was no validator with this address when that day began",
    "S_NOT_YET": "the day after this one has not finished yet",
    "S_FAR": "the start of this day is too far from the last day that was read; read an earlier network day first",
    "S_CONFLICT": "the chain's answer does not fit what was read before",
}


class Problem(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


# ---- hexadecimal values, exactly as the chain sends them


def is_address(x) -> bool:
    return type(x) is str and len(x) == 42 and x[:2] == "0x" and all(c in HEX for c in x[2:].lower())


def unhex(x) -> str:
    """The digits of a 0x value, small letters; a Problem for anything else."""
    if type(x) is not str or x[:2] != "0x" or any(c not in HEX for c in x[2:].lower()):
        raise Problem("S_ANSWER")
    return x[2:].lower()


def number(x) -> int:
    s = unhex(x)
    if not s or len(s) > 64:
        raise Problem("S_ANSWER")
    return int(s, 16)


def words(x) -> list:
    """An answer cut into its 32-byte numbers."""
    s = unhex(x)
    if len(s) % 64:
        raise Problem("S_ANSWER")
    return [int(s[i:i + 64], 16) for i in range(0, len(s), 64)]


def address_of(n: int) -> str:
    if n >> 160:
        raise Problem("S_ANSWER")
    return "0x" + format(n, "040x")


def word(x) -> str:
    """A number or an address as 32 bytes, for a question."""
    return x[2:].lower().rjust(64, "0") if type(x) is str else format(x, "064x")


# ---- questions to the chain


def packed(calls: list) -> str:
    """One question that asks many: a tiny program the chain runs without storing it.

    calls = [(contract, function, [values], numbers expected)]. For each call the program returns the size of the
    answer (0 when the call failed) and then that many numbers. So a failed call can never look like a zero.
    """
    code, out = b"", 0x400
    push2 = lambda n: b"\x61" + n.to_bytes(2, "big")  # noqa: E731
    for contract, function, values, size in calls:
        ask = bytes.fromhex(function + "".join(word(v) for v in values))
        for at in range(0, len(ask), 32):
            code += b"\x7f" + ask[at:at + 32].ljust(32, b"\0") + b"\x60" + bytes([at]) + b"\x52"  # write the question to memory
        # staticcall(gas, contract, 0, length, out + 32, 32 * size), then memory[out] = success * size of the answer
        code += push2(32 * size) + push2(out + 32) + b"\x60" + bytes([len(ask)]) + b"\x60\x00" + b"\x73" + bytes.fromhex(contract[2:]) + b"\x5a\xfa"
        code += b"\x3d\x02" + push2(out) + b"\x52"
        out += 32 + 32 * size
    return "0x" + (code + push2(out - 0x400) + push2(0x400) + b"\xf3").hex()


def unpacked(answer, calls: list) -> list:
    """The numbers of each call; a Problem unless every single call worked and gave the expected size."""
    w, at, out = words(answer), 0, []
    if len(w) != sum(1 + c[3] for c in calls):
        raise Problem("S_ANSWER")
    for _contract, _function, _values, size in calls:
        if w[at] != 32 * size:
            raise Problem("S_ANSWER")
        out.append(w[at + 1:at + 1 + size])
        at += 1 + size
    return out


def rows_of(answer, contract: str, event: str, first: int, last: int) -> list:
    """The rows of an event list, each checked: right contract, right event, right blocks, not withdrawn."""
    if type(answer) is not list:
        raise Problem("S_ANSWER")
    out, seen = [], set()
    for r in answer:
        if type(r) is not dict or type(r.get("topics")) is not list or not r["topics"] or r.get("removed", False) is not False:
            raise Problem("S_ANSWER")
        block = number(r.get("blockNumber"))
        if "0x" + unhex(r.get("address")) != contract or "0x" + unhex(r["topics"][0]) != event or not first <= block <= last:
            raise Problem("S_ANSWER")
        place = (block, number(r.get("logIndex")))
        if place in seen:
            raise Problem("S_ANSWER")
        seen.add(place)
        out.append({"block": block, "topics": [number(t) for t in r["topics"][1:]], "data": words(r.get("data")), "time": r.get("blockTimestamp"), "place": place})
    return out


def active_list(answer) -> list:
    """The validators that can be given duties, from selectableValidators()."""
    w = words(answer)
    if len(w) < 2 or w[0] != 32 or len(w) != 2 + w[1] or not 1 <= w[1] <= MAX_ACTIVE:
        raise Problem("S_ANSWER")
    out = [address_of(n) for n in w[2:]]
    if len(set(out)) != len(out):
        raise Problem("S_ANSWER")
    return out


class Chain:
    """Asks the chain. post(body) -> (status, text) is one web request."""

    def __init__(self, post):
        self.post = post

    def batch(self, asks: list) -> list:
        """Sends all questions, [(method, params)], in ONE web request: the address counts requests, not questions.

        Each answer is {"result": ...} or {"refused": True}. A question that was turned away as too quick is asked again.
        """
        out = [None] * len(asks)
        for _ in range(TRIES):
            left = [i for i in range(len(asks)) if out[i] is None]
            body = json.dumps([{"jsonrpc": "2.0", "id": i, "method": asks[i][0], "params": asks[i][1]} for i in left])
            try:
                status, text = self.post(body)
                got = json.loads(text) if status == 200 else None
            except Exception:
                got = None
            if type(got) is not list or sorted(str(a.get("id")) if type(a) is dict else "" for a in got) != sorted(str(i) for i in left):
                continue  # not one answer to each question
            for a in got:
                e = a.get("error")
                if a.get("result") is not None and "error" not in a:
                    out[int(a["id"])] = {"result": a["result"]}
                elif type(e) is dict and "limit" not in str(e.get("message", "")).lower():
                    out[int(a["id"])] = {"refused": True}
            if None not in out:
                return out
        raise Problem("S_BUSY")

    def ask(self, asks: list) -> list:
        """The results of all questions, or a Problem."""
        out = self.batch(asks)
        if any("result" not in a for a in out):
            raise Problem("S_ANSWER")
        return [a["result"] for a in out]


def view_of(calls: list, block="latest") -> tuple:
    """The question for many calls to contracts, as they stood after a block. Read the answer with unpacked()."""
    return "eth_call", [{"data": packed(calls)}, hex(block) if type(block) is int else block]


def active_at(block: int) -> tuple:
    return "eth_call", [{"to": STAKING, "data": "0x" + F_ACTIVE}, hex(block)]


def events_of(contract: str, topics: list, first: int, last: int) -> list:
    """Three questions for one event list: all of it, and its two halves. Read the answers with events_in()."""
    middle = (first + last) // 2
    spans = [(first, last), (first, middle), (min(middle + 1, last), last)]
    return [("eth_getLogs", [{"address": contract, "topics": topics, "fromBlock": hex(a), "toBlock": hex(b)}]) for a, b in spans]


def events_in(answers: list, contract: str, event: str, first: int, last: int) -> list:
    """The rows of a list, only when the whole and the two halves show exactly the same rows. An empty or cut list
    looks like good news, so one answer alone is not believed."""
    whole_list, one, two = (rows_of(a, contract, event, first, last) for a in answers)
    if first < last and any(x["place"] in {y["place"] for y in one} for x in two):
        raise Problem("S_ANSWER")
    parts = {x["place"]: x for x in one + two}
    if parts != {x["place"]: x for x in whole_list}:
        raise Problem("S_ANSWER")
    return whole_list


# ---- the readings. Every validator runs these itself; they return only finished facts.


def read_starts(chain: Chain, near_block: int, day: int) -> dict:
    """The first block and the time of this day and of the next two. near_block is a known block at or before the day."""
    q = {"address": STAKING, "topics": [E_DAY], "fromBlock": hex(near_block), "toBlock": hex(near_block + SCAN)}
    a, live = chain.batch([("eth_getLogs", [q])])[0], False
    if "result" not in a:  # the chain refuses a range that ends after its newest block
        q["toBlock"], live = "latest", True
        a = {"result": chain.ask([("eth_getLogs", [q])])[0]}
    found = {}
    for r in rows_of(a["result"], STAKING, E_DAY, near_block, 1 << 62):
        if len(r["data"]) != 1 or r["topics"] or r["data"][0] in found:
            raise Problem("S_ANSWER")
        found[r["data"][0]] = [r["block"], number(r["time"])]
    out = {str(d): found[d] for d in (day, day + 1, day + 2) if d in found}
    if len(out) < 3:
        raise Problem("S_NOT_YET" if live else "S_FAR")
    a, b, c = (out[str(d)] for d in (day, day + 1, day + 2))
    if not (a[0] < b[0] < c[0] and a[1] < b[1] < c[1]):
        raise Problem("S_ANSWER")
    return out


def excused(struck: int, active: int) -> bool:
    """At least one third of the active validators missed duties on the same day."""
    return 3 * struck >= active


def read_network(chain: Chain, near_block: int, day: int) -> dict:
    """near_block: a known first block of this day or of an earlier one."""
    starts = read_starts(chain, near_block, day)
    first, end, ready = (starts[str(day + i)][0] for i in range(3))
    active = active_list(chain.ask([active_at(first)])[0])
    # the chain's own counter of missed duties for every active validator, not the list of events
    groups = [active[i:i + GROUP] for i in range(0, len(active), GROUP)]
    asks = [[(STAKING, F_EPOCH, [], 1)] + [(IDLENESS, F_STRIKES, [v, day], 1) for v in g] for g in groups]
    epoch = [(STAKING, F_EPOCH, [], 1)]
    answers = chain.ask([view_of(epoch, first), view_of(epoch, end)] + [view_of(a, ready) for a in asks])
    if [unpacked(a, epoch)[0][0] for a in answers[:2]] != [day, day + 1]:
        raise Problem("S_ANSWER")
    counts = []
    for a, answer in zip(asks, answers[2:]):
        now, *rest = (x[0] for x in unpacked(answer, a))
        if now != day + 2:
            raise Problem("S_ANSWER")
        counts += rest
    struck = sum(1 for n in counts if n > 0)
    return {"starts": starts, "active": len(active), "struck": struck, "missed_duties": sum(counts), "excused": excused(struck, len(active))}


def day_result(strikes: int, strikes_before: int, excused_day: bool, excused_before: bool, votes: int, active: bool) -> str:
    """One of RESULTS. The order of these lines is the rule."""
    if excused_day:
        return "EXCUSED"
    if strikes >= STRIKES_MAX:
        return "SUSPENDED"
    if strikes_before >= STRIKES_MAX:  # still suspended because of the day before
        return "EXCUSED" if excused_before else "SUSPENDED"
    if strikes > 0:
        return "MISSED"
    if votes > 0:
        return "SERVED"
    return "NO_DUTY" if active else "ABSENT"


def holder_calls(validator: str) -> list:
    return [(STAKING, F_EPOCH, [], 1), (STAKING, F_VALIDATOR, [validator], 9), (validator, F_OPERATOR, [], 1), (validator, F_OWNER, [], 1)]


def outside_shares(chain: Chain, answer, validator: str, day: int, block: int) -> dict:
    """The shares all outside stakers held when a day began. answer: holder_calls(validator) after the day's first block.

    The validator's own operator and owner can stake with it like anybody else. Their shares are taken out, so a
    validator is not paid from its own deposit through these two accounts.
    """
    now, view, operator, owner = unpacked(answer, holder_calls(validator))
    if now[0] != day:
        raise Problem("S_ANSWER")
    own = sorted({address_of(operator[0]), address_of(owner[0])})
    if view[5] == 0:
        return {"shares": 0, "own": own}
    calls = [(STAKING, F_SHARES, [a, validator], 1) for a in own]
    theirs = sum(x[0] for x in unpacked(chain.ask([view_of(calls, block)])[0], calls))
    if theirs > view[5]:
        raise Problem("S_ANSWER")
    return {"shares": view[5] - theirs, "own": own}


def read_validator(chain: Chain, validator: str, day: int, net: dict, before: dict) -> dict:
    """net and before are the network records of this day and of the day before."""
    calls = [(STAKING, F_EPOCH, [], 1), (IDLENESS, F_STRIKES_MAX, [], 1), (IDLENESS, F_BAN_PERIOD, [], 1),
             (IDLENESS, F_STRIKES, [validator, day], 1), (IDLENESS, F_STRIKES, [validator, day - 1], 1)]
    first, last = net["start_block"], net["end_block"] - 1
    known = [(STAKING, F_IS_VALIDATOR, [validator], 1)]
    k, a, b1, b2, b3, c, d = chain.ask([
        view_of(known, first),
        view_of(calls, net["ready_block"]),
        *events_of(CONSENSUS, [E_VOTE, None, "0x" + word(validator)], first, last),
        active_at(first),
        view_of(holder_calls(validator), first),
    ])
    if unpacked(k, known)[0][0] != 1:  # Clarke keeps saying 1 for a validator that has left
        raise Problem("S_NO_VALIDATOR")
    now, most, ban, s, sb = (x[0] for x in unpacked(a, calls))
    if now != day + 2:
        raise Problem("S_ANSWER")
    if most != STRIKES_MAX or ban != BAN_PERIOD:
        raise Problem("S_RULES")
    votes = 0
    for r in events_in([b1, b2, b3], CONSENSUS, E_VOTE, first, last):
        if len(r["topics"]) != 2 or address_of(r["topics"][1]) != validator:
            raise Problem("S_ANSWER")
        votes += 1
    result = day_result(s, sb, net["excused"], before["excused"], votes, validator in active_list(c))
    held = outside_shares(chain, d, validator, day, first) if result in ("MISSED", "SUSPENDED", "ABSENT") else {"shares": 0, "own": []}
    return {"result": result, "strikes": s, "strikes_before": sb, "votes": votes, **held}


def read_penalties(chain: Chain, validator: str, first: int, last: int, starts: dict) -> dict:
    """Days with a penalty that is more than its missed duties. starts: first block of every day from first to last + 3."""
    days = list(range(first, last + 1))
    calls = [(STAKING, F_EPOCH, [], 1)] + [(SLASH, F_PENALTY, [validator, d], 1) for d in days] + [(IDLENESS, F_STRIKES, [validator, d], 1) for d in days]
    spans = [(starts[a], starts[min(a + PENALTY_CHUNK, last + 3)] - 1) for a in range(first, last + 3, PENALTY_CHUNK)]
    answers = chain.ask([view_of(calls, starts[last + 3])] + [q for a, b in spans for q in events_of(SLASH, [E_IDLE, "0x" + word(validator)], a, b)])
    now, *got = (x[0] for x in unpacked(answers[0], calls))
    if now != last + 3:
        raise Problem("S_ANSWER")
    totals, missed = got[:len(days)], sum(got[len(days):])
    listed, rows = {d: 0 for d in days}, 0
    for i, (a, b) in enumerate(spans):
        for r in events_in(answers[1 + 3 * i:4 + 3 * i], SLASH, E_IDLE, a, b):
            if len(r["topics"]) != 1 or address_of(r["topics"][0]) != validator or len(r["data"]) != 4:
                raise Problem("S_ANSWER")
            if r["data"][1] in listed:  # data: transaction, day, parts of 10,000, stage
                listed[r["data"][1]] += r["data"][2]
            rows += first - 1 <= r["data"][1] <= last
    out = []
    for d, total in zip(days, totals):
        if total < listed[d]:
            raise Problem("S_CONFLICT")
        if total > listed[d]:
            out.append({"day": d, "extra": total - listed[d]})
    # Clarke lists one penalty for every missed duty, booked on its day or the day before. A shorter list would make
    # ordinary penalties look serious.
    if out and rows < missed:
        raise Problem("S_ANSWER")
    if out:
        held = chain.ask([view_of(holder_calls(validator), starts[x["day"]]) for x in out])
        out = [{**x, **outside_shares(chain, h, validator, x["day"], starts[x["day"]])} for x, h in zip(out, held)]
    return {"serious": out}


def read_opening(chain: Chain, validator: str) -> dict:
    calls = [(STAKING, F_EPOCH, [], 1), (STAKING, F_IS_VALIDATOR, [validator], 1), (IDLENESS, F_STRIKES_MAX, [], 1), (IDLENESS, F_BAN_PERIOD, [], 1)]
    mine = [(validator, F_OPERATOR, [], 1), (validator, F_OWNER, [], 1)]
    a, b = chain.ask([view_of(calls), view_of(mine)])
    day, known, most, ban = (x[0] for x in unpacked(a, calls))
    if most != STRIKES_MAX or ban != BAN_PERIOD:
        raise Problem("S_RULES")
    if known != 1:
        return {"day": day, "known": False, "operator": "", "owner": ""}
    operator, owner = (address_of(x[0]) for x in unpacked(b, mine))
    return {"day": day, "known": True, "operator": operator, "owner": owner}


def read_share(chain: Chain, validator: str, staker: str, day: int, block: int) -> dict:
    """How many shares one staker held when a day began."""
    calls = [(STAKING, F_EPOCH, [], 1), (STAKING, F_SHARES, [staker, validator], 1)]
    now, held = (x[0] for x in unpacked(chain.ask([view_of(calls, block)])[0], calls))
    if now != day:
        raise Problem("S_ANSWER")
    return {"shares": held}


# ---- money, in the smallest unit of test GEN


def part(deposit: int, percent: int, left: int) -> int:
    """The agreed part of the whole deposit, never more than what is left."""
    return min(deposit * percent // 100, left)


def charge_for(result: str, p: dict) -> tuple:
    """(percent, missed days counted so far) for the next day of a promise."""
    if result == "MISSED":
        n = p["missed_days"] + 1
        return (p["missed_percent"] if n > p["free_missed"] else 0), n
    return (p["suspended_percent"] if result in ("SUSPENDED", "ABSENT") else 0), p["missed_days"]


# ---- dates (UTC)


def days_from_civil(y: int, m: int, d: int) -> int:
    y2 = y - (1 if m <= 2 else 0)
    era = y2 // 400
    yoe = y2 - era * 400
    doy = (153 * (m + (-3 if m > 2 else 9)) + 2) // 5 + d - 1
    return era * 146097 + yoe * 365 + yoe // 4 - yoe // 100 + doy - 719468


def civil(n: int) -> tuple:
    z = n + 719468
    era = z // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    m = mp + (3 if mp < 10 else -9)
    return yoe + era * 400 + (1 if m <= 2 else 0), m, doy - (153 * mp + 2) // 5 + 1


def iso(t: int) -> str:
    y, m, d = civil(t // DAY_SECONDS)
    r = t % DAY_SECONDS
    return f"{y:04d}-{m:02d}-{d:02d}T{r // 3600:02d}:{(r % 3600) // 60:02d}:{r % 60:02d}Z"


def seconds_of(stamp) -> int:
    """A transaction's own time, for example 2026-12-31T12:00:00.123456Z."""
    s = str(stamp)
    return days_from_civil(int(s[0:4]), int(s[5:7]), int(s[8:10])) * DAY_SECONDS + int(s[11:13]) * 3600 + int(s[14:16]) * 60 + int(s[17:19])


def minute_of(x) -> int:
    """Seconds for a time typed exactly as YYYY-MM-DD HH:MM in UTC, or -1."""
    if type(x) is not str or len(x) != 16 or (x[4], x[7], x[10], x[13]) != ("-", "-", " ", ":"):
        return -1
    if any(c not in "0123456789" for c in x[0:4] + x[5:7] + x[8:10] + x[11:13] + x[14:16]):
        return -1
    y, m, d, h, mi = int(x[0:4]), int(x[5:7]), int(x[8:10]), int(x[11:13]), int(x[14:16])
    if not (2000 <= y <= 2200 and 1 <= m <= 12 and 1 <= d <= 31 and h <= 23 and mi <= 59):
        return -1
    n = days_from_civil(y, m, d)
    return n * DAY_SECONDS + h * 3600 + mi * 60 if civil(n) == (y, m, d) else -1


def whole(x, low: int, high: int) -> bool:
    return type(x) is int and low <= x <= high


# ==== engine: end ====

RULES = {
    "what": "A record says what Clarke's public chain records showed for one finished day. It does not say why a duty was "
            "missed, and it does not say that a validator is good, safe or honest.",
    "source": RPC + ", the public address of the chain. The contract addresses and the questions are built by code.",
    "agreement": "Each validator of GenLayer asks the chain itself and agrees only if its whole result equals the leader's. "
                 "Decisions are by majority. Without a majority, or when the chain does not answer, nothing is stored and the call can be sent again.",
    "day": "A day is Clarke's own numbered day (an epoch, at least 24 hours). It is read once, after the following day has finished too.",
    "results": {
        "EXCUSED": "at least one third of the active validators missed duties that day, or the validator was still suspended because of such a day",
        "SUSPENDED": "three or more missed duties that day, or three or more the day before (Clarke suspends for the rest of that day and the next day)",
        "MISSED": "one or two missed duties",
        "SERVED": "no missed duty and at least one vote",
        "NO_DUTY": "active, no missed duty and no vote: the network gave it nothing to do",
        "ABSENT": "no missed duty, no vote, and not on the chain's list of active validators when the day began",
    },
    "order": "The results are tried in this order: excused day, suspended today, suspended from the day before, missed, served, no duty, absent.",
    "money": "MISSED costs the agreed part once the free missed days are used up, in the order of the days. SUSPENDED and ABSENT "
             "each cost the agreed part. EXCUSED, NO_DUTY and SERVED cost nothing. Every part is a percentage of the whole deposit, never more than what is left.",
    "penalties": "When the third day after the last day has begun, the contract compares the chain's total penalty for each day with the penalties the chain lists "
                 "for missed duties. If the total is higher, that day also costs the agreed part for a serious penalty, even on an excused day.",
    "stakers": "A bad day's part is split by the shares each outside staker held when that day began, rounded down. The validator's own stake, and "
               "what its operator and owner of that day staked with it, do not count. If nobody was staked, the part stays in the deposit. The contract cannot know whether another staker belongs to the validator.",
    "unclaimed": "What no staker has collected goes back to the validator only if it asks, after the waiting time in settings().",
    "notes": f"The validator can add up to {MAX_NOTES} notes to a bad day: two times and a cause from a list. They are its own words and change nothing else.",
}


# ------------------------------------------------------------------ the non-deterministic half (every node)


def _post(body: str) -> tuple:
    r = gl.nondet.web.request(RPC, method="POST", body=body, headers={"Content-Type": "application/json"})
    return int(r.status), (r.body or b"").decode("utf-8")


def agreed(fn, *args) -> dict:
    """Every validator runs the same reading itself and agrees only to exactly its own result."""

    def read() -> dict:
        try:
            return fn(Chain(_post), *args)
        except Problem as e:
            return {"problem": e.code}

    def check(res) -> bool:
        return isinstance(res, gl.vm.Return) and json.dumps(res.calldata, sort_keys=True) == json.dumps(read(), sort_keys=True)

    r = gl.vm.run_nondet_unsafe(read, check)
    if "problem" in r:
        raise gl.vm.UserError(r["problem"] + ": " + PROBLEMS[r["problem"]] + ". Nothing was stored.")
    return r


@gl.evm.contract_interface
class _Wallet:
    class View:
        pass

    class Write:
        pass


# ------------------------------------------------------------------ the contract


class ValidatorUptimePromise(gl.Contract):
    rehearsal: bool
    wait_unread: u256
    wait_unclaimed: u256
    first_known: u256
    starts: TreeMap[str, str]  # day -> [first block, time]
    networks: TreeMap[str, str]  # day -> network record
    days: TreeMap[str, str]  # "validator day" -> the validator's day
    day_index: TreeMap[str, u256]  # "validator" -> how many days read; "validator #n" -> the n-th day read
    tallies: TreeMap[str, str]  # validator -> how many days of each result
    promises: DynArray[str]
    promise_index: TreeMap[str, u256]  # "validator" -> how many promises; "validator #n" -> the n-th promise
    promise_days: TreeMap[str, str]  # "promise day" -> result and money of that day
    pots: TreeMap[str, str]  # "promise day kind" -> money set aside for the stakers of that day
    collected: TreeMap[str, bool]  # "promise day kind staker"
    notes: TreeMap[str, str]  # "promise day" -> the validator's own notes
    credits: TreeMap[str, u256]  # address -> money it can withdraw

    def __init__(self, first_day: int, first_block: int, first_time: int, rehearsal: bool):
        """first_day, first_block, first_time: where Clarke's records start for this contract. A rehearsal copy accepts
        days that are already over, asks nobody to prove that a validator is theirs, and has short waiting times."""
        if not whole(first_day, 2, 10 ** 9) or not whole(first_block, 1, 10 ** 15) or not whole(first_time, 1, 10 ** 11) or type(rehearsal) is not bool:
            raise gl.vm.UserError("C_SETUP: a day, its first block and its first second are needed")
        self.rehearsal = rehearsal
        self.wait_unread = u256(3600 if rehearsal else 60 * DAY_SECONDS)
        self.wait_unclaimed = u256(3600 if rehearsal else 90 * DAY_SECONDS)
        self.first_known = u256(first_day)
        self.starts[str(first_day)] = json.dumps([first_block, first_time])

    # ---- plumbing

    def _now(self) -> int:
        return seconds_of(gl.message_raw["datetime"])

    def _me(self) -> str:
        return gl.message.sender_address.as_hex.lower()

    def _address(self, x, what: str) -> str:
        if not is_address(x):
            raise gl.vm.UserError("C_ADDRESS: " + what + " is written 0x and 40 characters")
        return x.lower()

    def _promise(self, n) -> dict:
        if not whole(n, 1, len(self.promises)):
            raise gl.vm.UserError("C_NUMBER: there is no promise with that number")
        return json.loads(self.promises[n - 1])

    def _save(self, p: dict) -> None:
        self.promises[p["promise"] - 1] = json.dumps(p, sort_keys=True)

    def _mine(self, p: dict) -> None:
        if self._me() != p["by"]:
            raise gl.vm.UserError("C_NOT_YOURS: only the account that made this promise can do this")

    def _running(self, p: dict) -> None:
        if p["state"] != "RUNNING":
            raise gl.vm.UserError("C_ENDED: this promise has ended")

    def _credit(self, who: str, amount: int) -> None:
        if amount > 0:
            self.credits[who] = u256(int(self.credits.get(who, u256(0))) + amount)

    def _network(self, day: int) -> dict:
        x = self.networks.get(str(day), "")
        if not x:
            raise gl.vm.UserError(f"C_READ_FIRST: network day {day} has not been read yet; call read_network_day({day}) first")
        return json.loads(x)

    def _add(self, index, key: str, value: int) -> None:
        n = int(index.get(key, u256(0)))
        index[key + " #" + str(n)] = u256(value)
        index[key] = u256(n + 1)

    def _set_aside(self, p: dict, day: int, kind: str, percent: int, shares: int, own: list) -> int:
        """Moves a bad day's part out of the deposit into a pot for the stakers of that day."""
        amount = part(int(p["deposit"]), percent, int(p["left"])) if shares > 0 else 0
        if amount > 0:
            p["left"] = str(int(p["left"]) - amount)
            p["to_stakers"] = str(int(p["to_stakers"]) + amount)
            p["pots"].append([day, kind])
            self.pots[f"{p['promise']} {day} {kind}"] = json.dumps({"amount": str(amount), "paid": "0", "shares": str(shares), "own": own})
        return amount

    # ---- money in and out

    @gl.public.write.payable
    def fund(self) -> dict:
        """Adds the test GEN sent with the call to the caller's own balance here."""
        self._credit(self._me(), int(gl.message.value))
        return {"balance": str(int(self.credits.get(self._me(), u256(0))))}

    @gl.public.write
    def withdraw(self) -> dict:
        """Sends the caller its whole balance here."""
        me = self._me()
        amount = int(self.credits.get(me, u256(0)))
        if amount <= 0:
            raise gl.vm.UserError("C_NOTHING: this account has no balance here")
        self.credits[me] = u256(0)
        _Wallet(gl.message.sender_address).emit_transfer(value=u256(amount))
        return {"sent": str(amount)}

    # ---- readings of the chain (anyone can call them)

    @gl.public.write
    def read_network_day(self, day: int) -> dict:
        if not whole(day, int(self.first_known), 10 ** 9):
            raise gl.vm.UserError(f"C_DAY: this contract knows network days from {int(self.first_known)} on")
        if self.networks.get(str(day), ""):
            return self._network(day)  # read before: the stored record never changes
        near = day
        while not self.starts.get(str(near), ""):
            near -= 1
            if day - near > 200:
                raise gl.vm.UserError("S_FAR: " + PROBLEMS["S_FAR"])
        r = agreed(read_network, json.loads(self.starts[str(near)])[0], day)
        for d, x in r["starts"].items():
            old = self.starts.get(d, "")
            if old and json.loads(old) != x:
                raise gl.vm.UserError("S_CONFLICT: " + PROBLEMS["S_CONFLICT"])
            self.starts[d] = json.dumps(x)
        a, b, c = (r["starts"][str(day + i)] for i in range(3))
        rec = {"day": day, "start_block": a[0], "start": iso(a[1]), "end_block": b[0], "end": iso(b[1]), "ready_block": c[0], "active": r["active"],
               "struck": r["struck"], "missed_duties": r["missed_duties"], "excused": r["excused"], "read_at": iso(self._now())}
        self.networks[str(day)] = json.dumps(rec, sort_keys=True)
        return rec

    @gl.public.write
    def read_validator_day(self, validator: str, day: int) -> dict:
        v = self._address(validator, "a validator")
        if not whole(day, int(self.first_known) + 1, 10 ** 9):
            raise gl.vm.UserError(f"C_DAY: this contract judges days from {int(self.first_known) + 1} on")
        key = v + " " + str(day)
        if self.days.get(key, ""):
            return json.loads(self.days[key])  # read before: the stored record never changes
        rec = dict(agreed(read_validator, v, day, self._network(day), self._network(day - 1)))
        rec.update({"validator": v, "day": day, "shares": str(rec["shares"]), "read_at": iso(self._now())})
        self.days[key] = json.dumps(rec, sort_keys=True)
        self._add(self.day_index, v, day)
        t = json.loads(self.tallies.get(v, "{}"))
        t[rec["result"]] = t.get(rec["result"], 0) + 1
        self.tallies[v] = json.dumps(t, sort_keys=True)
        return rec

    # ---- promises

    @gl.public.write
    def open_promise(self, validator: str, deposit: int, first_day: int, number_of_days: int, free_missed_days: int,
                     missed_percent: int, suspended_percent: int, penalty_percent: int) -> dict:
        """Locks a deposit from the caller's balance here behind a promise for the days from first_day on."""
        v = self._address(validator, "a validator")
        if not whole(deposit, MIN_DEPOSIT, 10 ** 30):
            raise gl.vm.UserError("C_DEPOSIT: the deposit is at least 1 GEN")
        if not whole(number_of_days, MIN_DAYS, MAX_DAYS):
            raise gl.vm.UserError(f"C_DAYS: a promise is for {MIN_DAYS} to {MAX_DAYS} days")
        if not whole(free_missed_days, 0, MAX_FREE):
            raise gl.vm.UserError(f"C_FREE: free missed days are 0 to {MAX_FREE}")
        if not (whole(missed_percent, 1, 100) and whole(suspended_percent, missed_percent, 100) and whole(penalty_percent, suspended_percent, 100)):
            raise gl.vm.UserError("C_PERCENT: write whole percentages from 1 to 100; a suspended day costs at least as much as a missed "
                                  "day, and a serious penalty at least as much as a suspended day")
        low = int(self.first_known) + 1
        if not whole(first_day, low, 10 ** 9):
            raise gl.vm.UserError(f"C_DAY: the first day is {low} or later")
        me = self._me()
        have = int(self.credits.get(me, u256(0)))
        if have < deposit:
            raise gl.vm.UserError("C_BALANCE: your balance here is smaller than the deposit; call fund first")
        r = agreed(read_opening, v)
        if not r["known"]:
            raise gl.vm.UserError("C_VALIDATOR: Clarke has no validator with this address")
        if not self.rehearsal and me not in (r["operator"], r["owner"]):
            raise gl.vm.UserError("C_NOT_YOURS: only the operator or the owner of this validator can promise for it")
        low = low if self.rehearsal else max(low, r["day"] + 1)
        if not low <= first_day <= r["day"] + MAX_AHEAD:
            raise gl.vm.UserError(f"C_DAY: today is network day {r['day']}; the first day is {low} to {r['day'] + MAX_AHEAD}")
        self.credits[me] = u256(have - deposit)
        now = self._now()
        p = {"promise": len(self.promises) + 1, "validator": v, "by": me, "checked": me in (r["operator"], r["owner"]), "made_on_day": r["day"],
             "made_at": iso(now), "deposit": str(deposit), "left": str(deposit), "to_stakers": "0", "first_day": first_day,
             "last_day": first_day + number_of_days - 1, "next_day": first_day, "free_missed": free_missed_days, "missed_days": 0,
             "missed_percent": missed_percent, "suspended_percent": suspended_percent, "penalty_percent": penalty_percent,
             "state": "RUNNING", "touched": now, "pots": [], "notice": False}
        self.promises.append(json.dumps(p, sort_keys=True))
        self._add(self.promise_index, v, p["promise"])
        return p

    @gl.public.write
    def settle(self, promise_number: int) -> dict:
        """Applies the days that were read, in order, up to the first one that was not."""
        p = self._promise(promise_number)
        self._running(p)
        done = []
        while p["next_day"] <= p["last_day"]:
            d = p["next_day"]
            x = self.days.get(p["validator"] + " " + str(d), "")
            if not x:
                break
            r = json.loads(x)
            percent, p["missed_days"] = charge_for(r["result"], p)
            shares = int(r["shares"])
            amount = self._set_aside(p, d, "DAY", percent, shares, r["own"]) if percent else 0
            row = {"day": d, "result": r["result"], "percent": percent, "to_stakers": str(amount), "nobody_staked": percent > 0 and shares == 0}
            self.promise_days[f"{promise_number} {d}"] = json.dumps(row, sort_keys=True)
            done.append(row)
            p["next_day"] = d + 1
        if not done:
            raise gl.vm.UserError(f"C_READ_FIRST: day {p['next_day']} of this validator has not been read yet" if p["next_day"] <= p["last_day"]
                                  else "C_ALL_DONE: every day is settled; call check_penalties next")
        p["touched"] = self._now()
        self._save(p)
        return {"promise": promise_number, "settled": done, "left": p["left"], "next_day": p["next_day"], "last_day": p["last_day"]}

    @gl.public.write
    def check_penalties(self, promise_number: int) -> dict:
        """The last step: looks for penalties that are more than missed duties, then gives back what is left."""
        p = self._promise(promise_number)
        self._running(p)
        if p["next_day"] <= p["last_day"]:
            raise gl.vm.UserError(f"C_READ_FIRST: day {p['next_day']} is not settled yet")
        first, last = p["first_day"], p["last_day"]
        self._network(last + 1)
        blocks = {d: json.loads(self.starts[str(d)])[0] for d in range(first, last + 4)}
        found = agreed(read_penalties, p["validator"], first, last, blocks)["serious"]
        rows = []
        for f in found:
            amount = self._set_aside(p, f["day"], "PENALTY", p["penalty_percent"], f["shares"], f["own"])
            rows.append({"day": f["day"], "extra": f["extra"], "to_stakers": str(amount), "nobody_staked": f["shares"] == 0})
        self._credit(p["by"], int(p["left"]))
        p.update({"state": "CLOSED", "given_back": p["left"], "left": "0", "serious": rows, "touched": self._now()})
        self._save(p)
        return p

    @gl.public.write
    def collect(self, promise_number: int, day: int, staker: str) -> dict:
        """Credits one staker with its share of one bad day. Anyone can call it."""
        p = self._promise(promise_number)
        who = self._address(staker, "a staker")
        if p["state"] == "TAKEN_BACK":
            raise gl.vm.UserError("C_TOO_LATE: the waiting time is over and the validator took the rest back")
        kinds = [k for d, k in p["pots"] if type(day) is int and d == day and not self.collected.get(f"{promise_number} {d} {k} {who}", False)]
        if not kinds:
            raise gl.vm.UserError("C_NOTHING: no money is set aside for that day, or this staker has collected it")
        if who in json.loads(self.pots[f"{promise_number} {day} {kinds[0]}"])["own"]:
            raise gl.vm.UserError("C_OWN: that day this address was the validator's own operator or owner; its stake does not count")
        block = json.loads(self.starts[str(day)])[0]
        mine = agreed(read_share, p["validator"], who, day, block)["shares"]
        if mine <= 0:
            raise gl.vm.UserError("C_NOT_STAKED: this address was not staked with the validator when that day began")
        total = 0
        for k in kinds:
            key = f"{promise_number} {day} {k}"
            pot = json.loads(self.pots[key])
            amount = int(pot["amount"]) * mine // int(pot["shares"])
            if int(pot["paid"]) + amount > int(pot["amount"]):
                raise gl.vm.UserError("S_CONFLICT: " + PROBLEMS["S_CONFLICT"])
            pot["paid"] = str(int(pot["paid"]) + amount)
            self.pots[key] = json.dumps(pot)
            self.collected[key + " " + who] = True
            total += amount
        self._credit(who, total)
        return {"promise": promise_number, "day": day, "staker": who, "collected": str(total)}

    @gl.public.write
    def give_notice(self, promise_number: int) -> dict:
        """Ends a promise early: the seventh day after today becomes the last day."""
        p = self._promise(promise_number)
        self._mine(p)
        self._running(p)
        today = agreed(read_opening, p["validator"])["day"]
        last = max(today + NOTICE_DAYS, p["first_day"])
        if last >= p["last_day"]:
            raise gl.vm.UserError("C_NOTICE: the promise ends within the notice time anyway")
        p.update({"last_day": last, "notice": True})
        self._save(p)
        return p

    @gl.public.write
    def explain(self, promise_number: int, day: int, start: str, end: str, cause: str) -> dict:
        """Adds the validator's own note to a bad day: two times (YYYY-MM-DD HH:MM, UTC) and a cause from the list."""
        p = self._promise(promise_number)
        self._mine(p)
        x = self.promise_days.get(f"{promise_number} {day}", "") if type(day) is int else ""
        if not x or (json.loads(x)["result"] in ("SERVED", "NO_DUTY") and [day, "PENALTY"] not in p["pots"]):
            raise gl.vm.UserError("C_NO_BAD_DAY: notes are only for a settled day of this promise that was not served")
        a, b, now = minute_of(start), minute_of(end), self._now()
        if a < 0 or b < a or b > now:
            raise gl.vm.UserError("C_TIME: write two past times as YYYY-MM-DD HH:MM in UTC, the earlier one first")
        if a >= json.loads(self.starts[str(day + 1)])[1] or b < json.loads(self.starts[str(day - 1)])[1]:
            raise gl.vm.UserError("C_TIME: the two times must touch this day or the day before")
        if type(cause) is not str or cause not in CAUSES:
            raise gl.vm.UserError("C_CAUSE: the cause is one of " + ", ".join(CAUSES))
        rows = json.loads(self.notes.get(f"{promise_number} {day}", "[]"))
        if len(rows) >= MAX_NOTES:
            raise gl.vm.UserError(f"C_NOTES: a day has at most {MAX_NOTES} notes")
        rows.append({"start": start, "end": end, "cause": cause, "written_at": iso(now)})
        self.notes[f"{promise_number} {day}"] = json.dumps(rows)
        return {"promise": promise_number, "day": day, "notes": rows}

    @gl.public.write
    def take_back(self, promise_number: int) -> dict:
        """Gives the validator what is left when nobody finished the promise, or what no staker collected, after a long wait."""
        p = self._promise(promise_number)
        self._mine(p)
        now = self._now()
        if p["state"] == "RUNNING":
            if now - p["touched"] < int(self.wait_unread):
                raise gl.vm.UserError("C_WAIT: the waiting time without a settled day is not over yet")
            amount = int(p["left"])
            p.update({"state": "UNFINISHED", "given_back": p["left"], "left": "0", "touched": now})
        elif p["state"] in ("CLOSED", "UNFINISHED"):
            if now - p["touched"] < int(self.wait_unclaimed):
                raise gl.vm.UserError("C_WAIT: stakers can still collect; the waiting time is not over yet")
            amount = 0
            for d, k in p["pots"]:
                pot = json.loads(self.pots[f"{promise_number} {d} {k}"])
                amount += int(pot["amount"]) - int(pot["paid"])
            p.update({"state": "TAKEN_BACK", "unclaimed": str(amount), "touched": now})
        else:
            raise gl.vm.UserError("C_ENDED: nothing is left in this promise")
        self._credit(p["by"], amount)
        self._save(p)
        return p

    # ---- reads

    @gl.public.view
    def get_promise(self, promise_number: int) -> dict:
        """A promise with every settled day, the money set aside and the validator's notes."""
        p = self._promise(promise_number)
        p["days"] = []
        for d in range(p["first_day"], p["next_day"]):
            row = json.loads(self.promise_days[f"{promise_number} {d}"])
            row["notes"] = json.loads(self.notes.get(f"{promise_number} {d}", "[]"))
            p["days"].append(row)
        p["pots"] = [{"day": d, "kind": k, **json.loads(self.pots[f"{promise_number} {d} {k}"])} for d, k in p["pots"]]
        return p

    def _page(self, start, count) -> None:
        if not whole(start, 0, 10 ** 9) or not whole(count, 1, MAX_PAGE):
            raise gl.vm.UserError(f"C_PAGE: start is 0 or more and count is 1 to {MAX_PAGE}")

    @gl.public.view
    def recent_promises(self, start: int, count: int) -> dict:
        """Promises, newest first; start skips that many."""
        self._page(start, count)
        n = len(self.promises)
        return {"total": n, "promises": [json.loads(self.promises[i]) for i in range(n - 1 - start, max(-1, n - 1 - start - count), -1)]}

    @gl.public.view
    def promises_of(self, validator: str, start: int, count: int) -> dict:
        v = self._address(validator, "a validator")
        self._page(start, count)
        n = int(self.promise_index.get(v, u256(0)))
        return {"total": n, "promises": [json.loads(self.promises[int(self.promise_index[v + " #" + str(i)]) - 1])
                                         for i in range(n - 1 - start, max(-1, n - 1 - start - count), -1)]}

    @gl.public.view
    def track_record(self, validator: str, start: int, count: int) -> dict:
        """Every day read for a validator, the last one read first, and how many days of each result."""
        v = self._address(validator, "a validator")
        self._page(start, count)
        n = int(self.day_index.get(v, u256(0)))
        rows = [json.loads(self.days[v + " " + str(int(self.day_index[v + " #" + str(i)]))]) for i in range(n - 1 - start, max(-1, n - 1 - start - count), -1)]
        t = json.loads(self.tallies.get(v, "{}"))
        return {"validator": v, "total": n, "results": {k: t.get(k, 0) for k in RESULTS}, "days": rows}

    @gl.public.view
    def get_network_day(self, day: int) -> dict:
        if type(day) is not int:
            raise gl.vm.UserError("C_DAY: a day is a whole number")
        return self._network(day)

    @gl.public.view
    def get_validator_day(self, validator: str, day: int) -> dict:
        v = self._address(validator, "a validator")
        x = self.days.get(v + " " + str(day), "") if type(day) is int else ""
        if not x:
            raise gl.vm.UserError("C_READ_FIRST: this day of this validator has not been read yet")
        return json.loads(x)

    @gl.public.view
    def next_step(self, promise_number: int) -> dict:
        """The call that moves a promise forward. Anyone can send it."""
        p = self._promise(promise_number)
        if p["state"] != "RUNNING":
            return {"call": "", "args": []}
        d, last = p["next_day"], p["last_day"]
        for n in ([d - 1, d] if d <= last else [last + 1]):
            if not self.networks.get(str(n), ""):
                while not self.starts.get(str(n), ""):
                    n -= 1  # the start of this day is not known yet: read the last known day first
                return {"call": "read_network_day", "args": [n]}
        if d > last:
            return {"call": "check_penalties", "args": [promise_number]}
        if not self.days.get(p["validator"] + " " + str(d), ""):
            return {"call": "read_validator_day", "args": [p["validator"], d]}
        return {"call": "settle", "args": [promise_number]}

    @gl.public.view
    def balance_of(self, account: str) -> dict:
        return {"balance": str(int(self.credits.get(self._address(account, "an account"), u256(0))))}

    @gl.public.view
    def settings(self) -> dict:
        return {"rehearsal": self.rehearsal, "first_day": int(self.first_known) + 1, "wait_unread_seconds": int(self.wait_unread),
                "wait_unclaimed_seconds": int(self.wait_unclaimed), "causes": list(CAUSES), "promises": len(self.promises)}

    @gl.public.view
    def rules(self) -> dict:
        return dict(RULES)
