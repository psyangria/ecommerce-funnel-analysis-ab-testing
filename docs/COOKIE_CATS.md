# Supplement: reading a real A/B test (Cookie Cats)

The store data has no experiment, so this uses one from a mobile game to show how I read a real result. Nothing here applies to the store.

**Question:** did moving the game's first gate from level 30 to level 40 change how many players return?

**Main result.** All 90,189 players, compared in the group they were assigned to:

| | Gate at 30 | Gate at 40 | Difference | 95% CI | p |
|---|---:|---:|---:|---:|---:|
| Players | 44,700 | 45,489 | | | |
| **7-day retention** (primary) | 19.02% | 18.20% | −0.82 points | −1.33 to −0.31 | 0.0016 |
| 1-day retention (secondary) | 44.82% | 44.23% | −0.59 points | −1.24 to +0.06 | 0.07 |

The 7-day result holds after correcting for two outcomes (p = 0.003).

**Does it matter in practice?** It is a 4.3% relative drop, or about 8 fewer returning players per 1,000 installs (between 3 and 13).

**Can the test be trusted?**

- The split is slightly uneven (p = 0.009). That is a warning, though many teams only stop a test below 0.001.
- The groups differed in early play, before either gate could matter. For example, 41.2% against 40.3% played at least 25 rounds (p = 0.005). This suggests that part of the gap may come from the groups and not the gate.

**Decision:** keep the gate at level 30. The main result favours it, and no check suggests that level 40 is better. Because of the two warnings, rerun the test before relying on the exact size of the effect.

![Difference in retention, with 95% intervals](img/cookie_cats.png)

## Method notes

- **Primary outcome:** 7-day retention, for all players in their assigned group. The original test plan isn't public, so this is my choice. It is the outcome further from the install, and closer to long-term use.
- **What the test could detect:** about 0.73 points in 7-day retention, with 80% power.
- **Uneven split:** if the 789 "missing" level-30 players existed and fewer than 0.8% of them would have returned, the result would no longer be significant. That is an extreme case.
- **Early play:** the comparisons at 1, 5, 10, 15, 20 and 25 rounds overlap heavily. They are one piece of evidence, not six.
- **Players who reached 30 rounds:** retention is 43.9% against 43.0% (−0.87 points, 95% CI −1.94 to +0.19). This group is chosen by behaviour *after* assignment, so it is **not** a causal estimate and isn't used for the decision. As a consistency check: if only these players could be affected, their gap would need to be about −2.2 points to produce the full result. That is outside the interval, which fits with the groups having differed from the start.
