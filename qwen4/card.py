#!/usr/bin/env python3
"""Fills the result card from results/summary.json. usage: card.py > card.html, then screenshot at 1320x744"""
import json, os, html
d = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results/summary.json")))
f = lambda x: f"{x:.0f}"
def stat(v, u, t, s): return f'<div class="stat"><div class="v">{v}<small>{u}</small></div><h3>{t}</h3><p>{s}</p></div>'
def bar(name, a, b): return (f'<div class="row"><span>{name}</span><div class="bar"><i style="width:{100*b/max(a,b):.1f}%"></i>'
    f'<em style="width:{100*a/max(a,b):.1f}%"></em></div><b class="old">{f(a)}</b><b>{f(b)}</b></div>')
def eng(k, t, v): return f'<div class="eng"><span>{k}</span><p>{t}</p><b>{v}</b></div>'
F, P, M = d["first"], d["plain"], d["mtp2"]
print(f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Qwen4 35B on one Tesla M10</title><style>
*{{box-sizing:border-box;margin:0}}
body{{width:1320px;height:744px;padding:38px 60px 32px;color:#f4f1ec;font:17px/1.4 "Open Sans",sans-serif;display:flex;flex-direction:column;
background:radial-gradient(900px 420px at 0 0,#0d3b39 0,transparent 70%),radial-gradient(800px 420px at 100% 100%,#3a1f0c 0,transparent 70%),#0a0d0f}}
header,footer{{display:flex;justify-content:space-between;align-items:center}}
.logo{{display:flex;align-items:center;gap:15px;font-weight:800;font-size:23px}} .logo b{{color:#2dd4bf;font-weight:800}}
.logo i{{width:46px;height:46px;border-radius:11px;background:linear-gradient(135deg,#2dd4bf,#fb923c);color:#0a0d0f;font-style:normal;font-size:17px;display:grid;place-items:center}}
.pill{{white-space:nowrap;border:1px solid #2a3234;background:#12181a;border-radius:99px;padding:9px 19px;color:#a9b3b3;font-size:16px}} .pill b{{color:#fff}}
h1{{font-size:45px;line-height:1.12;font-weight:800;letter-spacing:-1px;margin-top:18px}}
h1 span{{background:linear-gradient(90deg,#2dd4bf,#fbbf6b 55%,#fb7a24);-webkit-background-clip:text;color:transparent}}
.sub{{color:#a9b3b3;font-size:18.5px;margin:9px 0 17px}} .sub b{{color:#fff}}
.stats{{display:grid;grid-template-columns:repeat(4,1fr);gap:18px}}
.stat,.box{{background:#11171a;border:1px solid #232c2f;border-radius:15px;padding:16px 20px;position:relative}}
.stat:before{{content:"";position:absolute;left:14px;right:14px;top:-1px;height:3px;border-radius:3px;background:linear-gradient(90deg,#2dd4bf,#fb923c)}}
.v{{font-size:43px;font-weight:800;line-height:1.1}} .v small{{font-size:18px;font-weight:600;color:#8d9898;margin-left:7px}}
h3{{font-size:19px;margin-top:7px}} .stat p{{color:#8d9898;font-size:14.5px}} .stat p b{{color:#dfe5e4}}
.two{{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin-top:17px}}
.box h4{{display:flex;justify-content:space-between;font-size:15.5px;font-weight:600;color:#c9d1d0;margin-bottom:7px}} .box h4 small{{color:#8d9898;font-size:13px}}
.row{{display:grid;grid-template-columns:180px 1fr 44px 48px;gap:10px;align-items:center;font-size:15.5px;height:28px;color:#d5dbda}} .row b{{text-align:right;color:#fff}} .row .old{{color:#8d9898;font-weight:600}}
.bar{{height:11px;position:relative;border-radius:3px;overflow:hidden;background:#1a2224}} .bar i,.bar em{{position:absolute;left:0;top:0;bottom:0}}
.bar i{{background:#fb923c}} .bar em{{background:#15605a;border-right:2px solid #fff}}
.eng{{display:grid;grid-template-columns:84px 1fr auto;gap:10px;font-size:15px;height:28px;align-items:center}} .eng span{{color:#2dd4bf;font-weight:700}} .eng p{{color:#d5dbda}}
footer{{margin-top:auto;align-items:flex-end}} .tags{{display:flex;gap:10px}} .warn{{border-color:#7a4a12;background:#231708;color:#fdba74}}
.src{{text-align:right;color:#8d9898;font-size:13px}} .src{{white-space:nowrap}} .tags .pill{{font-size:14.5px;padding:8px 15px}} .src div{{font-size:19px;color:#a9b3b3}} .src div b{{color:#fff}}
</style></head><body>
<header><div class="logo"><i>M10</i><span>TESLA <b>M10</b></span></div><div class="pill">Qwen4 35B-A3B · <b>MoE · Q4_K_XL</b> · patched <b>llama.cpp</b></div></header>
<h1>Qwen4 35B on one Tesla M10.<br><span>Four 8 GB chips from 2016, {f(M['code'])} tok/s.</span></h1>
<p class="sub">Every layer is split over all four chips, and they pass results straight to each other. <b>On an open-source driver.</b></p>
<div class="stats">
{stat(f(M['code']),'tok/s','Writing code',f"<b>{f(P['code'])}</b> without drafts · prose <b>{f(M['prose'])}</b>")}
{stat(f(P['read']),'tok/s','Reading 19k tokens',f"<b>{f(M['read'])}</b> with drafts on")}
{stat(f(M['after']),'tok/s','Writing after 19k',f"<b>{f(P['after'])}</b> without drafts")}
{stat('32','GB VRAM','One card, four chips','8 GB each, <b>32k</b> context tested')}
</div>
<div class="two"><div class="box"><h4><span>Tok/s, <b>first direct-link run → now</b></span><small>best mode for each</small></h4>
{bar('reading 19k tokens',F['read'],P['read'])}{bar('writing code',F['code'],M['code'])}{bar('writing prose',F['prose'],max(M['prose'],P['prose']))}{bar('writing after 19k',F['after'],M['after'])}
</div><div class="box"><h4><span>Inside the patches</span><small>every layer on all four chips</small></h4>
{eng('links','chip to chip, no trip through system RAM','9.8 GB/s total')}
{eng('experts','each chip holds a quarter of them, whole','64 per chip')}
{eng('attention','16 heads split 4 ways, unused positions skipped','4 per chip')}
{eng('accuracy','perplexity before / after attention + 16-bit links',d['ppl'])}
</div></div>
<footer><div class="tags"><div class="pill">✓ open Rust driver</div><div class="pill">✓ OpenAI API</div><div class="pill warn">⚠ measured on one machine only</div></div>
<div class="src"><div>github.com/<b>duncandoestech/nvidia-tesla-m10-llm</b></div>qwen4/ · measured {html.escape(d['date'])}<br>1 × Tesla M10 at 1255 MHz · 4 CPU cores · 31 GB of RAM · one user, greedy</div></footer>
</body></html>""")
