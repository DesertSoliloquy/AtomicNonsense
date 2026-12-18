"""Step 2: compute astrological chart data for every chartable event.

Reads data/events_clean.csv and plan/asteroid-numbers.csv, computes one chart per
chart_group (salvo detonations share a chart) with the Swiss Ephemeris, and writes
data/charts.sqlite plus CSV copies of each table in data/csv/.

Usage (Windows or Linux):
    pip install pyswisseph pandas
    python compute_charts.py --ephe C:\\path\\to\\ephe --root C:\\path\\to\\project

--ephe is a folder holding sepl_18.se1, semo_18.se1, seas_18.se1, sefstars.txt and the
asteroid files (se00010s.se1 and so on; subfolders such as ast0\\ are searched too).
Asteroids whose file is missing are listed in the bodies table with available = 0.

Conventions (see data/CHARTS_REPORT.md):
  tropical zodiac, geocentric, apparent positions; true lunar node;
  sidereal = tropical - Lahiri ayanamsa (true, including nutation);
  houses: W Whole Sign, E Equal (from Asc), O Porphyry, P Placidus, K Koch;
  Placidus and Koch are NULL where |lat| >= 90 - obliquity (polar circle);
  house placement by ecliptic longitude between cusps;
  sector10: 36 ten-degree sectors counted clockwise from the Ascendant
    (sector 1 = the 10 degrees just above the Ascendant, toward the Midheaven);
  gauquelin: Swiss Ephemeris Gauquelin sector (1-36) from rise/set of the disc centre.
"""
import argparse
import math
import os
import sqlite3
import sys

import pandas as pd
import swisseph as swe

SIGNS = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio",
         "Sagittarius", "Capricorn", "Aquarius", "Pisces"]
HOUSE_SYSTEMS = {"W": "Whole Sign", "E": "Equal", "O": "Porphyry", "P": "Placidus", "K": "Koch"}
# Traditional (Hellenistic/medieval) sign rulers, used by parts that need "ruler of a cusp".
RULER = ["Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury", "Venus", "Mars",
         "Jupiter", "Saturn", "Saturn", "Jupiter"]

PLANETS = [  # name, swe id, kind
    ("Sun", swe.SUN, "luminary"), ("Moon", swe.MOON, "luminary"),
    ("Mercury", swe.MERCURY, "planet"), ("Venus", swe.VENUS, "planet"),
    ("Mars", swe.MARS, "planet"), ("Jupiter", swe.JUPITER, "planet"),
    ("Saturn", swe.SATURN, "planet"), ("Uranus", swe.URANUS, "planet"),
    ("Neptune", swe.NEPTUNE, "planet"), ("Pluto", swe.PLUTO, "planet"),
    ("North Node (true)", swe.TRUE_NODE, "node"),
    ("Black Moon Lilith (mean)", swe.MEAN_APOG, "lunar_apogee"),
]
# Bodies in the standard seas_18.se1 file have their own Swiss Ephemeris ids.
MAIN_ASTEROIDS = {1: swe.CERES, 2: swe.PALLAS, 3: swe.JUNO, 4: swe.VESTA,
                  2060: swe.CHIRON, 5145: swe.PHOLUS}

