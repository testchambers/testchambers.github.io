"""Declarative bendycode demo specifications for TestChamber documentation.

Every spec runs against an unscored / author-original local smoke map (zero
scored suite_v1 benchmark contamination) through the real ``run_turn()`` sandbox.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# Unscored / author-original smoke maps (verified locally in testchamber/smoke.py).
MAP_DUAL_ROLE = 'workshop/17093866141393312246/1782237070'
MAP_FIZZLER = 'workshop/1008186498344588142/1587302363'
MAP_SURFACE = 'workshop/797611191256573720/1553906433'
MAP_BRIDGE = 'workshop/925933608038984203/1528060246'
MAP_FUNNEL = 'workshop/650003524254855359/1447706644'


@dataclass(frozen=True)
class TurnSpec:
    """One bendycode script turn in a demo."""

    title: str
    code: str
    # Optional console commands executed BEFORE recording this turn (e.g. positioning).
    pre_setup_cmds: tuple[str, ...] = ()
    # Optional post-turn pause ticks inside demo (not shown in code) for clean ending.
    pad_end_ticks: int = 15


@dataclass(frozen=True)
class DemoSpec:
    """Full specification for one recorded docs clip or multi-turn walkthrough."""

    slug: str
    category: str  # 'flagship' | 'primitive' | 'walkthrough'
    title: str
    subtitle: str
    map_name: str
    map_label: str
    obs_mode: str = 'global'
    max_rollbacks: int = 5
    # Optional one-time setup run AFTER start_episode() and BEFORE demo recording starts.
    setup_bendy_code: str = ''
    # Optional group + outcome tag for side-by-side primitive cards.
    pair_group: str = ''
    outcome: str = ''  # 'success' | 'failure' | ''
    turns: tuple[TurnSpec, ...] = field(default_factory=tuple)


DEMO_SPECS: tuple[DemoSpec, ...] = (
    # =========================================================================
    # 1. FLAGSHIP HERO (index.md adaptive player + README flagship GIF)
    # =========================================================================
    DemoSpec(
        slug='flagship_dual_role',
        category='flagship',
        title='Dual-Role Laser Solve',
        subtitle='Observe, recover from ActionError, solve geometry in NumPy while frozen, and execute.',
        map_name=MAP_DUAL_ROLE,
        map_label='Dual-Role Laser (Gate)',
        obs_mode='global',
        turns=(
            TurnSpec(
                title='Turn 1 — Inspect, Catch, Compute & Solve',
                code="""\
bendy.look(0, 0)
bendy.obs_ckpt(label="room_view")

cube = bendy.entities.first(cls="prop_weighted_cube")
btn  = bendy.entities.first(cls="prop_floor_button")
recv = bendy.entities.first(cls="point_laser_target")

try:
    bendy.grab(cube)  # too far (> 96u)
except ActionError as e:
    print(f"caught {e.code}: {e.detail}")

# World stays frozen during NumPy geometry
d = recv.pos - btn.pos
yaw = float(np.degrees(np.arctan2(d[1], d[0])))

bendy.goto(cube.pos, reaim_on_stop=True)
bendy.grab(cube)
bendy.goto(btn.pos)
bendy.place(btn.pos, yaw=yaw)
bendy.wait(20)
bendy.obs_ckpt([btn, recv], frame=True, label="solved")
""",
            ),
        ),
    ),

    # =========================================================================
    # 2. PRIMITIVE SHOWCASE — SIDE-BY-SIDE SUCCESS VS FAILURE PAIRS
    # =========================================================================
    # Pair A: Movement (goto on floor vs NO_ROUTE across toxic goo chasm)
    DemoSpec(
        slug='prim_move_ok',
        category='primitive',
        pair_group='movement',
        outcome='success',
        title='Navigation — Live Floor Routing',
        subtitle='goto() floods walkable floor at 32u resolution and routes cleanly to the ledge.',
        map_name=MAP_BRIDGE,
        map_label='Light Bridge Chamber',
        obs_mode='global',
        turns=(
            TurnSpec(
                title='goto() to reachable ledge',
                code="""\
