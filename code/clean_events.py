"""
clean_events.py  -  Step 1 of the fission-events astrology project.

Reads all_atombomb-tests.xls (a spreadsheet import of Wm. Robert Johnston's
nuclear test database, 2009 snapshot), repairs import damage, classifies each
row, adds the North Korean tests of 2013-2017, and writes:

    events_clean.csv        every row, cleaned, with flags (UTF-8)
    events_review.csv       rows that were repaired or need a human look
    cleaning_log.txt        one line per repair, with the original values

Usage (Windows or Linux, Python 3.10+):
    pip install xlrd
    python clean_events.py all_atombomb-tests.xls  output_folder

Nothing in the source file is changed.  Every repair is logged.
"""
import csv
import math
import os
import re
import sys
from datetime import datetime, timedelta

import xlrd

MONTHS = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()

# Column positions in the source sheet (header row 1).
C = dict(id=0, series=1, shot=2, code=3, year=4, mon=5, day=6, time=7, site=8,
         lat=9, lon=10, lt_code=11, hole=12, hob=13, gzalt=14, gz_code=15,
         type=16, pur=17, yd_mn=18, yd_mx=19, yd_est=20, yd_pref=21, mag=22,
         crat=23, vent=24, devic=25, warhead=26, r=27, n=28, sources=29)

SHOT_CODES = {"S", "SS", "X", "N", "?", "r"}
DEVICE_RE = re.compile(r"^(BF|FZ|IC|IP|IU|LI|ND|TC|TD|TN|SL|CTN|PR|ER)(\b|[-?\d])")
CURIE_RE = re.compile(r"(<|>)?\s*([\d.]+)\s*(k|M)?Ci\b")
POLAR = 66.5622  # Arctic/Antarctic circle, degrees

# Source sheet blocks, identified by blank separator rows and ID# resets.
# (first sheet row, last sheet row, country, list)
#   list: main = nuclear test list; H = hydronuclear/subcritical list;
#         N = non-nuclear and ambiguous events list; OTH = unattributed
BLOCKS = [
    (2, 7, "IND", "main"), (8, 14, "PAK", "main"), (15, 15, "UNK", "OTH"),
    (16, 17, "PRK", "main"), (18, 18, "CHN", "H"), (20, 67, "CHN", "main"),
    (69, 278, "FRA", "main"), (280, 295, "GBR", "H"), (297, 341, "GBR", "main"),
    (343, 432, "USSR", "N"), (434, 536, "USSR", "H"), (538, 1521, "USSR", "main"),
    (1523, 1543, "USA", "H"), (1546, 2675, "USA", "main"),
]

# North Korean tests after the 2009 snapshot.  Times UTC, positions and yield
# ranges from Wikipedia "List of nuclear weapons tests of North Korea", which
# cites USGS; verify against the USGS event pages before publication.
NK_ADDITIONS = [
    # id, y, m, d, hh, mm, ss, lat, lon, yd_min, yd_max
    (4003, 2013, 2, 12, 2, 57, 51.0, 41.26809, 129.08076, 6, 16),
    (4004, 2016, 1, 6, 1, 30, 1.0, 41.30900, 129.03399, 7, 16.5),
    (4005, 2016, 9, 9, 0, 30, 1.0, 41.298, 129.015, 15, 25),
    (4006, 2017, 9, 3, 3, 30, 1.94, 41.343, 129.036, 70, 280),
]


def num(v):
    """Return a float for a numeric cell or a clean numeric string, else None."""
    if isinstance(v, (int, float)) and v != "":
        return float(v)
    if isinstance(v, str):
        s = v.strip()
        if re.fullmatch(r"[-+]?\d*\.?\d+", s):
            return float(s)
    return None


def text(v):
    if v is None or v == "":
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def decimals(v):
    s = repr(float(v))
    return 0 if "." not in s else len(s.split(".")[1].rstrip("0"))


def km(lat1, lon1, lat2, lon2):
    p = math.pi / 180
    a = (math.sin((lat2 - lat1) * p / 2) ** 2 + math.cos(lat1 * p) * math.cos(lat2 * p)
         * math.sin((lon2 - lon1) * p / 2) ** 2)
    return 12742 * math.asin(math.sqrt(a))


class Row:
    def __init__(self, sheet_row, cells, country, lst):
        self.sheet_row = sheet_row
        self.c = cells          # list of (ctype, value)
        self.country = country
        self.list = lst
        self.issues = []        # problems left in the data
        self.repairs = []       # what we changed

    def v(self, key):
        return self.c[C[key]][1]

    def t(self, key):
        return self.c[C[key]][0]

    def repair(self, field, old, new, why):
        self.repairs.append(f"{field}: {old!r} -> {new!r} ({why})")


