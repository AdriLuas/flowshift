"""FlowShift — Where Solana Money Is Moving — data + analysis layer.

CoinGecko is the core dataset:
  GET /coins/categories                     -> narrative sector market cap,
                                               24h market-cap change, 24h volume
  GET /coins/markets?category=solana-ecosystem
                                            -> Solana-ecosystem tokens with
                                               24h / 7d / 30d price changes
  GET /global                               -> total market context

Solana on-chain attention comes from GeckoTerminal's public API
(CoinGecko's on-chain dataset; CoinGecko's own onchain pools endpoints
return HTTP 401 without a key):
  GET api.geckoterminal.com/api/v2/networks/solana/trending_pools

Honesty rules baked in:
- Periods are labelled exactly as the API labels them (24h / 7d / 30d).
  No week-over-week history is invented: the free API does not return
  historical category snapshots, so "rotation" here = current momentum +
  share of 24h volume ("share of attention"), not a fabricated time series.
- Category market-cap change can jump when CoinGecko reclassifies category
  membership, so |change| > 15% in 24h is flagged as a likely
  reconstitution outlier instead of being sold as pure price momentum.
- Every figure in the brief carries its source endpoint + fetch timestamp.
- Functions return None / [] on failure; the caller reports the gap.
"""

import json
import os
import statistics
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

CG_BASE = "https://api.coingecko.com/api/v3"
GT_BASE = "https://api.geckoterminal.com/api/v2"

# Narratives that actually trade on Solana (CoinGecko category ids,
# verified live against /coins/categories). Solana Ecosystem itself is
# tracked separately via /coins/markets because /coins/categories reports
# market_cap=0 / change=null for it.
SECTORS = [
    ("solana-meme-coins", "Solana Meme"),
    ("meme-token", "Meme (all chains)"),
    ("ai-agents", "AI Agents"),
    ("artificial-intelligence", "Artificial Intelligence"),
    ("decentralized-finance-defi", "DeFi"),
    ("depin", "DePIN"),
    ("gaming", "Gaming (GameFi)"),
    ("real-world-assets-rwa", "Real World Assets (RWA)"),
    ("prediction-markets", "Prediction Markets"),
    ("non-fungible-tokens-nft", "NFT"),
    ("liquid-staking", "Liquid Staking"),
    ("oracle", "Oracle"),
]

STABLECOINS = {"usdt", "usdc", "dai", "usds", "usde", "pyusd", "fdusd",
               "tusd", "usdd", "gusd", "frax", "lusd", "usdp", "eurc"}
OUTLIER_PCT = 15.0


# ------------------------------------------------------------------ fetching

def _get_json(url, headers=None, timeout=25):
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "rotation-radar/1.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 2:
                time.sleep(3 * (attempt + 1))
                continue
            return None
        except Exception:
            return None
    return None


def _cg_headers():
    h = {"User-Agent": "rotation-radar/1.0"}
    key = os.environ.get("COINGECKO_API_KEY", "").strip()
    if key:
        h["x-cg-demo-api-key"] = key
    return h


def cg(path, params=None):
    url = CG_BASE + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    return _get_json(url, headers=_cg_headers())


def gt(path, params=None):
    url = GT_BASE + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    return _get_json(url, headers={"User-Agent": "rotation-radar/1.0"})


# ------------------------------------------------------------------ pure math
# Kept side-effect free so tests/test_radar.py can verify them offline.

def momentum_score(change_24h_pct, turnover):
    """Transparent rotation score (higher = money rotating in).

    score = 24h market-cap change (percentage points, capped at +/-15 so a
    category-reconstitution jump cannot dominate) + 20 * turnover, where
    turnover = 24h volume / market cap. A sector churning 5% of its market
    cap per day therefore earns +1.0 — attention counts, price leads.
    """
    if change_24h_pct is None:
        change_24h_pct = 0.0
    capped = max(-OUTLIER_PCT, min(OUTLIER_PCT, change_24h_pct))
    return round(capped + 20.0 * (turnover or 0.0), 3)