bridge = bendy.bridges[0]
bendy.goto([448.0, 192.0, 384.0], reaim_on_stop=True)
bendy.look_at(bridge.center)
bendy.obs_ckpt(label="at_ledge")
""",
            ),
        ),
    ),
    DemoSpec(
        slug='prim_move_err',
        category='primitive',
        pair_group='movement',
        outcome='failure',
        title='Navigation — Floating in Funnel (NOT_GROUND)',
        subtitle='Calling goto() while suspended inside an excursion funnel fails fast with ActionError(NOT_GROUND).',
        map_name=MAP_FUNNEL,
        map_label='Excursion Funnel Chamber',
        obs_mode='global',
        setup_bendy_code="""\
bendy.goto([704.0, 960.0, 128.0])
bendy.goto([448.0, 792.0, 128.0])
bendy.look_at([448.0, 704.0, float(bendy.me.eye_pos[2])])
bendy.move("forward", 25, jump=True)
bendy.wait(15)
""",
        turns=(
            TurnSpec(
                title='goto() while floating in funnel',
                code="""\
bendy.wait(25)  # floating inside excursion funnel
print(f"in_funnel={bendy.me.in_funnel} on_ground={bendy.me.on_ground}")
bendy.goto([704.0, 800.0, 128.0])  # fails fast while floating!
""",
                pad_end_ticks=25,
            ),
        ),
    ),

    # Pair B: Manipulation (grab + place on button vs OUT_OF_REACH)
    DemoSpec(
        slug='prim_manip_ok',
        category='primitive',
        pair_group='manipulation',
        outcome='success',
        title='Manipulation — Grab & Seat on Button',
        subtitle='goto(cube.pos) stops inside the 96u grab reach; grab() confirms attachment and place() seats cleanly.',
        map_name=MAP_DUAL_ROLE,
        map_label='Dual-Role Laser',
        obs_mode='global',
        setup_bendy_code='bendy.look(0, 0)',
        turns=(
            TurnSpec(
                title='grab() & place() within reach',
                code="""\
cube = bendy.entities.first(cls="prop_weighted_cube")
btn  = bendy.entities.first(cls="prop_floor_button")

bendy.goto(cube.pos, reaim_on_stop=True)
bendy.grab(cube)
bendy.goto(btn.pos)
bendy.place(btn.pos)
bendy.wait(15)
""",
            ),
        ),
    ),
    DemoSpec(
        slug='prim_manip_err',
        category='primitive',
        pair_group='manipulation',
        outcome='failure',
        title='Manipulation — Out of Reach (OUT_OF_REACH)',
        subtitle='Calling grab() beyond the 96u reach fails immediately in 0 ticks with exact distance diagnostics.',
        map_name=MAP_DUAL_ROLE,
        map_label='Dual-Role Laser',
        obs_mode='global',
        setup_bendy_code='bendy.look(0, 0)',
        turns=(
            TurnSpec(
                title='grab() from across the room',
                code="""\
cube = bendy.entities.first(cls="prop_weighted_cube")
bendy.look_at(cube.pos)
bendy.grab(cube)  # 750u away (> 96u limit)
""",
                pad_end_ticks=25,
            ),
        ),
    ),

    # Pair C: Observation (egocentric look + obs_ckpt + ignore_transparent raycast vs out_of_fov)
    DemoSpec(
        slug='prim_obs_ok',
        category='primitive',
        pair_group='observation',
        outcome='success',
        title='Observation — FOV Raycast & obs_ckpt',
        subtitle='look_at() brings glass into frustum; ignore_transparent=True probes the portalable wall behind it.',
        map_name=MAP_SURFACE,
        map_label='Glass & Grating Surfaces',
        obs_mode='egocentric',
        setup_bendy_code='bendy.goto([192.0, 448.0, 256.0])\nbendy.goto([544.0, 608.0, 256.0])',
        turns=(
            TurnSpec(
                title='look_at() + obs_ckpt() + raycast()',
                code="""\
