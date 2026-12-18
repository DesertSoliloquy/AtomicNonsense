"""Step 3: test the chart database for an astrological effect.

Compares the real event charts with control charts that keep each event's real date
and place but give it the time of day of another event (Gauquelin's shuffle method),
and compares groups of events with each other. Writes data/analysis/ (results.sqlite,
CSV copies, figures) and prints a summary. The report is data/analysis/EFFECTS_REPORT.md.

Usage (Windows or Linux):
    pip install pyswisseph pandas numpy scipy matplotlib
    python test_effects.py --ephe C:\\path\\to\\ephe --db ..\\data\\charts.sqlite

--ephe is the same folder compute_charts.py uses. A full run (1,000 control sets for
each of three shuffles, plus the planted-effect checks) takes about two hours on 4
cores; --reps 100 gives a quick look. --groups-only redoes just the group comparisons. Results are reproducible: every random draw comes from
--seed (default 1945).

Controls (see CONTROLS below)
  clock_all        each chart keeps its date and place; its local mean time (clock time
                   at the site's longitude, so 06:00 means early morning everywhere) is
                   swapped with another chart's, as a random permutation over all charts.
  sunrise_all      the same, but the swapped quantity is hours after local sunrise.
  sunrise_matched  hours after sunrise, swapped only among charts of the same country,
                   setting (atmospheric or underground) and decade. The main control.
  moon             each chart keeps its place and clock time; its date moves 1 to 15 days
                   either way. Tests the Moon's sign and phase, which a same-day shuffle
                   cannot.

Features tested against controls (one test per body x feature x cell)
  house_W/E/O/P/K  house 1-12 in each house system (P and K: non-polar charts only)
  sector10         36 ten-degree sectors from the Ascendant, as in charts.sqlite
  gauquelin        Gauquelin sector 1-36 (rise/set method), Sun to Pluto
  sign_trop/sid    sign, only for points that move through the signs within a day
                   (Moon, Midheaven, Vertex, Parts); other bodies' signs can't be tested
                   with a same-day shuffle
Excluded: the Ascendant (its house and sector are fixed by definition), Descendant,
Imum Coeli and South Node (mirrors of other points), the Midheaven in quadrant houses.
"""
import argparse
import math
import os
import sqlite3
import sys
import time
from multiprocessing import Pool

import numpy as np
import pandas as pd
import swisseph as swe
from scipy import stats

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from compute_charts import PARTS, RULER, ephe_path  # noqa: E402

HS = ["W", "E", "O", "P", "K"]
SIGNS = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio",
         "Sagittarius", "Capricorn", "Aquarius", "Pisces"]
EXACT = {"Sun": swe.SUN, "Moon": swe.MOON, "Mercury": swe.MERCURY, "Venus": swe.VENUS,
         "Mars": swe.MARS, "Jupiter": swe.JUPITER, "Saturn": swe.SATURN,
         "Uranus": swe.URANUS, "Neptune": swe.NEPTUNE, "Pluto": swe.PLUTO,
         "North Node (true)": swe.TRUE_NODE, "Black Moon Lilith (mean)": swe.MEAN_APOG}
GAUQ_BODIES = ["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus",
               "Neptune", "Pluto"]
NOT_SCANNED = {"Ascendant", "Descendant", "Imum Coeli", "South Node (true)"}
FL = swe.FLG_SWIEPH | swe.FLG_SPEED


# ---------------------------------------------------------------- chart data
def load(db):
    con = sqlite3.connect(db)
    charts = pd.read_sql("SELECT * FROM charts WHERE in_default = 1 ORDER BY chart_id", con)
    bodies = pd.read_sql("SELECT body_id, name, kind FROM bodies ORDER BY body_id", con)
    pos = pd.read_sql("""SELECT p.* FROM positions p JOIN charts c USING(chart_id)
                         WHERE c.in_default = 1""", con)
    ev = pd.read_sql("SELECT * FROM events WHERE include_default = 1", con)
    con.close()
    return charts, bodies, pos, ev