# name in David's list, Swiss Ephemeris lookup (",Bayer" is unambiguous), constellation
STARS = [
    ("Alpheratz", ",alAnd", "Andromeda"), ("Baten Kaitos", ",zeCet", "Cetus"),
    ("Sharatan", ",beAri", "Aries"), ("Hamal", ",alAri", "Aries"),
    ("Menkar", ",alCet", "Cetus"), ("Mirfak", ",alPer", "Perseus"),
    ("Alcyone", ",etTau", "Taurus"), ("Algol", ",bePer", "Perseus"),
    ("Aldebaran", ",alTau", "Taurus"), ("Rigel", ",beOri", "Orion"),
    ("Bellatrix", ",gaOri", "Orion"), ("Capella", ",alAur", "Auriga"),
    ("Alhena", ",gaGem", "Gemini"), ("Polaris", ",alUMi", "Ursa Minor"),
    ("Betelgeuse", ",alOri", "Orion"), ("Sirius", ",alCMa", "Canis Major"),
    ("Canopus", ",alCar", "Carina"), ("Castor", ",alGem", "Gemini"),
    ("Pollux", ",beGem", "Gemini"), ("Procyon", ",alCMi", "Canis Minor"),
    ("Praesepe", ",M44", "Cancer"), ("Alphard", ",alHya", "Hydra"),
    ("Al Jabbah", ",etLeo", "Leo"), ("Regulus", ",alLeo", "Leo"),
    ("Zosma", ",deLeo", "Leo"), ("Denebola", ",beLeo", "Leo"),
    ("Vindemiatrix", ",epVir", "Virgo"), ("Algorab", ",deCrv", "Corvus"),
    ("Spica", ",alVir", "Virgo"), ("Arcturus", ",alBoo", "Bootes"),
    ("Alphecca", ",alCrB", "Corona Borealis"), ("Acrux", ",alCru", "Crux"),
    ("Zubenelgenubi", ",al-2Lib", "Libra"), ("Zubeneschamali", ",beLib", "Libra"),
    ("Unukalhai", ",alSer", "Serpens"), ("Antares", ",alSco", "Scorpius"),
    ("Ras Alhague", ",alOph", "Ophiuchus"), ("Lesath", ",upSco", "Scorpius"),
    ("Shaula", ",laSco", "Scorpius"), ("Kaus Australis", ",epSgr", "Sagittarius"),
    ("Facies", ",M22", "Sagittarius"), ("Nunki", ",siSgr", "Sagittarius"),
    ("Vega", ",alLyr", "Lyra"), ("Altair", ",alAql", "Aquila"),
    ("Deneb Algedi", ",deCap", "Capricornus"), ("Sadalmelik", ",alAqr", "Aquarius"),
    ("Fomalhaut", ",alPsA", "Piscis Austrinus"), ("Achernar", ",alEri", "Eridanus"),
    ("Markab", ",alPeg", "Pegasus"), ("Scheat", ",bePeg", "Pegasus"),
]

ANGLES = ["Ascendant", "Midheaven", "Descendant", "Imum Coeli", "Vertex",
          "South Node (true)"]

