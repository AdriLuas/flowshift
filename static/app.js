"use strict";
const $ = (id) => document.getElementById(id);
let shareText = "";

const usd = (v) => {
  if (v === null || v === undefined) return "n/a";
  const s = v < 0 ? "-" : ""; v = Math.abs(v);
  for (const [u, d] of [["T",1e12],["B",1e9],["M",1e6],["K",1e3]])
    if (v >= d) return `${s}$${(v/d).toFixed(2)}${u}`;
  return `${s}$${v.toFixed(2)}`;
};
const pct = (v, d=2) => v === null || v === undefined ? "n/a"
  : `<span class="${v >= 0 ? "pos" : "neg"}">${v >= 0 ? "+" : ""}${v.toFixed(d)}%</span>`;
const esc = (s) => String(s ?? "").replace(/[&<>"]/g,
  (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));

function card(label, big, detail) {
  return `<div class="card"><div class="label">${label}</div>
    <div class="big">${big}</div><div class="detail">${detail}</div></div>`;
}

function render(r) {
  shareText = r.share_text || "";
  $("generated").textContent = "Generated " + r.generated_at + " · cached 5 min";
  const s = r.sectors, eco = r.solana, b = eco.breadth_24h;
  let cards = "";
  if (s.length) {
    const top = s[0], bottom = s[s.length - 1];
    cards += card("🟢 Rotating in", esc(top.name) + (top.outlier ? ' <span class="warn">⚠️</span>' : ""),
      `Score ${top.score >= 0 ? "+" : ""}${top.score.toFixed(2)} · mcap ${usd(top.market_cap)} (${pct(top.change_24h)} 24h)<br>${top.attention_share.toFixed(1)}% of tracked volume`);
    cards += card("🔴 Rotating out", esc(bottom.name),
      `Score ${bottom.score >= 0 ? "+" : ""}${bottom.score.toFixed(2)} · mcap ${usd(bottom.market_cap)} (${pct(bottom.change_24h)} 24h)<br>${bottom.attention_share.toFixed(1)}% of tracked volume`);
  }
  if (eco.sol) cards += card("SOL", "$" + eco.sol.price.toLocaleString(undefined,{maximumFractionDigits:2}),
    `${pct(eco.sol.change_24h)} 24h · ${pct(eco.sol.change_7d)} 7d · ${pct(eco.sol.change_30d)} 30d`);
  if (b.pct_up !== null) cards += card("Solana breadth (24h)", b.pct_up.toFixed(0) + "% green",
    `of ${b.n} top ecosystem tokens with 24h data (stablecoins excluded)<br>median ${pct(b.median)} · 7d breadth ${eco.breadth_7d.pct_up.toFixed(0)}%`);
  $("cards").innerHTML = cards;

  const maxShare = Math.max(...s.map(x => x.attention_share), 1);
  $("sectors").innerHTML =
    `<tr><th>#</th><th>Narrative</th><th>Market cap</th><th>24h mcap Δ</th>
     <th>24h volume</th><th>Attention share</th><th></th><th>Turnover</th><th>Score</th></tr>` +
    s.map(x => `<tr><td>${x.rank}</td><td>${esc(x.name)}${x.outlier ? ' <span class="warn" title="Likely category reconstitution">⚠️</span>' : ""}</td>
      <td>${usd(x.market_cap)}</td><td>${pct(x.change_24h)}</td><td>${usd(x.volume_24h)}</td>
      <td>${x.attention_share.toFixed(1)}%</td>
      <td><div class="bar"><div style="width:${(100*x.attention_share/maxShare).toFixed(1)}%"></div></div></td>
      <td>${(x.turnover*100).toFixed(1)}%</td>
      <td><b>${x.score >= 0 ? "+" : ""}${x.score.toFixed(2)}</b></td></tr>`).join("");

  const tokenTable = (rows) =>
    `<tr><th>Token</th><th>Price</th><th>24h</th><th>7d</th><th>24h volume</th></tr>` +
    rows.map(t => `<tr><td><b>${esc(t.symbol)}</b> <span class="muted">${esc(t.name)}</span></td>
      <td>$${t.price >= 1 ? t.price.toLocaleString(undefined,{maximumFractionDigits:2}) : t.price.toPrecision(3)}</td>
      <td>${pct(t.change_24h,1)}</td><td>${pct(t.change_7d,1)}</td><td>${usd(t.volume_24h)}</td></tr>`).join("");
  $("gainers").innerHTML = tokenTable(eco.gainers_24h);
  $("losers").innerHTML = tokenTable(eco.losers_24h);

  $("pools").innerHTML =
    `<tr><th>Pool</th><th>DEX</th><th>Reserve</th><th>24h volume</th><th>24h Δ</th><th>Buy share</th></tr>` +
    r.pools.map(p => `<tr><td>${esc(p.name)}</td><td>${esc(p.dex)}</td><td>${usd(p.reserve_usd)}</td>
      <td>${usd(p.volume_24h)}</td><td>${pct(p.change_24h,1)}</td>
      <td>${p.buy_share === null ? "n/a" : p.buy_share.toFixed(1) + "%"}</td></tr>`).join("");

  $("brief").textContent = r.brief_markdown;
  $("sources").innerHTML = r.sources.map(x =>
    `<li><code>${esc(x.endpoint)}</code> — ${esc(x.used_for)} (fetched ${esc(x.fetched_at)}${x.ok ? "" : ', <span class="neg">no data returned</span>'})</li>`).join("");
  if (r.errors.length) {
    $("error").textContent = "Data gaps: " + r.errors.join(" ");
    $("error").classList.remove("hidden");
  } else $("error").classList.add("hidden");
  $("status").classList.add("hidden");
  $("results").classList.remove("hidden");
}

async function load(refresh) {
  $("status").textContent = "Loading live CoinGecko data…";
  $("status").classList.remove("hidden");
  try {
    const resp = await fetch("/api/radar" + (refresh ? "?refresh=1" : ""));
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || resp.status);
    render(data);
  } catch (e) {
    $("status").classList.add("hidden");
    $("error").textContent = "Could not load radar: " + e.message;
    $("error").classList.remove("hidden");
  }
}
$("refresh").addEventListener("click", () => load(true));
$("copy-share").addEventListener("click", async (ev) => {
  await navigator.clipboard.writeText(shareText);
  ev.target.textContent = "✓ Copied";
  setTimeout(() => ev.target.textContent = "⧉ Copy share text", 1600);
});
load(false);
