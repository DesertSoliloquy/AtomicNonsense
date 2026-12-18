# Step 3: Is there an astrological effect?

**Short answer: no effect turned up that looks like astrology.** Every "significant" result can be explained by when and where people chose to set off the bombs. The results that survive the strictest control come almost entirely from Soviet charts and don't appear in American ones. They also sit on bodies that barely move across the sky, so they record the Soviets' firing schedule rather than anything about those bodies. The method is not blind, though. When a fake effect was planted in the data it was found once it reached about 56 extra charts (3% of the total).

Code: `code/test_effects.py` (analysis) and `code/plot_effects.py` (figures). Results: `results.sqlite` in this folder, with a CSV copy of each table. Every random draw comes from seed 1945, so a rerun gives the same numbers.

## The data

The analysis uses the 1,852 charts in the analysis set (`charts.in_default = 1`), with each salvo counted as one chart. For every chart, the test looks at the house each body falls in under all five house systems, its 10° sector, the Gauquelin sector of the Sun through Pluto, and the sign of every point that moves through the signs within a day. That gives about 14,900 "placements" in all, such as "Mars in Placidus house 10" or "Pholus in sector 28".

A few points were left out because their answer is fixed by definition. These are the Ascendant's house, the Descendant, the Imum Coeli and the South Node, which are mirrors of other points, the Midheaven in the quadrant house systems, and the equal-house and sector positions of Parts that are counted from the Ascendant.

## Controls: what "expected" means

A placement counts as an effect only if it turns up more often than it would have anyway. "Anyway" is the hard part. Each control chart keeps its event's real date and place and changes only the time of day, by borrowing the time of another real event. That was Gauquelin's method. Each control was run 1,000 times, and each placement's real count was compared with the spread of its 1,000 control counts. The false-discovery correction (Benjamini–Hochberg, q < 0.05) then allows for the roughly 14,900 tests.

Three versions of the swap were tried. The difference between them turned out to be the main finding.

| Control | What is swapped | Placements passing (q < 0.05) | p < 0.05 (chance alone: ~744) |
|---|---|---|---|
| Clock time, all charts | local clock time, across all 1,852 charts | **2,529** | 4,062 |
| Sunrise, all charts | hours after local sunrise, across all charts | **87** | 1,803 |
| Sunrise, matched (main) | hours after sunrise, only within the same country, setting (atmospheric or underground) and decade | **37** | 1,461 |

![hits by control](figures/1_hits_by_control.png)

The clock-time swap was the plan we agreed on, and it fails badly. It "finds" 2,529 effects, because the test sites didn't schedule by the clock in the same way. Dawn at Nevada in June and dawn at Semipalatinsk in December fall at very different clock times. A test that gets the time of day wrong produces effects by the thousand. Your doubt about random controls was right, and this table puts a number on it.

Matching on hours after sunrise removes most of the false effects, and matching within country, setting and decade removes more. Each step that makes the control more like the real schedule shrinks the "effect", which is what a scheduling artifact does. A real effect would stay put.

![Sun sectors](figures/2_sun_sectors.png)

The Sun shows this most clearly. It sits in sectors 1 to 5, just above the Ascendant, in most charts because of the morning tests. The clock-time control (left) gets that shape wrong, while the sunrise-matched control (right) follows it closely.

## The 37 placements that survive the main control

These are in `replication.csv` and in the `scan_cells` table (`control = 'sunrise_matched'`). Four things count against them being astrology:

1. **Most come from the Soviet charts.** For each one, the USA charts and the USSR charts were tested separately. 22 of the 37 are strong in the Soviet charts and absent in the American ones (four of these are Midheaven sectors that American latitudes can't reach). Pholus in sector 28 is an example: z = 6.0 in USSR charts and 1.2 in USA charts. An astrological influence shouldn't care which government lit the fuse. Five show up only in American charts, and ten appear in both, mostly at modest strength (USA z between 2.2 and 3.3).
2. **They sit on bodies that barely move.** Quaoar, Varuna, Sedna, Ixion, Typhon, Nessus and Pholus all crawl through the same part of the zodiac for decades. Their house in a chart is therefore set almost entirely by the hour of the test, so they behave as stand-ins for the Soviet firing time. The same signal appears again and again across neighbouring bodies: Quaoar, Varuna, Ixion and Typhon all show it in whole-sign houses 6 to 8 and 12.
3. **Test series are clustered.** A series fired at the same hour on consecutive days puts the same slow bodies in the same houses each time. The shuffle breaks that clustering, so real data look more "lumpy" than the controls. This is also why the p-value chart below leans to the left even under the best control.
4. **The top result is the Sun in house 11** (Placidus, z = 5.9), with USSR z = 8.1 and USA z = 0.0. That is the Soviet habit of firing later in the morning than sunrise alone would predict. It's a timetable, not astrology.

![p-values](figures/3_pvalues_main.png)

Tested one body and house system at a time (`scan_bodies`), the main control gives 61 of 975 combinations with q < 0.05. They are the same Soviet slow-body and Sun-in-the-morning patterns.

## Gauquelin's key sectors

Gauquelin's claim was that a planet falls in the "key sectors" more often than chance. These are the sectors just after rising (36, 1, 2, 3) and just after culmination (9, 10, 11, 12). Against the main control:

| Planet | Real | Control average | z |
|---|---|---|---|
| Sun | 860 | 873 | −1.0 |
| Moon | 392 | 393 | −0.1 |
| **Mars** | **550** | **543** | **0.4** |
| Jupiter | 434 | 445 | −0.7 |
| Saturn | 418 | 414 | 0.3 |
| Uranus | 407 | 362 | 3.1 |
| Pluto | 385 | 374 | 0.8 |

There's no Mars effect for atom bombs. Uranus stands out, but it is the same story as above: USSR z = 3.9, USA z = 1.1, and other countries z = 0.0.

## The Moon

The Moon moves too far in a day for a same-day swap to test its sign, so it has a control of its own. Each chart keeps its clock time and place, and its date moves 1 to 15 days either way, 1,000 times. None of the 32 Moon placements (12 tropical signs, 12 sidereal signs and 8 phases) passes the correction, and the smallest p-value is 0.039. With 32 tests, about 1.6 would land below 0.05 by chance, and 3 did.

## Comparisons within the events

These compare two groups of real charts directly, with no control charts. The p-values come from shuffling the group labels 5,000 times. The same placements are used, except the sign tests are limited to fast points (Sun, Moon, Mercury, Venus, Mars, Midheaven, Vertex and the Parts). There were 873 tests per comparison.

| Comparison | Charts | q < 0.05 | p < 0.05 (chance: ~44) |
|---|---|---|---|
| High vs low yield (top vs bottom quarter), USA underground | 312 | **0** | 31 |
| High vs low yield, USSR underground | 160 | 71 | 207 |
| USA vs USSR | 1,555 | 613 | 633 |
| Atmospheric vs underground | 1,836 | 673 | 688 |

![group comparisons](figures/5_group_comparisons.png)

- **Yield, USA underground:** nothing. Big American bombs and small ones have the same charts.
- **Yield, USSR underground:** most low-yield Soviet tests were in the Degelen Mountain tunnels, while the high-yield ones were spread across Balapan, Degelen and Novaya Zemlya. Different sites ran different schedules, so they had different Ascendants. The 71 "hits" are one effect, the Ascendant's sign, repeated across every body whose whole-sign house depends on it.
- **USA vs USSR, and atmospheric vs underground:** hundreds of differences, as expected. The two countries kept different hours, and atmospheric testing ended in 1963 for the USA and USSR, so the two settings belong to different decades. These comparisons show that the tests do pick up real differences when there are some to find. Here those differences are human ones.

There was no "fizzle" comparison. The data has no flag for failed shots, and most events under 0.1 kt were deliberate safety experiments, not failures.

## Would it find a real effect? A planted test

To check the method's sensitivity, a fake effect was planted. Some charts had their time moved to the nearest moment on the same day that puts Mars in Placidus house 10, and then the whole scan was rerun against the main control (200 control sets each).

| Charts moved | Share | z for Mars in house 10 | Found after correction? |
|---|---|---|---|
| 19 | 1% | 1.7 | no |
| 37 | 2% | 3.2 | no |
| 56 | 3% | 5.0 | **yes** (q = 0.002) |
| 93 | 5% | 7.7 | **yes** (q < 0.0001) |

![planted effect](figures/4_planted_effect.png)

Mars is in house 10 in about 13% of charts anyway. An effect that pushes that to about 16% would have been caught, even among 14,900 tests. A smaller effect could hide in this data set, but it would be too small to matter to anyone casting a chart.

## Caveats

- **Signs of slow bodies weren't tested against controls.** A same-day swap can't move them. Pluto in Libra and similar results can't be separated from "the Cold War happened then".
- **The main control is still not a perfect match** for the Soviet schedule, as the left-leaning p-value chart shows. A stricter version could swap times only within a test series, but then a series fired at the same hour every day would leave the control nothing to swap.
- **No hypotheses were named in advance.** Everything here is an open scan. When you choose your own hypotheses, they can be tested against these same controls. They should be fixed before you look at `scan_cells`.
- **National charts**, such as the USA's Sibly chart, are a later add-on.

## Tables in `results.sqlite`

| Table | One row per |
|---|---|
| `scan_cells` | control × feature × body × cell: observed, control mean and sd, z, p, empirical p, q |
| `scan_bodies` | control × feature × body: whole-distribution test |
| `replication` | main-control placement, with z and p for USA and USSR charts separately |
| `moon_cells` | Moon sign and phase against the date-shift control |
| `group_tests` | comparison × feature × body: chi-square, permutation p, q |
| `planted_effect` | planted share: charts moved, z, q, detected |
| `chart_groups` | chart: country, setting, total yield (used for the comparisons) |

To see the main control's strongest results:

```sql
SELECT feature, body, cell, observed, ROUND(control_mean, 1) AS expected, ROUND(z, 2) AS z, q
FROM scan_cells WHERE control = 'sunrise_matched' ORDER BY p LIMIT 20;
```

---

# Step 3b: David's hypotheses

The three hypotheses, with their orbs, sectors, national charts and pass rule, were written down and committed (`plan/hypotheses.md`, commit `1273c2d`) before any of them was computed. Code: `code/test_hypotheses.py`. Results: `hypotheses.csv` and the `hypotheses` table in `results.sqlite`. There are 59 tests, corrected together with the Holm method.

**Result: 3 of the 59 tests pass the correction, all in hypothesis C (Gauquelin key sectors), and one of them, Urania, also meets the both-countries rule. It meets that rule by the narrowest possible margin.** Hypotheses A and B found nothing.

## A. Pluto aspects to national charts: nothing

None of the 27 tests comes close. The smallest p-values are India (2 of 3 charts, p = 0.012) and North Korea (3 of 6, p = 0.020), and with only 3 or 6 charts those mean nothing. The USA's Sibly chart gives z = 1.1 for natal Sun, −0.7 for Uranus and 1.1 for Neptune. The USSR's 1922 chart gives z = 0.5, 0.2 and 1.3. The alternative charts (USSR 1917, France 1792) don't change the picture.

## B. Aspects to 11° Aquarius: nothing

All 17 points fall within about one standard deviation of their controls (largest z = 1.8, for Icarus). The Ascendant and Midheaven are in aspect to 11° Aquarius in 9.8% and 9.2% of charts, against 9.2% and 8.7% expected.

## C. Gauquelin key sectors: three pass the correction

| Body | Real | Expected | z | Holm p | USA z (p) | USSR z (p) |
|---|---|---|---|---|---|---|
| Urania | 558 | 494 | 4.06 | 0.001 | 1.65 (0.04998) | 4.57 (0.000002) |
| Neptune | 383 | 335 | 3.52 | 0.013 | 0.90 (0.19) | 3.94 (0.00004) |
| Uranus | 407 | 362 | 3.14 | 0.049 | 1.12 (0.13) | 4.04 (0.00003) |

The other 12 bodies, including Pluto, Bombig, Oppenheimer and Hiroshima, don't pass.

The fixed rule also required the effect to show up in both USA and USSR charts, which I read as p < 0.05 in each.

- **Neptune and Uranus fail that rule.** They are Soviet-only, like the step 3 scan results.
- **Urania passes it.** Its USA p-value is 0.04998, which is 0.00002 under the line.

### How seriously to take Urania

**For it:**
- The test was fixed in advance, it passed the correction for 59 tests, and it met the pass rule.
- It isn't one test series. The excess (about 64 charts) is spread over many US and Soviet series, and no single series adds more than about 8.
- It isn't the control's known weakness for slow-moving bodies. I ran the same key-sector test on the 110 bodies that rise and set but that no hypothesis names: the other 54 asteroids, the Moon, Mercury to Saturn, and the 50 fixed stars. None reached z = 2.6 (`hypotheses_calibration.csv`; this check was added after seeing the results). Their z-scores have a spread of 1.11 rather than 1. Dividing by 1.11 still leaves Urania passing (z = 3.66, Holm p ≈ 0.007) and Neptune just passing (z = 3.17, Holm p ≈ 0.04).

**Against it:**
- The USA half of the rule passed with nothing to spare. One chart fewer and it would have failed.
- The effect is small: Urania is in a key sector in 30.1% of charts against 26.7% expected.
- In the USA charts, all of it is in the rising sectors (z = 3.4). In the culminating sectors the USA shows a deficit (z = −1.3). An astrological claim about "near the Ascendant and Midheaven" ought to show in both zones.
- It comes almost entirely from 1958 to 1976, with nothing in the 1980s or 1990s.
- Gauquelin's own results also passed tests of this kind, and the Mars effect still faded in later independent samples.

**Verdict:** by the letter of the rule fixed in advance, Urania in Gauquelin's key sectors counts as supported. It's a small, narrow result that needs an independent sample before anyone should believe it, and every nuclear test there is has already been used. Pluto aspects to national charts and 11° Aquarius found nothing.

### Why Urania's excess stops after 1976 (follow-up)

| Charts | Count | Real | Expected | z |
|---|---|---|---|---|
| USA 1945–1962 | 290 | 76 | 75.3 | 0.1 |
| USA 1963–1976 | 478 | 145 | 129.3 | 1.9 |
| USA 1977–1992 | 225 | 61 | 58.1 | 0.5 |
| USSR 1949–1962 | 98 | 50 | 29.1 | 5.2 |
| USSR 1963–1976 | 218 | 75 | 54.7 | 3.7 |
| USSR 1977–1990 | 246 | 59 | 59.2 | 0.0 |

The excess is mostly Soviet and stops in both countries at the same time. Two human changes fall at that point:

- The Threshold Test Ban Treaty's 150-kiloton limit, which both countries observed from 31 March 1976.
- A change in Soviet timing. The median Soviet test moved from 4.0 to 2.7 hours after sunrise, close to the American median of 2.6. The American median before 1977 was 1.5.

Urania's own motion didn't change. It is a main-belt asteroid on a 3.65-year orbit that repeats the same way throughout.