def read_sheet(path):
    wb = xlrd.open_workbook(path)
    sh = wb.sheet_by_index(0)
    rows = []
    for first, last, country, lst in BLOCKS:
        for r in range(first - 1, min(last, sh.nrows)):
            cells = [(sh.cell_type(r, c), sh.cell_value(r, c)) for c in range(sh.ncols)]
            if all(ct in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK) for ct, _ in cells):
                continue
            rows.append(Row(r + 1, cells, country, lst))
    return rows


def clean(row):
    """Return a dict of cleaned fields for one source row."""
    o = {}
    R = row

    o["country"] = R.country
    o["source_list"] = R.list
    o["source_id"] = text(R.v("id"))
    o["source_row"] = R.sheet_row
    o["series"] = text(R.v("series"))
    shot = text(R.v("shot"))
    code = text(R.v("code"))
    if code and code not in SHOT_CODES:
        R.repair("shot", shot, shot + code, "shot name split across two columns")
        shot, code = shot + code, ""
    o["shot"] = shot
    o["shot_code"] = code

    # ---- date ----------------------------------------------------------
    year, mon, day = R.v("year"), text(R.v("mon")).upper(), R.v("day")
    timev = R.v("time")
    lat, lon = R.v("lat"), R.v("lon")

    # Known garbled rows (text import shifted characters between columns).
    if R.list == "N" and o["source_id"] == "2007":
        R.repair("date/time/lat/lon", (year, R.v("mon"), R.v("day"), timev, lat, lon),
                 (1967, "JUN", 3, "09:20:59", 51.68, 75.10), "characters shifted across columns")
        year, mon, day, timev, lon = 1967, "JUN", 3, "09:20:59", 75.10
        R.issues.append("repaired_shifted_row")
    if R.list == "N" and o["source_id"] == "2016":
        R.repair("date/time", (R.v("mon"), R.v("day"), timev), ("JUL", 14, "14:59:49.01"),
                 "characters shifted across columns")
        mon, day, timev = "JUL", 14, "14:59:49.01"
        R.issues.append("repaired_shifted_row")

    y = int(year) if num(year) else None
    m = MONTHS.index(mon) + 1 if mon in MONTHS else None
    d = int(day) if num(day) else None
    o["year"], o["month"], o["day"] = y, m, d

    # ---- time ----------------------------------------------------------
    secs = None
    if R.t("time") == xlrd.XL_CELL_DATE or (isinstance(timev, float) and R.t("time") == xlrd.XL_CELL_NUMBER):
        secs = round(float(timev) * 86400, 2)
    elif isinstance(timev, str) and timev.strip():
        s = timev.strip().replace(";", ":")
        mt = re.search(r"(\d{1,2}):(\d{2}):(\d{2}(?:\.\d+)?)$", s)
        if mt:
            secs = int(mt[1]) * 3600 + int(mt[2]) * 60 + float(mt[3])
            if s != timev.strip() and "repaired_shifted_row" not in R.issues:
                R.repair("time", timev, s, "typo in time")
    o["has_date"] = all(x is not None for x in (y, m, d))
    o["has_time"] = secs is not None
    o["time_utc"] = ""
    o["datetime_utc"] = ""
    if o["has_date"]:
        try:
            base = datetime(y, m, d)
        except ValueError:
            R.issues.append("invalid_date")
            o["has_date"] = False
        else:
            if secs is not None:
                dt = base + timedelta(seconds=secs)
                o["datetime_utc"] = dt.isoformat(timespec="milliseconds")
                hh, rem = divmod(secs, 3600)
                mm, ss = divmod(rem, 60)
                o["time_utc"] = f"{int(hh):02d}:{int(mm):02d}:{ss:05.2f}"
    if not o["has_date"]:
        R.issues.append("no_full_date")
    elif not o["has_time"]:
        R.issues.append("no_time")
    if o["has_time"]:
        whole = abs(secs - round(secs)) < 0.005 or abs(secs % 60 - 0.04) < 0.005
        o["time_on_round_minute"] = whole and round(secs) % 60 == 0
        if secs == 0:
            R.issues.append("time_is_exactly_midnight")
    else:
        o["time_on_round_minute"] = ""

    # ---- position ------------------------------------------------------
    la, lo = num(lat), num(lon)
    if R.country == "USSR" and R.list == "main" and o["source_id"] in ("913", "935", "936", "937"):
        # '78.0  197' + leading '2' of next cell  -> 78.01972
        R.repair("lon", lon, 78.01972, "digits split across columns")
        lo = 78.01972
        R.issues.append("repaired_coordinates")
    if R.country == "USSR" and R.list == "main" and o["source_id"] == "325":
        R.repair("lat/lon", (lat, lon), (49.81972, 78.13722), "digits split across columns")
        la, lo = 49.81972, 78.13722
        R.issues.append("repaired_coordinates")
    o["lat"], o["lon"] = la, lo
    o["has_position"] = la is not None and lo is not None
    if not o["has_position"]:
        R.issues.append("no_position")
    else:
        o["coord_decimals"] = min(decimals(la), decimals(lo))
        if o["coord_decimals"] <= 1:
            R.issues.append("generic_site_position")
    o["above_polar_circle"] = bool(o["has_position"] and abs(la) > POLAR)
    o["loc_time_code"] = text(R.v("lt_code")) if R.t("lt_code") == xlrd.XL_CELL_TEXT else ""
    if R.v("lt_code") != "" and R.t("lt_code") != xlrd.XL_CELL_TEXT:
        R.issues.append("loc_time_code_garbled")

    # ---- site ----------------------------------------------------------
    site = R.v("site")
    if R.t("site") == xlrd.XL_CELL_ERROR or (isinstance(site, str) and "#NAME" in site):
        o["site"] = ""
        o["site_note"] = "off-site location; its area code began with - and was lost as #NAME? in Excel"
    else:
        o["site"] = text(site)
        o["site_note"] = ""

    # ---- burst geometry ------------------------------------------------
    hole = text(R.v("hole"))
    hob = num(R.v("hob"))
    if hole.endswith("-") and hob is not None and hob > 0:
        R.repair("hob", hob, -hob, "minus sign had slipped into HOLE column")
        hob = -hob
        hole = hole.rstrip("- ").strip()
    o["hole"] = hole
    o["hob_m"] = hob
    o["gzalt_m"] = num(R.v("gzalt"))
    o["gz_code"] = text(R.v("gz_code")) if R.t("gz_code") == xlrd.XL_CELL_TEXT else ""

    typ = text(R.v("type"))
    pur = text(R.v("pur"))
    if typ == "UG-" and pur.startswith("T"):
        R.repair("type/pur", (typ, pur), ("UG-T", pur[1:].strip()), "split across columns")
        typ, pur = "UG-T", pur[1:].strip()
    mp = re.fullmatch(r"(G|WR|SE)\s+(\S+)", pur)
    if mp and mp[1] == "G":
        R.repair("pur", pur, mp[2], "stray character from TYPE column")
        pur = mp[2]
    elif re.fullmatch(r"(WR|SE)\s+0", pur):
        R.repair("pur", pur, pur.split()[0], "stray '0' from yield column")
        pur = pur.split()[0]
    o["type"] = typ
    o["type_major"] = typ.split("-")[0] if typ else ""
    o["purpose"] = pur

    # ---- yields --------------------------------------------------------
    o["yield_min_kt"] = num(R.v("yd_mn"))
    o["yield_max_kt"] = num(R.v("yd_mx"))
    est = text(R.v("yd_est"))
    me = re.fullmatch(r"([<>]?)(\.?\d[\d.]*)\s*([A-Z]{0,2})", est)
    o["yield_est_kt"] = float(me[2]) if me else None
    o["yield_est_note"] = me[3] if me else (est if est else "")
    pref = R.v("yd_pref")
    o["yield_kt"] = num(pref)
    o["yield_code"] = "" if o["yield_kt"] is not None else text(pref)
    sp = re.fullmatch(r"(\S+)\s{2,}(\d+\.?\d*)", o["yield_code"])
    if sp and R.list == "main":
        # e.g. 'S    58': a note letter from the estimate column ran into the value
        R.repair("yield_kt", o["yield_code"], float(sp[2]), "note ran into value; low confidence")
        o["yield_kt"], o["yield_code"] = float(sp[2]), ""
        R.issues.append("yield_low_confidence")
    elif o["yield_code"] and o["yield_code"] not in ("H", "C", "EQ") and R.list == "main":
        R.issues.append("yield_unparsed")
    mag = text(R.v("mag"))
    mm_ = re.fullmatch(r"(\d\.?\d*)\s*([A-Z]?)", mag)
    sp = re.fullmatch(r"\d\s+(\d\.\d+)", mag)
    if sp:
        R.repair("mag", mag, float(sp[1]), "stray digit from previous column")
        mm_ = None
        o["mag_mb"], o["mag_note"] = float(sp[1]), ""
    else:
        o["mag_mb"] = float(mm_[1]) if mm_ else None
        o["mag_note"] = mm_[2] if mm_ else mag

    # ---- outcome fields (kept raw; layouts differ between national lists) --
    tail = [text(R.v(k)) for k in ("crat", "vent", "devic", "warhead", "r", "n")]
    o["crater_raw"], o["vent_raw"], o["device_raw"], o["warhead_raw"], o["r_raw"], o["n_raw"] = tail
    blob = " ".join(tail[1:3])
    o["vented"] = bool(re.search(r"(^|\s)V(\s|$)", o["vent_raw"]) or "Ci" in blob or
                       o["vent_raw"].startswith("V "))
    ci = CURIE_RE.search(blob)
    o["release_ci"] = (float(ci[2]) * {None: 1, "k": 1e3, "M": 1e6}[ci[3]]) if ci else None
    dev = ""
    for cand in (o["device_raw"], o["crater_raw"]):
        if DEVICE_RE.match(cand):
            dev = cand
            break
    o["device"] = dev
    o["device_class"] = re.match(r"[A-Z]+", dev)[0] if dev else ""
    if R.country == "USA":
        o["crater_m"] = None  # US crater column has two sub-fields; meaning unverified
    else:
        o["crater_m"] = num(o["crater_raw"])
    o["crater_or_collapse"] = o["crater_raw"].startswith("C") or bool(o["crater_m"])
    wh = o["warhead_raw"]
    if o["r_raw"].startswith("-") or o["r_raw"].startswith("=-"):
        wh = (wh + o["r_raw"].lstrip("=").split()[0].replace("#NAME?", "")).strip()
    o["warhead"] = re.sub(r"\s{2,}", " ", wh)
    o["sponsor_lab"] = o["r_raw"] if R.country == "USA" and R.list == "main" else ""
    o["sources"] = text(R.v("sources"))
    return o


