# Submission form values — FlowShift (Analytics, Data & Media track)

Listing: https://superteam.fun/earn/listing/long-tail-analytics-data-and-media-with-coingecko-data/
Deadline: 16 Dec 2026, 07:59 WITA. Paste each block into the matching field.

---

**Project name**

FlowShift — Where Solana Money Is Moving

**One-line pitch**

A live rotation tracker that ranks Solana narratives by momentum and share of attention, cross-checks them against on-chain DEX flow, and auto-writes a shareable brief where every figure traces to its CoinGecko endpoint.

**Description (longer)**

FlowShift answers the question Solana readers ask every day — where is the money rotating right now? — from live CoinGecko data, in one page a judge can run locally with zero installs (stdlib Python, no API key required).

It tracks 12 narratives that actually trade on Solana (Solana Meme, AI Agents, DePIN, DeFi, RWA, Prediction Markets, NFT, Liquid Staking…) and ranks them with a transparent momentum score: 24h category market-cap change (capped at ±15pp) plus 20× turnover (24h volume ÷ market cap), alongside each sector's attention share of tracked 24h volume. Inside the Solana ecosystem it measures breadth across the top-100 solana-ecosystem tokens (stablecoins excluded), gainers/losers over 24h/7d, and SOL as benchmark. A third layer shows trending Solana DEX pools — reserve, volume, buy share — so CEX-reported category volume can be cross-checked against where on-chain flow actually is.

The output is media-ready: summary cards, a rotation table, a copy-ready share text for X/Telegram, and an auto-written markdown brief (downloadable) where every figure carries a citation to its source endpoint and fetch timestamp.

The insight FlowShift is built around: category market caps sometimes jump because CoinGecko reclassifies category membership, not because prices moved. On 11 Dec 2026 the RWA category printed +69.8% in 24h. FlowShift flags moves beyond ±15% as likely reclassifications, caps their score contribution, and names the genuine rotation leader excluding them (that day: NFT, +2.39%, while AI Agents rotated out at −7.68% and only 28% of top Solana tokens were green). Honest numbers people can safely share — that is the product.

**How CoinGecko API is used**

CoinGecko is the core dataset. GET /coins/categories provides the 12 tracked narratives' market cap, 24h market-cap change and 24h volume that power the rotation ranking. GET /coins/markets?category=solana-ecosystem&price_change_percentage=24h,7d,30d provides the top-100 Solana-ecosystem tokens for breadth, gainers/losers and the SOL benchmark. GET /global provides total market context. The app runs keyless on the public Demo API; an optional COINGECKO_API_KEY in a local .env (never committed) only raises rate limits. Responses are cached 5 minutes, 429s retried with backoff, and any empty endpoint is surfaced as an explicit data gap. Periods are labelled exactly as the API returns them — no historical series is invented, because the free API exposes no category snapshots.

**How Solana is used**

The subject is Solana throughout: the token universe is CoinGecko's solana-ecosystem category, SOL is the benchmark asset, and the tracked narratives are those trading on Solana. On-chain attention comes from Solana DEX pools (reserve, 24h volume, buy/sell share) via GeckoTerminal's public API — CoinGecko's on-chain dataset; CoinGecko's own onchain pools endpoints return HTTP 401 without a key, so the public route is used and disclosed in the UI and brief. Read-only public data only: no wallet, no keys, no signing, no trades.

**GitHub repo**

<PASTE PUBLIC GITHUB URL HERE — repo must be public before submitting>

**Demo video**

<PASTE VIDEO URL HERE — file ready at demo/demo-video.mp4 (66s, silent, captioned); upload to YouTube (unlisted is fine) or as the form allows>

**X handle**

@jeonjoeeeee

**Anything else**

Runs locally from the README: `python3 app.py`, then http://localhost:8002 — stdlib Python 3.10+ only, no pip installs, no build step, no API key required, no public deployment. Screenshots with real data are in demo/ in the repo. Tests: `python3 tests/test_radar.py` (offline) or `--live`. This is a separate, original project for the Analytics, Data & Media track; a different project was submitted to the AI Agents track. Not financial advice.
