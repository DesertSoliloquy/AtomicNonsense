"""Step 3b: test the hypotheses fixed in plan/hypotheses.md.

Usage (Windows or Linux):
    python test_hypotheses.py --ephe C:\\path\\to\\ephe --db ..\\data\\charts.sqlite

Writes data/analysis/hypotheses.csv and the table `hypotheses` in
data/analysis/results.sqlite. Takes about 30 minutes on 4 cores (the time-shuffle part);
--time-reps 200 gives a quick look. Seed 1945, as in test_effects.py.
"""
import argparse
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
from compute_charts import ephe_path  # noqa: E402
import test_effects as TE  # noqa: E402

TE_MAIN = {1: swe.CERES, 2: swe.PALLAS, 3: swe.JUNO, 4: swe.VESTA, 2060: swe.CHIRON, 5145: swe.PHOLUS}
ORB = 2.0
TARGET = 311.0  # 11 degrees Aquarius
ASPECTS_A = (0, 60, 120)
ASPECTS_B = (0, 60, 90, 120, 180)
ASTEROIDS = ["Bombig", "Chernoby", "Curie", "Einstein", "Fermi", "Fukushima", "Hiroshima",
             "Icarus", "Oppenheimer", "Phaethon", "Urania"]
B_SLOW = ["Sun", "Pluto", "Uranus", "Neptune"] + ASTEROIDS  # date-shift control
C_BODIES = ["Sun", "Pluto", "Uranus", "Neptune"] + ASTEROIDS
KEY_RISE = {36, 1, 2, 3}
KEY_CULM = {9, 10, 11, 12}
SWE_ID = {"Sun": swe.SUN, "Pluto": swe.PLUTO, "Uranus": swe.URANUS, "Neptune": swe.NEPTUNE}

# country code in events -> national chart: (label, y, m, d, local hour, lat, lon, primary)
NATAL = {
    "USA": [("Sibly 1776-07-04", 1776, 7, 4, 17 + 10 / 60, 39.95, -75.17, True)],
    "USSR": [("Treaty of the Union 1922-12-30", 1922, 12, 30, 12.0, 55.75, 37.62, True),
             ("Revolution 1917-11-07", 1917, 11, 7, 12.0, 59.94, 30.31, False)],
    "GBR": [("Act of Union 1801-01-01", 1801, 1, 1, 0.0, 51.51, -0.13, True)],
    "FRA": [("Fifth Republic 1958-10-04", 1958, 10, 4, 12.0, 48.86, 2.35, True),
            ("First Republic 1792-09-22", 1792, 9, 22, 12.0, 48.86, 2.35, False)],
    "CHN": [("People's Republic 1949-10-01", 1949, 10, 1, 15.0, 39.90, 116.40, True)],
    "IND": [("Independence 1947-08-15", 1947, 8, 15, 0.0, 28.61, 77.21, True)],
    "PAK": [("Independence 1947-08-14", 1947, 8, 14, 12.0, 24.86, 67.01, True)],
    "PRK": [("DPRK 1948-09-09", 1948, 9, 9, 12.0, 39.04, 125.76, True)],
}


def body_id(name):
    if name in SWE_ID:
        return SWE_ID[name]
    num = {"Bombig": 100519, "Chernoby": 21454, "Curie": 7000, "Einstein": 2001, "Fermi": 8103,
           "Fukushima": 3915, "Hiroshima": 2247, "Icarus": 1566, "Oppenheimer": 67085,
           "Phaethon": 3200, "Urania": 30}[name]
    return swe.AST_OFFSET + num


def aspect_hit(lon, target, aspects, orb=ORB):
    sep = np.abs(((np.asarray(lon) - target + 180) % 360) - 180)
    return np.any([np.abs(sep - a) <= orb for a in aspects], axis=0)


def natal_positions():
    rows = []
    for c, charts in NATAL.items():
        for label, y, m, d, h, lat, lon, primary in charts:
            jd = swe.julday(y, m, d, h - lon / 15, swe.GREG_CAL)  # local mean time -> UT
            for body in ("Sun", "Uranus", "Neptune"):
                rows.append(dict(country=c, chart=label, primary=primary, body=body,
                                 lon=swe.calc_ut(jd, SWE_ID[body], swe.FLG_SWIEPH)[0][0]))
    return pd.DataFrame(rows)


