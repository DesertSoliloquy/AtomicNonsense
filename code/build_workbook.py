"""
build_workbook.py  -  turns the output of clean_events.py into one Excel
workbook for browsing: Summary, Events, Review, Repairs and Codebook sheets.

    pip install openpyxl pandas
    python build_workbook.py output_folder
"""
import os
import sys

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

CODEBOOK = [
    ("event_key", "Unique key: country-list-ID. Use this in every table and JOIN."),
    ("country", "USA, USSR, GBR, FRA, CHN, IND, PAK, PRK; UNK = unattributed (1979 Vela flash)."),
    ("source_list", "main = nuclear test list; H = hydronuclear/subcritical list; N = non-nuclear "
     "and ambiguous events list; OTH = unattributed; added = not in the source file."),
    ("source_id / source_row", "ID# and row number in all_atombomb-tests.xls (IDs repeat between lists)."),
    ("event_class", "nuclear_test, combat (Hiroshima, Nagasaki), hydronuclear_or_subcritical, "
     "non_nuclear_or_ambiguous (chemical blasts, earthquakes, doubtful events), unconfirmed."),
    ("include_default", "TRUE = proposed analysis set: nuclear test or combat use, full date, time and "
     "position, a nuclear yield, and a time that is not exactly 00:00:00."),
    ("chartable", "TRUE = has full date, time and position, so a chart can be cast."),
    ("chart_group", "Detonations within 1 second and 50 km of each other (salvos) share one group. "
     "Count each group once in statistics, or salvos will be over-counted."),
    ("time_utc / datetime_utc", "Time in UTC (GMT), to 0.01 second."),
    ("time_on_round_minute", "TRUE = the time is on a whole minute (seconds 00 or .04). Many of these "
     "are probably scheduled or rounded times, not measured ones."),
    ("loc_time_code", "Source accuracy code. A = announced; S = seismic; * = presumed; ? = uncertain; "
     "C = time conversion uncertain; blank = none given (most US events)."),
    ("site / site_note", "Test site code from the source. Off-site locations (codes that began with '-', "
     "e.g. peaceful explosions across the USSR) were turned into #NAME? errors by Excel and are blank."),
    ("lat / lon", "Degrees, north and east positive."),
    ("coord_decimals", "Decimal places in the position. 0-1 means a generic site position (e.g. 50, 78 "
     "for Semipalatinsk): fine for planets, coarse for house cusps."),
    ("above_polar_circle", "TRUE = latitude beyond 66.56. Placidus and Koch houses fail here."),
    ("hole, hob_m, gzalt_m, gz_code", "Shaft/tunnel name; height of burst in m (negative = depth); "
     "ground-zero altitude in m; ground-zero code."),
    ("type / type_major", "A atmospheric (A-AD airdrop, A-B balloon, A-R rocket); AH high altitude; AS "
     "surface (AS-T tower); AW water surface (AW-BG barge); AX space; CR cratering; UG underground "
     "(UG-S shaft, UG-T tunnel, UG-CS cavity/shaft); UW underwater."),
    ("purpose", "WR weapons related; WE weapons effects; SE safety; ST storage/transport; FS fundamental "
     "science; PR peaceful research; I-.. industrial (I-CV cavity, I-EM earth moving, I-FE fire "
     "extinguishing, I-OS oil stimulation, I-SS seismic sounding); VU Vela Uniform; JV joint "
     "verification; ME military exercise; C combat."),
    ("yield_min_kt / yield_max_kt", "Official yield range, kilotons. 0.001 to 20 means 'less than 20 kt'."),
    ("yield_est_kt / yield_est_note", "Unofficial estimate; note S = seismic, T = total, MX = maximum, "
     "R = reported, E = estimated."),
    ("yield_kt", "Preferred yield from the source, kilotons. yield_code H = hydronuclear, C = chemical, "
     "EQ = earthquake when there is no number."),
    ("no_nuclear_yield", "TRUE = device class ND (no detonation) or preferred yield 0."),
    ("mag_mb", "Seismic body-wave magnitude."),
    ("device / device_class", "BF boosted fission; FZ fizzle; IC/IP/IU implosion (composite, "
     "plutonium, uranium core); LI linear implosion; ND no detonation; TN/TC/TD/CTN thermonuclear; SL "
     "layer-cake; PR primary; ER enhanced radiation. ? = uncertain."),
    ("vented / release_ci", "TRUE if the source marks venting (V) or a release; release in curies "
     "when a number is given."),
    ("crater_m / crater_or_collapse", "Crater diameter in m (non-US lists) / crater or collapse pit "
     "formed. The US crater column has two sub-fields whose meaning is unverified, so it stays raw."),
    ("*_raw", "The original cell text, kept because these columns were laid out differently in each "
     "national list."),
    ("issues", "Flags: no_time, no_position, no_full_date, generic_site_position, "
     "time_is_exactly_midnight, repaired_coordinates, repaired_shifted_row, yield_low_confidence, "
     "yield_unparsed, loc_time_code_garbled, added_from_outside_source."),
    ("repairs", "Every change made to the original values, with the reason."),
]


ROUTINE = ("hob:", "pur:", "shot:", "type/pur:")


def needs_look(r):
    reps = [x.strip() for x in r["repairs"].split("|") if x.strip()]
    odd_rep = any(not x.startswith(ROUTINE) for x in reps)
    odd_iss = any(i and i != "generic_site_position" for i in r["issues"].split(";"))
    return odd_rep or odd_iss


