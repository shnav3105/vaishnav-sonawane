#!/usr/bin/env python3
"""Ridgeline station-network checker.

Usage:  python check.py <pack_folder>        (writes ./flags.csv)

Reads stations.csv, data/Sxx.csv and gps/Sxx.nmea from the pack and writes one row per
problem it believes is real. See README.md for what each check does and its thresholds.
Needs only pandas + numpy. Nothing here is specific to the 8 sample stations or the six
weeks: stations come from stations.csv, thresholds are physical or relative to the network,
and no dates are hard-coded.
"""
import os
import sys

import numpy as np
import pandas as pd

STEP = pd.Timedelta("10min")
CH = ["temp_c", "rh_pct", "pressure_hpa", "wind_kmh", "wind_dir_deg", "rain_mm", "ghi_wm2"]
FMT = "%Y-%m-%d %H:%M"
FLAGS = []


def add(sid, ch, start, end, issue, action, note):
    FLAGS.append(dict(station_id=sid, channel=ch,
                      start_utc=pd.Timestamp(start).strftime(FMT),
                      end_utc=pd.Timestamp(end).strftime(FMT),
                      issue=issue, action=action, note=note))


# ------------------------------------------------------------------ helpers
def runs(mask):
    """(first, last) positions, inclusive, of each run of True."""
    m = np.asarray(mask, dtype=bool)
    if not m.any():
        return []
    d = np.diff(np.r_[0, m.astype(int), 0])
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0] - 1))


def nmea_ok(sentence):
    if "*" not in sentence:
        return False
    body, cs = sentence[1:].split("*", 1)
    x = 0
    for c in body:
        x ^= ord(c)
    try:
        return x == int(cs.strip()[:2], 16)
    except ValueError:
        return False


