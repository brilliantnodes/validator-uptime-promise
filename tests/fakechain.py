"""A pretend Clarke chain for the tests: it answers the same questions as the public address, from a small record book.

It runs the packed question with its own tiny machine, so the tests do not trust the contract's own way of building it.
"""
import json

from eth_hash.auto import keccak

STAKING = "0x711d111510af2bb35c3929b709677a1e9f8ffce2"
IDLENESS = "0x86e53f1775bdc173468d4fa2d87154dbbb0889f2"
SLASH = "0x06aa1ca3cffdf648a4f4fa8a32db0304e9d98f03"
CONSENSUS = "0xa44222e0bedab12329557499ae6e555b1c9d02ee"


def fp(text):
    return keccak(text.encode()).hex()


F = {fp(s)[:8]: s for s in ("epoch()", "isValidator(address)", "operator()", "owner()", "strikesMax()", "banPeriod()", "strikesPerEpoch(address,uint256)",
                            "slashPerValidator(address,uint256)", "validatorView(address)", "selectableValidators()", "sharesOf(address,address)")}
EV = {s.split("(")[0]: "0x" + fp(s) for s in ("EpochAdvance(uint256)", "ValidatorReceivedStrike(bytes32,address,uint256)",
                                              "VoteRevealed(bytes32,address,uint8,bool,uint8)", "SlashedFromIdleness(address,bytes32,uint256,uint256,uint8)")}
w = lambda n: format(int(n, 16) if isinstance(n, str) else int(n), "064x")  # noqa: E731


class Refuse(Exception):
    pass


