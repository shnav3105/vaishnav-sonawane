Name: Vaishnav Sonawane
Email: vaiyt3105@gmail.com / 1272250322@mitwpu.edu.in
Video: https://drive.google.com/file/d/1R3bRwwdyTugrM318QcfrBL5saXmis3Z4/view?usp=sharing
Run: `python check.py <path-to-pack-folder>`

# Ridgeline station checker

`check.py` reads a data pack (`stations.csv`, `data/Sxx.csv`, `gps/Sxx.nmea`) and writes `flags.csv` into the folder you run it from. It needs Python 3 with `pandas` and `numpy` and runs in about 2 s. Stations are read from `stations.csv`; every threshold is physical or relative to the other stations, and no dates are hard-coded.
`python make_report.py <pack>` rebuilds `report.html` from `flags.csv`; the report is also saved as `report.pdf` (A4, one page).

## What each check does

| Check | Rule | Action |
|---|---|---|
| Logger clock vs GPS | Hourly `$GPRMC` time vs logger stamp; offset > 2 min for 3+ fixes. The data row where the clock jumped is found from the step in the file's timestamps. | correct (shift) |
| Duplicates / gaps | Repeated timestamps (identical or not); missing 10-min records | exclude |
| Sensor error codes | Temperature exactly -40 or 85 (reset/limit codes) and other usual sentinels | exclude |
| Out of physical range | Per-channel limits | exclude |
| Stuck sensor | Temperature >= 3 h, pressure >= 6 h, non-zero wind >= 3 h identical to 0.1 | exclude |
| Humidity pinned | RH >= 99.5 % for >= 8 h (dips under 1 h tolerated) while most other stations are not saturated | exclude |
| Pressure step | One-step jump vs the other stations' change, with the offset persisting | correct (offset) |
| Wind scale change | 12-hour ratio to the other stations' median wind; best single step >= 1.7x | correct (factor) |
| Rain gauge | Nothing for 48 h while the network median has >= 5 mm; a release of >= 5 mm in 10 min | exclude |
| Sunshine | Above 1.5 x solar constant x sin(sun elevation); zero by day; whole days under 30 % of the network | exclude |
| Temperature exposure | After lapse-rate correction, a bias that grows with the station's own sunshine from an onset day, with night unchanged | exclude |
| Elevation cold/warm | Mean differs > 4 C but elevation (6.5 K/km) explains it | keep |
| Metadata | GPS median position > 1 km or altitude > 50 m from `stations.csv`; GPS jumps | correct / exclude |

Checks that compare stations need 3-4 stations and are skipped otherwise. A broken file gives a `file unreadable` flag instead of stopping the run. I tested generalisation on a perturbed copy of the pack (a station removed, a new pressure step, a wind scale change, a stuck temperature).

## What I did not get to

- Wind direction is not checked (it differs naturally between sites, so there is no easy network reference).
- The S07 change time is good to a few hours, and the x4 factor is an estimate; it could be 3.6 (a unit change), which the data cannot separate.
- The S04 shield fault is judged against a lapse-rate-corrected median of 7 stations spread over 1,500 m of elevation, which is a coarse reference.
- Rain is only checked for blockage and bursts, not for a gauge that reads consistently low.
- Ranking stations for the technician visit is done by hand, not by the code.
