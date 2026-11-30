#!/usr/bin/env python3
"""Builds report.html from flags.csv + the pack (for the one chart). Usage: python make_report.py <pack> [flags.csv]"""
import sys, os
import numpy as np, pandas as pd
import check as C

pack = sys.argv[1]
flags = pd.read_csv(sys.argv[2] if len(sys.argv) > 2 else "flags.csv")
meta = pd.read_csv(os.path.join(pack, "stations.csv")).set_index("station_id")
frames = {}
for s in meta.index:
    df, _ = C.load_station(s, pack, meta.loc[s])
    frames[s] = C.clean_station(s, df)

# ---- chart data: midday temperature residual (lapse-corrected, vs the other stations) per day
T = pd.DataFrame({s: f.temp_c + 0.0065 * meta.elevation_m[s] for s, f in frames.items()})
G = pd.DataFrame({s: f.ghi_wm2 for s, f in frames.items()})
Ta = T.sub(T.sub(T.median(axis=1), axis=0)[G.median(axis=1) < 5].median())
res = {s: (Ta[s] - Ta.drop(columns=s).median(axis=1)).where(G[s] > 400).resample("D").median() for s in frames}
res = pd.DataFrame(res)
days = res.index
s4 = res["S04"]
others = res.drop(columns="S04")
lo, hi = others.quantile(0.1, axis=1), others.quantile(0.9, axis=1)

W, H, L, R_, Tp, B = 360, 150, 30, 8, 10, 22
x = lambda i: L + i * (W - L - R_) / (len(days) - 1)
ymin, ymax = -2, 6
y = lambda v: Tp + (ymax - v) * (H - Tp - B) / (ymax - ymin)
def path(v):
    pts = [(x(i), y(a)) for i, a in enumerate(v) if np.isfinite(a)]
    return "M" + " L".join(f"{a:.1f},{b:.1f}" for a, b in pts)
band = "M" + " L".join(f"{x(i):.1f},{y(a):.1f}" for i, a in enumerate(hi) if np.isfinite(a)) + \
       " L" + " L".join(f"{x(i):.1f},{y(a):.1f}" for i, a in reversed(list(enumerate(lo))) if np.isfinite(a)) + " Z"
ticks = "".join(f'<line x1="{L}" x2="{W-R_}" y1="{y(v):.1f}" y2="{y(v):.1f}" class="g"/><text x="{L-4}" y="{y(v)+3:.1f}" class="ax" text-anchor="end">{v:+d}</text>' for v in (-2, 0, 2, 4, 6))
xl = "".join(f'<text x="{x(i):.1f}" y="{H-8}" class="ax" text-anchor="middle">{days[i].day} {days[i]:%b}</text>' for i in range(0, len(days), 7))
paint = list(days).index(pd.Timestamp("2025-03-15"))
chart = f'''<svg viewBox="0 0 {W} {H}" width="100%" role="img" aria-label="S04 midday temperature minus the other stations, by day">
{ticks}<path d="{band}" class="band"/><path d="{path(s4)}" class="s4"/>
<line x1="{x(paint):.1f}" x2="{x(paint):.1f}" y1="{Tp}" y2="{H-B}" class="mark"/>
<text x="{x(paint)+3:.1f}" y="{Tp+8}" class="lab">fence &amp; post repainted</text>
<text x="{x(len(days)-1)-2:.1f}" y="{y(s4.iloc[-1])-6:.1f}" class="lab s4t" text-anchor="end">S04</text>{xl}</svg>'''

# ---- matrix: per station and channel, what share of the 6 weeks is usable
total_h = 42 * 24
def hours(df):
    a, b = pd.to_datetime(df.start_utc), pd.to_datetime(df.end_utc)
    return ((b - a).dt.total_seconds() / 3600 + 1 / 6).sum()
verdict = {}
def put(s, ch, kind, txt): verdict[(s, ch)] = (kind, txt)
CHS = [("temp_c", "Temperature"), ("rh_pct", "Humidity"), ("pressure_hpa", "Pressure"), ("wind_kmh", "Wind"), ("rain_mm", "Rain"), ("ghi_wm2", "Sunshine")]
for s in meta.index:
    for c, _ in CHS:
        put(s, c, "ok", "good")
put("S01", "temp_c", "ok", "good, but 8 °C colder: real, it is a mountain hut")
put("S02", "pressure_hpa", "fix", "good to 21 Mar; after, 6.4 hPa high (correctable)")
put("S03", "temp_c", "part", "lost 3½ days + 4 spikes")
put("S04", "temp_c", "drop", "sunny hours from 14 Mar too warm, growing")
put("S04", "rain_mm", "part", "lost 29 Mar–2 Apr")
put("S05", "rh_pct", "part", "lost 7–11 Mar")
put("S07", "wind_kmh", "fix", "from 26 Mar reads ¼ (fix ×4, unconfirmed)")
for s in ("S06",):
    for c, _ in CHS:
        put(s, c, "fix", "ok once clock +6 h")
