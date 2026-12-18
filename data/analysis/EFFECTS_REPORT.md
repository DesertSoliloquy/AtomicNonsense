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