bendy.look_at([640.0, 608.0, 320.0])
bendy.obs_ckpt(label="glass_wall")

front = bendy.raycast(bendy.me.yaw, bendy.me.pitch)
behind = bendy.raycast(
    bendy.me.yaw, bendy.me.pitch, ignore_transparent=True
)
print(f"front={front.surface} ({front.dist:.0f}u)")
print(f"behind={behind.surface} portalable={behind.portalable}")
""",
                pad_end_ticks=25,
            ),
        ),
    ),
    DemoSpec(
        slug='prim_obs_err',
        category='primitive',
        pair_group='observation',
        outcome='failure',
        title='Observation — Outside Camera Frustum (out_of_fov)',
        subtitle='Raycasts are strictly camera-FOV-gated: probing behind the camera returns out_of_fov=True without leaking geometry.',
        map_name=MAP_SURFACE,
        map_label='Glass & Grating Surfaces',
        obs_mode='egocentric',
        setup_bendy_code='bendy.goto([192.0, 448.0, 256.0])\nbendy.goto([544.0, 608.0, 256.0])\nbendy.look(180.0, 0.0)',
        turns=(
            TurnSpec(
                title='raycast() behind camera FOV',
                code="""\
# Facing yaw=180 deg, probing yaw=0 deg (directly behind)
hit = bendy.raycast(0.0, 0.0)
print(f"hit={hit.hit} out_of_fov={hit.out_of_fov}")
bendy.obs_ckpt(label="facing_away")
""",
                pad_end_ticks=25,
            ),
        ),
    ),

    # Pair D: Portals (clean wall shot vs FIZZLED through emancipation grill)
    DemoSpec(
        slug='prim_portal_ok',
        category='primitive',
        pair_group='portals',
        outcome='success',
        title='Portals — Clean Linked Placement',
        subtitle='shoot() aims directly at any 3D point on a portalable panel and refreshes bendy.portals immediately.',
        map_name=MAP_BRIDGE,
        map_label='Light Bridge Chamber',
        obs_mode='global',
        setup_bendy_code='bendy.goto([448.0, 192.0, 384.0])\nbendy.look_at([896.0, 576.0, 576.0])',
        turns=(
            TurnSpec(
                title='shoot() onto unobstructed panels',
                code="""\
bendy.shoot("blue", [896.0, 576.0, 576.0])
bendy.shoot("orange", [256.0, 0.0, 440.0])
bendy.wait(15)
print(f"linked={bendy.portals.blue.linked}")
""",
            ),
        ),
    ),
    DemoSpec(
        slug='prim_portal_err',
        category='primitive',
        pair_group='portals',
        outcome='failure',
        title='Portals — Blocked by Fizzler (FIZZLED)',
        subtitle='Firing a portal through an active emancipation grill fails with ActionError(FIZZLED).',
        map_name=MAP_FIZZLER,
        map_label='Fizzler Chamber',
        obs_mode='global',
        setup_bendy_code='bendy.goto([1344.0, 256.0, 128.0])',
        turns=(
            TurnSpec(
                title='shoot() through active fizzler',
                code="""\
fiz = bendy.entities.by_name("fiz15-brush")
aim = [fiz.pos[0], fiz.pos[1], bendy.me.eye_pos[2]]
bendy.look_at(aim)

behind = bendy.raycast(
    bendy.me.yaw, bendy.me.pitch, ignore_transparent=True
)
bendy.shoot("blue", behind.pos)  # blocked by fizzler!
""",
                pad_end_ticks=25,
            ),
        ),
    ),

    # =========================================================================
    # 3. COMPLEX LINE-BY-LINE INTERACTIVE WALKTHROUGHS (demos.md)
    # =========================================================================
    # Walkthrough 1: Multi-Turn Egocentric Recon -> TurnReport -> Fizzler Probe & Recovery
    DemoSpec(
        slug='wt_egocentric_recon',
        category='walkthrough',
        title='1. Multi-Turn Egocentric Recon & Error Recovery',
        subtitle='Turn 1 scans an unseen room in egocentric mode and ships 4 Set-of-Mark frames into Turn 2, which probes an active fizzler, catches FIZZLED, and adapts.',
        map_name=MAP_FIZZLER,
        map_label='Fizzler Chamber (egocentric)',
        obs_mode='egocentric',
        setup_bendy_code='bendy.goto([1344.0, 160.0, 128.0])',
        turns=(
            TurnSpec(
                title='Turn 1 — Egocentric 360° Scan',
                code="""\