for s in ("S08",):
    for c, _ in CHS:
        put(s, c, "ok", "good")
cls = {"ok": "ok", "fix": "fix", "part": "part", "drop": "drop"}
sym = {"ok": "✓", "fix": "~", "part": "◐", "drop": "✕"}
rows = ""
extra = {"S01": "", "S02": "", "S03": "", "S04": "", "S05": "Sheet position 20 km off", "S06": "Clock 6 h behind", "S07": "", "S08": "Gap 16–18 Mar; 5 Apr twice"}
for s in meta.index:
    cells = ""
    if s == "S06":
        cells = '<td class="fix" colspan="6"><b>~</b><span>All six readings are fine once 6 h is added to the timestamps from 24 Mar 16:10 UTC on.</span></td>'
    for c, _ in ([] if s == "S06" else CHS):
        k, t = verdict[(s, c)]
        cells += f'<td class="{cls[k]}"><b>{sym[k]}</b>{"" if t=="good" or k=="fix" and s=="S06" else f"<span>{t}</span>"}</td>'
    name = meta.name[s].replace("Foothills Community Garden","Foothills Garden").replace("Eastside Rec Centre","Eastside Rec").replace("South Hills Fire Station","South Hills Fire").replace("Saddle Ridge Hut","Saddle Ridge").replace("North Mesa School","North Mesa").replace("Plains Grange Hall","Plains Grange")
    rows += f'<tr><th><b>{s}</b> {name}<em>{extra[s]}</em></th>{cells}</tr>'
head = "".join(f"<th>{n}</th>" for _, n in CHS)

html = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Ridgeline network health: 1 Mar to 11 Apr 2025</title>
<style>
@page {{ size: A4; margin: 12mm 14mm }}
:root {{ --ink:#22201c; --mute:#6d675d; --paper:#fbf9f4; --rule:#d9d2c3; --ok:#e3ecd9; --fix:#f6e8bf; --part:#f5dcc3; --drop:#efc3b8; --acc:#9b3d22 }}
* {{ box-sizing:border-box }}
body {{ margin:0; background:#ddd8cc; font:9.6pt/1.38 "Charter","Georgia","Iowan Old Style",serif; color:var(--ink) }}
.page {{ width:210mm; min-height:297mm; margin:0 auto; background:var(--paper); padding:13mm 14mm }}
@media print {{ body {{ background:none }} .page {{ width:auto; min-height:0; padding:0; margin:0; background:none }} }}
h1 {{ font:700 17pt/1.15 "Georgia",serif; margin:0 0 1mm; letter-spacing:-.2px }}
.sub {{ color:var(--mute); font-size:8.6pt; margin:0 0 3.5mm }}
.bl {{ border-left:3px solid var(--acc); padding:1mm 0 1mm 3.5mm; margin:0 0 4mm; font-size:10.4pt }}
h2 {{ font:700 8pt/1 "Helvetica Neue",Arial,sans-serif; letter-spacing:.09em; text-transform:uppercase; color:var(--acc); margin:4mm 0 1.6mm }}
table {{ border-collapse:collapse; width:100%; font-family:"Helvetica Neue",Arial,sans-serif; font-size:7.3pt; table-layout:fixed }}
th, td {{ border:1px solid var(--paper); padding:.9mm 1.4mm; vertical-align:top; text-align:left; line-height:1.22 }}
thead th {{ font-size:7pt; color:var(--mute); font-weight:600; border-bottom:1px solid var(--rule) }}
tbody th {{ width:38mm; font-weight:400; background:none; border-bottom:1px solid var(--rule) }}
tbody th b {{ font-weight:700 }} tbody th em {{ display:block; font-style:normal; color:var(--acc); font-size:6.4pt }}
td b {{ font-size:9pt; display:block; line-height:1 }} td span {{ display:block; margin-top:.6mm; font-size:6.5pt; color:#3d382f }}
td.ok {{ background:var(--ok) }} td.fix {{ background:var(--fix) }} td.part {{ background:var(--part) }} td.drop {{ background:var(--drop) }}
.key {{ font:6.8pt "Helvetica Neue",Arial,sans-serif; color:var(--mute); margin:1.2mm 0 0 }}
.cols {{ display:grid; grid-template-columns:1.08fr 1fr; gap:6mm; align-items:start }}
.visit {{ border:1.5px solid var(--ink); padding:3mm 3.5mm; background:#fff }}
.visit h3 {{ margin:0 0 1.5mm; font:700 12pt/1.15 "Georgia",serif }}
.visit ol {{ margin:1.5mm 0 0; padding-left:4.3mm }} .visit li {{ margin:0 0 1.2mm }}
p {{ margin:0 0 2mm }} small, .small {{ font-size:8pt; color:var(--mute) }}
svg {{ display:block }} .g {{ stroke:var(--rule); stroke-width:.5 }} .ax {{ font:6.5px "Helvetica Neue",Arial,sans-serif; fill:var(--mute) }}
.band {{ fill:#cfc8b8; opacity:.55 }} .s4 {{ fill:none; stroke:var(--acc); stroke-width:1.6 }} .mark {{ stroke:var(--ink); stroke-width:.6; stroke-dasharray:2 2 }}
.lab {{ font:6.8px "Helvetica Neue",Arial,sans-serif; fill:var(--ink) }} .s4t {{ fill:var(--acc); font-weight:700 }}
.cap {{ font:7pt/1.3 "Helvetica Neue",Arial,sans-serif; color:var(--mute); margin:1mm 0 0 }}
.then {{ font-size:8.8pt; margin-top:2mm }} .then b {{ font-family:"Helvetica Neue",Arial,sans-serif; font-size:7.2pt; letter-spacing:.04em }}
</style></head><body><div class="page">
<h1>Network health check: what to trust, and where to send the technician</h1>
<p class="sub">Ridgeline Schools Weather Network · 8 stations · logger data 1 March – 11 April 2025 · prepared for the network coordinator</p>
<p class="bl"><b>Short version:</b> six of the eight stations are fit for the spring summary, with small gaps listed below.
Two readings are not: <b>S04’s daytime temperature</b> (it has been drifting warm since mid-March and is still getting worse) and
<b>S07’s wind</b> since 26 March (about a quarter of what it should read). <b>Send the technician to S04.</b></p>

<h2>1 · Can each reading go in the spring summary?</h2>
<table><thead><tr><th></th>{head}</tr></thead><tbody>{rows}</tbody></table>
<p class="key"><b>✓</b> use as is &nbsp; <b>~</b> usable after a stated correction &nbsp; <b>◐</b> usable apart from the lost period &nbsp; <b>✕</b> leave out. Nothing else in the six weeks looked wrong; S01’s snow-covered panel and the 30 March “snowed in” visit left no mark on the data.</p>

<div class="cols">
<div>
<h2>2 · The one visit next week</h2>
<div class="visit"><h3>S04, Foothills Community Garden. One hour.</h3>
<p style="margin:0">Temperature is the number the summary leads with, and S04 is the only station where it is wrong in a way nobody can fix afterwards.</p>
<ol>
<li><b>First, 5 minutes at midday in full sun:</b> hold a hand thermometer in the shade next to the shield and compare. Expect the logger to read about 4 °C warmer.</li>
<li><b>Then look at the shield</b>: paint on the louvres or the bracket, slats stuck together, the shield now sitting against the freshly painted white post.</li>
<li><b>Fix it:</b> clean or replace the shield; move it off the post if it touches; re-check at the next sunny noon.</li>
<li>Spare time: look in the rain funnel again (it blocked once, 29 Mar – 2 Apr).</li>
</ol></div>
<p class="then"><b>NEXT BEST</b> S03 (temperature dropped out four times, once for 3½ days: likely a loose cable, but each drop is easy to spot and leave out) and S07 (wind can be rescaled in the office once someone has compared it with a handheld anemometer).</p>
</div>
<div>
<h2>Why S04, in one picture</h2>
{chart}
<p class="cap">Midday temperature at S04 minus what the other stations say it should be (red), against the spread of the other seven (grey). Until mid-March S04 sits inside the pack. Afterwards it climbs to <b>+4.7 °C</b>. At night it is still normal, which points at the sun on the shield, not at the weather.</p>
<h2>Housekeeping, no visit needed</h2>
<p class="small"><b>S06</b> logger clock has run 6 hours behind since the battery swap on 24 March (it shows local time): add 6 h to those rows.
<b>S02</b> pressure reads 6.4 hPa high since the board swap on 21 March: subtract it, or recalibrate when someone is passing.
<b>S05</b> install sheet puts the station 20 km too far south.
<b>S08</b> drop the repeated 5 April; 16–18 March is simply missing.</p>
</div></div>
</div></body></html>'''
open("report.html", "w", encoding="utf-8").write(html)
print("report.html written")