def priority(r):
    if r["include_default"] and needs_look(r):
        return 1, "In the analysis set but repaired or flagged: please check"
    if r["event_class"] in ("nuclear_test", "combat") and not r["include_default"]:
        return 2, "Nuclear test left out of the analysis set"
    if r["repairs"] and not needs_look(r):
        return 4, "Routine repair only (sign of depth, split name or code)"
    return 3, "Other repaired or flagged row"


def style_sheet(ws, df, widths=None):
    ws.append(list(df.columns))
    for row in df.itertuples(index=False):
        ws.append([None if (isinstance(v, float) and pd.isna(v)) else v for v in row])
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="34495E")
        c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = ws.dimensions
    for i, col in enumerate(df.columns, 1):
        w = (widths or {}).get(col) or min(max(len(str(col)), *(len(str(v)) for v in df[col].head(300))) + 2, 40)
        ws.column_dimensions[get_column_letter(i)].width = w


def main(outdir):
    d = pd.read_csv(os.path.join(outdir, "events_clean.csv"), keep_default_na=False,
                    na_values=[""])
    for b in ("include_default", "chartable", "has_date", "has_time", "has_position",
              "above_polar_circle", "no_nuclear_yield", "vented", "crater_or_collapse"):
        d[b] = d[b].astype(str).eq("True")
    d["issues"] = d["issues"].fillna("")
    d["repairs"] = d["repairs"].fillna("")

    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    inc = d[d.include_default]
    lines = [
        ("Fission events: cleaned dataset (step 1)", None),
        ("Source: all_atombomb-tests.xls (Johnston's Archive, 2009 snapshot) + 4 North Korean tests 2013-2017", None),
        (None, None),
        ("Rows in total", len(d)),
        ("Nuclear tests and combat uses", int(d.event_class.isin(["nuclear_test", "combat"]).sum())),
        ("Hydronuclear / subcritical experiments", int((d.event_class == "hydronuclear_or_subcritical").sum())),
        ("Non-nuclear or ambiguous events", int((d.event_class == "non_nuclear_or_ambiguous").sum())),
        ("Unconfirmed (1979 Vela flash)", int((d.event_class == "unconfirmed").sum())),
        ("Chartable (full date, time and position)", int(d.chartable.sum())),
        ("Proposed analysis set (include_default)", len(inc)),
        ("   ...as distinct charts (salvos counted once)", int(inc.chart_group.nunique())),
        ("   ...above the polar circle (no Placidus/Koch)", int(inc.above_polar_circle.sum())),
        ("   ...time on a round minute", int((inc.time_on_round_minute.astype(str) == "True").sum())),
        ("   ...generic site position (0-1 decimals)", int(inc.issues.str.contains("generic_site").sum())),
        ("   ...with a preferred yield", int(inc.yield_kt.notna().sum())),
        ("   ...vented", int(inc.vented.sum())),
        ("Rows with a logged repair", int((d.repairs != "").sum())),
        (None, None),
        ("Analysis set by country", None),
    ]
    for k, v in inc.groupby("country").size().sort_values(ascending=False).items():
        lines.append(("   " + k, int(v)))
    lines += [(None, None), ("Analysis set by decade", None)]
    for k, v in inc.groupby(inc.year // 10 * 10).size().items():
        lines.append((f"   {int(k)}s", int(v)))
    for a, b in lines:
        ws.append([a, b])
    ws["A1"].font = Font(bold=True, size=14)
    ws.column_dimensions["A"].width = 60
    ws.column_dimensions["B"].width = 12

    ev = wb.create_sheet("Events")
    style_sheet(ev, d, {"repairs": 60, "issues": 40, "shot": 24, "series": 16})

    rv = d[(d.repairs != "") | ((d.issues != "") & d.event_class.isin(["nuclear_test", "combat"])
           & ~d.issues.eq("generic_site_position"))].copy()
    pr = rv.apply(priority, axis=1)
    rv.insert(0, "priority", [p[0] for p in pr])
    rv.insert(1, "why_listed", [p[1] for p in pr])
    rv = rv.sort_values(["priority", "datetime_utc"])
    cols = ["priority", "why_listed", "event_key", "series", "shot", "datetime_utc", "year",
            "month", "day", "time_utc", "lat", "lon", "site", "type", "yield_kt", "event_class",
            "include_default", "issues", "repairs"]
    style_sheet(wb.create_sheet("Review"), rv[cols], {"why_listed": 44, "repairs": 70, "issues": 40})

    log = open(os.path.join(outdir, "cleaning_log.txt"), encoding="utf-8").read().splitlines()
    style_sheet(wb.create_sheet("Repairs"), pd.DataFrame({"repair": log}), {"repair": 140})

    cb = wb.create_sheet("Codebook")
    style_sheet(cb, pd.DataFrame(CODEBOOK, columns=["column", "meaning"]), {"column": 32, "meaning": 120})
    for row in cb.iter_rows(min_row=2):
        row[1].alignment = Alignment(wrap_text=True, vertical="top")

    path = os.path.join(outdir, "events_clean.xlsx")
    wb.save(path)
    print("wrote", path, "review rows:", len(rv), dict(rv.priority.value_counts().sort_index()))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