# In egocentric mode, entities & panels appear only once seen
for yaw in (0, 90, 180, -90):
    bendy.look(yaw, -5)
    bendy.obs_ckpt(label=f"scan_{yaw}")

print(f"discovered {len(bendy.entities)} entities, {len(bendy.panels)} panels")
""",
                pad_end_ticks=10,
            ),
            TurnSpec(
                title='Turn 2 — Probe Fizzler, Catch FIZZLED & Adapt',
                code="""\
fiz = bendy.entities.first(cls="trigger_portal_cleanser")
bendy.goto([1344.0, 256.0, 128.0])
bendy.look_at([fiz.pos[0], fiz.pos[1], bendy.me.eye_pos[2]])

front = bendy.raycast(bendy.me.yaw, bendy.me.pitch)
behind = bendy.raycast(bendy.me.yaw, bendy.me.pitch, ignore_transparent=True)
print(f"raycast: {front.surface}@{front.dist:.0f}u -> {behind.surface}@{behind.dist:.0f}u")

try:
    bendy.shoot("blue", behind.pos)
except ActionError as e:
    print(f"caught {e.code} — aiming at unobstructed wall panel")

near = [p for p in bendy.panels.where(kind="wall") if p.center[1] < fiz.pos[1]]
wall = min(near, key=lambda p: float(p.center[1]))
for u in (0.2, 0.8):
    pt = wall.uv(u, 0.5)
    bendy.look_at(pt)
    if bendy.raycast(bendy.me.yaw, bendy.me.pitch).portalable:
        bendy.shoot("blue", pt)
        break
bendy.obs_ckpt(["portals"], frame=True, label="blue_placed")
""",
                pad_end_ticks=20,
            ),
        ),
    ),

    # Walkthrough 2: NumPy 3D Laser Geometry (Dual-Role Laser Solve)
    DemoSpec(
        slug='wt_laser_geometry',
        category='walkthrough',
        title='2. NumPy 3D Geometry: Dual-Role Laser Alignment',
        subtitle='Finds which floor button lies on the active laser axis and computes the exact redirect yaw in NumPy while Portal 2 stays completely frozen (0 ticks).',
        map_name=MAP_DUAL_ROLE,
        map_label='Dual-Role Laser (Gate)',
        obs_mode='global',
        turns=(
            TurnSpec(
                title='Turn 1 — Frozen-World NumPy Solve & Execute',
                code="""\
bendy.look(0, 0)
bendy.obs_ckpt(label="initial_chamber")

cube = bendy.entities.first(cls="prop_weighted_cube", cube_type="reflective")
btn  = bendy.entities.first(cls="prop_floor_button")
recv = bendy.entities.first(cls="point_laser_target")
beam = bendy.beams[0]

# Check 2D perpendicular offset from button to laser beam (0 ticks!)
rel_xy = btn.pos[:2] - beam.origin[:2]
fwd_xy = beam.forward[:2] / np.linalg.norm(beam.forward[:2])
perp_err = float(np.linalg.norm(rel_xy - np.dot(rel_xy, fwd_xy) * fwd_xy))

# Exact horizontal redirect yaw from button to laser receiver (0 ticks!)
d = recv.pos - btn.pos
yaw_deg = float(np.degrees(np.arctan2(d[1], d[0])))
print(f"btn perp_err={perp_err:.1f}u (<=24u hits), redirect yaw={yaw_deg:.1f} deg")

