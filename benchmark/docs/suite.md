# Suite v1

<p class="bp-lead">13 chambers: one warmup, 11 scored puzzles, and one bonus.</p>

`benchmarks/suite_v1.json` defines the core suite. Every chamber has been verified end-to-end in live Portal 2.

## Chambers

| Code | Workshop ID | Chamber | Difficulty | Role |
| --- | --- | --- | --- | --- |
| `c00` | `3750451721` | Dual-Role Laser *(author-original)* | Gate | Warmup (reported separately) |
| `c01` | `885607481` | Reiteration | Easy | Scored (Block A) |
| `c02` | `68466161` | Some Logic Required | Easy | Scored (Block B) |
| `c03` | `68457918` | Gate | Medium | Scored (Block A) |
| `c04` | `129438766` | No Elements 01: Intro | Medium | Scored (Block A) |
| `c05` | `129438874` | No Elements 03: Build | Medium | Scored (Block B) |
| `c06` | `68459208` | Simplified | Medium | Scored (Block B) |
| `c07` | `103109678` | Azorae's Pinpoint | Hard-Tricky | Scored (Block A) |
| `c08` | `1349853768` | Azorae's Stride | Hard-Tricky | Scored (Block B) |
| `c09` | `1860304337` | Paradigm | Hard-Tricky | Scored (Block B) |
| `c10` | `1985844780` | Reliquiae #1 | Hard-Large | Scored (Block A) |
| `c11` | `2004870001` | Reliquiae #4 | Hard-Large | Scored (Block B) |
| `c12` | `2057494469` | Reliquiae #11 | Hard-Tricky | Unscored bonus |

## Suite structure

- **Separate warmup (`c00`):** *Dual-Role Laser* is an original map checking basic Portal 2 mechanics and `bendycode` usage. Keeping it out of the 11-chamber average stops a near-100% sanity check from padding headline numbers.
- **Two balanced blocks (`5 + 6`):** Block A and Block B balance difficulty and split multi-part Workshop series (*No Elements 01/03*, *Azorae's Pinpoint/Stride*, *Reliquiae #1/#4*). Human sessions counterbalance the recommended block order (`AB` vs. `BA`) across volunteers.
- **Hidden titles & map files:** Both AI prompts and Observation Room menus show only codes (`c00`–`c12`) so titles never hint at solutions. Only our own `c00.bsp` is committed to git; third-party Workshop maps are referenced by Workshop ID and SHA-256 hash.