def rank_sectors(rows):
    """rows: dicts with market_cap, volume_24h, change_24h. Adds turnover,
    attention_share (share of tracked 24h volume), score, outlier flag,
    rank. Returns a new list sorted by score desc. Input is not mutated."""
    total_vol = sum(r.get("volume_24h") or 0 for r in rows)
    out = []
    for r in rows:
        mcap = r.get("market_cap") or 0
        vol = r.get("volume_24h") or 0
        turnover = (vol / mcap) if mcap > 0 else 0.0
        chg = r.get("change_24h")
        out.append({**r,
                    "turnover": round(turnover, 5),
                    "attention_share": round(100.0 * vol / total_vol, 2) if total_vol else 0.0,
                    "score": momentum_score(chg, turnover),
                    "outlier": chg is not None and abs(chg) > OUTLIER_PCT})
    out.sort(key=lambda x: x["score"], reverse=True)
    for i, r in enumerate(out, 1):
        r["rank"] = i
    return out


def breadth(tokens, field="change_24h"):
    """Share of tokens up over the period + median change. tokens: dicts
    with `field` possibly None (excluded, counted in `missing`)."""
    vals = [t[field] for t in tokens if t.get(field) is not None]
    if not vals:
        return {"n": 0, "missing": len(tokens), "pct_up": None, "median": None}
    up = sum(1 for v in vals if v > 0)
    return {"n": len(vals), "missing": len(tokens) - len(vals),
            "pct_up": round(100.0 * up / len(vals), 1),
            "median": round(statistics.median(vals), 2)}


def buy_share(buys, sells):
    total = (buys or 0) + (sells or 0)
    return round(100.0 * buys / total, 1) if total else None