# Execute physical pickup + oriented placement in one turn
bendy.goto(cube.pos, reaim_on_stop=True)
bendy.grab(cube)
bendy.goto(btn.pos)
bendy.place(btn.pos, yaw=yaw_deg)
bendy.wait(20)
bendy.obs_ckpt([btn, recv], frame=True, label="dual_role_solved")
""",
                pad_end_ticks=20,
            ),
        ),
    ),

    # Walkthrough 3: Hard Light Bridges & Portal Projection
    DemoSpec(
        slug='wt_light_bridge',
        category='walkthrough',
        title='3. Portal-Projected Hard Light Bridge Over Goo',
        subtitle='Probes a primary light bridge, redirects it across a goo chasm via linked portals, queries the live orange-emitted bridge segment, and walks onto b.uv(0.5, 0.5).',
        map_name=MAP_BRIDGE,
        map_label='Light Bridge Chamber',
        obs_mode='global',
        turns=(
            TurnSpec(
                title='Turn 1 — Redirect Bridge & Cross Goo Chasm',
                code="""\
b0 = bendy.bridges[0]
bendy.goto([448.0, 192.0, 384.0], reaim_on_stop=True)
bendy.look_at(b0.center)

hit = bendy.raycast(bendy.me.yaw, bendy.me.pitch)
print(f"primary bridge: surface={hit.surface} kind={b0.kind}")

# Catch the primary bridge with blue and project it out orange
bendy.shoot("blue", [896.0, 576.0, 576.0])
bendy.shoot("orange", [256.0, 0.0, 440.0])
bendy.wait(15)

# Query live portal-emitted bridge provenance (source='orange')
b1 = [b for b in bendy.bridges if b.source == "orange"][0]
print(f"projected bridge center={np.round(b1.center, 1).tolist()}")

mount = [b1.center[0], 256.0, b1.center[2]]
bendy.goto(mount)
bendy.goto(b1.uv(0.5, 0.5))
bendy.obs_ckpt(["bridges", "portals"], frame=True, label="over_goo")
""",
                pad_end_ticks=20,
            ),
        ),
    ),

    # Walkthrough 4: Atomic Savestate + Automatic DIED_ROLLBACK + Recovery
    DemoSpec(
        slug='wt_rollback_recovery',
        category='walkthrough',
        title='4. Atomic Savestates & Automatic DIED_ROLLBACK',
        subtitle='Saves a .p2sav checkpoint on the ledge, steps into toxic goo triggering automatic DIED_ROLLBACK with monotonic Ledger accounting, then recovers cleanly in Turn 2.',
        map_name=MAP_BRIDGE,
        map_label='Light Bridge Chamber (Rollbacks)',
        obs_mode='global',
        max_rollbacks=5,
        setup_bendy_code='bendy.goto([448.0, 192.0, 384.0])',
        turns=(
            TurnSpec(
                title='Turn 1 — Save Checkpoint & Fatal Goo Step',
                code="""\
bendy.save("ledge_ckpt")
bendy.look(90.0, 20.0)
bendy.obs_ckpt(label="before_fall")

# Reckless step off the ledge into toxic goo -> triggers DIED_ROLLBACK
bendy.move("forward", 140)
bendy.wait(180)
""",
                pad_end_ticks=5,
            ),
            TurnSpec(
                title='Turn 2 — Restored on Ledge, Safe Portal Bridge',
                code="""\
# Auto-restored to 'ledge_ckpt'; Ledger keeps rollbacks=1/5 & monotonic ticks
print(f"restored health={bendy.me.health} rollbacks={bendy.ledger.rollbacks_used}/{bendy.ledger.max_rollbacks}")
bendy.shoot("blue", [896.0, 576.0, 576.0])
bendy.shoot("orange", [256.0, 0.0, 440.0])
bendy.wait(15)

b1 = [b for b in bendy.bridges if b.source == "orange"][0]
bendy.goto([b1.center[0], 256.0, b1.center[2]])
bendy.goto(b1.uv(0.5, 0.5))
bendy.obs_ckpt(label="safe_crossing")
""",
                pad_end_ticks=20,
            ),
        ),
    ),
)

SPECS_BY_SLUG: dict[str, DemoSpec] = {s.slug: s for s in DEMO_SPECS}