def classify(o):
    """event_class and the default analysis flag."""
    if o["source_list"] == "N":
        cls = "non_nuclear_or_ambiguous"
    elif o["source_list"] == "H":
        cls = "hydronuclear_or_subcritical"
    elif o["source_list"] == "OTH":
        cls = "unconfirmed"          # 1979 Vela incident
    elif o["purpose"] == "C":
        cls = "combat"
    else:
        cls = "nuclear_test"
    o["event_class"] = cls
    no_det = o["device_class"] == "ND" or o["yield_kt"] == 0
    o["no_nuclear_yield"] = bool(no_det)
    o["chartable"] = bool(o["has_date"] and o["has_time"] and o["has_position"])
    # A time of exactly 00:00:00 is almost always a missing time stored as zero.
    midnight = "time_is_exactly_midnight" in o["issues"]
    o["include_default"] = bool(o["chartable"] and cls in ("nuclear_test", "combat")
                                and not no_det and not midnight)


def add_groups(rows):
    """Salvo detonations share one moment and place: give them one chart_group."""
    pts = sorted([o for o in rows if o["chartable"]], key=lambda o: o["datetime_utc"])
    gid = 0
    last = None
    for o in pts:
        t = datetime.fromisoformat(o["datetime_utc"])
        if (last and o["country"] == last["country"]
                and abs((t - datetime.fromisoformat(last["datetime_utc"])).total_seconds()) < 1.0
                and km(o["lat"], o["lon"], last["lat"], last["lon"]) < 50):
            o["chart_group"] = last["chart_group"]
        else:
            gid += 1
            o["chart_group"] = f"G{gid:04d}"
        last = o
    for o in rows:
        o.setdefault("chart_group", "")
    sizes = {}
    for o in rows:
        if o["chart_group"]:
            sizes[o["chart_group"]] = sizes.get(o["chart_group"], 0) + 1
    for o in rows:
        o["chart_group_size"] = sizes.get(o["chart_group"], "")


