"""Shared helpers. The chain is mocked by fakechain.py: no network and no Studio."""
import json
import types
from pathlib import Path

import pytest

from .fakechain import FakeChain

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = str(ROOT / "contracts" / "validator_uptime_promise.py")
GEN = 10 ** 18


def engine():
    src = Path(CONTRACT).read_text()
    ns = {}
    exec(compile(src[src.index("# ==== engine: begin"):src.index("# ==== engine: end")], "engine", "exec"), ns)
    ns["PAUSE"] = 1  # the tests need no real pause
    return types.SimpleNamespace(**ns)


E = engine()


def addr(a):
    return a if isinstance(a, str) else "0x" + bytes(a).hex()


def refused(fn, code):
    with pytest.raises(Exception) as e:
        fn()
    assert code in str(e.value), str(e.value)


class Desk:
    """The contract, the pretend chain and the people."""

    def __init__(self, vm, deploy, people, rehearsal=False):
        self.vm, self.chain, self.sent = vm, FakeChain(), []
        self.op, self.s1, self.s2, self.eve = people
        self.v, self.w = self.chain.everyone[0], self.chain.everyone[1]
        self.chain.people[self.v] = (addr(self.op), "0x" + "99" * 20)
        vm._live_web_handler = self._web
        vm._gl_call_hook = self._hook
        vm.warp("2026-12-31T12:00:00.000000Z")
        vm.sender = self.op
        c = self.chain
        self.c = deploy(CONTRACT, c.first, c.block[c.first], c.time[c.first], rehearsal)

    def _web(self, data):
        assert data["url"] == E.RPC and data["method"] == "POST"
        body = data.get("body")
        status, text = self.chain.post(body.decode() if isinstance(body, bytes) else body)
        return {"ok": {"response": {"status": status, "headers": {}, "body": text.encode()}}}

    def _hook(self, vm, request):
        if "EthSend" in request:
            self.sent.append((addr(request["EthSend"]["address"].as_bytes if hasattr(request["EthSend"]["address"], "as_bytes") else request["EthSend"]["address"]), int(request["EthSend"]["value"])))
            return {"ok": None}
        return None

    def as_(self, who):
        self.vm.sender = who
        self.vm.value = 0
        return self.c

    def fund(self, who, gen):
        self.vm.sender = who
        self.vm.value = gen * GEN
        r = self.c.fund()
        self.vm.value = 0
        return r

    def open(self, first=None, days=3, deposit=100, free=1, parts=(5, 10, 50), v=None, who=None):
        who = who or self.op
        self.fund(who, deposit)
        return self.as_(who).open_promise(v or self.v, deposit * GEN, first or self.chain.today + 1, days, free, *parts)

    def read(self, *days, v=None):
        out = []
        for d in days:
            for n in (d - 1, d):
                try:
                    self.c.get_network_day(n)
                except Exception:
                    self.c.read_network_day(n)
            out.append(self.c.read_validator_day(v or self.v, d))
        return out

    def balance(self, who):
        return int(self.c.balance_of(addr(who))["balance"])


@pytest.fixture
def people(direct_alice, direct_bob, direct_charlie, direct_owner):
    return direct_alice, direct_bob, direct_charlie, direct_owner


@pytest.fixture
def desk(direct_vm, direct_deploy, people):
    return Desk(direct_vm, direct_deploy, people)


@pytest.fixture
def old(direct_vm, direct_deploy, people):
    return Desk(direct_vm, direct_deploy, people, rehearsal=True)


__all__ = ["CONTRACT", "Desk", "E", "FakeChain", "GEN", "ROOT", "addr", "desk", "json", "old", "people", "pytest", "refused"]
