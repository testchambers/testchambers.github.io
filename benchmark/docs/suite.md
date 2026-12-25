# Suite v1

<p class="bp-lead" markdown="1">$13$ curated chambers calibrated to human perception of difficulty: $1$ warmup gate, $11$ scored puzzles, and $1$ unscored bonus.</p>

While the [TestChamber](https://testchambers.github.io/TestChamber/) harness lets you evaluate agents on **any set of Portal 2 maps** with your own metrics, `benchmarks/suite_v1.json` defines our **v1 reference suite**. It is curated by [@ashutoshbsathe](https://github.com/ashutoshbsathe) according to human perception of difficulty to serve as a shared common ground for **human studies** and **AI agent testing**. It tests whether the harness is expressive enough for real, difficult puzzles while enabling a direct comparison against human players across difficulty tiers.

Every chamber in Suite v1 has been verified end-to-end in live Portal 2.

## Chambers

| Code | Chamber | Difficulty | Role |
| --- | --- | --- | --- |
| c00 | [Dual-Role Laser](https://steamcommunity.com/sharedfiles/filedetails/?id=3750451721) *(author-original)* | Gate | Warmup (reported separately) |
| c01 | [Reiteration](https://steamcommunity.com/sharedfiles/filedetails/?id=885607481) | Easy | Scored (Block A) |
| c02 | [Some Logic Required](https://steamcommunity.com/sharedfiles/filedetails/?id=68466161) | Easy | Scored (Block B) |
| c03 | [Gate](https://steamcommunity.com/sharedfiles/filedetails/?id=68457918) | Medium | Scored (Block A) |
| c04 | [No Elements 01: Intro](https://steamcommunity.com/sharedfiles/filedetails/?id=129438766) | Medium | Scored (Block A) |
| c05 | [No Elements 03: Build](https://steamcommunity.com/sharedfiles/filedetails/?id=129438874) | Medium | Scored (Block B) |
| c06 | [Simplified](https://steamcommunity.com/sharedfiles/filedetails/?id=68459208) | Medium | Scored (Block B) |
| c07 | [Azorae's Pinpoint](https://steamcommunity.com/sharedfiles/filedetails/?id=103109678) | Hard-Tricky | Scored (Block A) |
| c08 | [Azorae's Stride](https://steamcommunity.com/sharedfiles/filedetails/?id=1349853768) | Hard-Tricky | Scored (Block B) |
| c09 | [Paradigm](https://steamcommunity.com/sharedfiles/filedetails/?id=1860304337) | Hard-Tricky | Scored (Block B) |
| c10 | [Reliquiae #1](https://steamcommunity.com/sharedfiles/filedetails/?id=1985844780) | Hard-Large | Scored (Block A) |
| c11 | [Reliquiae #4](https://steamcommunity.com/sharedfiles/filedetails/?id=2004870001) | Hard-Large | Scored (Block B) |
| c12 | [Reliquiae #11](https://steamcommunity.com/sharedfiles/filedetails/?id=2057494469) | Hard-Tricky | Unscored bonus |

## Suite structure

- **Human-calibrated difficulty tiers:** The $11$ scored chambers span $2$ Easy, $4$ Medium, $3$ Hard-Tricky, and $2$ Hard-Large multi-subchamber puzzles, selected according to human perception of difficulty so results stratify cleanly without ceiling saturation.
- **Separate warmup (c00):** *Dual-Role Laser* is an author-original map checking basic Portal 2 mechanics and `bendycode` usage. Keeping it out of the $11$-chamber average stops a near-$100\%$ sanity check from padding headline numbers.
- **Unscored bonus (c12):** *Reliquiae #11* is a super compact three-axis laser alignment challenge with custom visuals, reported separately from the $11$-chamber headline total.
- **Two balanced blocks ($5 + 6$):** Block A and Block B balance difficulty and split multi-part Workshop series (*No Elements 01/03*, *Azorae's Pinpoint/Stride*, *Reliquiae #1/#4*). Ongoing human sessions in [Observation Room](https://testchambers.github.io/ObservationRoom/) counterbalance the recommended block order (`AB` vs. `BA`) across volunteers.
- **Hidden titles & map files:** Both AI prompts and Observation Room menus show only codes (c00–c12) so titles never hint at solutions. Only our own `c00.bsp` is committed to git; third-party Workshop maps are referenced by Steam Workshop link and SHA-256 hash.