class Engine:
    """Fast chart: the same results as compute_charts.compute_chart for the positions
    this analysis uses, at any time on (or near) the chart's real date. Planets, node
    and Black Moon Lilith are exact; asteroids move linearly from the stored position
    and speed (they move under 1 degree a day); fixed stars are held at the stored
    position (they move about 1 arcsecond a month)."""

    def __init__(self, charts, bodies, pos):
        self.names = list(bodies["name"])
        self.idx = {n: i for i, n in enumerate(self.names)}
        self.kind = list(bodies["kind"])
        nb = len(self.names)
        bid = {b: i for i, b in enumerate(bodies["body_id"])}
        cid = {c: i for i, c in enumerate(charts["chart_id"])}
        self.lon0 = np.full((len(charts), nb), np.nan)
        self.spd0 = np.zeros((len(charts), nb))
        r = pos["chart_id"].map(cid).to_numpy()
        c = pos["body_id"].map(bid).to_numpy()
        self.lon0[r, c] = pos["lon_trop"].to_numpy()
        self.spd0[r, c] = pos["speed_lon"].fillna(0).to_numpy()
        self.jd0 = charts["jd_ut"].to_numpy()
        self.lat = charts["lat"].to_numpy()
        self.lon = charts["lon"].to_numpy()
        self.ayan = charts["ayanamsa_lahiri"].to_numpy()
        self.eps = charts["obliquity"].to_numpy()
        self.polar = charts["polar"].to_numpy().astype(bool)
        self.interp = np.array([k == "asteroid" for k in self.kind])
        self.exact = [(self.idx[n], sid) for n, sid in EXACT.items()]
        self.gq = [(self.idx[n], EXACT[n]) for n in GAUQ_BODIES]
        self.parts = [(self.idx[p[1]],) + tuple(p[2:6]) for p in PARTS]

    def chart(self, i, jd, gauq=True):
        """Returns (lon[nb], cusps{hs: 12 or None}, gauquelin{body_index: sector})."""
        lon = self.lon0[i].copy()
        dt = jd - self.jd0[i]
        lon[self.interp] = (lon[self.interp] + self.spd0[i, self.interp] * dt) % 360
        sun = None
        for k, sid in self.exact:
            x = swe.calc_ut(jd, sid, FL)[0]
            lon[k] = x[0]
            if sid == swe.SUN:
                sun = x
        lat, glon = self.lat[i], self.lon[i]
        cusps = {}
        c, am = swe.houses_ex(jd, lat, glon, b"O")
        cusps["O"] = np.array(c[:12])
        asc, mc, vtx = am[0], am[1], am[3]
        for hs in "PK":
            cusps[hs] = None if self.polar[i] else np.array(swe.houses_ex(jd, lat, glon, hs.encode())[0][:12])
        cusps["W"] = (np.floor(asc / 30) * 30 + 30 * np.arange(12)) % 360
        cusps["E"] = (asc + 30 * np.arange(12)) % 360
        ix = self.idx
        lon[ix["Ascendant"]], lon[ix["Midheaven"]] = asc, mc
        lon[ix["Descendant"]], lon[ix["Imum Coeli"]] = (asc + 180) % 360, (mc + 180) % 360
        lon[ix["Vertex"]] = vtx
        lon[ix["South Node (true)"]] = (lon[ix["North Node (true)"]] + 180) % 360
        day = swe.azalt(jd, swe.ECL2HOR, (glon, lat, 0), 0, 0, (sun[0], sun[1], sun[2]))[1] >= 0
        por = cusps["O"]
        ref = {n: lon[k] for n, k in ix.items()}
        ref["cusp2"], ref["cusp8"], ref["cusp11"] = por[1], por[7], por[10]
        ref["ruler2"] = ref[RULER[int(por[1] // 30)]]
        ref["ruler9"] = ref[RULER[int(por[8] // 30)]]
        for k, base, plus, minus, swap in self.parts:
            p, m = (plus, minus) if (day or not swap) else (minus, plus)
            v = (ref[base] + ref[p] - ref[m]) % 360
            ref[self.names[k]] = v
            lon[k] = v
        g = {}
        if gauq:
            geo = (glon, lat, 0.0)
            for k, sid in self.gq:
                try:
                    s = swe.gauquelin_sector(jd, sid, 2, geo, 1013.25, 15.0, swe.FLG_SWIEPH)
                    g[k] = int(math.floor(s)) if s and s >= 1 else 0
                except swe.Error:
                    g[k] = 0
        return lon, cusps, g


def houses_of(lon, cusps):
    """Vectorised compute_charts.placement: house 1-12 for each longitude."""
    d = (lon[:, None] - cusps[None, :]) % 360
    span = (np.roll(cusps, -1) - cusps) % 360
    ok = d < span[None, :]
    h = np.argmax(ok, axis=1) + 1
    h[~ok.any(axis=1)] = 12
    return h


# ---------------------------------------------------------------- feature layout
class Layout:
    """Which (feature, body, cell) each count slot holds."""

    def __init__(self, eng):
        self.blocks = []  # (feature, body_idx array, ncells, offset)
        n = eng.names
        scan = [i for i, nm in enumerate(n) if nm not in NOT_SCANNED]
        off = 0

        def add(feat, bodies, ncell):
            nonlocal off
            b = np.array(bodies)
            self.blocks.append((feat, b, ncell, off))
            off += len(b) * ncell

        asc_part = {eng.idx[p[1]] for p in PARTS if p[2] == "Ascendant"}
        for hs in HS:
            bl = [i for i in scan if not (n[i] == "Midheaven" and hs in "OPK")
                  and not (hs == "E" and i in asc_part)]
            add(f"house_{hs}", bl, 12)
        add("sector10", [i for i in scan if i not in asc_part], 36)
        add("gauquelin", [eng.idx[x] for x in GAUQ_BODIES], 36)
        fast = [i for i in scan if n[i] in ("Moon", "Midheaven", "Vertex") or eng.kind[i] == "arabic_part"]
        add("sign_trop", fast, 12)
        add("sign_sid", fast, 12)
        self.size = off
        self.eng = eng

    def counts(self, i_list, jds, gauq=True, groups=None, ngroups=1):
        """Count array (ngroups x slots) for one set of charts (chart indexes, julian
        days); groups gives each chart's group number (default: all in group 0)."""
        eng = self.eng
        out = np.zeros((ngroups, self.size), dtype=np.int32)
        for i, jd in zip(i_list, jds):
            cnt = out[0 if groups is None else groups[i]]
            lon, cusps, g = eng.chart(i, jd, gauq)
            asc = lon[eng.idx["Ascendant"]]
            for feat, b, nc, off in self.blocks:
                if feat.startswith("house_"):
                    cu = cusps[feat[-1]]
                    if cu is None:
                        continue
                    v = houses_of(lon[b], cu)
                elif feat == "sector10":
                    v = (np.floor(((asc - lon[b]) % 360) / 10).astype(int) % 36) + 1
                elif feat == "gauquelin":
                    if not gauq:
                        continue
                    v = np.array([g[k] for k in b])
                    keep = v > 0
                    np.add.at(cnt, off + np.arange(len(b))[keep] * nc + v[keep] - 1, 1)
                    continue
                elif feat == "sign_trop":
                    v = (lon[b] // 30).astype(int) + 1
                else:
                    v = (((lon[b] - eng.ayan[i]) % 360) // 30).astype(int) + 1
                np.add.at(cnt, off + np.arange(len(b)) * nc + v - 1, 1)
        return out

    def table(self):
        rows = []
        n = self.eng.names
        for feat, b, nc, off in self.blocks:
            for j, k in enumerate(b):
                for c in range(nc):
                    rows.append((off + j * nc + c, feat, n[k], c + 1))
        return pd.DataFrame(rows, columns=["slot", "feature", "body", "cell"])


# ---------------------------------------------------------------- controls
def anchors(eng, kind):
    """Per chart: the anchor JD and the event's offset from it in hours (-12, 12]."""
    lmt_noon = np.round(eng.jd0 + eng.lon / 360) - eng.lon / 360  # nearest local mean noon
    if kind == "lmt":
        anc = lmt_noon
    else:  # sunrise on the event's local date; no sunrise (polar day/night): 6h before noon
        anc = lmt_noon - 0.25
        for i in range(len(anc)):
            try:
                res, t = swe.rise_trans(lmt_noon[i] - 0.5, swe.SUN, swe.CALC_RISE,
                                        (eng.lon[i], eng.lat[i], 0), 1013.25, 15.0, swe.FLG_SWIEPH)
            except swe.Error:
                continue
            if res == 0 and abs(t[0] - (lmt_noon[i] - 0.25)) < 0.5:
                anc[i] = t[0]
    off = ((eng.jd0 - anc) * 24 + 12) % 24 - 12
    return anc, off


_W = {}


GROUP_NAMES = ["USA", "USSR", "other"]


def country_groups(charts, ev):
    """0 = USA, 1 = USSR, 2 = everyone else: used to check whether a result replicates."""
    c = chart_attributes(charts, ev)["country"].to_numpy()
    return np.where(c == "USA", 0, np.where(c == "USSR", 1, 2))


def strata_labels(charts, ev, how):
    """Group label per chart; times are only swapped within a group."""
    if how == "none":
        return np.zeros(len(charts), dtype=int)
    a = chart_attributes(charts, ev)
    parts = []
    if "country" in how:
        parts.append(a["country"].fillna("?"))
    if "setting" in how:
        parts.append(a["setting"])
    if "decade" in how:
        parts.append((pd.to_datetime(charts["datetime_utc"]).dt.year // 10).astype(str))
    lab = parts[0].astype(str)
    for p in parts[1:]:
        lab = lab + "|" + p.astype(str)
    return pd.factorize(lab)[0]


def _init(db, ephe, kind, strata="none"):
    swe.set_ephe_path(ephe_path(ephe))
    swe.set_sid_mode(swe.SIDM_LAHIRI, 0, 0)
    charts, bodies, pos, ev = load(db)
    eng = Engine(charts, bodies, pos)
    lab = strata_labels(charts, ev, strata)
    _W["strata"] = [np.flatnonzero(lab == g) for g in np.unique(lab)]
    _W["lay"] = Layout(eng)
    _W["grp"] = country_groups(charts, ev)
    _W["eng"] = eng
    _W["kind"] = kind
    _W["anc"], _W["off"] = anchors(eng, kind) if kind in ("lmt", "sunrise") else (None, None)


def _rep(args):
    seed, rep, kind, override_jd = args
    eng, lay = _W["eng"], _W["lay"]
    rng = np.random.default_rng([seed, {"lmt": 1, "sunrise": 2, "moon": 3}[kind], rep])
    n = len(eng.jd0)
    if override_jd is not None:  # planted data: anchors from the planted times
        anc = _W["anc"]
        off = ((override_jd - anc) * 24 + 12) % 24 - 12
    else:
        anc, off = _W["anc"], _W["off"]
    perm = np.arange(n)
    for idx in _W["strata"]:
        perm[idx] = idx[rng.permutation(len(idx))]
    jds = anc + off[perm] / 24
    return lay.counts(range(n), jds, groups=_W["grp"], ngroups=3)


def run_controls(db, ephe, kind, reps, seed, procs, override_jd=None, strata="none"):
    with Pool(procs, initializer=_init, initargs=(db, ephe, kind, strata)) as pool:
        out = pool.map(_rep, [(seed, r, kind, override_jd) for r in range(reps)], chunksize=4)
    return np.stack(out)


def moon_counts(eng, jds):
    """Moon sign (trop, sid) and phase octant counts: 12 + 12 + 8 slots."""
    cnt = np.zeros(32, dtype=np.int32)
    for i, jd in enumerate(jds):
        m = swe.calc_ut(jd, swe.MOON, FL)[0][0]
        s = swe.calc_ut(jd, swe.SUN, FL)[0][0]
        cnt[int(m // 30)] += 1
        cnt[12 + int(((m - eng.ayan[i]) % 360) // 30)] += 1
        cnt[24 + int(((m - s) % 360) // 45)] += 1
    return cnt


MOON_TABLE = pd.DataFrame(
    [("sign_trop", "Moon", c + 1) for c in range(12)] + [("sign_sid", "Moon", c + 1) for c in range(12)]
    + [("phase8", "Moon", c + 1) for c in range(8)], columns=["feature", "body", "cell"])


# name, time anchor, strata. The last is the main control.
CONTROLS = [("clock_all", "lmt", "none"),
            ("sunrise_all", "sunrise", "none"),
            ("sunrise_matched", "sunrise", "country_setting_decade")]
MAIN = "sunrise_matched"


# ---------------------------------------------------------------- statistics
def bh(p):
    """Benjamini-Hochberg q-values."""
    p = np.asarray(p, float)
    q = np.full_like(p, np.nan)
    ok = ~np.isnan(p)
    pp = p[ok]
    o = np.argsort(pp)
    r = pp[o] * len(pp) / (np.arange(len(pp)) + 1)
    r = np.minimum.accumulate(r[::-1])[::-1]
    qq = np.empty_like(pp)
    qq[o] = np.minimum(r, 1)
    q[ok] = qq
    return q


def compare(obs, ctrl, table):
    """Cell-level z test of observed counts against the control distribution."""
    mu = ctrl.mean(0)
    sd = ctrl.std(0, ddof=1)
    t = table.copy()
    t["observed"] = obs
    t["control_mean"] = mu
    t["control_sd"] = sd
    t["ratio"] = np.where(mu > 0, obs / np.where(mu > 0, mu, 1), np.nan)
    testable = (sd > 0.5) & (mu >= 5)
    z = np.where(testable, (obs - mu) / np.where(sd > 0, sd, 1), np.nan)
    t["z"] = z
    t["p"] = np.where(testable, 2 * stats.norm.sf(np.abs(np.nan_to_num(z))), np.nan)
    ex = (np.abs(ctrl - mu) >= np.abs(obs - mu) - 1e-9).sum(0)
    t["p_empirical"] = np.where(testable, (ex + 1) / (len(ctrl) + 1), np.nan)
    t["q"] = bh(t["p"])
    return t


def body_level(obs, ctrl, table):
    """One test per body x feature: sum over cells of (O - mean)^2 / var, with the
    p-value taken from the same statistic computed for each control set."""
    mu = ctrl.mean(0)
    var = ctrl.var(0, ddof=1)
    ok = (var > 0.25) & (mu >= 5)
    w = np.where(ok, 1 / np.where(ok, var, 1), 0)
    rows = []
    for (feat, body), g in table.groupby(["feature", "body"], sort=False):
        s = g.index.to_numpy()
        if w[s].sum() == 0:
            continue
        so = float(((obs[s] - mu[s]) ** 2 * w[s]).sum())
        sc = ((ctrl[:, s] - mu[s]) ** 2 * w[s]).sum(1)
        # scaled chi-square matched to the control statistics' mean and variance, for
        # p-values smaller than 1 / number of control sets
        m, v = float(sc.mean()), float(sc.var(ddof=1))
        k, a = 2 * m * m / v, v / (2 * m)
        rows.append((feat, body, so, m, (np.sum(sc >= so) + 1) / (len(sc) + 1),
                     float(stats.chi2.sf(so / a, k))))
    t = pd.DataFrame(rows, columns=["feature", "body", "stat", "control_stat_mean",
                                    "p_empirical", "p"])
    t["q"] = bh(t["p"])
    return t


# ---------------------------------------------------------------- planted effect
def plant(eng, frac, seed, body="Mars", hs="P", house=10):
    """Move a fraction of charts (where body is not already in house) to the nearest
    time on the same local date that puts it there. Returns new JDs and count moved."""
    rng = np.random.default_rng([seed, 99, int(frac * 1000)])
    k = eng.idx[body]
    jds = eng.jd0.copy()
    cand = []
    for i in rng.permutation(len(jds)):
        if eng.polar[i]:
            continue
        lon, cu, _ = eng.chart(i, jds[i], gauq=False)
        if houses_of(lon[[k]], cu[hs])[0] != house:
            cand.append(i)
    target = int(round(frac * len(jds)))
    moved = 0
    for i in cand:
        if moved >= target:
            break
        best = None
        for step in range(1, 360):  # 4-minute steps, up to 12 hours either way
            for sgn in (1, -1):
                jd = eng.jd0[i] + sgn * step * 4 / 1440
                lon, cu, _ = eng.chart(i, jd, gauq=False)
                if houses_of(lon[[k]], cu[hs])[0] == house:
                    best = jd
                    break
            if best:
                break
        if best:
            jds[i] = best
            moved += 1
    return jds, moved


# ---------------------------------------------------------------- group comparisons
def chart_attributes(charts, ev):
    g = ev.sort_values(["chart_group", "datetime_utc"]).groupby("chart_group")
    a = pd.DataFrame({
        "country": g["country"].first(),
        "type_major": g["type_major"].first(),
        "yield_kt": g["yield_kt"].sum(min_count=1),
        "yield_missing": g["yield_kt"].apply(lambda s: s.isna().any()),
    })
    a.loc[a["yield_missing"], "yield_kt"] = np.nan
    t = a["type_major"].fillna("")
    a["setting"] = np.where(t.str.startswith("A"), "atmospheric",
                            np.where(t.str.endswith("UG"), "underground", "other"))
    return charts[["chart_id", "jd_ut"]].merge(a, left_on="chart_id", right_index=True, how="left")


COMPARE_SIGN_BODIES = ["Sun", "Moon", "Mercury", "Venus", "Mars", "Midheaven", "Vertex"]


def group_tests(pos, bodies, attr, seed=1945, n_perm=5000):
    """Chi-square tests of independence between a two-way grouping and each placement.
    p is from shuffling the group labels n_perm times (many tables have small counts);
    p_chi2_table is the textbook chi-square p, for comparison."""
    nm = dict(zip(bodies["body_id"], bodies["name"]))
    kind = dict(zip(bodies["body_id"], bodies["kind"]))
    p = pos.copy()
    p["body"] = p["body_id"].map(nm)
    p["kind"] = p["body_id"].map(kind)
    p = p[~p["body"].isin(NOT_SCANNED)]
    p["sign_trop_n"] = (p["lon_trop"] // 30).astype(int) + 1
    p["sign_sid_n"] = (p["lon_sid"] // 30).astype(int) + 1
    comps = []

    def yq(sub, label):
        y = sub["yield_kt"]
        lo, hi = y.quantile(0.25), y.quantile(0.75)
        s = pd.Series(np.where(y >= hi, "high", np.where(y <= lo, "low", None)), index=sub.index)
        comps.append((label, sub.loc[s.notna(), "chart_id"], s[s.notna()].to_numpy()))

    us_ug = attr[(attr.country == "USA") & (attr.setting == "underground") & attr.yield_kt.notna()]
    su_ug = attr[(attr.country == "USSR") & (attr.setting == "underground") & attr.yield_kt.notna()]
    yq(us_ug, "yield: top vs bottom quarter, USA underground")
    yq(su_ug, "yield: top vs bottom quarter, USSR underground")
    cu = attr[attr.country.isin(["USA", "USSR"])]
    comps.append(("country: USA vs USSR", cu["chart_id"], cu["country"].to_numpy()))
    st = attr[attr.setting != "other"]
    comps.append(("setting: atmospheric vs underground", st["chart_id"], st["setting"].to_numpy()))

    rows = []
    for ci, (label, ids, grp) in enumerate(comps):
        lab = pd.Series(grp, index=ids.to_numpy())
        names = sorted(set(lab))
        q = p[p["chart_id"].isin(lab.index)]
        rng = np.random.default_rng([seed, 5, ci])
        for feat in [f"house_{h}" for h in HS] + ["sign_trop_n", "sign_sid_n"]:
            sub = q if feat.startswith("house") else q[q["body"].isin(COMPARE_SIGN_BODIES) | (q["kind"] == "arabic_part")]
            if feat.startswith("house") and feat[-1] in "OPK":
                sub = sub[sub["body"] != "Midheaven"]
            wide = sub.pivot(index="chart_id", columns="body", values=feat)
            wide = wide.loc[[c for c in lab.index if c in wide.index]]
            y = (lab.loc[wide.index].to_numpy() == names[0]).astype(np.float32)
            v = wide.to_numpy()
            for j, body in enumerate(wide.columns):
                ok = ~np.isnan(v[:, j])
                if ok.sum() < 20:
                    continue
                x = v[ok, j].astype(int)
                cells = np.unique(x)
                if len(cells) < 2:
                    continue
                oh = (x[:, None] == cells[None, :]).astype(np.float32)  # charts x cells
                yy = y[ok]
                tot = oh.sum(0)
                na = yy.sum()
                n = len(yy)
                if na == 0 or na == n:
                    continue
                perms = np.stack([rng.permutation(yy) for _ in range(n_perm)])
                ca = np.vstack([yy[None, :], perms]) @ oh  # group-A counts, first row = real
                ea = tot * na / n
                eb = tot * (n - na) / n
                chi = ((ca - ea) ** 2 / ea + (tot - ca - eb) ** 2 / eb).sum(1)
                p_perm = (np.sum(chi[1:] >= chi[0] - 1e-9) + 1) / (n_perm + 1)
                p_asym = float(stats.chi2.sf(chi[0], len(cells) - 1))
                rows.append((label, feat.replace("_n", ""), body, n, len(cells) - 1, float(chi[0]),
                             p_perm, p_asym, float(((np.minimum(ea, eb)) < 5).mean()),
                             " vs ".join(names)))
    t = pd.DataFrame(rows, columns=["comparison", "feature", "body", "n_charts", "dof", "chi2",
                                    "p", "p_chi2_table", "share_expected_under_5", "groups"])
    t["q"] = t.groupby("comparison")["p"].transform(bh)
    return t


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ap.add_argument("--db", default=os.path.join(root, "data", "charts.sqlite"))
    ap.add_argument("--ephe", required=True)
    ap.add_argument("--out", default=os.path.join(root, "data", "analysis"))
    ap.add_argument("--reps", type=int, default=1000)
    ap.add_argument("--plant-reps", type=int, default=200)
    ap.add_argument("--plant", default="0.01,0.02,0.03,0.05")
    ap.add_argument("--seed", type=int, default=1945)
    ap.add_argument("--procs", type=int, default=os.cpu_count())
    ap.add_argument("--save-controls", default=None, help="folder for the raw control counts (large)")
    ap.add_argument("--groups-only", action="store_true", help="only redo the group comparisons")
    ap.add_argument("--validate", action="store_true", help="only check the engine against the database")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    swe.set_ephe_path(ephe_path(args.ephe))
    swe.set_sid_mode(swe.SIDM_LAHIRI, 0, 0)
    charts, bodies, pos, ev = load(args.db)
    eng = Engine(charts, bodies, pos)
    lay = Layout(eng)
    table = lay.table()
    log = lambda m: print(time.strftime("%H:%M:%S"), m, file=sys.stderr, flush=True)

    # 1. the fast engine must reproduce the database at the real times
    grp_lab = country_groups(charts, ev)
    obs3 = lay.counts(range(len(charts)), eng.jd0, groups=grp_lab, ngroups=3)
    obs = obs3.sum(0)
    ref = reference_counts(pos, bodies, charts, lay)
    bad = int(np.abs(obs - ref).sum())
    log(f"engine check: {bad} placements differ from charts.sqlite (of {int(ref.sum())})")
    if args.validate:
        return
    con = sqlite3.connect(os.path.join(args.out, "results.sqlite"))
    if args.groups_only:
        attr = chart_attributes(charts, ev)
        grp = group_tests(pos, bodies, attr, args.seed)
        grp.to_sql("group_tests", con, index=False, if_exists="replace")
        grp.to_csv(os.path.join(args.out, "group_tests.csv"), index=False)
        return
    tab = table.drop(columns="slot")

    # 2. time-shuffle controls; the last one listed is the main control
    cells_all, body_all, repl = [], [], None
    for name, kind, strata in CONTROLS:
        t0 = time.time()
        ctrl3 = run_controls(args.db, args.ephe, kind, args.reps, args.seed, args.procs, strata=strata)
        ctrl = ctrl3.sum(1)
        log(f"{name}: {args.reps} control sets in {time.time() - t0:.0f}s")
        cell = compare(obs, ctrl, tab)
        cell.insert(0, "control", name)
        body = body_level(obs, ctrl, tab)
        body.insert(0, "control", name)
        cells_all.append(cell)
        body_all.append(body)
        if name == MAIN:
            # does each result show up separately in the USA charts and the USSR charts?
            r = cell[["feature", "body", "cell", "z", "q"]].copy()
            for g, gname in enumerate(GROUP_NAMES[:2]):
                c = compare(obs3[g], ctrl3[:, g], tab)
                r[f"z_{gname}"] = c["z"].to_numpy()
                r[f"p_{gname}"] = c["p"].to_numpy()
            r["replicates"] = ((r.p_USA < 0.05) & (r.p_USSR < 0.05)
                               & (np.sign(r.z_USA) == np.sign(r.z_USSR)))
            repl = r
        if args.save_controls:
            np.savez_compressed(os.path.join(args.save_controls, f"control_counts_{name}.npz"),
                                counts=ctrl3.astype(np.int16))
        _W.clear()
    cells = pd.concat(cells_all)
    bodyt = pd.concat(body_all)
    cells.to_sql("scan_cells", con, index=False, if_exists="replace")
    bodyt.to_sql("scan_bodies", con, index=False, if_exists="replace")
    repl.to_sql("replication", con, index=False, if_exists="replace")

    # 3. Moon: date-shift control
    mo = moon_counts(eng, eng.jd0)
    mc = []
    for r in range(args.reps):
        rng = np.random.default_rng([args.seed, 3, r])
        k = rng.integers(1, 16, len(eng.jd0)) * rng.choice([-1, 1], len(eng.jd0))
        mc.append(moon_counts(eng, eng.jd0 + k))
    moon = compare(mo, np.stack(mc), MOON_TABLE)
    moon.insert(0, "control", "moon")
    moon.to_sql("moon_cells", con, index=False, if_exists="replace")
    log("moon control done")

    # 4. group comparisons
    attr = chart_attributes(charts, ev)
    attr.to_sql("chart_groups", con, index=False, if_exists="replace")
    grp = group_tests(pos, bodies, attr, args.seed)
    grp.to_sql("group_tests", con, index=False, if_exists="replace")
    log("group comparisons done")

    # 5. planted effect: Mars in Placidus house 10, tested against the main control
    slot = table[(table.feature == "house_P") & (table.body == "Mars") & (table.cell == 10)].slot.iloc[0]
    kind, strata = [(k, s) for n, k, s in CONTROLS if n == MAIN][0]
    prow = []
    for frac in [float(x) for x in args.plant.split(",") if x]:
        jds, moved = plant(eng, frac, args.seed)
        pobs = lay.counts(range(len(charts)), jds)[0]
        pc = run_controls(args.db, args.ephe, kind, args.plant_reps, args.seed + 7, args.procs,
                          override_jd=jds, strata=strata).sum(1)
        _W.clear()
        pcell = compare(pobs, pc, tab)
        hit = pcell.iloc[slot]
        prow.append(dict(planted_share=frac, charts_moved=moved, observed=int(hit.observed),
                         control_mean=hit.control_mean, z=hit.z, p=hit.p, q=hit.q,
                         detected=bool(hit.q < 0.05),
                         other_cells_q_under_005=int((pcell.q < 0.05).sum() - (hit.q < 0.05))))
        log(f"planted {frac:.0%}: moved {moved}, z={hit.z:.2f}, q={hit.q:.3g}")
    power = pd.DataFrame(prow)
    power.to_sql("planted_effect", con, index=False, if_exists="replace")

    for t in ["scan_cells", "scan_bodies", "replication", "moon_cells", "group_tests",
              "planted_effect", "chart_groups"]:
        pd.read_sql(f"SELECT * FROM {t}", con).to_csv(os.path.join(args.out, f"{t}.csv"), index=False)
    con.close()
    summarize(cells, bodyt, moon, grp, power, repl)


def reference_counts(pos, bodies, charts, lay):
    """The same count array built straight from charts.sqlite, to check the engine."""
    cnt = np.zeros(lay.size, dtype=np.int64)
    nm = dict(zip(bodies["body_id"], bodies["name"]))
    p = pos.copy()
    p["name"] = p["body_id"].map(nm)
    ay = dict(zip(charts["chart_id"], charts["ayanamsa_lahiri"]))
    for feat, b, nc, off in lay.blocks:
        names = [lay.eng.names[k] for k in b]
        sub = p[p["name"].isin(names)]
        j = sub["name"].map({n: x for x, n in enumerate(names)}).to_numpy()
        if feat.startswith("house_") or feat in ("sector10", "gauquelin"):
            col = feat
            v = sub[col].to_numpy(dtype=float)
        elif feat == "sign_trop":
            v = (sub["lon_trop"] // 30).to_numpy() + 1
        else:
            v = (((sub["lon_trop"] - sub["chart_id"].map(ay)) % 360) // 30).to_numpy() + 1
        ok = ~np.isnan(v) & (v > 0)
        np.add.at(cnt, off + j[ok] * nc + v[ok].astype(int) - 1, 1)
    return cnt


def summarize(cells, bodyt, moon, grp, power, repl):
    for kind in cells.control.unique():
        c = cells[cells.control == kind]
        n = c.p.notna().sum()
        print(f"\n[{kind}] {n} cells tested; p<0.05: {(c.p < 0.05).sum()} (chance: {0.05 * n:.0f}); "
              f"q<0.05: {(c.q < 0.05).sum()}")
        print(c.sort_values("p").head(12)[["feature", "body", "cell", "observed", "control_mean", "z", "p", "q"]].to_string())
        b = bodyt[bodyt.control == kind]
        print(f"  body-level: {len(b)} tests; p<0.05: {(b.p < 0.05).sum()}; q<0.05: {(b.q < 0.05).sum()}")
    print(f"\n[moon] {moon.p.notna().sum()} cells; min p {moon.p.min():.3g}; q<0.05: {(moon.q < 0.05).sum()}")
    for comp, g in grp.groupby("comparison"):
        print(f"[{comp}] {len(g)} tests; p<0.05: {(g.p < 0.05).sum()}; q<0.05: {(g.q < 0.05).sum()}")
    h = repl[repl.q < 0.05]
    print(f"[replication, {MAIN}] {len(h)} cells with q<0.05; replicate in both USA and USSR: {int(h.replicates.sum())}")
    print(power.to_string())


if __name__ == "__main__":
    main()
