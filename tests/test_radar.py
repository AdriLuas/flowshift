"""Offline smoke tests for the rotation/momentum math + a live check.

Run:  python3 tests/test_radar.py            (offline math tests)
      python3 tests/test_radar.py --live     (also fetches live CoinGecko data)
Exits non-zero on any failure. Stdlib only.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import radar  # noqa: E402

FAILURES = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail else ""))
    if not cond:
        FAILURES.append(name)


def offline():
    # momentum_score: price leads, turnover adds, outliers are capped.
    check("score flat/no turnover = 0", radar.momentum_score(0.0, 0.0) == 0.0)
    check("score +5% chg, 5% turnover = 6.0",
          radar.momentum_score(5.0, 0.05) == 6.0, str(radar.momentum_score(5.0, 0.05)))
    check("score caps +69% reconstitution jump at +15",
          radar.momentum_score(69.65, 0.0) == 15.0)
    check("score caps -40% at -15", radar.momentum_score(-40.0, 0.0) == -15.0)
    check("score tolerates None change", radar.momentum_score(None, 0.1) == 2.0)

    rows = [
        {"id": "a", "name": "A", "market_cap": 100e9, "change_24h": 2.0, "volume_24h": 5e9},
        {"id": "b", "name": "B", "market_cap": 10e9, "change_24h": -3.0, "volume_24h": 5e9},
        {"id": "c", "name": "C", "market_cap": 1e9, "change_24h": 50.0, "volume_24h": 0.0},
    ]
    ranked = radar.rank_sectors(rows)
    check("attention shares sum to 100",
          abs(sum(r["attention_share"] for r in ranked) - 100.0) < 0.05,
          str([r["attention_share"] for r in ranked]))
    check("turnover computed", ranked[0]["turnover"] >= 0)
    check("outlier flagged only for C",
          [r["id"] for r in ranked if r["outlier"]] == ["c"])
    check("ranks are 1..n in score order",
          [r["rank"] for r in ranked] == [1, 2, 3]
          and ranked[0]["score"] >= ranked[1]["score"] >= ranked[2]["score"])
    check("input rows not mutated", "score" not in rows[0])

    b = radar.breadth([{"change_24h": 1.0}, {"change_24h": -2.0},
                       {"change_24h": 3.0}, {"change_24h": None}])
    check("breadth pct_up/median/missing",
          b == {"n": 3, "missing": 1, "pct_up": 66.7, "median": 1.0}, str(b))
    check("breadth empty is honest None",
          radar.breadth([])["pct_up"] is None)
    check("buy_share", radar.buy_share(75, 25) == 75.0 and radar.buy_share(0, 0) is None)
    check("fmt_usd", radar.fmt_usd(1.7e12) == "$1.70T" and radar.fmt_usd(None) == "n/a")


def live():
    r = radar.build_radar()
    check("live: sectors ranked", len(r["sectors"]) >= 8,
          f"{len(r['sectors'])} sectors; top={r['sectors'][0]['name'] if r['sectors'] else '-'}")
    check("live: solana tokens", r["solana"]["tradeable_count"] >= 50,
          f"{r['solana']['tradeable_count']} tradeable")
    check("live: trending pools", len(r["pools"]) >= 5, f"{len(r['pools'])} pools")
    check("live: brief has sources", "## Sources" in r["brief_markdown"])
    print("\n--- share text ---\n" + r["share_text"])


if __name__ == "__main__":
    offline()
    if "--live" in sys.argv:
        live()
    print(f"\n{len(FAILURES)} failure(s)")
    sys.exit(1 if FAILURES else 0)
