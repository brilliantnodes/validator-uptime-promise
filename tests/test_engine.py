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
    assert {E.E_DAY} == set(EV.values())


@pytest.mark.parametrize("today,before,active,result", [
    (0, 0, True, "SERVED"), (0, 0, False, "ABSENT"), (1, 0, True, "MISSED"), (2, 2, True, "MISSED"), (3, 0, True, "SUSPENDED"), (4, 0, True, "SUSPENDED"),
    (0, 3, False, "SUSPENDED"), (0, 3, True, "SUSPENDED"), (1, 3, True, "SUSPENDED"), (0, 2, False, "ABSENT"), (0, 2, True, "SERVED"), (1, 0, False, "MISSED")])
def test_results(today, before, active, result):
    c = FakeChain()
    c.strike(V, 20, today)
    c.strike(V, 19, before)
    if not active:
        c.active[20] = c.everyone[1:]
    c.stake(V, "0x" + "55" * 20, 7)
    r = judge(c, V, 20)
    assert (r["result"], r["strikes"], r["strikes_before"]) == (result, today, before)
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
    assert judge(c, V, 19)["result"] == "EXCUSED" and judge(c, V, 20)["result"] == "EXCUSED" and judge(c, V, 21)["result"] == "SERVED"
    c.strike(V, 20, 3)  # new missed duties on the next day are its own
    assert judge(c, V, 20)["result"] == "SUSPENDED"


def test_edges_of_a_day():
    c = FakeChain()
    c.strike(V, 20, 1, at=0)
    c.strike(V, 20, 1, at=999)
    r = judge(c, V, 20)
    assert (r["result"], r["strikes"]) == ("MISSED", 2)
    assert (judge(c, V, 21)["result"], judge(c, V, 19)["result"]) == ("SERVED", "SERVED")


def test_a_day_waits_for_the_next_one():
    c = FakeChain()
    k = E.Chain(c.post)
    c.today = 21
    problem(lambda: net(k, c, 20), "S_NOT_YET")
    c.today = 22
    assert net(k, c, 20)["ready_block"] == c.block[22]
    far = FakeChain(days=700, size=1000)
    far.today = 690
    problem(lambda: E.read_network(E.Chain(far.post), far.block[10], 600), "S_FAR")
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
    problem(lambda: E.outside_shares(k, V, [(k.ask([E.view_of(E.holder_calls(V), c.block[21])])[0], 20, c.block[21])]), "S_ANSWER")


def test_penalties():
    c = FakeChain()
    starts = {d: c.block[d] for d in c.block}
    k = E.Chain(c.post)
    c.stake(V, "0x" + "55" * 20, 7)
    look = lambda a, b: [(x["day"], x["extra"], x["shares"]) for x in E.read_penalties(k, V, a, b, starts)["serious"]]  # noqa: E731
    c.strike(V, 15, 4)
    # a duty missed in the first minutes of day 17 whose penalty belongs to day 16 (seen twice on Clarke)
    c.strike(V, 17, 1, at=3, penalty_day=16)
    assert look(15, 17) == [] and look(12, 14) == [] and look(16, 16) == [] and look(17, 18) == []
    c.extra = [(c.block[16] + 9, V, 16, 500), (c.block[18] + 9, V, 18, 100), (c.block[19], V, 15, 100), (c.block[21], V, 17, 700), (c.block[15], c.everyone[1], 15, 500)]
    assert look(15, 16) == [(16, 600, 7)]  # one for the whole promise
    assert look(15, 15) == [] and look(16, 16) == [(16, 500, 7)] and look(18, 18) == [(18, 100, 7)]
    c.extra = [(c.block[21], V, 17, 700)]
    assert look(17, 17) == [] and look(17, 18) == [(17, 600, 7)]  # booked after the last look's block: too late; in that block: counted
    c.extra = [(c.block[15], V, 15, 1)]
    assert look(15, 15) == [(15, 1, 7)] and look(14, 16) == [(15, 1, 7)]


def test_penalties_that_move_two_days_running_are_not_serious():
    """The case that failed in the third attack: one missed duty on day 19 booked on day 18, one of day 20 booked on day 19."""
    c = FakeChain()
    starts = {d: c.block[d] for d in c.block}
    c.strike(V, 19, 1, at=3, penalty_day=18)
    c.strike(V, 20, 1, at=3, penalty_day=19)
    for a in range(14, 20):
        for b in range(a, 20):
            assert E.read_penalties(E.Chain(c.post), V, a, b, starts)["serious"] == [], (a, b)


