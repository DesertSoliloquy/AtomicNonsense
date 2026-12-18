# Step 1: Cleaning report

**Input:** `all_atombomb-tests.xls`, 2,659 data rows. It is an Excel import of Wm. Robert Johnston's nuclear test database ([johnstonsarchive.net](https://johnstonsarchive.net/nuclear/tests/index.html)), a 2009 snapshot. The four North Korean tests from 2013 to 2017 were added from [Wikipedia's list](https://en.wikipedia.org/wiki/List_of_nuclear_weapons_tests_of_North_Korea), which cites USGS.

**Output:** `events_clean.xlsx`, with Summary, Events, Review, Repairs and Codebook sheets. The same data is in `events_clean.csv`, along with `events_review.csv` and `cleaning_log.txt`. All of it can be rebuilt with `code/clean_events.py` and `code/build_workbook.py`.

## Results

| | Rows |
|---|---|
| All rows | 2,663 |
| Nuclear tests and the two combat uses | 2,431 |
| Hydronuclear and subcritical experiments | 141 |
| Non-nuclear or ambiguous events (chemical blasts, earthquakes) | 90 |
| Unconfirmed (1979 Vela flash) | 1 |
| Chartable (full date, time and position) | 2,357 |
| **Proposed analysis set** | **2,240** |
| ...as distinct charts, counting each salvo once | 1,852 |

The proposed analysis set (`include_default`) contains every nuclear test or combat use that has a full date, time and position and a nuclear yield, and whose time isn't exactly 00:00:00. Everything else stays in the file with a flag, so any choice can be reversed with a filter.

## What the source file had wrong

1. **It holds four separate lists.** Each country's sheet has a main test list, a hydronuclear list and a "non-nuclear and ambiguous events" list. ID numbers restart in each list, which is why ID# isn't unique. The new key, `event_key`, joins country, list and ID (for example `USSR-main-1`).
2. **The text import shifted characters between columns in a few places.** Examples are minus signs on burial depths (522 rows), split shot names, garbled Degelen coordinates (5 rows) and yields with a note letter run into the number (6 rows). Every repair is logged with the original value.
3. **Excel destroyed off-site location codes.** Codes that began with "-", such as the peaceful explosions across the USSR, Hiroshima and Nagasaki, became `#NAME?`. Their latitude and longitude are intact, so only the site label is lost.
4. **The columns after MAG are laid out differently for each country.** The US crater and vent columns hold two sub-fields, and Soviet venting figures sit in the DEVIC column. Those cells are kept as raw text. Only the parts that can be read reliably are parsed: a vented flag, the release in curies, the device class and the crater/collapse flag.

## Things that matter for astrology

- **Time precision.** In the analysis set, 584 times fall exactly on a whole minute. These are likely planned or rounded times. A 1-minute error moves the Ascendant about 0.25°, which is harmless for signs and planets but matters for house cusps and 10° sectors. Use `time_on_round_minute` and `loc_time_code` to test whether any result holds up on the precise-time subset.
- **Salvos.** Several devices fired at the same moment produce one chart. If salvos aren't counted once, through `chart_group`, they inflate any "effect".
- **Arctic sites.** 211 events, at Novaya Zemlya and some peaceful explosions in Siberia, lie above the polar circle, where Placidus and Koch houses don't exist.
- **Generic positions.** 268 events have positions given only to whole degrees (e.g. 50 N, 78 E). Planet positions are unaffected, but houses are approximate.

## Compared with your earlier cleaned file

All 2,129 rows of the earlier file are found in the new data, and they collapse to 1,820 distinct moment-and-place combinations. Of those, 1,720 are in the new analysis set. The other 100 are non-nuclear events, hydronuclear experiments or zero-yield tests. The new set adds 200 French tests, which were absent from the earlier file, plus the 4 new North Korean tests and 7 other events.

## Open points for David

- Check the 16 rows marked priority 1 on the Review sheet. They're all in the analysis set but were repaired or added from outside the source.
- Kvarts-2 (`USSR-main-846`): the preferred yield reads "85" but the official range is 8.5 kt, so it's probably 8.5.
- The North Korean times and positions should be checked against the USGS event pages.
- Joe-1 (`USSR-main-1`) is listed at 00:00:00 with the code "time conversion uncertain", so it's excluded. Its widely published time is about 01:00 UTC, but I didn't change it without a source.