def dm_to_deg(v, hemi):
    v = float(v)
    d = int(v // 100)
    x = d + (v - d * 100) / 60.0
    return -x if hemi in "SW" else x


def sun_elevation(t, lat, lon):
    """Solar elevation (deg) for UTC timestamps. NOAA low-precision formulae."""
    t = pd.Series(t)
    n = t.dt.dayofyear + (t.dt.hour + t.dt.minute / 60.0) / 24.0
    g = 2 * np.pi / 365.0 * (n - 1)
    eot = 229.18 * (0.000075 + 0.001868 * np.cos(g) - 0.032077 * np.sin(g)
                    - 0.014615 * np.cos(2 * g) - 0.040849 * np.sin(2 * g))
    dec = (0.006918 - 0.399912 * np.cos(g) + 0.070257 * np.sin(g) - 0.006758 * np.cos(2 * g)
           + 0.000907 * np.sin(2 * g) - 0.002697 * np.cos(3 * g) + 0.00148 * np.sin(3 * g))
    ha = np.radians(((t.dt.hour * 60 + t.dt.minute + eot + 4 * lon) - 720) / 4.0)
    la = np.radians(lat)
    return np.degrees(np.arcsin(np.sin(la) * np.sin(dec) + np.cos(la) * np.cos(dec) * np.cos(ha))).values


def hav_km(lat1, lon1, lat2, lon2):
    p = np.pi / 180
    a = (np.sin((lat2 - lat1) * p / 2) ** 2
         + np.cos(lat1 * p) * np.cos(lat2 * p) * np.sin((lon2 - lon1) * p / 2) ** 2)
    return 2 * 6371 * np.arcsin(np.sqrt(a))


def setnan(df, a, b, c):
    df.iloc[a:b + 1, df.columns.get_loc(c)] = np.nan


# ------------------------------------------------------------------ GPS
def read_gps(path):
    rmc, gga, bad = [], [], 0
    if not os.path.exists(path):
        return pd.DataFrame(), pd.DataFrame(), 0
    for line in open(path, errors="replace"):
        line = line.strip()
        if "," not in line:
            continue
        ts, sen = line.split(",", 1)
        try:
            lt = pd.Timestamp(ts)
        except Exception:
            bad += 1
            continue
        if not nmea_ok(sen):
            bad += 1
            continue
        f = sen.split("*")[0].split(",")
        try:
            if f[0].endswith("RMC"):
                ok = f[2] == "A" and f[3] != ""
                t = pd.to_datetime(f[9] + f[1][:6], format="%d%m%y%H%M%S", errors="coerce")
                rmc.append(dict(logger=lt, gps=t, valid=ok,
                                lat=dm_to_deg(f[3], f[4]) if ok else np.nan,
                                lon=dm_to_deg(f[5], f[6]) if ok else np.nan))
            elif f[0].endswith("GGA"):
                gga.append(dict(logger=lt, alt=float(f[9]) if f[9] else np.nan))
        except (ValueError, IndexError):
            bad += 1
    return pd.DataFrame(rmc), pd.DataFrame(gga), bad


# ------------------------------------------------------------------ phase 1: one station
def load_station(sid, pack, meta):
    """Return (frame on a true-UTC 10-min grid, (gps_lat, gps_lon)). Faults are flagged on the way."""
    raw = pd.read_csv(os.path.join(pack, "data", f"{sid}.csv"))
    raw["timestamp_utc"] = pd.to_datetime(raw["timestamp_utc"], errors="coerce")
    nbad = int(raw["timestamp_utc"].isna().sum())
    raw = raw.dropna(subset=["timestamp_utc"]).reset_index(drop=True)
    if nbad:
        add(sid, "all", raw.timestamp_utc.min(), raw.timestamp_utc.max(), "unreadable timestamps",
            "exclude", f"{nbad} rows had no readable timestamp and were dropped.")
    for c in CH:
        raw[c] = pd.to_numeric(raw.get(c), errors="coerce")
    t0, t1 = raw.timestamp_utc.min(), raw.timestamp_utc.max()

    rmc, gga, nbad_gps = read_gps(os.path.join(pack, "gps", f"{sid}.nmea"))
    pos = (np.nan, np.nan)

    # --- GPS: position, altitude, no-fix spells --------------------------------------
    if len(rmc):
        v = rmc[rmc.valid]
        if len(v):
            pos = (v.lat.median(), v.lon.median())
            dkm = hav_km(meta.lat, meta.lon, pos[0], pos[1])
            if dkm > 1.0:
                add(sid, "metadata", t0, t1, "install-sheet position wrong", "correct",
                    f"GPS median fix is {dkm:.1f} km from stations.csv (lat {pos[0]-meta.lat:+.4f}, "
                    f"lon {pos[1]-meta.lon:+.4f} deg); the fix is stable to ~10 m, so the sheet is the likelier error.")
            far = (hav_km(pos[0], pos[1], rmc.lat.values, rmc.lon.values) > 0.3) & rmc.valid.values
            for a, b in runs(far):
                if b - a + 1 >= 3:
                    add(sid, "metadata", rmc.logger[a], rmc.logger[b], "GPS position jump", "exclude",
                        "GPS fixes sit more than 300 m from the station's usual position (moved or GPS fault).")
        for a, b in runs(~rmc.valid.values):
            if b - a + 1 >= 6:
                add(sid, "metadata", rmc.logger[a], rmc.logger[b], "GPS no fix for hours", "keep",
                    f"{b-a+1} hourly GPS fixes in a row are void, so the logger clock cannot be verified there.")
    if len(gga):
        alt = gga.alt.median()
        if np.isfinite(alt) and abs(alt - meta.elevation_m) > 50:
            add(sid, "metadata", t0, t1, "install-sheet elevation wrong", "correct",
                f"GPS altitude median {alt:.0f} m vs {meta.elevation_m:.0f} m on the sheet.")
    if nbad_gps > max(5, 0.05 * (len(rmc) + len(gga))):
        add(sid, "metadata", t0, t1, "corrupt GPS sentences", "keep",
            f"{nbad_gps} GPS lines failed checksum or parsing and were ignored.")

    # --- logger clock vs GPS UTC -------------------------------------------------------
    shift = np.zeros(len(raw))
    if len(rmc):
        r = rmc[rmc.valid & rmc.gps.notna()].copy()
        r["off"] = (r.logger - r.gps).dt.total_seconds()          # logger minus true time
        r["bad"] = r.off.abs() > 120
        dts = raw.timestamp_utc.diff()
        for a, b in runs(r.bad.values):
            if b - a + 1 < 3:
                continue
            seg = r.iloc[a:b + 1]
            off = np.round(seg.off.median() / 60.0) * 60.0
            # the data row where the clock changed: a step in logger time of (10 min + off)
            hits = np.where((dts - STEP).dt.total_seconds().sub(off).abs() < 90)[0]
            if len(hits):
                i0 = int(hits[0])
            else:  # no visible step: start at the first row stamped at/after the first bad fix
                later = np.where(raw.timestamp_utc >= seg.logger.iloc[0])[0]
                if not len(later):
                    continue
                i0 = int(later[0])
            # clock back to normal later?  last bad fix is followed by a good one
            i1 = len(raw) - 1
            if b + 1 < len(r):
                after = np.where(raw.timestamp_utc.values > seg.logger.iloc[-1].to_datetime64())[0]
                after = after[after > i0]
                if len(after):
                    i1 = int(after[0]) - 1
            shift[i0:i1 + 1] = -off
            hrs = off / 3600.0
            add(sid, "all", raw.timestamp_utc[i0] - pd.Timedelta(seconds=off),
                raw.timestamp_utc[i1] - pd.Timedelta(seconds=off),
                f"logger clock {hrs:+.1f} h off GPS UTC", "correct",
                f"All {b-a+1} GPS fixes from {seg.logger.iloc[0]:%Y-%m-%d %H:%M} show logger time {hrs:+.1f} h from GPS UTC "
                f"and the file's timestamps jump/overlap at that point. Fix: add {-hrs:.1f} h to timestamp_utc from that row on.")
    raw["t"] = raw.timestamp_utc + pd.to_timedelta(shift, unit="s")

    # --- duplicate rows, then gaps -------------------------------------------------------
    dup = raw.duplicated("t", keep="first").values      # file order: a repeated block stays contiguous
    if dup.any():
        first = raw[~dup].set_index("t")
        for a, b in runs(dup):
            blk = raw.iloc[a:b + 1]
            same = np.allclose(first.reindex(blk.t)[CH].values.astype(float),
                               blk[CH].values.astype(float), equal_nan=True)
            add(sid, "all", blk.t.iloc[0], blk.t.iloc[-1],
                "duplicated block of rows" if same else "repeated timestamps, different values", "exclude",
                f"{b-a+1} rows repeat timestamps already in the file ({'identical values' if same else 'values differ'}); "
                f"keep one copy only so sums and averages are not double-counted.")
        raw = raw[~dup]
    df = raw.sort_values("t").set_index("t")[CH]
    grid = pd.date_range(df.index.min().ceil("10min"), df.index.max(), freq="10min")
    df = df.reindex(grid)
    for a, b in runs(df.isna().all(axis=1).values):
        n = b - a + 1
        add(sid, "all", grid[a], grid[b], "missing records", "exclude",
            f"{n} consecutive 10-min records ({n/6:.1f} h) are absent from the file.")
    return df, pos


def clean_station(sid, df):
    """Checks that need no neighbours; bad values become NaN so later checks ignore them."""
    sentinels = dict(temp_c=[-40.0, 85.0, 127.0, -999.0, -9999.0], pressure_hpa=[0.0, -999.0],
                     rh_pct=[-999.0], wind_kmh=[-999.0], rain_mm=[-999.0], ghi_wm2=[-999.0])
    lim = dict(temp_c=(-60, 55), pressure_hpa=(300, 1090), wind_kmh=(0, 250), wind_dir_deg=(0, 360),
               rain_mm=(0, 25), ghi_wm2=(0, 1500), rh_pct=(0, 105))
    for c in CH:
        x = df[c]
        sent = x.isin(sentinels.get(c, []))
        lo, hi = lim[c]
        oor = ((x < lo) | (x > hi)) & ~sent
        for mask, what in ((sent, "sensor error code"), (oor, "impossible value")):
            for a, b in runs(mask.values):
                vals = sorted(set(x.iloc[a:b + 1].round(1)))[:3]
                add(sid, c, df.index[a], df.index[b], what, "exclude",
                    f"{b-a+1} reading(s) of {', '.join(f'{v:g}' for v in vals)}: "
                    + ("a sensor error/reset code, not a measurement." if what == "sensor error code"
                       else f"outside physical range {lo}..{hi}."))
        df.loc[sent | oor, c] = np.nan

    for c, n in (("temp_c", 18), ("pressure_hpa", 36), ("wind_kmh", 18)):   # flat lines
        x = df[c]
        same = ((x.diff() == 0) & x.notna())
        if c == "wind_kmh":
            same &= x > 0
        for a, b in runs(same.values):
            if b - a + 2 >= n:
                a0 = a - 1
                add(sid, c, df.index[a0], df.index[b], "sensor stuck at one value", "exclude",
                    f"{c} reads exactly {x.iloc[b]:g} for {(b-a0+1)/6:.0f} h; real air never holds still to 0.1.")
                setnan(df, a0, b, c)
    return df


# ------------------------------------------------------------------ phase 2: against the network
def others(frames, sid, c, minn=3):
    cols = {s: f[c] for s, f in frames.items() if s != sid}
    if len(cols) < minn:
        return None
    m = pd.DataFrame(cols)
    ref = m.median(axis=1)
    ref[m.notna().sum(axis=1) < minn] = np.nan
    return ref


def check_rh(sid, df, frames):
    x = df["rh_pct"]
    ref = others(frames, sid, "rh_pct")
    hi = pd.Series((x >= 99.5).astype(float).values).rolling(7, center=True, min_periods=1).max().values > 0
    hi &= (x.rolling(7, center=True, min_periods=1).max() >= 99.5).values
    for a, b in runs(hi):                     # saturated, allowing short dips (<= 1 h)
        while b > a and not x.iloc[b] >= 99.5:
            b -= 1
        n = b - a + 1
        if n < 48:
            continue
        corrob = (ref.iloc[a:b + 1] >= 95).mean() if ref is not None else 0.0
        if corrob < 0.5:
            add(sid, "rh_pct", df.index[a], df.index[b], "humidity pinned at/above 100 %", "exclude",
                f"RH >= 99.5 % for {n/6:.0f} h (peak {x.iloc[a:b+1].max():g}; above 100 is impossible) "
                f"while most other stations were not saturated.")
            setnan(df, a, b, "rh_pct")
    for a, b in runs((df["rh_pct"] > 100).values):
        add(sid, "rh_pct", df.index[a], df.index[b], "humidity above 100 %", "exclude",
            f"{b-a+1} reading(s) above 100 % (max {df['rh_pct'].iloc[a:b+1].max():g}).")
        setnan(df, a, b, "rh_pct")


def check_pressure_step(sid, df, frames):
    cols = {s: f["pressure_hpa"].diff() for s, f in frames.items() if s != sid}
    if len(cols) < 3:
        return
    r = df["pressure_hpa"].diff() - pd.DataFrame(cols).median(axis=1)
    mad = np.nanmedian(np.abs(r - np.nanmedian(r))) * 1.4826 + 1e-6
    lvl = pd.DataFrame({s: f["pressure_hpa"] - f["pressure_hpa"].median()
                        for s, f in frames.items() if s != sid}).median(axis=1)
    res = (df["pressure_hpa"] - df["pressure_hpa"].median()) - lvl
    for i in np.where(np.abs(r.values) > max(1.5, 8 * mad))[0]:
        step = np.nansum(r.values[max(0, i - 1):i + 2])
        pre, post = res.iloc[max(0, i - 36):i].median(), res.iloc[i + 1:i + 37].median()
        if abs(step) >= 1.5 and abs(post - pre) >= 0.6 * abs(step):   # a level change, not a spike
            add(sid, "pressure_hpa", df.index[i], df.index[-1], "pressure level step", "correct",
                f"Pressure jumps {step:+.1f} hPa in one 10-min step while the neighbours do not, and the offset stays "
                f"to the end of the data (board swap/recalibration?). Fix: subtract {step:.1f} hPa from then on.")
            return


def check_wind_scale(sid, df, frames):
    ref = others(frames, sid, "wind_kmh")
    if ref is None:
        return
    x = df["wind_kmh"]
    ok = (ref > 4) & x.notna()
    ratio = (x.where(ok).resample("12h").sum(min_count=6) / ref.where(ok).resample("12h").sum(min_count=6))
    ratio = ratio[ratio > 0].dropna()
    if len(ratio) < 12:
        return
    lr = np.log(ratio.values)
    best = None
    for k in range(4, len(lr) - 3):
        a, b = lr[:k], lr[k:]
        spread = max(np.median(np.abs(a - np.median(a))), np.median(np.abs(b - np.median(b))), 0.05)
        score = abs(np.median(b) - np.median(a)) / spread
        if best is None or score > best[0]:
            best = (score, k, np.median(b) - np.median(a))
    score, k, d = best
    if abs(d) < np.log(1.7) or score < 3:
        return
    edge = ratio.index[k]
    pre_r, post_r = np.exp(np.median(lr[:k])), np.exp(np.median(lr[k:]))
    bestt, bests = edge, 0.0
    for t in x.index[(x.index >= edge - pd.Timedelta("24h")) & (x.index <= edge + pd.Timedelta("12h"))]:
        p = (x.index < t) & (x.index >= t - pd.Timedelta("3h")) & ok.values
        q = (x.index >= t) & (x.index < t + pd.Timedelta("3h")) & ok.values
        if p.sum() < 6 or q.sum() < 6:
            continue
        sc = abs(np.log((x[q].sum() / ref[q].sum() + 1e-6) / (x[p].sum() / ref[p].sum() + 1e-6)))
        if sc > bests:
            bests, bestt = sc, t
    add(sid, "wind_kmh", bestt, df.index[-1], "wind speed scale change", "correct",
        f"From {bestt:%Y-%m-%d %H:%M} this station's wind is {post_r/pre_r:.2f}x its earlier share of the network's wind "
        f"({pre_r:.2f} -> {post_r:.2f}); the weather did not change. Looks like a different sensor/unit "
        f"(m/s read as km/h would be x3.6). Change time is good to a few hours. Fix: multiply by {pre_r/post_r:.1f} from then on; confirm side-by-side.")


def check_rain(sid, df, frames):
    r = df["rain_mm"]
    ref = others(frames, sid, "rain_mm")
    if ref is None:
        return
    dumps = runs(((r >= 5.0) & (ref.fillna(0) < 1.0)).values)
    r0, f0 = r.fillna(0), ref.fillna(0)
    loc48, ref48 = r0.rolling(288, min_periods=1).sum(), f0.rolling(288, min_periods=1).sum()
    for a, b in runs(((loc48 == 0) & (ref48 >= 5.0)).values):
        tips = np.where(r0.values[:a] > 0)[0]
        last_tip = tips[-1] if len(tips) else 0
        cum = f0.iloc[last_tip:].cumsum().values - f0.iloc[last_tip]
        onset = last_tip + int(np.argmax(cum >= 1.0))          # network has had >= 1 mm since the gauge last tipped
        start = onset
        while start > last_tip + 1 and f0.iloc[max(0, start - 6):start].sum() > 0:
            start -= 1
        end = b
        for da, db in dumps:                                    # the release when the funnel is cleared
            if 0 <= da - b <= 432:
                end = db
        if end - start + 1 < 36:
            continue
        burst = sum(r0.iloc[da:db + 1].sum() for da, db in dumps if start <= da <= end)
        add(sid, "rain_mm", df.index[start], df.index[end], "rain gauge blocked, then dumped", "exclude",
            f"Gauge logs nothing while the network median records {f0.iloc[start:end+1].sum():.0f} mm"
            + (f", then {burst:.0f} mm arrives in a few 10-min steps (far above any real rate)" if burst else "")
            + ": a blocked funnel holding water. Totals for this window are unusable; do not spread the burst back in time.")
        setnan(df, start, end, "rain_mm")
    for a, b in dumps:
        if df["rain_mm"].iloc[a:b + 1].notna().all():
            add(sid, "rain_mm", df.index[a], df.index[b], "implausible rain burst", "exclude",
                f"{r.iloc[a:b+1].sum():.1f} mm in {(b-a+1)*10} min while the network median is ~0.")
            setnan(df, a, b, "rain_mm")


def check_ghi(sid, df, lat, lon, frames):
    el = sun_elevation(pd.Series(df.index - pd.Timedelta("5min")), lat, lon)
    x = df["ghi_wm2"]
    limit = np.where(el > 0, 1.5 * 1361 * np.sin(np.radians(np.clip(el, 0, 90))) + 60, 60)
    for a, b in runs((x.values > limit)):
        add(sid, "ghi_wm2", df.index[a], df.index[b], "sunlight above clear-sky limit", "exclude",
            f"{b-a+1} reading(s) exceed what the sun can deliver at that elevation.")
        setnan(df, a, b, "ghi_wm2")
    for a, b in runs(((el > 20) & (x.values == 0))):
        if b - a + 1 >= 6:
            add(sid, "ghi_wm2", df.index[a], df.index[b], "sunlight sensor reads zero by day", "exclude",
                f"{b-a+1} consecutive daytime readings of 0 W/m2.")
            setnan(df, a, b, "ghi_wm2")
    ref = others(frames, sid, "ghi_wm2")
    if ref is not None:
        both = x.notna() & ref.notna() & (ref > 50)
        num = x.where(both).resample("D").sum(min_count=36)
        den = ref.where(both).resample("D").sum(min_count=36)
        for d, v in (num / den).items():
            if np.isfinite(v) and v < 0.3 and den[d] > 3000:
                add(sid, "ghi_wm2", d, d + pd.Timedelta("23h50min"), "sunlight far below network", "exclude",
                    f"Day total is {v:.0%} of the network median on a day the others had sun (snow, dirt, shading?).")


def check_temp_daytime_bias(frames, meta):
    """Station minus lapse-corrected network median. A shield/exposure fault heats the sensor in
    proportion to sunlight, so look for a change point after which (residual) = c + b * own_GHI."""
    if len(frames) < 4:
        return
    T = pd.DataFrame({s: f["temp_c"] + 0.0065 * meta.loc[s, "elevation_m"] for s, f in frames.items()})
    Gn = pd.DataFrame({s: f["ghi_wm2"] for s, f in frames.items()})
    Ta = T.sub(T.sub(T.median(axis=1), axis=0)[Gn.median(axis=1) < 5].median())   # remove constant offsets (night)
    for s in frames:
        r = Ta[s] - Ta.drop(columns=s).median(axis=1)
        g = Gn[s]
        m = (g > 100) & r.notna()
        if m.sum() < 400:
            continue
        rr, gg, tt = r[m].values, g[m].values, r[m].index
        sse0 = ((rr - rr.mean()) ** 2).sum()
        days = pd.DatetimeIndex(sorted(set(tt.normalize())))
        age = np.asarray((tt - tt[0]).total_seconds()) / 86400.0
        best = None
        for d in days[2:-5]:
            a0 = (d - tt[0]).total_seconds() / 86400.0
            ramp = np.clip(age - a0, 0, None)                     # days since onset
            X = np.c_[np.ones(len(rr)), gg / 1000.0 * ramp]       # bias = b * sunshine * days since onset
            coef, *_ = np.linalg.lstsq(X, rr, rcond=None)
            sse = ((rr - X @ coef) ** 2).sum()
            if coef[1] > 0 and (best is None or sse < best[0]):
                best = (sse, d, coef[1], ramp.max())
        if best is None:
            continue
        sse, d, b, span = best
        gain = 1 - sse / sse0
        peak = b * span * 0.9                     # warm bias at ~900 W/m2 on the last day
        n = r[~m & (g < 5)]
        n_shift = n[n.index >= d].median() - n[n.index < d].median()
        if peak >= 1.5 and gain > 0.15 and abs(n_shift) < 0.4 * peak:
            add(s, "temp_c", d, frames[s].index[-1], "daytime warm bias growing with sunshine", "exclude",
                f"Against the lapse-corrected network median, sunny-hour readings run warmer and warmer from about "
                f"{d:%Y-%m-%d} (about {peak:+.1f} C at midday by the last day) while night readings do not move "
                f"({n_shift:+.1f} C): sun-driven shield heating, and it keeps growing, so a fixed correction would be wrong. "
                f"Exclude sunny-hour (GHI > 100 W/m2) temperatures until the shield is checked.")


def check_elevation_cold(frames, meta):
    if len(frames) < 4:
        return
    mean = pd.DataFrame({s: f["temp_c"] for s, f in frames.items()}).mean()
    med, emed = mean.median(), meta.loc[list(frames), "elevation_m"].median()
    for s in frames:
        d = mean[s] - med
        expect = -6.5 * (meta.loc[s, "elevation_m"] - emed) / 1000.0
        if abs(d) > 4 and abs(d - expect) < 3:
            f = frames[s]
            add(s, "temp_c", f.index[0], f.index[-1], "much colder/warmer than the rest", "keep",
                f"Averages {d:+.1f} C against the network median; its elevation ({meta.loc[s,'elevation_m']:.0f} m vs median "
                f"{emed:.0f} m) predicts {expect:+.1f} C. Real, so do not call it a fault, but keep it out of unadjusted network averages.")


# ------------------------------------------------------------------ main
def main():
    if len(sys.argv) != 2:
        sys.exit("usage: python check.py <pack_folder>")
    pack = sys.argv[1]
    meta = pd.read_csv(os.path.join(pack, "stations.csv")).set_index("station_id")
    frames, pos = {}, {}
    for s in meta.index:
        if not os.path.exists(os.path.join(pack, "data", f"{s}.csv")):
            continue
        try:
            df, p = load_station(s, pack, meta.loc[s])
            frames[s], pos[s] = clean_station(s, df), p
        except Exception as e:  # one broken file must not stop the run
            add(s, "all", "1970-01-01 00:00", "1970-01-01 00:00", "file unreadable", "exclude",
                f"{type(e).__name__}: {e}")
    for s, df in frames.items():
        lat, lon = pos[s] if np.isfinite(pos[s][0]) else (meta.loc[s, "lat"], meta.loc[s, "lon"])
        check_rh(s, df, frames)
        check_pressure_step(s, df, frames)
        check_wind_scale(s, df, frames)
        check_rain(s, df, frames)
        check_ghi(s, df, lat, lon, frames)
    check_temp_daytime_bias(frames, meta)
    check_elevation_cold(frames, meta)
    cols = ["station_id", "channel", "start_utc", "end_utc", "issue", "action", "note"]
    out = pd.DataFrame(FLAGS, columns=cols).drop_duplicates()
    out = out.sort_values(["station_id", "start_utc", "channel"]).reset_index(drop=True)
    out.to_csv("flags.csv", index=False)
    print(f"{len(out)} flags written to flags.csv")


if __name__ == "__main__":
    main()