def fmt_usd(v):
    if v is None:
        return "n/a"
    sign = "-" if v < 0 else ""
    v = abs(v)
    for unit, div in (("T", 1e12), ("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if v >= div:
            return f"{sign}${v/div:,.2f}{unit}"
    return f"{sign}${v:,.2f}"


def fmt_pct(v, digits=2):
    return "n/a" if v is None else f"{v:+.{digits}f}%"


# ------------------------------------------------------------------ assembly

def _sector_rows(categories):
    by_id = {c.get("id"): c for c in categories or []}
    rows = []
    for cid, label in SECTORS:
        c = by_id.get(cid)
        if not c:
            continue
        rows.append({
            "id": cid, "name": label,
            "market_cap": c.get("market_cap"),
            "change_24h": c.get("market_cap_change_24h"),
            "volume_24h": c.get("volume_24h"),
            "top_coins": c.get("top_3_coins_id") or [],
            "updated_at": c.get("updated_at"),
        })
    return rank_sectors(rows)


def _solana_tokens(markets):
    tokens = []
    for m in markets or []:
        sym = (m.get("symbol") or "").lower()
        tokens.append({
            "id": m.get("id"), "symbol": (m.get("symbol") or "?").upper(),
            "name": m.get("name"), "price": m.get("current_price"),
            "market_cap": m.get("market_cap"), "volume_24h": m.get("total_volume"),
            "change_24h": m.get("price_change_percentage_24h_in_currency"),
            "change_7d": m.get("price_change_percentage_7d_in_currency"),
            "change_30d": m.get("price_change_percentage_30d_in_currency"),
            "stablecoin": sym in STABLECOINS,
            "last_updated": m.get("last_updated"),
        })
    return tokens


def _trending_pools(payload, limit=10):
    pools = []
    for p in (payload or {}).get("data") or []:
        a = p.get("attributes", {})
        try:
            tx = (a.get("transactions") or {}).get("h24") or {}
            vol = (a.get("volume_usd") or {}).get("h24")
            pools.append({
                "name": a.get("name", "?"),
                "address": a.get("address", ""),
                "dex": ((p.get("relationships") or {}).get("dex") or {}).get("data", {}).get("id", "?"),
                "reserve_usd": float(a.get("reserve_in_usd") or 0),
                "volume_24h": float(vol) if vol is not None else None,
                "change_24h": float((a.get("price_change_percentage") or {}).get("h24"))
                              if (a.get("price_change_percentage") or {}).get("h24") is not None else None,
                "buys_24h": tx.get("buys"), "sells_24h": tx.get("sells"),
                "buy_share": buy_share(tx.get("buys"), tx.get("sells")),
                "created_at": a.get("pool_created_at"),
            })
        except (TypeError, ValueError):
            continue
    return pools[:limit]


def build_radar():
    """Fetch everything and assemble the full report dict (incl. brief)."""
    fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    sources, errors = [], []

    categories = cg("/coins/categories")
    sources.append({"endpoint": "CoinGecko GET /coins/categories",
                    "used_for": "narrative sector market cap, 24h market-cap change, 24h volume",
                    "fetched_at": fetched_at, "ok": bool(categories)})
    if not categories:
        errors.append("CoinGecko /coins/categories returned no data (rate limit?).")

    markets = cg("/coins/markets", {
        "vs_currency": "usd", "category": "solana-ecosystem",
        "order": "market_cap_desc", "per_page": 100, "page": 1,
        "price_change_percentage": "24h,7d,30d"})
    sources.append({"endpoint": "CoinGecko GET /coins/markets?category=solana-ecosystem&price_change_percentage=24h,7d,30d",
                    "used_for": "top-100 Solana-ecosystem tokens: price, market cap, volume, 24h/7d/30d change",
                    "fetched_at": fetched_at, "ok": bool(markets)})
    if not markets:
        errors.append("CoinGecko /coins/markets (solana-ecosystem) returned no data.")

    glob = cg("/global")
    sources.append({"endpoint": "CoinGecko GET /global",
                    "used_for": "total crypto market cap + 24h change (context)",
                    "fetched_at": fetched_at, "ok": bool(glob)})

    pools_payload = gt("/networks/solana/trending_pools", {"page": 1})
    sources.append({"endpoint": "GeckoTerminal GET /networks/solana/trending_pools (CoinGecko on-chain dataset)",
                    "used_for": "trending Solana DEX pools: reserve, 24h volume, buys/sells",
                    "fetched_at": fetched_at, "ok": bool(pools_payload)})
    if not pools_payload:
        errors.append("GeckoTerminal trending_pools returned no data.")

    sectors = _sector_rows(categories)
    tokens = _solana_tokens(markets)
    tradeable = [t for t in tokens if not t["stablecoin"]]
    by24 = sorted([t for t in tradeable if t["change_24h"] is not None],
                  key=lambda t: t["change_24h"], reverse=True)
    by7 = sorted([t for t in tradeable if t["change_7d"] is not None],
                 key=lambda t: t["change_7d"], reverse=True)
    sol = next((t for t in tokens if t["id"] == "solana"), None)
    g = (glob or {}).get("data") or {}

    report = {
        "generated_at": fetched_at,
        "sectors": sectors,
        "solana": {
            "token_count": len(tokens),
            "tradeable_count": len(tradeable),
            "stablecoins_excluded": len(tokens) - len(tradeable),
            "sol": sol,
            "breadth_24h": breadth(tradeable, "change_24h"),
            "breadth_7d": breadth(tradeable, "change_7d"),
            "gainers_24h": by24[:8], "losers_24h": by24[-8:][::-1],
            "gainers_7d": by7[:8], "losers_7d": by7[-8:][::-1],
            "total_volume_24h": sum(t["volume_24h"] or 0 for t in tradeable),
        },
        "pools": _trending_pools(pools_payload),
        "global": {
            "total_market_cap_usd": (g.get("total_market_cap") or {}).get("usd"),
            "market_cap_change_24h": g.get("market_cap_change_percentage_24h_usd"),
            "active_cryptocurrencies": g.get("active_cryptocurrencies"),
        },
        "sources": sources,
        "errors": errors,
    }
    report["brief_markdown"] = make_brief(report)
    report["share_text"] = make_share_text(report)
    return report


# ------------------------------------------------------------------ writing

def make_share_text(r):
    s = r["sectors"]
    if not s:
        return "FlowShift — Where Solana Money Is Moving: data unavailable right now."
    top, bottom = s[0], s[-1]
    genuine = next((x for x in s if not x["outlier"]), top)
    b = r["solana"]["breadth_24h"]
    lines = [f"🛰️ FlowShift — Where Solana Money Is Moving — {r['generated_at']}"]
    if top["outlier"]:
        lines.append(f"⚠️ {top['name']} prints {fmt_pct(top['change_24h'])} mcap 24h — "
                     "likely a CoinGecko category reclassification, not pure momentum.")
    lines += [
        f"Rotating in: {genuine['name']} ({fmt_pct(genuine['change_24h'])} mcap 24h, "
        f"{genuine['attention_share']:.1f}% of tracked volume)",
        f"Rotating out: {bottom['name']} ({fmt_pct(bottom['change_24h'])} 24h)",
    ]
    if b["pct_up"] is not None:
        lines.append(f"Solana breadth: {b['pct_up']:.0f}% of {b['n']} top Solana-ecosystem tokens with 24h data "
                     f"are green in 24h (median {fmt_pct(b['median'])})")
    lines.append("Data: CoinGecko API + GeckoTerminal (Solana pools). Not financial advice.")
    return "\n".join(lines)


def make_brief(r):
    """Auto-written brief. Every figure comes from `r` (live data only);
    the Sources section makes each number traceable."""
    s, sol_eco, pools, g = r["sectors"], r["solana"], r["pools"], r["global"]
    L = []
    L.append(f"# FlowShift Brief — Where Solana Money Is Moving — {r['generated_at']}")
    L.append("")
    L.append("*Auto-written by FlowShift — Where Solana Money Is Moving from live CoinGecko data. "
             "Periods are labelled exactly as the API reports them (24h / 7d / 30d); "
             "no historical series is invented. Not financial advice.*")
    L.append("")
    if g["total_market_cap_usd"]:
        L.append(f"**Market context.** Total crypto market cap is {fmt_usd(g['total_market_cap_usd'])} "
                 f"({fmt_pct(g['market_cap_change_24h'])} in 24h) across "
                 f"{g['active_cryptocurrencies']:,} active cryptocurrencies. [1]")
        L.append("")
    if s:
        top, bottom = s[0], s[-1]
        L.append("## Where the money is rotating")
        L.append("")
        L.append(f"**Rotating in: {top['name']}** leads the radar with a momentum score of "
                 f"{top['score']:+.2f} — market cap {fmt_usd(top['market_cap'])} "
                 f"({fmt_pct(top['change_24h'])} in 24h), {fmt_usd(top['volume_24h'])} of 24h volume "
                 f"({top['attention_share']:.1f}% of all tracked narrative volume, "
                 f"{top['turnover']*100:.1f}% daily turnover). [2]")
        if top["outlier"]:
            genuine = next((x for x in s if not x["outlier"]), None)
            L.append(f"> ⚠️ A 24h category move beyond ±{OUTLIER_PCT:.0f}% usually reflects CoinGecko "
                     "reclassifying category membership, not pure price action — treat this "
                     "headline number with suspicion. The score caps its contribution at "
                     f"±{OUTLIER_PCT:.0f} points for exactly this reason.")
            if genuine:
                L.append("")
                L.append(f"**Genuine rotation leader (excluding the flagged outlier): "
                         f"{genuine['name']}** — score {genuine['score']:+.2f}, "
                         f"{fmt_pct(genuine['change_24h'])} market cap in 24h, "
                         f"{genuine['attention_share']:.1f}% of tracked volume. [2]")
        L.append("")
        L.append(f"**Rotating out: {bottom['name']}** sits last (score {bottom['score']:+.2f}, "
                 f"{fmt_pct(bottom['change_24h'])} market cap in 24h, "
                 f"{bottom['attention_share']:.1f}% of tracked volume). [2]")
        L.append("")
        L.append("| # | Narrative | Market cap | 24h mcap Δ | 24h volume | Attention share | Turnover | Score |")
        L.append("|---|---|---|---|---|---|---|---|")
        for x in s:
            flag = " ⚠️" if x["outlier"] else ""
            L.append(f"| {x['rank']} | {x['name']}{flag} | {fmt_usd(x['market_cap'])} | "
                     f"{fmt_pct(x['change_24h'])} | {fmt_usd(x['volume_24h'])} | "
                     f"{x['attention_share']:.1f}% | {x['turnover']*100:.1f}% | {x['score']:+.2f} |")
        L.append("")
        L.append("*Score = 24h market-cap change (capped at ±15pp) + 20 × turnover "
                 "(24h volume ÷ market cap). Attention share = sector 24h volume ÷ "
                 "sum of tracked sectors' 24h volume. ⚠️ = likely category "
                 "reconstitution, see note above.*")
        L.append("")
    b24, b7 = sol_eco["breadth_24h"], sol_eco["breadth_7d"]
    L.append("## Inside the Solana ecosystem")
    L.append("")
    if sol_eco["sol"]:
        sol = sol_eco["sol"]
        L.append(f"SOL itself trades at ${sol['price']:,.2f} ({fmt_pct(sol['change_24h'])} 24h, "
                 f"{fmt_pct(sol['change_7d'])} 7d, {fmt_pct(sol['change_30d'])} 30d). [3]")
        L.append("")
    if b24["pct_up"] is not None:
        L.append(f"Breadth: **{b24['pct_up']:.0f}%** of {b24['n']} top "
                 f"Solana-ecosystem tokens with 24h data (stablecoins excluded) are green over 24h, "
                 f"median move {fmt_pct(b24['median'])}; over 7d breadth is "
                 f"{b7['pct_up']:.0f}% (median {fmt_pct(b7['median'])}). Combined 24h volume "
                 f"of these tokens: {fmt_usd(sol_eco['total_volume_24h'])}. [3]")
        L.append("")
    for title, rows, field in (("Top gainers (24h)", sol_eco["gainers_24h"][:5], "change_24h"),
                               ("Top losers (24h)", sol_eco["losers_24h"][:5], "change_24h"),
                               ("Top gainers (7d)", sol_eco["gainers_7d"][:5], "change_7d")):
        if rows:
            L.append(f"**{title}:** " + ", ".join(
                f"{t['symbol']} {fmt_pct(t[field], 1)}" for t in rows) + " [3]")
            L.append("")
    if pools:
        L.append("## On-chain attention (Solana DEX pools)")
        L.append("")
        L.append("Trending Solana pools right now — where on-chain flow is actually "
                 "concentrating, as opposed to CEX-reported category volume: [4]")
        L.append("")
        L.append("| Pool | DEX | Reserve | 24h volume | 24h Δ | Buy share (24h txns) |")
        L.append("|---|---|---|---|---|---|")
        for p in pools[:8]:
            L.append(f"| {p['name']} | {p['dex']} | {fmt_usd(p['reserve_usd'])} | "
                     f"{fmt_usd(p['volume_24h'])} | {fmt_pct(p['change_24h'], 1)} | "
                     f"{p['buy_share'] if p['buy_share'] is not None else 'n/a'}"
                     f"{'%' if p['buy_share'] is not None else ''} |")
        L.append("")
    if r["errors"]:
        L.append("## Data gaps in this edition")
        L.append("")
        for e in r["errors"]:
            L.append(f"- {e}")
        L.append("")
    L.append("## Sources (every figure above traces to one of these)")
    L.append("")
    # Brief citation numbering: [1]=global [2]=categories [3]=markets [4]=pools.
    # r["sources"] is built in fetch order (categories, markets, global, pools).
    order = [2, 0, 1, 3]
    for i, idx in enumerate(order, 1):
        if idx >= len(r["sources"]):
            continue
        src = r["sources"][idx]
        L.append(f"- [{i}] `{src['endpoint']}` — {src['used_for']}. "
                 f"Fetched {src['fetched_at']}.")
    L.append("")
    L.append("*FlowShift — Where Solana Money Is Moving — Long Tail Hackathon (CoinGecko API × Superteam Solana), "
             "Analytics, Data & Media track. Runs locally: `python3 app.py`.*")
    return "\n".join(L) + "\n"