class Table:
    """6-hourly longitudes, linearly interpolated (fast bodies such as Icarus move a few
    degrees a day at most near Earth, well under the 2-degree orb per step)."""

    def __init__(self, names, jd0, jd1):
        self.t = np.arange(np.floor(jd0) - 1, np.ceil(jd1) + 1, 0.25)
        self.lon = {}
        for n in names:
            bid = body_id(n)
            v = np.array([swe.calc_ut(t, bid, swe.FLG_SWIEPH)[0][0] for t in self.t])
            self.lon[n] = np.unwrap(np.radians(v))

    def __call__(self, name, jd):
        return np.degrees(np.interp(jd, self.t, self.lon[name])) % 360


def date_shift_jds(jd, country, reps, rng):
    """reps x n array: each country's test days slid by one random offset, wrapping
    inside the country's testing window; time of day kept."""
    out = np.empty((reps, len(jd)))
    day = np.floor(jd + 0.5)
    for c in np.unique(country):
        i = np.flatnonzero(country == c)
        s, L = day[i].min(), day[i].max() - day[i].min() + 1
        u = rng.integers(0, int(L), reps)[:, None]
        rel = day[i] - s
        out[:, i] = jd[i][None, :] + ((rel[None, :] + u) % L) - rel[None, :]
    return out


def summarize_test(obs, ctrl):
    mu, sd = float(ctrl.mean()), float(ctrl.std(ddof=1))
    z = (obs - mu) / sd if sd > 0 else np.nan
    p = float(stats.norm.sf(z)) if sd > 0 else 1.0
    p_emp = (np.sum(ctrl >= obs) + 1) / (len(ctrl) + 1)
    return dict(observed=int(obs), control_mean=mu, control_sd=sd, z=z, p=p, p_empirical=p_emp)


# ---------------------------------------------------------------- time-shuffle part
# Gauquelin sectors (Swiss Ephemeris method 2) come from the rising and setting times
# of the body's centre: the arc from rise to set is sectors 1-18 and from set to the
# next rise 19-36, each divided evenly in time. Rise and set times on an event's date
# are fixed whatever the hour, so they are computed once per chart and body, and the
# sector at any shuffled hour is read from them. This reproduces positions.gauquelin.
WINDOW = 1.6  # days either side of the chart's local noon


def _events(args):
    ephe, rows, ids = args
    swe.set_ephe_path(ephe_path(ephe))
    out = []
    for noon, lat, lon in rows:
        geo = (lon, lat, 0.0)
        per = []
        for bid in ids:
            ev = []
            cent = swe.BIT_DISC_CENTER | swe.BIT_NO_REFRACTION  # method 2: centre, no refraction
            for kind, flag in ((1, swe.CALC_RISE | cent), (0, swe.CALC_SET | cent)):
                t = noon - WINDOW
                while True:
                    try:
                        res, tt = swe.rise_trans(t, bid, flag, geo, 1013.25, 15.0, swe.FLG_SWIEPH)
                    except swe.Error:
                        break
                    if res != 0 or tt[0] > noon + WINDOW:
                        break
                    ev.append((tt[0], kind))
                    t = tt[0] + 0.01
            ev.sort()
            per.append((np.array([e[0] for e in ev]), np.array([e[1] for e in ev], dtype=int)))
        out.append(per)
    return out


def gauquelin_from_events(times, ev):
    """Sector 1-36 (0 = undefined) for an array of times, from one chart-body's events."""
    et, ek = ev
    sec = np.zeros(len(times), dtype=int)
    if len(et) < 2:
        return sec
    i = np.searchsorted(et, times, side="right") - 1
    ok = (i >= 0) & (i < len(et) - 1)
    i = np.where(ok, i, 0)
    a, b = et[i], et[np.minimum(i + 1, len(et) - 1)]
    ok &= ek[i] != ek[np.minimum(i + 1, len(et) - 1)]
    frac = np.clip((times - a) / np.where(b > a, b - a, 1), 0, 0.999999)
    base = np.where(ek[i] == 1, 1, 19)
    sec[ok] = (base + np.floor(18 * frac).astype(int))[ok]
    return sec