def nk_rows():
    out = []
    for i, y, m, d, hh, mm, ss, la, lo, ymin, ymax in NK_ADDITIONS:
        dt = datetime(y, m, d, hh, mm) + timedelta(seconds=ss)
        o = dict(country="PRK", source_list="added", source_id=str(i), source_row="",
                 series="", shot=f"DPRK test {i - 4000}", shot_code="", year=y, month=m,
                 day=d, has_date=True, has_time=True,
                 time_utc=f"{hh:02d}:{mm:02d}:{ss:05.2f}",
                 datetime_utc=dt.isoformat(timespec="milliseconds"),
                 time_on_round_minute=False, lat=la, lon=lo, has_position=True,
                 coord_decimals=min(decimals(la), decimals(lo)), above_polar_circle=False,
                 loc_time_code="S", site="P", site_note="Punggye-ri", hole="", hob_m=None,
                 gzalt_m=None, gz_code="", type="UG-T", type_major="UG", purpose="WR",
                 yield_min_kt=ymin, yield_max_kt=ymax, yield_est_kt=None, yield_est_note="",
                 yield_kt=None, yield_code="", mag_mb=None, mag_note="", crater_raw="",
                 vent_raw="", device_raw="", warhead_raw="", r_raw="", n_raw="",
                 vented=False, release_ci=None, device="", device_class="", crater_m=None,
                 crater_or_collapse=False, warhead="", sponsor_lab="",
                 sources="Wikipedia list of DPRK tests (USGS times); verify",
                 issues="added_from_outside_source", repairs="")
        out.append(o)
    return out


