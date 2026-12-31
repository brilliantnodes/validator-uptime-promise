"""The reading rules, with the engine alone."""
import random

from .common import *  # noqa
from .fakechain import EV, F, STAKING, w

V = "0x" + format(0xA0, "040x")


def net(chain, c, day):
    r = E.read_network(chain, c.block[max(c.first, day - 1)], day)
    s = r["starts"]
    return {"start_block": s[str(day)][0], "end_block": s[str(day + 1)][0], "ready_block": s[str(day + 2)][0], "excused": r["excused"], **r}


def judge(c, v, day):
    k = E.Chain(c.post)
    return E.read_validator(k, v, day, net(k, c, day), net(k, c, day - 1))


def problem(fn, code):
    with pytest.raises(E.Problem) as e:
        fn()
    assert e.value.code == code


def test_fingerprints():
    ours = {getattr(E, k): k for k in vars(E) if k.startswith("F_")}
    assert set(ours) == set(F)
    assert {E.E_DAY, E.E_STRIKE, E.E_VOTE, E.E_IDLE} == set(EV.values())


@pytest.mark.parametrize("today,before,votes,active,result", [
    (0, 0, 1, True, "SERVED"), (0, 0, 0, True, "NO_DUTY"), (0, 0, 0, False, "ABSENT"), (0, 0, 1, False, "SERVED"), (1, 0, 9, True, "MISSED"),
    (2, 2, 0, True, "MISSED"), (3, 0, 9, True, "SUSPENDED"), (4, 0, 0, True, "SUSPENDED"), (0, 3, 0, False, "SUSPENDED"), (1, 3, 5, True, "SUSPENDED"),
    (0, 2, 0, False, "ABSENT"), (1, 0, 0, False, "MISSED")])
def test_results(today, before, votes, active, result):
    c = FakeChain()
    c.strike(V, 20, today)
    c.strike(V, 19, before)
    c.vote(V, 20, votes)
    if not active:
        c.active[20] = c.everyone[1:]
    c.stake(V, "0x" + "55" * 20, 7)
    r = judge(c, V, 20)
    assert (r["result"], r["strikes"], r["strikes_before"], r["votes"]) == (result, today, before, votes)
    assert r["shares"] == (7 if result in ("MISSED", "SUSPENDED", "ABSENT") else 0)