# Arabic Parts. Formula: base + plus - minus by day; at night plus and minus swap if
# night_swap. Sources: PAULUS = Paulus Alexandrinus, Introduction ch. 23 (the seven
# Hermetic lots, as tabulated in Wikipedia "Arabic parts"); BIRUNI = al-Biruni, Book of
# Instruction in the Elements of the Art of Astrology (1029), sec. 476, R. Ramsay Wright
# translation (1934), as tabulated by G. Noonan at astrologysoftware.com article 131.
# match: exact = same name as David's list; closest = nearest lot the source has.
PAULUS = "Paulus Alexandrinus, Introduction ch. 23 (Hermetic lots)"
BIRUNI = "al-Biruni, Book of Instruction (1029) sec. 476, Wright transl. 1934"
PARTS = [
    # n, David's name, base, plus, minus, night_swap, source, source's name, match
    (1, "Part of Fortune", "Ascendant", "Moon", "Sun", True, PAULUS, "Fortune (Tyche)", "exact"),
    (2, "Part of Spirit", "Ascendant", "Sun", "Moon", True, PAULUS, "Spirit (Daimon)", "exact"),
    (3, "Part of Eros", "Ascendant", "Venus", "Part of Spirit", True, PAULUS, "Eros", "exact"),
    (4, "Part of Necessity", "Ascendant", "Part of Fortune", "Mercury", True, PAULUS, "Necessity (Ananke)", "exact"),
    (5, "Part of Courage", "Ascendant", "Part of Fortune", "Mars", True, PAULUS, "Courage (Tolma)", "exact"),
    (6, "Part of Victory", "Ascendant", "Jupiter", "Part of Spirit", True, PAULUS, "Victory (Nike)", "exact"),
    (7, "Part of Nemesis", "Ascendant", "Part of Fortune", "Saturn", True, PAULUS, "Nemesis", "exact"),
    (15, "Part of Marriage", "Ascendant", "Venus", "Saturn", False, BIRUNI, "Marriage of Men (7th)", "closest"),
    (16, "Part of Love", "Ascendant", "Part of Spirit", "Part of Fortune", True, BIRUNI, "Friendship and Love (general)", "exact"),
    (17, "Part of Sex & Love", "Ascendant", "Venus", "Sun", False, BIRUNI, "Intercourse (7th)", "closest"),
    (18, "Part of Children", "Ascendant", "Saturn", "Jupiter", True, BIRUNI, "Children (5th)", "exact"),
    (19, "Part of Sons", "Ascendant", "Jupiter", "Mars", False, BIRUNI, "Condition of Males (5th)", "closest"),
    (20, "Part of Daughters", "Ascendant", "Venus", "Moon", False, BIRUNI, "Females (5th)", "closest"),
    (21, "Part of Father", "Ascendant", "Saturn", "Sun", True, BIRUNI, "Parents (4th)", "exact"),
    (22, "Part of Mother", "Ascendant", "Moon", "Venus", True, BIRUNI, "Mothers (10th)", "exact"),
    (23, "Part of Siblings", "Ascendant", "Jupiter", "Saturn", False, BIRUNI, "Brothers (3rd)", "exact"),
    (24, "Part of Grandparents", "Ascendant", "Saturn", "cusp2", True, BIRUNI, "Grandparents (4th)", "exact"),
    (25, "Part of Ancestors", "Ascendant", "Mars", "Saturn", True, BIRUNI, "Ancestors and Relations (4th)", "exact"),
    (26, "Part of Abundance in the Home", "Ascendant", "Sun", "Moon", False, BIRUNI, "Abundance in House (11th)", "exact"),
    (27, "Part of Real Estate", "Ascendant", "Jupiter", "Mercury", True, BIRUNI, "Real Estate according to Hermes (4th)", "exact"),
    (29, "Part of Substance / Possessions", "Ascendant", "cusp2", "ruler2", True, BIRUNI, "Property (2nd)", "exact"),
    (31, "Part of Profession / Vocation", "Ascendant", "Venus", "Mercury", True, BIRUNI, "Merchants and Their Work (10th)", "closest"),
    (32, "Part of Fame", "Ascendant", "Sun", "Saturn", False, BIRUNI, "Celebrated Persons of Rank (10th)", "closest"),
    (33, "Part of Success", "Ascendant", "Venus", "Part of Fortune", True, BIRUNI, "Success (11th)", "exact"),
    (35, "Part of Authority", "Ascendant", "Moon", "Mars", True, BIRUNI, "Kings and Sultans (10th)", "closest"),
    (36, "Part of Trade / Commerce", "Ascendant", "Part of Fortune", "Part of Spirit", True, BIRUNI, "Buying and Selling (10th)", "exact"),
    (37, "Part of Reason & Sense", "Ascendant", "Mars", "Mercury", True, BIRUNI, "Reasoning and Eloquence (1st)", "closest"),
    (41, "Part of Long Travels", "Ascendant", "cusp11", "ruler9", False, BIRUNI, "Journeys (9th)", "closest"),
    (44, "Part of Sickness / Disease", "Ascendant", "Mars", "Saturn", True, BIRUNI, "Disease according to Hermes (6th)", "exact"),
    (46, "Part of Death", "Saturn", "cusp8", "Moon", False, BIRUNI, "Death (8th)", "exact"),
    (50, "Part of Secret Enemies", "Ascendant", "Mars", "Saturn", False, BIRUNI, "Enmity according to Some Ancients (12th)", "closest"),
]
# David's items 8-14 are the same seven Hermetic lots under their planetary names.
PART_ALIASES = {8: ("Part of Saturn", 7), 9: ("Part of Jupiter", 6), 10: ("Part of Mars", 5),
                11: ("Part of Venus", 3), 12: ("Part of Mercury", 4),
                13: ("Part of the Sun / Future", 2), 14: ("Part of the Moon", 1)}