class FakeChain:
    def __init__(self, days=60, first=10, size=1000, block=100000):
        self.block = {first + i: block + i * size for i in range(days)}  # day -> its first block
        self.time = {first + i: 1797000000 + i * 86400 for i in range(days)}
        self.first, self.today = first, first + 20
        self.active = {}  # day -> list, else self.everyone
        self.everyone = ["0x" + format(0xA0 + i, "040x") for i in range(12)]
        self.people = {v: ("0x" + format(0xB000 + i, "040x"), "0x" + format(0xC000 + i, "040x")) for i, v in enumerate(self.everyone)}
        self.strikes, self.votes, self.idle, self.extra = [], [], [], []
        self.shares = {}  # (validator, staker) -> [(from day, shares)]
        self.rule = (3, 2)
        self.log, self.break_with, self.dead, self.busy = [], None, set(), 0
        self.busy_questions = self.requests = 0

    # ---- writing the record book
    def strike(self, v, day, n=1, at=500, penalty_day=None):
        for i in range(n):
            self.strikes.append((self.block[day] + at + i, v))
            self.idle.append((self.block[day] + at + i, v, penalty_day or day, 100))

    def vote(self, v, day, n=1, at=100):
        self.votes += [(self.block[day] + at + i, v) for i in range(n)]

    def stake(self, v, who, shares, day=0):
        self.shares.setdefault((v, who), []).append((day, shares))

    # ---- what the chain's contracts answer at a block
    def head(self):
        return self.block[self.today] + 900

    def day_at(self, b):
        return max(d for d in self.block if self.block[d] <= b)

    def shares_at(self, v, who, b):
        rows = [s for d, s in self.shares.get((v, who), []) if d == 0 or self.block[d] <= b]
        return rows[-1] if rows else 0

    def view(self, to, data, b):
        name = F.get(data[:8])
        a = [data[8 + 64 * i:72 + 64 * i] for i in range((len(data) - 8) // 64)]
        ad = lambda i: "0x" + a[i][24:]  # noqa: E731
        if (to, name) in self.dead:
            raise Refuse()
        if to == STAKING and name == "epoch()":
            return w(self.day_at(b))
        if to == STAKING and name == "isValidator(address)":
            return w(ad(0) in self.people)
        if to == STAKING and name == "selectableValidators()":
            x = self.active.get(self.day_at(b), self.everyone)
            return w(32) + w(len(x)) + "".join(w(v) for v in x)
        if to == STAKING and name == "validatorView(address)":
            total = sum(self.shares_at(v, who, b) for v, who in self.shares if v == ad(0))
            return "".join(w(x) for x in (0, 0, 7, 7, 9, total, 0, 0, 1))
        if to == STAKING and name == "sharesOf(address,address)":
            return w(self.shares_at(ad(1), ad(0), b))
        if to == IDLENESS and name == "strikesMax()":
            return w(self.rule[0])
        if to == IDLENESS and name == "banPeriod()":
            return w(self.rule[1])
        if to == IDLENESS and name == "strikesPerEpoch(address,uint256)":
            return w(sum(1 for x, v in self.strikes if v == ad(0) and x <= b and self.day_at(x) == int(a[1], 16)))
        if to == SLASH and name == "slashPerValidator(address,uint256)":
            d = int(a[1], 16)
            return w(sum(p for x, v, e, p in self.idle + self.extra if v == ad(0) and e == d and x <= b))
        if to in self.people and name in ("operator()", "owner()"):
            return w(self.people[to][name == "owner()"])
        if to not in (STAKING, IDLENESS, SLASH, CONSENSUS) and to not in self.people:
            return ""  # an address without a program: the call works and says nothing
        raise Refuse()

    def run(self, code, b):
        """A tiny machine: only the ten instructions the packed question may use."""
        code, mem, st, at, last = bytes.fromhex(code), bytearray(200000), [], 0, 0
        while True:
            op = code[at]
            at += 1
            if 0x60 <= op <= 0x7F:
                n = op - 0x5F
                st.append(int.from_bytes(code[at:at + n], "big"))
                at += n
            elif op == 0x52:
                p, v = st.pop(), st.pop()
                mem[p:p + 32] = v.to_bytes(32, "big")
            elif op == 0x02:
                st.append(st.pop() * st.pop() % 2 ** 256)
            elif op == 0x3D:
                st.append(last)
            elif op == 0x5A:
                st.append(10 ** 9)
            elif op == 0xFA:
                _gas, to, p, n, out, room = (st.pop() for _ in range(6))
                try:
                    r = bytes.fromhex(self.view("0x" + format(to, "040x"), bytes(mem[p:p + n]).hex(), b))
                    st.append(1)
                except Refuse:
                    r = b"\x08\xc3\x79\xa0" + b"\x11" * 96
                    st.append(0)
                last = len(r)
                mem[out:out + min(room, last)] = r[:room]
            elif op == 0xF3:
                p, n = st.pop(), st.pop()
                return bytes(mem[p:p + n]).hex()
            else:
                raise AssertionError(f"instruction {op:x} is not expected")

    def rows(self, q):
        first, last = int(q["fromBlock"], 16), self.head() if q["toBlock"] == "latest" else int(q["toBlock"], 16)
        if last > self.head() or first > last:
            raise Refuse()
        tx = "0x" + "11" * 32
        rows = {STAKING: [(self.block[d], ["0x" + fp("EpochAdvance(uint256)")], w(d)) for d in self.block if d <= self.today],
                IDLENESS: [(b, [EV["ValidatorReceivedStrike"], tx], w(v) + w(1)) for b, v in self.strikes],
                CONSENSUS: [(b, [EV["VoteRevealed"], tx, "0x" + w(v)], w(1) + w(0) + w(1)) for b, v in self.votes],
                SLASH: [(b, [EV["SlashedFromIdleness"], "0x" + w(v)], tx[2:] + w(e) + w(p) + w(3)) for b, v, e, p in self.idle]}[q["address"]]
        out = []
        for i, (b, topics, data) in enumerate(sorted(rows, key=lambda r: r[0])):
            if first <= b <= last and all(t is None or (k < len(topics) and topics[k] == t) for k, t in enumerate(q["topics"])):
                out.append({"address": q["address"], "topics": topics, "data": "0x" + data, "blockNumber": hex(b), "blockTimestamp": hex(self.time[self.day_at(b)] if b in self.block.values() else 5),
                            "transactionHash": tx, "logIndex": hex(i), "removed": False})
        return out

    def post(self, body):
        """One web request with a list of questions; the answers come back in another order, as the standard allows."""
        self.requests += 1
        if self.busy > 0:
            self.busy -= 1
            return 200, json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32017, "message": "Rate Limit Exceeded. Please get an api key"}})
        out = []
        for q in json.loads(body):
            if self.busy_questions > 0:  # only this question is turned away
                self.busy_questions -= 1
                out.append({"jsonrpc": "2.0", "id": q["id"], "error": {"code": -32017, "message": "Rate Limit Exceeded. Please get an api key"}})
                continue
            a = self.answer(q)
            if isinstance(a, tuple):
                return a
            out.append({"jsonrpc": "2.0", "id": q["id"], **a})
        return 200, json.dumps(out[::-1])

    def answer(self, q):
        self.log.append(q)
        try:
            if q["method"] == "eth_getLogs":
                r = self.rows(q["params"][0])
            elif q["method"] == "eth_getCode":
                r = "0x60" if q["params"][0] in self.people else "0x"
            else:
                c, b = q["params"]
                b = self.head() if b == "latest" else int(b, 16)
                if b > self.head():
                    raise Refuse()
                r = "0x" + (self.view(c["to"], c["data"][2:], b) if "to" in c else self.run(c["data"][2:], b))
        except Refuse:
            return {"error": {"code": -32000, "message": "invalid block range params"}}
        r = self.break_with(q, r) if self.break_with else r
        return r if isinstance(r, tuple) else {"result": r}
