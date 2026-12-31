"""The contract itself: who may do what, and where every coin goes."""
import random

from .common import *  # noqa


def finish(desk, first, last):
    desk.chain.today = last + 4
    desk.read(*range(first, last + 1))
    s = desk.c.settle(1)
    desk.c.read_network_day(last + 1)
    return s, desk.c.check_penalties(1)


def test_two_moved_penalties_cost_only_the_missed_duties(desk):
    """The payment that was wrong in the third attack."""
    c = desk.chain
    c.stake(desk.v, addr(desk.s1), 30)
    desk.open(free=0)  # days 31 to 33
    c.strike(desk.v, 32, 1, at=3, penalty_day=31)
    c.strike(desk.v, 33, 1, at=3, penalty_day=32)
    s, p = finish(desk, 31, 33)
    assert [x["result"] for x in s["settled"]] == ["SERVED", "MISSED", "MISSED"]
    assert p["serious"] == [] and p["to_stakers"] == str(2 * desk_part(p)) and int(p["given_back"]) == int(p["deposit"]) - 2 * desk_part(p)


def desk_part(p):
    return int(p["deposit"]) * p["missed_percent"] // 100


def test_two_serious_penalties_cost_the_part_once(desk):
    c = desk.chain
    c.stake(desk.v, addr(desk.s1), 30)
    desk.open(free=0)
    c.extra = [(c.block[31] + 5, desk.v, 31, 500), (c.block[33] + 5, desk.v, 33, 1000)]
    _, p = finish(desk, 31, 33)
    assert p["serious"] == [{"day": 33, "extra": 1500, "to_stakers": str(int(p["deposit"]) * p["penalty_percent"] // 100), "nobody_staked": False}]


def test_from_promise_to_payment(desk):
    c = desk.chain
    c.stake(desk.v, addr(desk.s1), 30)
    c.stake(desk.v, addr(desk.s2), 10)
    p = desk.open(free=1)
    assert (p["first_day"], p["last_day"], p["checked"], p["state"], desk.balance(desk.op)) == (31, 33, True, "RUNNING", 0)
    c.strike(desk.v, 32, 3)
    c.extra = [(c.block[31] + 5, desk.v, 31, 500)]
    s, p = finish(desk, 31, 33)
    assert [(x["result"], x["to_stakers"]) for x in s["settled"]] == [("SERVED", "0"), ("SUSPENDED", str(10 * GEN)), ("SUSPENDED", str(10 * GEN))]
    assert p["serious"] == [{"day": 31, "extra": 500, "to_stakers": str(50 * GEN), "nobody_staked": False}]
    assert p["state"] == "CLOSED" and p["given_back"] == str(30 * GEN) and desk.balance(desk.op) == 30 * GEN
    desk.as_(desk.eve)
    assert desk.c.collect(1, 32, addr(desk.s1))["collected"] == str(75 * GEN // 10) and desk.vm.run_validator() is True
    refused(lambda: desk.c.collect(1, 32, addr(desk.s1)), "C_NOTHING")
    refused(lambda: desk.c.collect(1, 32, addr(desk.eve)), "C_NOT_STAKED")
    for d in (34, 30, "32", True):
        refused(lambda: desk.c.collect(1, d, addr(desk.s1)), "C_NOTHING")
    assert desk.c.collect(1, 31, addr(desk.s1).upper().replace("0X", "0x"))["collected"] == str(375 * GEN // 10)
    refused(lambda: desk.c.withdraw(), "C_NOTHING")
    desk.as_(desk.s1).withdraw()
    refused(lambda: desk.c.withdraw(), "C_NOTHING")
    assert desk.sent == [(addr(desk.s1), 45 * GEN)]
    for fn in (lambda: desk.c.settle(1), lambda: desk.c.check_penalties(1), lambda: desk.as_(desk.op).give_notice(1)):
        refused(fn, "C_ENDED")
    x = desk.c.get_promise(1)
    assert [d["result"] for d in x["days"]] == ["SERVED", "SUSPENDED", "SUSPENDED"] and len(x["pots"]) == 3


def test_every_reading_needs_agreement(desk):
    c = desk.chain
    c.today = 40
    c.strike(desk.v, 31, 1)
    c.stake(desk.v, addr(desk.s1), 5)

    def differs(change):
        assert desk.vm.run_validator() is True
        good, c.break_with = c.break_with, change
        assert desk.vm.run_validator() is False
        c.break_with = good

    desk.c.read_network_day(30)
    differs(lambda q, r: [] if isinstance(r, list) and q["params"][0]["address"] == E.STAKING else r)
    desk.c.read_network_day(31)
    c.strike(c.everyone[4], 31, 1)  # one more missed duty is another answer
    assert desk.vm.run_validator() is False
    c.strikes.pop()
    assert desk.vm.run_validator() is True
    desk.c.read_validator_day(desk.v, 31)
    c.stake(desk.v, addr(desk.s2), 1)
    assert desk.vm.run_validator() is False  # one share more is another answer
    c.shares.pop((desk.v, addr(desk.s2)))
    c.busy = 99
    assert desk.vm.run_validator() is False


def test_nothing_is_stored_when_the_chain_is_silent(desk):
    desk.chain.today = 40
    desk.chain.busy = 10 ** 6
    refused(lambda: desk.c.read_network_day(30), "S_BUSY")
    desk.fund(desk.op, 5)
    refused(lambda: desk.c.open_promise(desk.v, 5 * GEN, 41, 3, 0, 1, 1, 1), "S_BUSY")
    desk.chain.busy = 0
    assert desk.balance(desk.op) == 5 * GEN and desk.c.recent_promises(0, 10)["total"] == 0
    refused(lambda: desk.c.get_network_day(30), "C_READ_FIRST")
    refused(lambda: desk.c.read_validator_day(desk.v, 30), "C_READ_FIRST")
    desk.c.read_network_day(30)
    refused(lambda: desk.c.read_validator_day(desk.v, 30), "C_READ_FIRST")  # the day before is needed too
    n, first = desk.chain.requests, desk.c.get_network_day(30)
    assert desk.c.read_network_day(30) == first and desk.chain.requests == n  # not read again
    refused(lambda: desk.c.read_network_day(39), "S_NOT_YET")
    for d in (9, True, "30", None, -1):
        refused(lambda: desk.c.read_network_day(d), "C_DAY")
    for d in (10, True, "30"):
        refused(lambda: desk.c.read_validator_day(desk.v, d), "C_DAY")
    refused(lambda: desk.c.read_validator_day("0x12", 30), "C_ADDRESS")


def test_who_may_promise_and_what(desk):
    desk.fund(desk.eve, 100)
    refused(lambda: desk.c.open_promise(desk.v, 100 * GEN, 31, 3, 0, 1, 1, 1), "C_NOT_YOURS")
    refused(lambda: desk.c.open_promise("0x" + "12" * 20, 100 * GEN, 31, 3, 0, 1, 1, 1), "C_VALIDATOR")
    desk.fund(desk.op, 100)
    good = [desk.v, 100 * GEN, 31, 3, 0, 5, 10, 50]
    for i, values, code in ((0, ("x", None), "C_ADDRESS"), (1, (0, GEN - 1, True, "5"), "C_DEPOSIT"), (1, (101 * GEN,), "C_BALANCE"),
                            (2, (30, 29, 38, 11), "C_DAY"), (2, (10, True, "31", -1), "C_DAY"), (3, (1, 31, True, "3"), "C_DAYS"), (4, (-1, 6, True, "0"), "C_FREE"),
                            (5, (0, 11, 101, True), "C_PERCENT"), (6, (4, 51, 101), "C_PERCENT"), (7, (9, 101, 0), "C_PERCENT")):
        for v in values:
            refused(lambda: desk.c.open_promise(*good[:i], v, *good[i + 1:]), code)
    assert desk.balance(desk.op) == 100 * GEN
    p = desk.c.open_promise(*good[:2], 37, *good[3:])
    assert p["first_day"] == 37 and desk.balance(desk.op) == 0
    # the owner may promise too, and a deposit can come from what an earlier promise gave back
    desk.chain.people[desk.w] = ("0x" + "98" * 20, addr(desk.eve))
    assert desk.as_(desk.eve).open_promise(desk.w, 60 * GEN, 31, 2, 0, 1, 2, 3)["promise"] == 2
    assert desk.balance(desk.eve) == 40 * GEN


def test_days_are_settled_in_order(desk):
    c = desk.chain
    c.stake(desk.v, addr(desk.s1), 1)
    for d in (31, 32, 33):
        c.strike(desk.v, d, 1)
    desk.open(free=1)
    refused(lambda: desk.c.settle(1), "C_READ_FIRST")
    c.today = 37
    desk.read(33)
    refused(lambda: desk.c.settle(1), "C_READ_FIRST")  # day 33 alone would use the free day on the wrong day
    desk.read(31)
    assert [x["day"] for x in desk.c.settle(1)["settled"]] == [31]
    refused(lambda: desk.c.check_penalties(1), "C_READ_FIRST")
    desk.read(32)
    assert [(x["day"], x["percent"]) for x in desk.c.settle(1)["settled"]] == [(32, 5), (33, 5)]
    refused(lambda: desk.c.settle(1), "C_ALL_DONE")
    refused(lambda: desk.c.check_penalties(1), "C_READ_FIRST")  # network day 34 is needed
    c.today = 35
    refused(lambda: desk.c.read_network_day(34), "S_NOT_YET")
    c.today = 36
    desk.c.read_network_day(34)
    assert desk.c.check_penalties(1)["given_back"] == str(90 * GEN)
    for n in (0, 2, True, "1", None):
        refused(lambda: desk.c.settle(n), "C_NUMBER")


def test_shares_of_that_day_count(desk):
    c = desk.chain
    c.stake(desk.v, addr(desk.s1), 10, 25)
    c.stake(desk.v, addr(desk.s1), 0, 32)  # left on day 32
    c.stake(desk.v, addr(desk.s2), 30, 32)  # came on day 32
    c.strike(desk.v, 31, 3)
    desk.open(free=0)
    c.today = 37
    desk.read(31, 32, 33)
    desk.c.settle(1)
    assert desk.c.collect(1, 31, addr(desk.s1))["collected"] == str(10 * GEN)
    refused(lambda: desk.c.collect(1, 31, addr(desk.s2)), "C_NOT_STAKED")
    refused(lambda: desk.c.collect(1, 32, addr(desk.s1)), "C_NOT_STAKED")
    assert desk.c.collect(1, 32, addr(desk.s2))["collected"] == str(10 * GEN)


def test_nobody_staked(desk):
    desk.chain.strike(desk.v, 31, 3)
    desk.open(free=0)
    s, p = finish(desk, 31, 33)
    assert [x["nobody_staked"] for x in s["settled"]] == [True, True, False] and p["given_back"] == str(100 * GEN) and p["pots"] == []


def test_a_deposit_runs_out(desk):
    c = desk.chain
    c.stake(desk.v, addr(desk.s1), 3)
    for d in (31, 33, 35):
        c.strike(desk.v, d, 3)
    desk.open(days=6, parts=(1, 40, 90), deposit=10)
    s, p = finish(desk, 31, 36)
    assert [int(x["to_stakers"]) // GEN for x in s["settled"]] == [4, 4, 2, 0, 0, 0] and p["given_back"] == "0" and desk.balance(desk.op) == 0


def test_notice(desk):
    desk.open(days=30)
    refused(lambda: desk.as_(desk.eve).give_notice(1), "C_NOT_YOURS")
    desk.as_(desk.op)
    p = desk.c.give_notice(1)
    assert (p["last_day"], p["notice"]) == (37, True)
    refused(lambda: desk.c.give_notice(1), "C_NOTICE")
    desk.chain.strike(desk.v, 36, 3)
    desk.chain.stake(desk.v, addr(desk.s1), 3)
    s, p = finish(desk, 31, 37)
    assert p["given_back"] == str(80 * GEN)  # days inside the notice time still count


def test_the_validators_own_notes(desk):
    desk.chain.strike(desk.v, 32, 3)
    desk.open()
    finish(desk, 31, 33)
    desk.vm.warp("2027-06-01T00:00:00Z")
    c, day = desk.chain, E.iso
    t = lambda d, plus=0: day(c.time[d] + plus)[:16].replace("T", " ")  # noqa: E731
    say = lambda d=32, a=None, b=None, why="NETWORK_PROVIDER": desk.c.explain(1, d, a or t(32, 60), b or t(32, 3600), why)  # noqa: E731
    refused(lambda: desk.as_(desk.eve).explain(1, 32, t(32), t(33), "SERVER"), "C_NOT_YOURS")
    desk.as_(desk.op)
    for d in (31, 34, "32", True):
        refused(lambda: say(d), "C_NO_BAD_DAY")
    for a, b in ((t(32, 7200), t(32, 60)), ("yesterday", None), (t(33), t(34)), (t(29), t(30)), (None, "2027-07-01 00:00")):
        refused(lambda: say(a=a, b=b), "C_TIME")
    refused(lambda: say(why="ALIENS"), "C_CAUSE")
    before = desk.c.get_promise(1)
    for _ in range(3):
        say()
    refused(say, "C_NOTES")
    after = desk.c.get_promise(1)
    assert [len(d["notes"]) for d in after["days"]] == [0, 3, 0]
    for x in (before, after):
        for d in x["days"]:
            d.pop("notes")
    assert before == after
    assert say(33, t(32, 5), t(33, 5))["notes"][0]["cause"] == "NETWORK_PROVIDER"


def test_taking_back(desk):
    desk.chain.stake(desk.v, addr(desk.s1), 1)
    desk.chain.stake(desk.v, addr(desk.s2), 1)
    desk.chain.strike(desk.v, 31, 3)
    desk.open(free=0)
    refused(lambda: desk.as_(desk.eve).take_back(1), "C_NOT_YOURS")
    desk.as_(desk.op)
    desk.vm.warp("2027-03-01T11:59:59Z")
    refused(lambda: desk.c.take_back(1), "C_WAIT")
    desk.chain.today = 37
    desk.read(31)
    desk.c.settle(1)  # a settled day starts the waiting time again
    desk.vm.warp("2027-04-30T11:59:58Z")
    refused(lambda: desk.c.take_back(1), "C_WAIT")
    desk.vm.warp("2027-04-30T11:59:59Z")
    p = desk.c.take_back(1)
    assert (p["state"], p["given_back"]) == ("UNFINISHED", str(90 * GEN))
    refused(lambda: desk.c.settle(1), "C_ENDED")
    assert desk.c.collect(1, 31, addr(desk.s1))["collected"] == str(5 * GEN)
    desk.vm.warp("2027-07-29T11:59:58Z")
    refused(lambda: desk.c.take_back(1), "C_WAIT")
    desk.vm.warp("2027-07-29T11:59:59Z")
    p = desk.c.take_back(1)
    assert (p["state"], p["unclaimed"], desk.balance(desk.op)) == ("TAKEN_BACK", str(5 * GEN), 95 * GEN)
    refused(lambda: desk.c.collect(1, 31, addr(desk.s2)), "C_TOO_LATE")
    refused(lambda: desk.c.take_back(1), "C_ENDED")


def test_the_rehearsal_copy(old, direct_deploy=None):
    s = old.c.settings()
    assert s["rehearsal"] is True and s["wait_unread_seconds"] == 3600
    old.fund(old.eve, 100)
    p = old.c.open_promise(old.v, 100 * GEN, 12, 10, 0, 5, 10, 50)  # past days, somebody else's validator
    assert (p["checked"], p["first_day"], p["last_day"]) == (False, 12, 21)
    refused(lambda: old.c.open_promise(old.v, GEN, 10, 10, 0, 5, 10, 50), "C_DAY")


def test_lists(desk):
    desk.chain.today = 45
    desk.chain.strike(desk.v, 35)
    desk.read(*range(31, 43))
    t = desk.c.track_record(desk.v, 0, 5)
    assert t["total"] == 12 and [x["day"] for x in t["days"]] == [42, 41, 40, 39, 38] and t["results"]["SERVED"] == 11 and t["results"]["MISSED"] == 1
    assert [x["day"] for x in desk.c.track_record(desk.v, 10, 10)["days"]] == [32, 31] and desk.c.track_record(desk.w, 0, 10)["total"] == 0
    for _ in range(3):
        desk.open(deposit=1)
    assert [p["promise"] for p in desk.c.recent_promises(1, 10)["promises"]] == [2, 1]
    assert [p["promise"] for p in desk.c.promises_of(desk.v, 0, 2)["promises"]] == [3, 2] and desk.c.promises_of(desk.w, 0, 2)["total"] == 0
    for a in ((-1, 5), (0, 0), (0, 11), (True, 5)):
        refused(lambda: desk.c.recent_promises(*a), "C_PAGE")
    assert set(desk.c.rules()["results"]) == set(E.RESULTS)


@pytest.mark.parametrize("seed", range(12))
def test_no_coin_is_lost_or_made(desk, seed):
    """Random stories: at every step the money inside equals the money put in minus the money sent out."""
    r, c = random.Random(seed), desk.chain
    c.today = 30
    people = [addr(x) for x in (desk.s1, desk.s2, desk.eve)] + ["0x" + format(0xF0 + i, "040x") for i in range(4)]
    for who in people[: r.randrange(0, 8)]:
        c.stake(desk.v, who, r.randrange(1, 10 ** 21), r.choice((0, 0, 31, 33)))
    days = r.randrange(2, 12)
    parts = sorted(r.randrange(1, 101) for _ in range(3))
    desk.open(days=days, deposit=r.randrange(1, 90), free=r.randrange(0, 3), parts=parts)
    put = int(desk.c.get_promise(1)["deposit"])
    for d in range(30, 31 + days):
        k = r.choice((0, 0, 0, 1, 2, 3, 5))
        c.strike(desk.v, d, k)
        if r.random() < .15:
            c.active[d] = c.everyone[1:]
        if r.random() < .1:
            c.extra.append((c.block[d] + 7, desk.v, d, 500))
        if r.random() < .15:
            for v in c.everyone[1:6]:
                c.strike(v, d)

    def inside():
        p = desk.c.get_promise(1)
        pots = sum(int(x["amount"]) - int(x["paid"]) for x in p["pots"])
        assert all(0 <= int(x["paid"]) <= int(x["amount"]) for x in p["pots"])
        return int(p["left"]) + pots * (p["state"] != "TAKEN_BACK") + sum(desk.balance(x) for x in people + [addr(desk.op)])

    assert inside() == put
    s, p = finish(desk, 31, 30 + days)
    assert inside() == put and int(p["given_back"]) + int(p["to_stakers"]) == put
    for x in desk.c.get_promise(1)["pots"]:
        for who in people:
            try:
                desk.c.collect(1, x["day"], who)
            except Exception as e:
                assert "C_NOTHING" in str(e) or "C_NOT_STAKED" in str(e)
        assert inside() == put
    for x in desk.c.get_promise(1)["pots"]:
        assert int(x["amount"]) - int(x["paid"]) < 8  # only what rounding down leaves
    desk.vm.warp("2028-01-01T00:00:00Z")
    desk.as_(desk.op).take_back(1)
    assert inside() == put


@pytest.mark.parametrize("first", [12, 20, 27])
def test_next_step_leads_every_promise_to_its_end(old, first):
    """Whoever follows next_step() reaches the end, also when earlier days were never read."""
    c = old.chain
    c.today = 40
    c.strike(old.v, first + 1, 3)
    old.open(first=first, days=3)
    said = []
    for _ in range(60):
        n = old.c.next_step(1)
        if not n["call"]:
            break
        said.append(n["call"])
        getattr(old.as_(old.eve), n["call"])(*n["args"])
    p = old.c.get_promise(1)
    assert p["state"] == "CLOSED" and len(p["days"]) == 3 and p["days"][1]["result"] == "SUSPENDED"
    assert old.c.get_validator_day(old.v, first + 1)["strikes"] == 3
    refused(lambda: old.c.get_validator_day(old.v, first + 9), "C_READ_FIRST")
    refused(lambda: old.c.next_step(2), "C_NUMBER")
    assert said.count("read_validator_day") == 3 and said[-1] == "check_penalties"


def test_the_validator_is_not_paid_from_its_own_deposit(desk):
    c = desk.chain
    c.stake(desk.v, addr(desk.op), 30)
    c.stake(desk.v, addr(desk.s1), 10)
    c.strike(desk.v, 31, 3)
    desk.open()
    finish(desk, 31, 33)
    refused(lambda: desk.c.collect(1, 31, addr(desk.op)), "C_OWN")
    assert desk.c.collect(1, 31, addr(desk.s1))["collected"] == str(10 * GEN)


def test_a_day_is_read_only_once(desk):
    c = desk.chain
    c.today = 40
    first = desk.read(31)[0]
    c.strike(desk.v, 31, 3)
    n = c.requests
    assert desk.c.read_validator_day(desk.v, 31) == first and c.requests == n
    assert desk.c.track_record(desk.v, 0, 10)["total"] == 1


def test_a_rehearsal_starts_at_most_seven_days_ahead_too(old):
    today = old.chain.today
    old.fund(old.eve, 100)
    old.as_(old.eve)
    for first in (today + 8, 10 ** 9):
        refused(lambda: old.c.open_promise(old.v, 5 * GEN, first, 3, 0, 1, 1, 1), "C_DAY")
    assert old.c.open_promise(old.v, 5 * GEN, today + 7, 3, 0, 1, 1, 1)["first_day"] == today + 7