def main(src, outdir):
    os.makedirs(outdir, exist_ok=True)
    rows = read_sheet(src)
    cleaned = []
    log = []
    for R in rows:
        o = clean(R)
        o["issues"] = ";".join(dict.fromkeys(R.issues))
        o["repairs"] = " | ".join(R.repairs)
        cleaned.append(o)
        for rep in R.repairs:
            log.append(f"sheet row {R.sheet_row} ({R.country} {R.list} #{o['source_id']} "
                       f"{o['shot'] or o['series']}): {rep}")
    cleaned += nk_rows()
    for o in cleaned:
        classify(o)
        o["event_key"] = f"{o['country']}-{o['source_list']}-{o['source_id']}"
    keys = [o["event_key"] for o in cleaned]
    dup = {k for k in keys if keys.count(k) > 1}
    for o in cleaned:
        if o["event_key"] in dup:
            o["event_key"] += f"-r{o['source_row']}"
    add_groups(cleaned)

    # Site recovery: a lost site name takes the site of the nearest
    # same-country event within 25 km.
    named = [o for o in cleaned if o["site"] and o["has_position"]]
    for o in cleaned:
        if not o["site"] and o["site_note"].startswith("off-site") and o["has_position"]:
            best = min((x for x in named if x["country"] == o["country"]),
                       key=lambda x: km(o["lat"], o["lon"], x["lat"], x["lon"]), default=None)
            if best and km(o["lat"], o["lon"], best["lat"], best["lon"]) < 25:
                log.append(f"sheet row {o['source_row']} ({o['event_key']}): site '' -> "
                           f"'{best['site']}' (nearest named site, "
                           f"{km(o['lat'], o['lon'], best['lat'], best['lon']):.1f} km)")
                o["site"] = best["site"]
                o["site_note"] = "inferred from nearest named site"

    cols = ["event_key", "country", "source_list", "source_id", "source_row", "event_class",
            "include_default", "chartable", "chart_group", "chart_group_size", "series", "shot",
            "shot_code", "year", "month", "day", "time_utc", "datetime_utc", "has_date",
            "has_time", "time_on_round_minute", "loc_time_code", "site", "site_note", "lat",
            "lon", "has_position", "coord_decimals", "above_polar_circle", "hole", "hob_m",
            "gzalt_m", "gz_code", "type", "type_major", "purpose", "yield_min_kt",
            "yield_max_kt", "yield_est_kt", "yield_est_note", "yield_kt", "yield_code",
            "no_nuclear_yield", "mag_mb", "mag_note", "device", "device_class", "warhead",
            "sponsor_lab", "vented", "release_ci", "crater_m", "crater_or_collapse",
            "crater_raw", "vent_raw", "device_raw", "warhead_raw", "r_raw", "n_raw", "sources",
            "issues", "repairs"]
    cleaned.sort(key=lambda o: (o["datetime_utc"] or f"{o['year'] or 0:04d}", o["event_key"]))
    with open(os.path.join(outdir, "events_clean.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(cleaned)
    review = [o for o in cleaned if o["repairs"] or (o["issues"] and o["event_class"] in
              ("nuclear_test", "combat") and not set(o["issues"].split(";")) <= {"generic_site_position"})]
    with open(os.path.join(outdir, "events_review.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(review)
    with open(os.path.join(outdir, "cleaning_log.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(log) + "\n")
    print(f"{len(cleaned)} rows written; {sum(o['include_default'] for o in cleaned)} in the "
          f"default analysis set; {len(review)} rows for review; {len(log)} repairs logged.")
    return cleaned


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
