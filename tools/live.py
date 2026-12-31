"""Live helper: puts the two copies on GenLayer Studio and sends single calls. Test GEN only.

  python tools/live.py deploy [real|rehearsal]   both copies, or one (addresses go to live.json)
  python tools/live.py call real|rehearsal ROLE FUNCTION 'JSON list of values' [GEN]
"""
import json
import sys
from pathlib import Path

import studio as S

ROOT = Path(__file__).resolve().parents[1]
BOOK = ROOT / "live.json"
CODE = (ROOT / "contracts" / "validator_uptime_promise.py").read_text()
START = {"real": [22, 1313613, 0x6B350465, False], "rehearsal": [2, 942823, 1796907937, True]}


def book():
    return json.loads(BOOK.read_text()) if BOOK.exists() else {}


def role(name):
    if name not in S.ACCTS:
        try:
            S.load_account("vup", name)
        except (FileNotFoundError, KeyError):
            S.make_accounts("vup", [name], fund=2000)
    return S.ACCTS[name][1].address


def call(copy, who, fn, args, gen=0):
    role(who)
    tx, r = S.send(who, book()[copy], fn, args, int(gen * S.G))
    votes = list(r["votes"].values())
    return {"copy": copy, "who": who, "fn": fn, "args": args, "tx": tx, "status": r["status"], "execution": r["execution"],
            "votes": {k: votes.count(k) for k in set(votes)}, "result": r["result"]}


if __name__ == "__main__":
    if sys.argv[1] == "deploy":
        role("maker")
        b = book()
        for name, args in ((n, START[n]) for n in sys.argv[2:] or START):
            tx, address, r = S.deploy("maker", CODE, args)
            print(name, address, tx, r["status"], r["execution"], r["result"] if r["execution"] != "SUCCESS" else "")
            b = {**book(), name: address}
            BOOK.write_text(json.dumps(b, indent=1))
    else:
        copy, who, fn, args = sys.argv[2:6]
        print(json.dumps(call(copy, who, fn, json.loads(args), float(sys.argv[6]) if len(sys.argv) > 6 else 0), indent=1))