def test_one_third():
    for struck, out in ((3, "MISSED"), (4, "EXCUSED")):  # 12 active validators
        c = FakeChain()
        for v in c.everyone[:struck]:
            c.strike(v, 20)
        assert judge(c, V, 20)["result"] == out
    # one validator with many missed duties is still one validator; one that is not active does not count
    c = FakeChain()
    c.strike(V, 20, 9)
    c.strike("0x" + "77" * 20, 20)
    n = net(E.Chain(c.post), c, 20)
    assert (n["struck"], n["missed_duties"], n["active"], n["excused"]) == (1, 9, 12, False)
    for a in range(1, 40):
        assert [s for s in range(a + 1) if E.excused(s, a)][0] == -(-a // 3)


def test_suspension_from_an_excused_day_is_excused():
    c = FakeChain()
    for v in c.everyone[:4]:
        c.strike(v, 19, 3)
    assert judge(c, V, 19)["result"] == "EXCUSED" and judge(c, V, 20)["result"] == "EXCUSED" and judge(c, V, 21)["result"] == "NO_DUTY"
    c.strike(V, 20, 3)  # new missed duties on the next day are its own
    assert judge(c, V, 20)["result"] == "SUSPENDED"


def test_edges_of_a_day():
    c = FakeChain()
    c.strike(V, 20, 1, at=0)
    c.strike(V, 20, 1, at=999)
    c.vote(V, 21, 1, at=0)
    c.vote(V, 19, 1, at=999)
    r = judge(c, V, 20)
    assert (r["result"], r["strikes"], r["votes"]) == ("MISSED", 2, 0)
    assert (judge(c, V, 21)["result"], judge(c, V, 19)["result"]) == ("SERVED", "SERVED")


def test_a_day_waits_for_the_next_one():
    c = FakeChain()
    k = E.Chain(c.post)
    c.today = 21
    problem(lambda: net(k, c, 20), "S_NOT_YET")
    c.today = 22
    assert net(k, c, 20)["ready_block"] == c.block[22]
    far = FakeChain(days=300, size=1000)
    far.today = 290
    problem(lambda: E.read_network(E.Chain(far.post), far.block[10], 200), "S_FAR")
    assert E.read_network(E.Chain(far.post), far.block[10], 100)["active"] == 12


def test_a_failed_question_is_never_a_zero():
    c = FakeChain()
    c.strike(V, 20, 3)
    for dead in (("0x86e53f1775bdc173468d4fa2d87154dbbb0889f2", "strikesPerEpoch(address,uint256)"), (STAKING, "epoch()")):
        c.dead = {dead}
        problem(lambda: judge(c, V, 20), "S_ANSWER")
    # an address without a program answers "worked" and says nothing
    k = E.Chain(c.post)
    none = [("0x" + "12" * 20, E.F_EPOCH, [], 1)]
    problem(lambda: E.unpacked(k.ask([E.view_of(none)])[0], none), "S_ANSWER")


def test_busy_and_broken_answers():
    c = FakeChain()
    c.vote(V, 20)
    c.busy = E.TRIES - 1
    assert judge(c, V, 20)["result"] == "SERVED"
    c.busy = E.TRIES
    problem(lambda: judge(c, V, 20), "S_BUSY")
    c.busy = 0
    ok = judge(c, V, 20)
    for n in range(1, 12):  # single questions turned away inside a request are asked again, and nothing gets mixed up
        c.busy_questions = n
        assert judge(c, V, 20) == ok
    c.busy_questions = 0
    good = c.post
    for bad in ((500, "x"), (200, "<html>"), (200, "[]"), (200, "{}"), (200, '{"result": null}'), (429, ""),
                (200, '[{"id": 0, "result": "0x"}, {"id": 0, "result": "0x"}]'), (200, '[{"id": 7, "result": "0x"}]'), (200, "[1]")):
        c.post = lambda body, bad=bad: bad
        problem(lambda: judge(c, V, 20), "S_BUSY")
    c.post = good

    def swap(change):
        c.break_with = lambda q, r: change(q, r)
        problem(lambda: judge(c, V, 20), "S_ANSWER")
        c.break_with = None

    logs = lambda f: (lambda q, r: [f(dict(x)) for x in r] if isinstance(r, list) else r)  # noqa: E731
    swap(logs(lambda x: {**x, "removed": True}))
    swap(logs(lambda x: {**x, "address": "0x" + "00" * 20}))
    swap(logs(lambda x: {**x, "blockNumber": "0x1"}))
    swap(logs(lambda x: {**x, "topics": ["0x" + "00" * 32]}))
    swap(logs(lambda x: {**x, "data": x["data"] + "0"}))
    swap(logs(lambda x: {**x, "blockTimestamp": None}))
    swap(lambda q, r: r if isinstance(r, list) else r + "00")
    swap(lambda q, r: r if isinstance(r, list) else r[2:])
    swap(lambda q, r: r if isinstance(r, list) else 5)
    swap(lambda q, r: r if isinstance(r, list) else "0x")
    swap(lambda q, r: {} if isinstance(r, list) else r)
    assert judge(c, V, 20) == ok


def test_changed_rules_judge_nothing():
    for rule in ((4, 2), (3, 1), (2, 2)):
        c = FakeChain()
        c.rule = rule
        problem(lambda: judge(c, V, 20), "S_RULES")
        problem(lambda: E.read_opening(E.Chain(c.post), V), "S_RULES")


def test_the_block_must_belong_to_the_day():
    c = FakeChain()
    k = E.Chain(c.post)
    n, b = net(k, c, 20), net(k, c, 19)
    problem(lambda: E.read_validator(k, V, 20, {**n, "ready_block": c.block[23]}, b), "S_ANSWER")
    problem(lambda: E.outside_shares(k, k.ask([E.view_of(E.holder_calls(V), c.block[21])])[0], V, 20, c.block[21]), "S_ANSWER")


def test_penalties():
    c = FakeChain()
    starts = {d: c.block[d] for d in c.block}
    k = E.Chain(c.post)
    c.stake(V, "0x" + "55" * 20, 7)
    look = lambda a, b: E.read_penalties(k, V, a, b, starts)["serious"]  # noqa: E731
    c.strike(V, 15, 4)
    # a duty missed in the first seconds of day 17 whose penalty belongs to day 16 (seen twice on Clarke)
    c.strike(V, 17, 1, at=3, penalty_day=16)
    assert look(15, 17) == [] and look(12, 14) == []
    c.extra = [(c.block[16] + 9, V, 16, 500), (c.block[18] + 9, V, 17, 100), (c.block[21], V, 17, 100), (c.block[15], c.everyone[1], 15, 500)]
    own = sorted(c.people[V])
    assert look(15, 17) == [{"day": 16, "extra": 500, "shares": 7, "own": own}, {"day": 17, "extra": 100, "shares": 7, "own": own}]
    assert look(16, 16) == [{"day": 16, "extra": 500, "shares": 7, "own": own}]
    c.idle.append((c.block[15] + 1, V, 15, 100))
    c.extra.append((c.block[15] + 1, V, 15, -100))
    problem(lambda: look(15, 17), "S_CONFLICT")


def test_long_promises_ask_in_steps():
    c = FakeChain()
    c.today = 50
    for d in range(12, 42):
        c.strike(V, d, 2)
    assert E.read_penalties(E.Chain(c.post), V, 12, 41, c.block)["serious"] == []
    assert sum(q["method"] == "eth_getLogs" for q in c.log) == 4 * 3


def test_how_many_requests_a_reading_needs():
    c = FakeChain()
    c.today = 30
    k = E.Chain(c.post)
    n, b = net(k, c, 20), net(k, c, 19)

    def cost(fn):
        at = c.requests
        fn()
        return c.requests - at

    starts = {d: c.block[d] for d in c.block}
    assert cost(lambda: E.read_validator(k, V, 20, n, b)) == 1
    assert cost(lambda: E.read_penalties(k, V, 12, 20, starts)) == 1
    assert cost(lambda: E.read_opening(k, V)) == 1
    assert cost(lambda: E.read_share(k, V, c.everyone[1], 20, c.block[20])) == 1
    assert cost(lambda: net(k, c, 20)) == 4  # one more than usual, because this chain is short: its newest block is near
    c.stake(V, c.everyone[1], 5)
    c.strike(V, 20, 1)
    assert cost(lambda: E.read_validator(k, V, 20, n, b)) == 2


def lists(change, which=None):
    """Spoils the event lists of one contract, for the n-th list question of a reading or for all of them."""
    seen = []

    def spoil(q, r):
        if not isinstance(r, list) or q["params"][0]["address"] == STAKING:
            return r
        seen.append(1)
        return change(r) if which is None or len(seen) - 1 == which else r

    return spoil


def test_an_empty_or_cut_list_is_not_believed():
    c = FakeChain()
    c.vote(V, 20, 4, at=100)
    c.vote(V, 20, 3, at=800)
    ok = judge(c, V, 20)
    assert (ok["result"], ok["votes"]) == ("SERVED", 7)
    for change in (lambda r: [], lambda r: r[1:], lambda r: r[:-1], lambda r: r + r[-1:]):
        for which in range(3):
            c.break_with = lists(change, which)
            problem(lambda: judge(c, V, 20), "S_ANSWER")
    c.break_with = None


def test_a_short_list_of_penalties_makes_nothing_serious():
    c = FakeChain()
    starts = {d: c.block[d] for d in c.block}
    k = E.Chain(c.post)
    c.strike(V, 15, 2)
    c.strike(V, 17, 1, at=3, penalty_day=16)
    look = lambda a, b: E.read_penalties(k, V, a, b, starts)["serious"]  # noqa: E731
    assert look(14, 17) == []
    for change in (lambda r: [], lambda r: r[1:], lambda r: r[:-1]):
        c.break_with = lists(change)
        problem(lambda: look(14, 17), "S_ANSWER")
    c.break_with = None
    c.extra = [(c.block[16] + 9, V, 16, 500)]
    assert [x["extra"] for x in look(14, 17)] == [500]


def test_the_counter_and_not_the_list_says_who_missed_duties():
    c = FakeChain()
    for v in c.everyone[:4]:
        c.strike(v, 20, 1)
    c.break_with = lists(lambda r: [])
    n = net(E.Chain(c.post), c, 20)
    assert (n["struck"], n["missed_duties"], n["excused"]) == (4, 4, True)


def test_many_active_validators():
    c = FakeChain()
    many = ["0x" + format(i, "040x") for i in range(1, 251)]
    c.active = {20: many}
    for v in many[-3:] + many[:2]:
        c.strike(v, 20, 2)
    n = net(E.Chain(c.post), c, 20)
    assert (n["active"], n["struck"], n["missed_duties"]) == (250, 5, 10)


def test_money_and_dates():
    p = {"missed_days": 0, "free_missed": 1, "missed_percent": 5, "suspended_percent": 10}
    assert E.charge_for("MISSED", p) == (0, 1) and E.charge_for("MISSED", {**p, "missed_days": 1}) == (5, 2)
    assert [E.charge_for(r, p)[0] for r in ("SUSPENDED", "ABSENT", "EXCUSED", "NO_DUTY", "SERVED")] == [10, 10, 0, 0, 0]
    assert E.part(101, 50, 1000) == 50 and E.part(100, 50, 20) == 20 and E.part(100, 50, 0) == 0
    from datetime import datetime, timezone
    r = random.Random(1)
    for _ in range(3000):
        t = r.randrange(946684800, 7258118400)
        z = datetime.fromtimestamp(t, timezone.utc)
        assert E.iso(t) == z.strftime("%Y-%m-%dT%H:%M:%SZ") and E.seconds_of(z.strftime("%Y-%m-%dT%H:%M:%S.123456Z")) == t
        assert E.minute_of(z.strftime("%Y-%m-%d %H:%M")) == t // 60 * 60
    for bad in ("2026-02-29 10:00", "2026-13-01 10:00", "2026-01-01 24:00", "2026-01-01 10:60", "2026-1-01 10:00", "2026-01-01T10:00", "2026-01-01 10:00 ",
                "2026-01-01 1٠:00", None, 5, "", "2026-04-31 00:00", "2026-01-00 00:00"):
        assert E.minute_of(bad) == -1
    assert E.minute_of("2028-02-29 00:00") > 0


def test_typed_values():
    assert E.is_address("0x" + "aB" * 20)
    for bad in ("0x" + "ab" * 19, "0X" + "ab" * 20, "ab" * 21, "0x" + "zz" * 20, None, 5, "0x" + "ab" * 20 + " "):
        assert not E.is_address(bad)
    assert E.whole(3, 1, 3) and not any(E.whole(x, 0, 3) for x in (True, 1.0, "1", None, 4, -1))
    assert w(5) == E.word(5) and w(V) == E.word(V)


def test_the_operator_and_the_owner_are_not_outside_stakers():
    c = FakeChain()
    op, owner = c.people[V]
    c.strike(V, 20, 1)
    c.stake(V, "0x" + "55" * 20, 7)
    c.stake(V, owner, 40)
    c.stake(V, op, 50, day=20)
    c.stake(V, op, 60, day=21)
    r = judge(c, V, 20)
    assert (r["shares"], r["own"]) == (7, sorted([op, owner]))
    c.people[V] = (owner, owner)  # one account for both
    assert (judge(c, V, 20)["shares"], judge(c, V, 20)["own"]) == (57, [owner])
    c.shares = {(V, owner): c.shares[V, owner]}
    assert judge(c, V, 20)["shares"] == 0


def test_an_address_without_a_validator_gets_no_record():
    c = FakeChain()
    problem(lambda: judge(c, "0x" + "77" * 20, 20), "S_NO_VALIDATOR")


def test_a_promise_check_with_penalties_needs_three_requests():
    c = FakeChain()
    c.stake(V, c.everyone[1], 5)
    c.extra = [(c.block[16] + 9, V, 16, 500)]
    E.read_penalties(E.Chain(c.post), V, 14, 17, {d: c.block[d] for d in c.block})
    assert c.requests == 3