PARTS_DROPPED = {28: "Part of Movable Property", 30: "Part of Inheritance",
                 34: "Part of Accomplishment", 38: "Part of Astrology", 39: "Part of Art",
                 40: "Part of Short Travels", 42: "Part of Being in a Foreign Land",
                 43: "Part of Enlightenment", 45: "Part of Surgery", 47: "Part of Sorrow",
                 48: "Part of Sudden Luck", 49: "Part of Sudden Parting"}

NAN = None


def norm(x):
    return x % 360.0


def sign_of(lon):
    return int(norm(lon) // 30)


def placement(lon, cusps):
    """House 1-12 for an ecliptic longitude, given 12 cusp longitudes."""
    for i in range(12):
        a, b = cusps[i], cusps[(i + 1) % 12]
        span = norm(b - a)
        if norm(lon - a) < span:
            return i + 1
    return 12  # rounding at a cusp


def sector10(lon, asc):
    return int(norm(asc - lon) // 10) % 36 + 1


def find_file(ephe, fname):
    if os.path.exists(os.path.join(ephe, fname)):
        return ""
    for sub in sorted(os.listdir(ephe)):
        if os.path.isdir(os.path.join(ephe, sub)) and os.path.exists(os.path.join(ephe, sub, fname)):
            return sub
    return None


def build_bodies(ephe, ast_csv):
    bodies = []  # dict rows
    bid = 0

    def add(**kw):
        nonlocal bid
        bid += 1
        row = dict(body_id=bid, name=None, kind=None, swe_id=None, mpc_number=None,
                   star_lookup=None, constellation=None, ephemeris_file=None,
                   available=1, note=None)
        row.update(kw)
        bodies.append(row)
        return row

    for name, sid, kind in PLANETS:
        add(name=name, kind=kind, swe_id=sid, ephemeris_file="sepl_18/semo_18")
    for name in ANGLES:
        add(name=name, kind="angle" if name != "South Node (true)" else "node")
    ast = pd.read_csv(ast_csv)
    for r in ast.itertuples():
        num = int(r.number)
        kind = "asteroid"
        if num in MAIN_ASTEROIDS:
            add(name=r.name, kind=kind, swe_id=MAIN_ASTEROIDS[num], mpc_number=num,
                ephemeris_file="seas_18.se1")
            continue
        fname = r.file_short_1500_2100
        sub = find_file(ephe, fname) if isinstance(fname, str) else None
        if sub is None and isinstance(r.file_long, str):
            sub = find_file(ephe, r.file_long)
            fname = r.file_long if sub is not None else fname
        add(name=r.name, kind=kind, swe_id=swe.AST_OFFSET + num, mpc_number=num,
            ephemeris_file=fname, available=0 if sub is None else 1,
            note=None if sub is not None else "ephemeris file not found; positions not computed")
    for name, lookup, const in STARS:
        add(name=name, kind="fixed_star", star_lookup=lookup, constellation=const,
            ephemeris_file="sefstars.txt")
    for n, name, *_ in PARTS:
        add(name=name, kind="arabic_part", note=f"David's list no. {n}")
    return bodies


def ephe_path(ephe):
    subs = [os.path.join(ephe, s) for s in sorted(os.listdir(ephe))
            if os.path.isdir(os.path.join(ephe, s))]
    sep = ";" if os.name == "nt" else ":"
    return sep.join([ephe] + subs)


def compute_chart(jd, lat, lon, bodies, gauq=True):
    """Returns (chart_info, positions[list of dict], cusps[list of dict])."""
    fl = swe.FLG_SWIEPH | swe.FLG_SPEED
    eps = swe.calc_ut(jd, swe.ECL_NUT, 0)[0][0]  # true obliquity
    polar = abs(lat) >= 90.0 - eps
    geopos = (lon, lat, 0.0)

    # houses
    cusps = {}
    ascmc = None
    for hs in HOUSE_SYSTEMS:
        if hs in "PK" and polar:
            cusps[hs] = None
            continue
        c, am = swe.houses_ex(jd, lat, lon, hs.encode())
        cusps[hs] = list(c[:12])
        if hs == "O":
            ascmc = am
    asc, mc, armc, vertex = ascmc[0], ascmc[1], ascmc[2], ascmc[3]
    if True:  # whole sign cusps start at 0 deg of the Ascendant's sign
        cusps["W"] = [norm(sign_of(asc) * 30 + 30 * i) for i in range(12)]

    pos = {}  # name -> dict(lon, lat, dist, speed, decl, ra)
    # bodies
    for b in bodies:
        if b["kind"] in ("luminary", "planet", "node", "lunar_apogee", "asteroid") and b["swe_id"] is not None:
            if not b["available"]:
                continue
            try:
                x, rf = swe.calc_ut(jd, b["swe_id"], fl)
                e, _ = swe.calc_ut(jd, b["swe_id"], fl | swe.FLG_EQUATORIAL)
            except swe.Error as err:
                b["available"] = 0
                b["note"] = f"calc error: {err}"
                continue
            pos[b["name"]] = dict(lon=x[0], lat=x[1], dist=x[2], speed=x[3], ra=e[0], decl=e[1])
        elif b["kind"] == "fixed_star":
            x, _, _ = swe.fixstar2_ut(b["star_lookup"], jd, fl)
            e, _, _ = swe.fixstar2_ut(b["star_lookup"], jd, fl | swe.FLG_EQUATORIAL)
            pos[b["name"]] = dict(lon=x[0], lat=x[1], dist=x[2], speed=x[3], ra=e[0], decl=e[1])

    def ecl_point(l):
        ra, decl, _ = swe.cotrans((l, 0.0, 1.0), -eps)
        return dict(lon=l, lat=0.0, dist=None, speed=None, ra=ra, decl=decl)

    pos["Ascendant"] = ecl_point(asc)
    pos["Midheaven"] = ecl_point(mc)
    pos["Descendant"] = ecl_point(norm(asc + 180))
    pos["Imum Coeli"] = ecl_point(norm(mc + 180))
    pos["Vertex"] = ecl_point(vertex)
    nn = pos["North Node (true)"]
    pos["South Node (true)"] = dict(lon=norm(nn["lon"] + 180), lat=-nn["lat"], dist=nn["dist"],
                                    speed=nn["speed"], ra=norm(nn["ra"] + 180), decl=-nn["decl"])

    # sect: day if the Sun's centre is above the true horizon
    az = swe.azalt(jd, swe.ECL2HOR, geopos, 0, 0, (pos["Sun"]["lon"], pos["Sun"]["lat"], pos["Sun"]["dist"]))
    sun_alt = az[1]
    day = sun_alt >= 0

    # Arabic parts (cusps from Porphyry, which exists at every latitude)
    por = cusps["O"]
    ref = {k: v["lon"] for k, v in pos.items()}
    ref["cusp2"], ref["cusp8"], ref["cusp11"] = por[1], por[7], por[10]
    ref["ruler2"] = ref[RULER[sign_of(por[1])]]
    ref["ruler9"] = ref[RULER[sign_of(por[8])]]
    for n, name, base, plus, minus, swap, *_ in PARTS:
        p, m = (plus, minus) if (day or not swap) else (minus, plus)
        lonp = norm(ref[base] + ref[p] - ref[m])
        ref[name] = lonp
        pos[name] = ecl_point(lonp)

    # ayanamsa (true, Lahiri): difference between tropical and sidereal Sun
    sid_sun = swe.calc_ut(jd, swe.SUN, swe.FLG_SWIEPH | swe.FLG_SIDEREAL)[0][0]
    ayan = norm(pos["Sun"]["lon"] - sid_sun)

    rows = []
    for b in bodies:
        if b["name"] not in pos:
            continue
        p = pos[b["name"]]
        lon_t = p["lon"]
        lon_s = norm(lon_t - ayan)
        r = dict(body_id=b["body_id"], lon_trop=lon_t, sign_trop=SIGNS[sign_of(lon_t)],
                 deg_in_sign_trop=lon_t % 30, lon_sid=lon_s, sign_sid=SIGNS[sign_of(lon_s)],
                 deg_in_sign_sid=lon_s % 30, ecl_lat=p["lat"], dist_au=p["dist"],
                 speed_lon=p["speed"],
                 retrograde=None if p["speed"] is None or b["kind"] in ("fixed_star",) else int(p["speed"] < 0),
                 ra=p["ra"], decl=p["decl"])
        for hs in HOUSE_SYSTEMS:
            r[f"house_{hs}"] = None if cusps[hs] is None else placement(lon_t, cusps[hs])
        r["sector10"] = sector10(lon_t, asc)
        r["gauquelin"] = None
        if gauq and b["kind"] in ("luminary", "planet", "asteroid", "fixed_star"):
            body = b["star_lookup"] if b["kind"] == "fixed_star" else b["swe_id"]
            try:
                g = swe.gauquelin_sector(jd, body, 2, geopos, 1013.25, 15.0, swe.FLG_SWIEPH)
                r["gauquelin"] = int(math.floor(g)) if g and g >= 1 else None
            except swe.Error:
                r["gauquelin"] = None  # circumpolar: never rises or sets
        rows.append(r)

    cusp_rows = []
    for hs in HOUSE_SYSTEMS:
        if cusps[hs] is None:
            continue
        for i, c in enumerate(cusps[hs]):
            cl = norm(c)
            cs = norm(cl - ayan)
            cusp_rows.append(dict(system=hs, house=i + 1, lon_trop=cl, sign_trop=SIGNS[sign_of(cl)],
                                  lon_sid=cs, sign_sid=SIGNS[sign_of(cs)]))
    info = dict(asc=asc, mc=mc, armc=armc, vertex=vertex, obliquity=eps, ayanamsa_lahiri=ayan,
                sun_altitude=sun_alt, sect="day" if day else "night", polar=int(polar),
                placidus_koch_defined=int(not polar), delta_t_sec=swe.deltat(jd) * 86400)
    return info, rows, cusp_rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap.add_argument("--ephe", required=True)
    ap.add_argument("--out", default=None, help="SQLite path (default data/charts.sqlite)")
    ap.add_argument("--no-gauquelin", action="store_true")
    args = ap.parse_args()

    root = args.root
    out = args.out or os.path.join(root, "data", "charts.sqlite")
    swe.set_ephe_path(ephe_path(args.ephe))
    swe.set_sid_mode(swe.SIDM_LAHIRI, 0, 0)

    ev = pd.read_csv(os.path.join(root, "data", "events_clean.csv"), low_memory=False)
    bodies = build_bodies(args.ephe, os.path.join(root, "plan", "asteroid-numbers.csv"))

    ch = ev[ev["chartable"] == True].copy()
    ch = ch.sort_values(["chart_group", "datetime_utc", "event_key"])
    charts, positions, cusps = [], [], []
    groups = list(ch.groupby("chart_group", sort=True))
    for k, (gid, g) in enumerate(groups):
        first = g.iloc[0]
        t = pd.Timestamp(first["datetime_utc"])
        hour = t.hour + t.minute / 60 + (t.second + t.microsecond / 1e6) / 3600
        jd = swe.julday(t.year, t.month, t.day, hour, swe.GREG_CAL)
        info, rows, crows = compute_chart(jd, float(first["lat"]), float(first["lon"]),
                                          bodies, gauq=not args.no_gauquelin)
        charts.append(dict(chart_id=gid, datetime_utc=first["datetime_utc"], jd_ut=jd,
                           lat=float(first["lat"]), lon=float(first["lon"]),
                           n_events=len(g), in_default=int(g["include_default"].any()),
                           all_default=int(g["include_default"].all()),
                           time_on_round_minute=int(bool(first["time_on_round_minute"])),
                           coord_decimals=first["coord_decimals"], **info))
        for r in rows:
            r["chart_id"] = gid
            positions.append(r)
        for r in crows:
            r["chart_id"] = gid
            cusps.append(r)
        if (k + 1) % 200 == 0:
            print(f"{k + 1}/{len(groups)} charts", file=sys.stderr)

    if os.path.exists(out):
        os.remove(out)
    con = sqlite3.connect(out)
    ev.to_sql("events", con, index=False)
    pd.DataFrame(bodies).to_sql("bodies", con, index=False)
    pd.DataFrame(charts).to_sql("charts", con, index=False)
    pos_df = pd.DataFrame(positions)
    pos_df = pos_df[["chart_id"] + [c for c in pos_df.columns if c != "chart_id"]]
    for c in [f"house_{hs}" for hs in HOUSE_SYSTEMS] + ["sector10", "gauquelin", "retrograde"]:
        pos_df[c] = pos_df[c].astype("Int64")
    pos_df.to_sql("positions", con, index=False)
    cus_df = pd.DataFrame(cusps)
    cus_df[["chart_id"] + [c for c in cus_df.columns if c != "chart_id"]].to_sql("cusps", con, index=False)
    pd.DataFrame([dict(system=k, name=v) for k, v in HOUSE_SYSTEMS.items()]).to_sql("house_systems", con, index=False)

    bid = {b["name"]: b["body_id"] for b in bodies}
    prow = []
    for n, name, base, plus, minus, swap, src, src_name, match in PARTS:
        prow.append(dict(list_no=n, name=name, body_id=bid[name], status="computed",
                         formula_day=f"{base} + {plus} - {minus}",
                         formula_night=f"{base} + {minus} - {plus}" if swap else f"{base} + {plus} - {minus}",
                         source=src, source_name=src_name, match=match, alias_of=None))
    for n, (name, target) in PART_ALIASES.items():
        tname = [p[1] for p in PARTS if p[0] == target][0]
        prow.append(dict(list_no=n, name=name, body_id=bid[tname], status="alias",
                         formula_day=None, formula_night=None, source=PAULUS,
                         source_name=None, match="alias", alias_of=tname))
    for n, name in PARTS_DROPPED.items():
        prow.append(dict(list_no=n, name=name, body_id=None, status="dropped",
                         formula_day=None, formula_night=None, source=None, source_name=None,
                         match=None, alias_of=None))
    pd.DataFrame(prow).sort_values("list_no").to_sql("arabic_parts", con, index=False)

    cur = con.cursor()
    cur.executescript("""
        CREATE INDEX ix_events_group ON events(chart_group);
        CREATE UNIQUE INDEX ix_charts ON charts(chart_id);
        CREATE UNIQUE INDEX ix_bodies ON bodies(body_id);
        CREATE UNIQUE INDEX ix_pos ON positions(chart_id, body_id);
        CREATE INDEX ix_pos_body ON positions(body_id);
        CREATE UNIQUE INDEX ix_cusps ON cusps(chart_id, system, house);
        CREATE VIEW positions_named AS
            SELECT p.*, b.name AS body, b.kind FROM positions p JOIN bodies b USING(body_id);
        CREATE VIEW default_positions AS
            SELECT p.*, b.name AS body, b.kind FROM positions p
            JOIN bodies b USING(body_id) JOIN charts c USING(chart_id) WHERE c.in_default = 1;
    """)
    con.commit()

    csv_dir = os.path.join(os.path.dirname(out), "csv")
    os.makedirs(csv_dir, exist_ok=True)
    for t in ["bodies", "charts", "positions", "cusps", "arabic_parts"]:
        pd.read_sql(f"SELECT * FROM {t}", con).to_csv(os.path.join(csv_dir, f"{t}.csv"), index=False)
    con.close()
    missing = [b["name"] for b in bodies if not b["available"]]
    print(f"wrote {out}: {len(charts)} charts, {len(positions)} positions, {len(cusps)} cusps")
    if missing:
        print(f"{len(missing)} bodies without ephemeris: {', '.join(missing)}")


if __name__ == "__main__":
    main()