def test_moved_penalties_never_look_serious_and_a_large_one_is_found():
    r = random.Random(11)
    for _ in range(4000):
        a = 10
        b = a + r.randrange(0, 30)
        total, strikes = {d: 0 for d in range(a - 2, b + 5)}, {d: 0 for d in range(a - 2, b + 5)}
        for d in range(a - 1, b + 4):
            for _ in range(r.choice((0, 0, 0, 1, 2, 3, 4))):
                strikes[d] += 1
                total[d - (r.random() < .5)] += 100
        assert E.serious_penalty(total, strikes, a, b, 100) == (0, 0)
        hidden = 100 * sum(strikes[d] for d in range(a, b + 2)) - sum(total[d] for d in range(a, b + 1))
        day = r.randrange(a, b + 1)
        alone = {d: 100 * strikes[d] for d in strikes}  # nothing moved: the day is exact
        assert E.serious_penalty({**alone, day: alone[day] + 100 * strikes[b + 1] + 100}, strikes, a, b, 100) == (day, 100)
        for size in (hidden, hidden + 1, hidden + 500):
            got = E.serious_penalty({**total, day: total[day] + size}, strikes, a, b, 100)
            assert got[1] == size - hidden and (got[1] == 0 or a <= got[0] <= b)
        assert E.serious_penalty({**total, day: total[day] + 5000}, strikes, a, b, 100)[0] == day


def test_the_day_that_gets_a_serious_penalty():
    f = lambda t, s: E.serious_penalty(dict(enumerate(t, 5)), dict(enumerate(s, 5)), 5, 7, 100)  # noqa: E731
    assert f([100, 100, 0, 0], [0, 0, 0, 0]) == (5, 200)  # equal: the earliest
    assert f([100, 300, 0, 0], [1, 1, 0, 0]) == (6, 200)
    assert f([0, 500, 0, 900], [0, 0, 0, 2]) == (6, 300)  # the day after the promise: its duties are taken off, its penalties do not count
    assert f([0, 200, 0, 0], [0, 0, 0, 2]) == (0, 0)
    assert f([100, 100, 100, 0], [0, 0, 1, 1]) == (5, 100)  # day 8 was booked on day 7, day 7 on day 6
    assert f([100, 0, 500, 0], [0, 1, 0, 0]) == (7, 500)


def test_a_changed_size_of_the_ordinary_penalty_judges_nothing():
    c = FakeChain()
    starts = {d: c.block[d] for d in c.block}
    c.each = {17: 200, 18: 200, 19: 200}
    problem(lambda: E.read_penalties(E.Chain(c.post), V, 14, 16, starts), "S_RULES")
    assert E.read_penalties(E.Chain(c.post), V, 13, 13, starts)["serious"] == []


def test_the_longest_promise_is_still_one_small_request():
    c = FakeChain()
    c.today = 50
    for d in range(12, 42):
        c.strike(V, d, 2)
    assert E.read_penalties(E.Chain(c.post), V, 12, 41, c.block)["serious"] == []
    assert c.requests == 1 and not any(q["method"] == "eth_getLogs" for q in c.log)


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
    c.extra = [(c.block[d], V, d, 100) for d in (14, 15, 16)]
    assert cost(lambda: E.read_penalties(k, V, 12, 20, starts)) == 3


def test_days_with_very_many_blocks():
    c = FakeChain(days=30, size=130000)
    c.today = 30
    assert net(E.Chain(c.post), c, 20)["ready_block"] == c.block[22]


def test_a_cut_list_of_days_stores_nothing():
    c = FakeChain()
    for cut in (lambda r: [], lambda r: r[1:], lambda r: r[:1], lambda r: r[:1] + r[2:]):
        c.break_with = lambda q, r, cut=cut: cut(r) if isinstance(r, list) else r
        with pytest.raises(E.Problem):
            E.read_network(E.Chain(c.post), c.block[20], 20)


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
    assert [E.charge_for(r, p)[0] for r in ("SUSPENDED", "ABSENT", "EXCUSED", "SERVED")] == [10, 10, 0, 0]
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
