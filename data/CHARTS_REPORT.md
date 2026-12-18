# Step 2: Chart database report

**Output:** `charts.sqlite` (SQLite, one file), with a CSV copy of each calculated table in `csv/`. Rebuild everything with `code/compute_charts.py` (instructions at the top of the script).

## What is in it

| Table | Rows | One row per |
|---|---|---|
| `events` | 2,663 | event in `events_clean.csv`, all columns, joined to charts by `chart_group` = `chart_id` |
| `charts` | 1,967 | chart (salvo detonations share one). `in_default = 1` marks the 1,852 analysis-set charts |
| `bodies` | 164 | planet, node, angle, asteroid, fixed star or Arabic Part |
| `positions` | 322,588 | chart × body |
| `cusps` | 115,260 | chart × house system × house |
| `arabic_parts` | 50 | item on your list of Parts: formula, source, or why it was dropped |
| `house_systems` | 5 | W Whole Sign, E Equal, O Porphyry, P Placidus, K Koch |

I calculated every chartable event group (1,967), not only the 1,852 in the analysis set, so a different filter needs no rerun. The views `positions_named` and `default_positions` (analysis set only) add body names to positions.

Each `positions` row has: tropical longitude, sign and degree; sidereal longitude, sign and degree; ecliptic latitude; distance; speed and a retrograde flag; right ascension and declination; the house in each of the five systems (`house_W`, `house_E`, `house_O`, `house_P`, `house_K`); `sector10`; and `gauquelin`.

## Settings

- **Positions:** Swiss Ephemeris 2.10.03 (pyswisseph), DE441-based files, geocentric, apparent, tropical. True lunar node (South Node = North Node + 180°). Black Moon Lilith (mean lunar apogee) is included as an extra point, separate from asteroid 1181 Lilith.
- **Sidereal:** tropical minus the Lahiri ayanamsa, the most common sidereal choice. The value used for each chart is in `charts.ayanamsa_lahiri` (23.09° for Trinity). Houses and sectors don't depend on the zodiac, so they're the same for both.
- **Times:** the UTC times from the cleaned file, treated as UT. For a salvo, the chart uses the earliest member's time and position. Members of a salvo differ by at most about a second and a few hundred metres.
- **House placement:** by ecliptic longitude between cusps, which is how astrology programs usually do it. Whole Sign houses start at 0° of the Ascendant's sign.
- **Polar charts:** Placidus and Koch are undefined where |latitude| ≥ 90° − obliquity. That covers 115 charts (211 events, all in the analysis set). They have no P or K cusps and NULL `house_P` and `house_K`, and `charts.polar = 1` marks them.
- **10° sectors:** `sector10` counts 36 sectors clockwise from the Ascendant. Sector 1 is the 10° just above the Ascendant (toward the Midheaven), and sector 36 is the 10° just below it. The formula is `floor(((Asc − longitude) mod 360) / 10) + 1`. For counterclockwise numbering, use `37 − sector10`, which differs only for points exactly on a sector boundary.
- **Gauquelin sectors:** `gauquelin` is the Swiss Ephemeris Gauquelin sector (1 to 36), from the rising and setting times of the body's centre, which is the method of *The Mars Effect*. It is NULL for bodies that never rise or set that day (circumpolar) and for calculated points (angles, nodes, Parts).
- **Day or night chart (sect):** day if the Sun's centre is above the horizon. 1,760 charts are day charts and 207 are night charts (`charts.sect`). Trinity, at 05:29 local time, is a night chart.

## Check against an independent calculation

I recomputed the Sun, Moon, Mars and Saturn and the Ascendant for Trinity and seven random charts with Astropy, a separate astronomy library. Sun and Moon agree within 6 arcseconds. The Ascendant agrees within 20″, which is about one second of time. Mars and Saturn agree within 40″, which reflects Astropy's lower-precision built-in planet theory. All differences are under 0.01°.

Trinity (1945-07-16 11:29:21 UT, 33.675 N, 106.475 W) comes out with the Ascendant at 14°41' Cancer, the Midheaven at 29°47' Pisces, the Sun at 23°33' Cancer and the Moon at 14°38' Libra. I couldn't open astro.com's published chart from here, so please compare these with a reference chart you trust.

## Fixed stars

All 50 stars on your list come from the Swiss Ephemeris star catalogue, `sefstars.txt`, and are looked up by Bayer designation so that names with two entries (Menkar, Algol and others) resolve to the star you meant. Menkar is α Ceti. Al Jabbah is η Leonis. Praesepe is the M44 cluster, and Facies is the M22 cluster. Star positions include precession and proper motion for each date.

## Arabic Parts

The formula for a Part is Ascendant + A − B by day. For most Parts, A and B swap at night. The `arabic_parts` table gives each formula, its source and, where the source's name differs from yours, the source's name.

- **Sources:** Items 1 to 7 are the seven Hermetic lots of Paulus Alexandrinus (*Introduction*, ch. 23). The rest come from al-Biruni's *Book of Instruction in the Elements of the Art of Astrology* (1029), §476, in R. Ramsay Wright's 1934 translation. I read those formulas from G. Noonan's table of al-Biruni's lots on astrologysoftware.com and couldn't check them against the book itself. A spot check of a few against your own references would be worthwhile.
- **31 computed:** `match = exact` means the source has a lot with your name. `closest` means I used the nearest lot the source has: Marriage is Marriage of Men, Sex & Love is Intercourse, Sons is Condition of Males, Daughters is Females, Profession is Merchants and Their Work, Fame is Celebrated Persons of Rank, Authority is Kings and Sultans, Reason & Sense is Reasoning and Eloquence, Long Travels is Journeys (9th house), and Secret Enemies is Enmity (12th house).
- **7 aliases:** Items 8 to 14 (the Parts of Saturn, Jupiter, Mars, Venus, Mercury, the Sun and the Moon) are the same seven Hermetic lots under their planetary names. Saturn is Nemesis, Jupiter is Victory, Mars is Courage, Venus is Eros, Mercury is Necessity, the Sun is Spirit and the Moon is Fortune. They point to those Parts instead of being stored twice.
- **12 dropped, with no classical formula found:** Movable Property, Inheritance, Accomplishment, Astrology, Art, Short Travels, Being in a Foreign Land, Enlightenment, Surgery, Sorrow, Sudden Luck and Sudden Parting. Modern formulas exist for some of these but differ from author to author.
- **Cusps and rulers:** Parts that use a house cusp or "the ruler of" a cusp take the Porphyry cusps, which exist at every latitude, and the traditional sign rulers. Death is projected from Saturn, as in al-Biruni, rather than from the Ascendant.
- **Watch for duplicates:** in a day chart, Sickness, Ancestors and Secret Enemies all reduce to Ascendant + Mars − Saturn, and Abundance in the Home equals Spirit. Count each of these as one point in any test, or they will inflate a result.

## Asteroids

All 65 asteroids on your list are included. Ceres, Pallas, Juno, Vesta, Chiron and Pholus come from the standard `seas_18.se1` file. The other 59 come from the files you supplied. Their headers confirm each one is the asteroid it should be, and the plausibility checks pass (Eris at about 96 AU, Sedna at 85 to 112 AU). Abundantia uses the long file, `se00151.se1`, which covers the same dates. Each file name is recorded in `bodies.ephemeris_file`. The ephemeris files aren't in the database or the repository, and the script reads them from the folder given with `--ephe`.

## Size

`charts.sqlite` is 57 MB. The largest CSV, `positions.csv`, is 66 MB, which is under GitHub's 100 MB per-file limit.