def shuffled_jds(charts, ev, eng, reps, seed):
    anc, off = TE.anchors(eng, "sunrise")
    lab = TE.strata_labels(charts, ev, "country_setting_decade")
    strata = [np.flatnonzero(lab == g) for g in np.unique(lab)]
    out = np.empty((reps, len(anc)))
    for r in range(reps):
        rng = np.random.default_rng([seed, 11, r])
        perm = np.arange(len(anc))
        for idx in strata:
            perm[idx] = idx[rng.permutation(len(idx))]
        out[r] = anc + off[perm] / 24
    return out


def time_counts(J, eng, events, grp):
    """J: sets x charts julian days (row 0 may be the real times). Returns
    sets x 3 groups x (Asc hit, MC hit, then per C body: key, rising, culminating, defined)."""
    R, n = J.shape
    nb = len(C_BODIES)
    out = np.zeros((R, 3, 2 + 4 * nb), dtype=np.int32)
    for i in range(n):
        g = grp[i]
        asc = np.empty(R)
        mc = np.empty(R)
        for r in range(R):
            am = swe.houses_ex(J[r, i], eng.lat[i], eng.lon[i], b"O")[1]
            asc[r], mc[r] = am[0], am[1]
        out[:, g, 0] += aspect_hit(asc, TARGET, ASPECTS_B)
        out[:, g, 1] += aspect_hit(mc, TARGET, ASPECTS_B)
        for k in range(nb):
            sec = gauquelin_from_events(J[:, i], events[i][k])
            rise = np.isin(sec, list(KEY_RISE))
            culm = np.isin(sec, list(KEY_CULM))
            out[:, g, 2 + 4 * k] += rise | culm
            out[:, g, 3 + 4 * k] += rise
            out[:, g, 4 + 4 * k] += culm
            out[:, g, 5 + 4 * k] += sec > 0
    return out


