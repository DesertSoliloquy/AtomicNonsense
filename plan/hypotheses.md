# Hypotheses fixed before testing (step 3b)

David proposed these on 2026-12-18 from claims some astrologers make. They are written down exactly and committed to the repository before any of them is computed, so neither the choices nor the results can be adjusted afterwards. Any later change gets its own dated entry at the end of this file.

All positions are tropical and geocentric, as in `charts.sqlite`. The test set is the 1,852 analysis-set charts, with each salvo counted as one chart. Every hypothesis predicts *more* charts than expected, so every test is one-sided.

## A. Pluto and national birth charts

**Claim:** atomic events happen when transiting Pluto is in conjunction (0°), sextile (60°) or trine (120°) with a nation's natal Sun, Uranus or Neptune.

- Each country's events are tested against its own birth chart: USA events against the USA chart, and so on.
- **Orb:** 2°.
- **Measure:** the share of the country's charts in which Pluto is within orb of any of the three aspects to the natal point.
- **Tests:** 8 countries × 3 natal points = 24, plus a pooled test of all countries for each natal point (3). That makes 27.
- **Birth charts** (date, place and local time; the natal Sun moves 0.5° at most if the time is wrong, and Uranus and Neptune move almost nothing):

| Country | Chart | Date | Place | Time |
|---|---|---|---|---|
| USA | Sibly (Declaration of Independence) | 1776-07-04 | Philadelphia | 17:10 LMT |
| USSR | Treaty of the Union | 1922-12-30 | Moscow | 12:00 (time not certain) |
| UK | Act of Union | 1801-01-01 | London | 00:00 |
| France | Fifth Republic | 1958-10-04 | Paris | 12:00 (time not certain) |
| China | People's Republic proclaimed | 1949-10-01 | Beijing | 15:00 |
| India | Independence | 1947-08-15 | New Delhi | 00:00 |
| Pakistan | Independence | 1947-08-14 | Karachi | 12:00 (time not certain) |
| North Korea | DPRK founded | 1948-09-09 | Pyongyang | 12:00 (time not certain) |

Other candidate charts, such as the USSR's 1917-11-07 revolution chart and France's 1792-09-22 First Republic, are reported separately and don't count toward the result.

**Control (date shift):** Pluto moves about 2° a year, so a chart's time of day can't change its aspects. Instead, each country's whole sequence of test dates is slid along by the same random number of days, wrapping around inside that country's testing window (first test to last test), 10,000 times. That keeps the country's clustering of tests and its time of day, and asks only whether these particular days were special. A window covers part of Pluto's 248-year orbit at most, so this test has little power.

## B. Aspects to 11° Aquarius

**Claim (astrologer Jessica Adams):** 11° Aquarius (311° tropical) is sensitive for nuclear events.

- **Points (17):** Ascendant, Midheaven, Sun, Pluto, Uranus, Neptune, and the asteroids Bombig, Chernoby, Curie, Einstein, Fermi, Fukushima, Hiroshima, Icarus, Oppenheimer, Phaethon and Urania.
- **Aspects:** conjunction 0°, sextile 60°, square 90°, trine 120°, opposition 180°.
- **Orb:** 2° for all points.
- **Measure:** the share of charts in which the point is within orb of any of these aspects to 311°.
- **Tests:** 17.
- **Controls:**
  - *Ascendant and Midheaven:* the main time-shuffle control from step 3. Each chart keeps its date and place and takes hours-after-sunrise from another chart of the same country, setting and decade. 2,000 sets.
  - *All other points:* the date-shift control from A, applied country by country, 10,000 sets.
- **Caveat:** the Sun's longitude is the time of year, so a Sun result can't be told apart from seasonal scheduling of tests.

## C. Gauquelin key sectors

**Claim:** these bodies fall in Gauquelin's key sectors, just past rising or just past culminating, more often than expected.

- **Bodies (15):** Sun, Pluto, Uranus, Neptune, and the 11 asteroids listed in B.
- **Key sectors:** 36, 1, 2 and 3 (just past rising, near the Ascendant), and 9, 10, 11 and 12 (just past culminating, near the Midheaven), counted together. They are also reported separately, but those numbers don't count toward the result.
- **Sector method:** the same as `positions.gauquelin`, which is the Swiss Ephemeris Gauquelin sector from the rising and setting of the body's centre. A chart where the body doesn't rise or set that day doesn't count.
- **Measure:** the share of charts in the key sectors.
- **Tests:** 15.
- **Control:** the main time-shuffle control, 2,000 sets.

## Deciding

There are 27 + 17 + 15 = **59 tests**. Each p-value is one-sided and comes from a normal curve fitted to the control counts (their mean and spread), so it isn't limited by the number of control sets. The share of control sets that match or beat the real count is reported alongside it as a check. The 59 are corrected together with the Holm method at 5%. A hypothesis counts as supported only if a test passes after correction **and** the effect appears in both USA and USSR charts where both countries have enough charts. The national-chart tests are each a single country's, so they are exempt from that rule.
