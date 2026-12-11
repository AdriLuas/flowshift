# FlowShift — Where Solana Money Is Moving

**Long Tail Hackathon (CoinGecko API × Superteam Solana) — Analytics, Data & Media track**

One page that answers a question every Solana reader asks daily: *where is the
money rotating right now?* FlowShift ranks 12 crypto narratives that actually
trade on Solana (Solana Meme, AI Agents, DePIN, DeFi, RWA, Prediction Markets…)
by momentum and share of attention, measures breadth inside the Solana
ecosystem, shows the DEX pools where on-chain flow is concentrating — and
auto-writes the whole thing into a shareable brief where **every figure traces
to its CoinGecko endpoint and fetch timestamp**.

The twist that makes the insight honest: category market caps sometimes jump
because CoinGecko reclassifies category membership, not because prices moved.
FlowShift flags any 24h category move beyond ±15% as a likely reclassification
and caps its contribution to the score — so the headline never sells an
accounting change as momentum. (Live example below: RWA printed +69.8% in 24h.)

> **Not financial advice.** No number is invented; periods are labelled exactly
> as the API reports them.

## Run it (judges: start here)

Stdlib Python only (Python 3.10+) — **no `pip install`, no build step, no API
key required**.

```bash
cp .env.example .env   # optional; add COINGECKO_API_KEY only to raise rate limits
./run.sh               # or: python3 app.py
# open http://localhost:8002
```

First load fetches live data (a few seconds; results are cached 5 minutes to
respect the free-tier rate limit). Then:

- **Refresh live data** — re-fetch everything.
- **Download brief (.md)** — the auto-written report as markdown (`/api/brief.md`).
- **Copy share text** — a ready-to-post summary for X/Telegram.

Tests: `python3 tests/test_radar.py` (offline math tests) or
`python3 tests/test_radar.py --live` (also verifies live endpoints).

## How it works

| Layer | What it shows |
|---|---|
| **Narrative rotation table** | 12 Solana-relevant CoinGecko categories ranked by a transparent momentum score: `24h market-cap change (capped at ±15pp) + 20 × turnover`, where turnover = 24h volume ÷ market cap. Plus **attention share** = the sector's slice of tracked 24h volume, with bars. ⚠️ flags likely category reclassifications. |
| **Inside Solana** | Top-100 `solana-ecosystem` tokens (stablecoins excluded): breadth (% green over 24h and 7d, median move), gainers/losers with 24h/7d changes, SOL itself as the ecosystem benchmark (24h/7d/30d). |
| **On-chain attention** | Trending Solana DEX pools: reserve, 24h volume, 24h price change, and buy share of 24h transactions — where flow actually is, vs CEX-reported category volume. |
| **The brief** | Auto-written markdown report (readable in-page, downloadable) + copy-ready share text. Every figure carries a source citation `[1]–[4]` resolved to endpoint + timestamp. |

## How CoinGecko API is used

CoinGecko data is the core of the product — remove it and nothing remains.

| Endpoint | Used for |
|---|---|
| `GET /coins/categories` | The 12 tracked narratives: market cap, 24h market-cap change, 24h volume, top coins. This powers the rotation ranking. |
| `GET /coins/markets?category=solana-ecosystem&price_change_percentage=24h,7d,30d` | Top-100 Solana-ecosystem tokens: price, market cap, volume, 24h/7d/30d changes → breadth, gainers/losers, SOL benchmark. (The `solana-ecosystem` category reports `market_cap: 0` in `/coins/categories`, so it is sourced here instead — noted in code.) |
| `GET /global` | Total crypto market cap + 24h change for market context. |

Works keyless on the public Demo API. If `COINGECKO_API_KEY` is set in a local
`.env` (never committed — see `.gitignore`), it is sent as `x-cg-demo-api-key`
to raise rate limits. Responses are cached 5 minutes; 429s are retried with
backoff; any endpoint that returns nothing is reported as an explicit data gap
in the UI and the brief instead of being silently filled.

## How Solana is used

- The subject is Solana specifically: the token universe is CoinGecko's
  `solana-ecosystem` category, SOL is the benchmark asset, and the tracked
  narratives are the ones that trade on Solana (Solana Meme first among them).
- **On-chain flow** comes from Solana DEX pools via GeckoTerminal's public API
  (`GET api.geckoterminal.com/api/v2/networks/solana/trending_pools`) —
  CoinGecko's own on-chain dataset. CoinGecko's onchain pools endpoints return
  HTTP 401 without a key, so the public GeckoTerminal route is used; this is
  stated in the UI, the brief's sources, and the code.
- Read-only public data only. **No wallet, no private keys, no signing, no trades.**

## Data sources & limitations (read this before quoting a number)

- **No fabricated history.** The free CoinGecko API exposes no historical
  category snapshots, so FlowShift does **not** claim week-over-week rotation.
  "Rotation" = current momentum (24h category change; 24h/7d/30d token changes)
  + share of 24h volume. Periods are labelled exactly as returned.
- **Category reclassification.** A category's market cap can jump when
  CoinGecko changes its membership. Moves beyond ±15% in 24h are flagged ⚠️
  and capped in the score; the brief names the genuine leader excluding them.
- **Attention share** is relative to the 12 tracked narratives, not the whole
  market, and category volume is largely CEX-reported — which is why the
  on-chain pool layer exists as a cross-check.
- **Breadth** counts tokens with data for that period (missing values are
  excluded and the denominator is shown); stablecoins are excluded.
- Free-tier rate limits can make a refresh slow or return a data gap; the app
  says so rather than showing stale numbers as live (cache age is displayed).

## Live snapshot (real data, 11 Dec 2026 09:55 UTC)

- ⚠️ **RWA printed +69.80%** category market cap in 24h ($67.39B) — flagged as
  likely reclassification; **Prediction Markets +18.51%** likewise.
- **Genuine rotation leader: NFT** (+2.39% mcap 24h, score +4.84, 3.5% of
  tracked volume). **Rotating out: AI Agents** (−7.68%, score −5.60).
- DeFi held the largest attention share (30.3% of tracked volume) despite a
  flat −0.16% — attention ≠ momentum, which is the point of showing both.
- **Solana breadth: only 28%** of 91 top ecosystem tokens with 24h data were
  green (median −1.26%); SOL $57.26 (−4.04% 24h, −15.16% 7d, −31.80% 30d).
- Trending on-chain flow was concentrated in PumpSwap memecoin pools
  (e.g. TWO/SOL, Punch/SOL) with buy share above 54% — on-chain speculation
  continuing while the ecosystem breadth was red.

Reproduce it: run the app — your numbers will be newer than these.

## Screenshots

![Overview — summary cards + rotation table](demo/01-overview.png)
![Full report](demo/02-full-report.png)
![Auto-written brief](demo/03-brief.png)

Demo video (66s, silent with captions): `demo/demo-video.mp4`
(regenerate: `python3 demo/screenshot.py && python3 demo/make_video.py`).

## Repo structure

```
.
├── app.py               # web server (stdlib only, port 8002)
├── radar.py             # CoinGecko/GeckoTerminal data layer + rotation math + brief writer
├── static/              # UI: index.html, app.js, style.css (no build step)
├── tests/test_radar.py  # offline math tests + optional --live check
├── demo/                # screenshots, demo-video.mp4, screenshot.py, make_video.py
├── .env.example         # placeholder only — never commit a real .env
├── .gitignore           # ignores .env
└── run.sh
```

Built by Jeo ([@jeonjoeeeee](https://x.com/jeonjoeeeee)) for the Long Tail
Hackathon, Analytics, Data & Media track. Runs locally from this README; no
public deployment.