def main():
    ap = argparse.ArgumentParser()
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ap.add_argument("--db", default=os.path.join(root, "data", "charts.sqlite"))
    ap.add_argument("--ephe", required=True)
    ap.add_argument("--out", default=os.path.join(root, "data", "analysis"))
    ap.add_argument("--date-reps", type=int, default=10000)
    ap.add_argument("--time-reps", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=1945)
    ap.add_argument("--procs", type=int, default=os.cpu_count())
    args = ap.parse_args()
    log = lambda m: print(time.strftime("%H:%M:%S"), m, file=sys.stderr, flush=True)
    swe.set_ephe_path(ephe_path(args.ephe))
    charts, bodies, pos, ev = TE.load(args.db)
    attr = TE.chart_attributes(charts, ev)
    country = attr["country"].fillna("?").to_numpy()
    jd = charts["jd_ut"].to_numpy()
    grp = TE.country_groups(charts, ev)
    rows = []

    # ---- date-shift part: A and the slow points of B
    tab = Table(sorted(set(B_SLOW) | {"Pluto"}), jd.min() - 1, jd.max() + 1)
    log("ephemeris table built")
    rng = np.random.default_rng([args.seed, 10])
    sj = date_shift_jds(jd, country, args.date_reps, rng)
    natal = natal_positions()
    pl_obs, pl_ctrl = tab("Pluto", jd), tab("Pluto", sj)
    for (c, label, primary), g in natal.groupby(["country", "chart", "primary"], sort=False):
        m = country == c
        for _, r in g.iterrows():
            o = aspect_hit(pl_obs[m], r.lon, ASPECTS_A).sum()
            cc = aspect_hit(pl_ctrl[:, m], r.lon, ASPECTS_A).sum(1)
            rows.append(dict(hypothesis="A", test=f"Pluto conj/sextile/trine natal {r.body}",
                             country=c, chart=label, primary=bool(primary), n_charts=int(m.sum()),
                             control="date shift", **summarize_test(o, cc)))
    prim = natal[natal.primary]
    for body in ("Sun", "Uranus", "Neptune"):
        target = np.zeros(len(jd))
        ok = np.zeros(len(jd), bool)
        for _, r in prim[prim.body == body].iterrows():
            target[country == r.country] = r.lon
            ok |= country == r.country
        o = aspect_hit(pl_obs[ok], target[ok], ASPECTS_A).sum()
        cc = aspect_hit(pl_ctrl[:, ok], target[ok][None, :], ASPECTS_A).sum(1)
        rows.append(dict(hypothesis="A", test=f"Pluto conj/sextile/trine natal {body}",
                         country="all", chart="each country's own chart", primary=True,
                         n_charts=int(ok.sum()), control="date shift", **summarize_test(o, cc)))
    for b in B_SLOW:
        lo, lc = tab(b, jd), tab(b, sj)
        r = dict(hypothesis="B", test=f"{b} aspect to 11 Aquarius", country="all", chart=None,
                 primary=True, n_charts=len(jd), control="date shift",
                 **summarize_test(aspect_hit(lo, TARGET, ASPECTS_B).sum(), aspect_hit(lc, TARGET, ASPECTS_B).sum(1)))
        for gi, gname in enumerate(["USA", "USSR"]):
            m = grp == gi
            s = summarize_test(aspect_hit(lo[m], TARGET, ASPECTS_B).sum(), aspect_hit(lc[:, m], TARGET, ASPECTS_B).sum(1))
            r[f"z_{gname}"], r[f"p_{gname}"] = s["z"], s["p"]
        rows.append(r)
    log("date-shift tests done")

    # ---- time-shuffle part: Asc and MC in B, and C
    eng = TE.Engine(charts, bodies, pos)
    noon = np.round(jd + eng.lon / 360) - eng.lon / 360
    rows_in = list(zip(noon, eng.lat, eng.lon))
    chunks = [rows_in[i::args.procs * 4] for i in range(args.procs * 4)]
    with Pool(args.procs) as pool:
        parts = pool.map(_events, [(args.ephe, c, [body_id(n) for n in C_BODIES]) for c in chunks])
    events = [None] * len(jd)
    for ci, part in enumerate(parts):
        for j, per in enumerate(part):
            events[ci + j * args.procs * 4] = per
    log("rise and set times done")
    # check against the database at the real times
    bid = dict(zip(bodies["name"], bodies["body_id"]))
    cid = {c: i for i, c in enumerate(charts["chart_id"])}
    mism, tot = 0, 0
    for k, b in enumerate(C_BODIES):
        db = pos[pos.body_id == bid[b]].set_index("chart_id")["gauquelin"]
        for c, v in db.items():
            i = cid[c]
            mine = gauquelin_from_events(np.array([jd[i]]), events[i][k])[0]
            tot += 1
            mism += int((0 if pd.isna(v) else int(v)) != mine)
    log(f"Gauquelin check: {mism} of {tot} chart-body sectors differ from charts.sqlite")
    J = shuffled_jds(charts, ev, eng, args.time_reps, args.seed)
    t0 = time.time()
    allc = time_counts(np.vstack([jd[None, :], J]), eng, events, grp)
    obs, ctrl = allc[0], allc[1:]
    log(f"time shuffle: {args.time_reps} sets in {time.time() - t0:.0f}s")
    tot_o, tot_c = obs.sum(0), ctrl.sum(1)

    def add(hyp, test, col, primary=True):
        r = dict(hypothesis=hyp, test=test, country="all", chart=None, primary=primary,
                 n_charts=len(jd), control="time shuffle (sunrise, matched)",
                 **summarize_test(tot_o[col], tot_c[:, col]))
        for gi, gname in enumerate(["USA", "USSR"]):
            s = summarize_test(obs[gi, col], ctrl[:, gi, col])
            r[f"z_{gname}"], r[f"p_{gname}"] = s["z"], s["p"]
        rows.append(r)

    add("B", "Ascendant aspect to 11 Aquarius", 0)
    add("B", "Midheaven aspect to 11 Aquarius", 1)
    for k, b in enumerate(C_BODIES):
        add("C", f"{b} in Gauquelin key sectors", 2 + 4 * k)
        add("C", f"{b} in rising sectors 36, 1-3", 2 + 4 * k + 1, primary=False)
        add("C", f"{b} in culminating sectors 9-12", 2 + 4 * k + 2, primary=False)

    # ---- calibration (added after the results, not part of the fixed tests): the same
    # key-sector test for every other body that rises and sets, none of which the
    # hypotheses name. It shows how large a z the main control gives bodies with no
    # claimed connection to nuclear events.
    from compute_charts import STARS
    others = [(n, swe.AST_OFFSET + int(num) if int(num) not in TE_MAIN else TE_MAIN[int(num)], "asteroid")
              for n, num in pd.read_csv(os.path.join(root, "plan", "asteroid-numbers.csv"))[["name", "number"]].itertuples(index=False)
              if n not in C_BODIES]
    others += [(n, sid, "planet") for n, sid in (("Moon", swe.MOON), ("Mercury", swe.MERCURY), ("Venus", swe.VENUS),
                                                   ("Mars", swe.MARS), ("Jupiter", swe.JUPITER), ("Saturn", swe.SATURN))]
    others += [(n, look, "fixed star") for n, look, _ in STARS]
    with Pool(args.procs) as pool:
        parts = pool.map(_events, [(args.ephe, c, [o[1] for o in others]) for c in chunks])
    oev = [None] * len(jd)
    for ci, part in enumerate(parts):
        for j, per in enumerate(part):
            oev[ci + j * args.procs * 4] = per
    JJ = np.vstack([jd[None, :], J])
    cal = []
    for k, (n, _, kind) in enumerate(others):
        cnt = np.zeros((JJ.shape[0], 3), dtype=np.int32)
        for i in range(len(jd)):
            sec = gauquelin_from_events(JJ[:, i], oev[i][k])
            cnt[:, grp[i]] += np.isin(sec, list(KEY_RISE | KEY_CULM))
        r = dict(body=n, kind=kind, **summarize_test(cnt[0].sum(), cnt[1:].sum(1)))
        for gi, gname in enumerate(["USA", "USSR"]):
            ss = summarize_test(cnt[0, gi], cnt[1:, gi])
            r[f"z_{gname}"], r[f"p_{gname}"] = ss["z"], ss["p"]
        cal.append(r)
    cal = pd.DataFrame(cal)
    cal.to_csv(os.path.join(args.out, "hypotheses_calibration.csv"), index=False)
    log(f"calibration: {len(cal)} other bodies; z >= 3.1: {int((cal.z >= 3.1).sum())}; "
        f"z >= 4: {int((cal.z >= 4).sum())}")

    res = pd.DataFrame(rows)
    pm = res.primary & ~((res.hypothesis == "A") & res.chart.str.contains("Revolution|First Republic", na=False))
    # Holm over the 59 primary tests
    p = res.loc[pm, "p"].to_numpy()
    order = np.argsort(p)
    adj = np.maximum.accumulate(np.minimum(1, p[order] * (len(p) - np.arange(len(p)))))
    holm = np.empty_like(p)
    holm[order] = adj
    res["p_holm"] = np.nan
    res.loc[pm, "p_holm"] = holm
    res["passes"] = res["p_holm"] < 0.05
    res["share_observed"] = res.observed / res.n_charts
    res["share_expected"] = res.control_mean / res.n_charts
    log(f"{int(pm.sum())} primary tests; passing after Holm: {int(res.passes.sum())}")
    os.makedirs(args.out, exist_ok=True)
    res.to_csv(os.path.join(args.out, "hypotheses.csv"), index=False)
    con = sqlite3.connect(os.path.join(args.out, "results.sqlite"))
    res.to_sql("hypotheses", con, index=False, if_exists="replace")
    con.close()
    cols = ["hypothesis", "test", "country", "n_charts", "observed", "control_mean", "z", "p", "p_holm"]
    print(res[res.primary].sort_values("p")[cols].head(20).to_string())


if __name__ == "__main__":
    main()
