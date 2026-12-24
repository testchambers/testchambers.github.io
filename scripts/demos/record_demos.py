"""Record curated bendycode demos, render 720p videos via Portal 2, and export web assets.

Pipeline (Option A — zero C++ changes):
  1. Boot one Portal 2 harness instance and run each DemoSpec via ``run_turn()``.
  2. Instrument ``Bendy`` + ``sys.settrace`` on ``<bendycode>`` to capture exact
     line-to-tick timelines, stdout deltas, ActionErrors, obs_ckpt frames, and
     verbatim ``TurnReport`` next-turn inputs.
  3. Record one clean Source ``.dem`` segment per turn (flushing ``stop`` before
     collection so demo headers/footers write cleanly).
  4. Render every ``.dem`` segment offline in Portal 2 at 1280x720 @ 60Hz via
     ``startmovie``, save a high-res 720p 60fps master in ``runs/demo_masters/``
     (gitignored), and write compressed fast-seek 720p 30fps MP4 + WebP frames +
     ``timeline.json`` into ``../testchambers.github.io/assets/demos/<slug>/``.

Usage:
    uv run python scripts/demos/record_demos.py
    uv run python scripts/demos/record_demos.py --only flagship_dual_role
    uv run python scripts/demos/record_demos.py --render-only --only wt_laser_geometry
"""

from __future__ import annotations

import argparse
import inspect
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from PIL import Image

HUB_ROOT = Path(__file__).resolve().parents[2]
TESTCHAMBER_ROOT = HUB_ROOT.parent / 'TestChamber'
for _p in (str(HUB_ROOT), str(TESTCHAMBER_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from game_launcher import DEFAULT_GAME_ARGS, GameInstance
from p2harness import harness_pb2
from testchamber.bendy import Bendy
from testchamber.runner import _BENDYCODE_FILENAME, TurnReport, run_turn
from testchamber.session import collect_demos, open_harness_session, portal2_game_dir

from scripts.demos.specs import DEMO_SPECS, SPECS_BY_SLUG, DemoSpec

MASTERS_ROOT = HUB_ROOT / '.demo_masters'
WEB_DEMOS_ROOT = HUB_ROOT / 'assets' / 'demos'

RENDER_WIDTH = 1280
RENDER_HEIGHT = 720
RENDER_FPS = 60
WEB_FPS = 30
WEB_CRF = 23
MASTER_CRF = 16
REWIND_TRANSITION_FRAMES = 18  # 0.3s visual rewind flash between DIED_ROLLBACK turns

_INSTRUMENTED_METHODS = (
    'goto',
    'move',
    'look',
    'look_at',
    'wait',
    'use',
    'press',
    'grab',
    'place',
    'orient',
    'shoot',
    'traverse',
    'obs_ckpt',
    'raycast',
    'save',
    'load',
)


def _caller_bendycode_line() -> int | None:
    frame = inspect.currentframe()
    try:
        while frame is not None:
            if frame.f_code.co_filename == _BENDYCODE_FILENAME:
                return frame.f_lineno
            frame = frame.f_back
        return None
    finally:
        del frame


def _encode_webp(png_bytes: bytes, quality: int = 88) -> bytes:
    with Image.open(io.BytesIO(png_bytes)) as img:
        buf = io.BytesIO()
        img.save(buf, format='WEBP', quality=quality, method=4)
        return buf.getvalue()


def _read_demo_header(dem_path: Path) -> dict[str, Any]:
    data = dem_path.read_bytes()[:1072]
    if len(data) < 1072:
        return {'ticks': 0, 'frames': 0, 'time_s': 0.0, 'map': ''}
    map_name = data[536:796].split(b'\x00', 1)[0].decode('utf-8', errors='replace')
    time_s, ticks, frames, _signon = struct.unpack('<fiii', data[1056:1072])
    return {'ticks': ticks, 'frames': frames, 'time_s': round(time_s, 3), 'map': map_name}


def _instrument_bendy(bendy: Bendy) -> tuple[list[dict[str, Any]], Any]:
    """Attach line-accurate call hooks to Bendy, returning (events_list, restore_fn)."""
    events: list[dict[str, Any]] = []
    originals: dict[str, Any] = {}

    for name in _INSTRUMENTED_METHODS:
        orig = getattr(bendy, name)
        originals[name] = orig

        def _make_wrapper(mname: str, fn: Any):
            def wrapped(*args: Any, **kwargs: Any) -> Any:
                lineno = _caller_bendycode_line()
                if lineno is None:
                    # Setup/internal call outside <bendycode> — do not clutter timeline.
                    return fn(*args, **kwargs)
                t0 = int(bendy.tick)
                trace_before = len(bendy.turn_trace)
                ckpts_before = len(bendy.turn_ckpts)
                try:
                    res = fn(*args, **kwargs)
                    t1 = int(bendy.tick)
                    rec = (
                        bendy.turn_trace[-1]
                        if len(bendy.turn_trace) > trace_before
                        else None
                    )
                    ckpt_idx: int | None = None
                    ckpt_label = ''
                    ckpt_text = ''
                    if mname == 'obs_ckpt' and len(bendy.turn_ckpts) > ckpts_before:
                        ckpt_idx = len(bendy.turn_ckpts) - 1
                        c = bendy.turn_ckpts[-1]
                        ckpt_label = c.label
                        ckpt_text = c.text
                    detail = rec.detail if rec else ''
                    if mname == 'raycast' and res is not None:
                        if getattr(res, 'out_of_fov', False):
                            detail = 'out_of_fov=True'
                        else:
                            detail = (
                                f'surface={res.surface} dist={res.dist:.0f}u '
                                f'portalable={res.portalable}'
                            )
                    events.append(
                        {
                            'line': lineno,
                            'kind': _classify_event(mname, ok=True, res=res),
                            'method': mname,
                            'args': rec.args if rec else _brief_args(args, kwargs),
                            'tick_start': t0,
                            'tick_end': t1,
                            'ticks_reported': int(rec.ticks) if rec else max(0, t1 - t0),
                            'ok': True,
                            'code': rec.code if rec else 'OK',
                            'detail': detail,
                            'ckpt_idx': ckpt_idx,
                            'ckpt_label': ckpt_label,
                            'ckpt_text': ckpt_text,
                        }
                    )
                    return res
                except BaseException as exc:
                    t1 = int(bendy.tick)
                    stop_reason = getattr(exc, 'stop_reason', '')
                    code = stop_reason or getattr(exc, 'code', type(exc).__name__)
                    detail = getattr(exc, 'detail', str(exc))
                    kind = 'rollback' if stop_reason == 'DIED_ROLLBACK' else 'error'
                    events.append(
                        {
                            'line': lineno,
                            'kind': kind,
                            'method': mname,
                            'args': _brief_args(args, kwargs),
                            'tick_start': t0,
                            'tick_end': t1,
                            'ticks_reported': max(0, t1 - t0),
                            'ok': False,
                            'code': code,
                            'detail': detail,
                            'ckpt_idx': None,
                            'ckpt_label': '',
                            'ckpt_text': '',
                        }
                    )
                    raise

            return wrapped

        setattr(bendy, name, _make_wrapper(name, orig))

    def restore() -> None:
        for name, orig in originals.items():
            setattr(bendy, name, orig)

    return events, restore


def _classify_event(method: str, *, ok: bool, res: Any) -> str:
    if not ok:
        return 'error'
    if method == 'obs_ckpt':
        return 'ckpt'
    if method == 'raycast':
        return 'error' if getattr(res, 'out_of_fov', False) else 'raycast'
    if method in ('save', 'load'):
        return method
    return 'action'


def _brief_args(args: tuple[Any, ...], kwargs: dict[str, Any]) -> str:
    parts = [repr(a) for a in args]
    parts.extend(f'{k}={v!r}' for k, v in kwargs.items())
    text = ', '.join(parts)
    return text if len(text) <= 80 else text[:77] + '...'


def _run_turn_traced(
    bendy: Bendy, code: str
) -> tuple[TurnReport, list[dict[str, Any]], list[tuple[int, int]]]:
    """Run one turn while recording both Bendy events and pure-Python compute lines."""
    events, restore = _instrument_bendy(bendy)
    visited_lines: list[tuple[int, int]] = []  # (lineno, bendy.tick at line entry)

    def _trace(frame: Any, event: str, _arg: Any):
        if frame.f_code.co_filename == _BENDYCODE_FILENAME:
            if event == 'line':
                visited_lines.append((frame.f_lineno, int(bendy.tick)))
            return _trace
        return None

    prev_trace = sys.gettrace()
    sys.settrace(_trace)
    try:
        report = run_turn(bendy, code)
    finally:
        sys.settrace(prev_trace)
        restore()
    return report, events, visited_lines


def _build_turn_steps(
    code: str,
    events: list[dict[str, Any]],
    visited_lines: list[tuple[int, int]],
    turn_idx: int,
    demo_origin_tick: int,
    ckpt_frame_map: dict[int, str],
) -> list[dict[str, Any]]:
    """Merge Bendy call events with meaningful pure-Python / NumPy compute lines."""
    code_lines = code.splitlines()
    # Map bendy events by occurrence order; also insert notable 0-tick compute/print lines
    # (lines containing np., math., print(, or except ) when they didn't invoke Bendy.
    event_lines_by_pos: dict[int, list[dict[str, Any]]] = {}
    for ev in events:
        event_lines_by_pos.setdefault(ev['line'], []).append(ev)

    # Walk visited_lines in exact execution order so compute lines appear in chronological spot!
    consumed_counts: dict[int, int] = {}
    seen_compute: set[tuple[int, int]] = set()
    steps: list[dict[str, Any]] = []

    def _is_notable_compute(src: str) -> bool:
        s = src.strip()
        if not s or s.startswith('#') or s.startswith('try:') or s.startswith('for '):
            return False
        if s.startswith('except '):
            return False
        return any(
            tok in s
            for tok in (
                'np.',
                'math.',
                'print(',
                'bendy.entities',
                'bendy.panels',
                'bendy.bridges',
                'bendy.beams',
                'bendy.portals',
            )
        )

    for lineno, entry_tick in visited_lines:
        idx = consumed_counts.get(lineno, 0)
        evs_for_line = event_lines_by_pos.get(lineno, [])
        if idx < len(evs_for_line):
            ev = evs_for_line[idx]
            consumed_counts[lineno] = idx + 1
            ckpt_img = (
                ckpt_frame_map.get(ev['ckpt_idx'])
                if ev['ckpt_idx'] is not None
                else None
            )
            steps.append(
                {
                    'turn': turn_idx,
                    'line': lineno,
                    'code': code_lines[lineno - 1].strip()
                    if 1 <= lineno <= len(code_lines)
                    else '',
                    'kind': ev['kind'],
                    'method': ev['method'],
                    'args': ev['args'],
                    'ok': ev['ok'],
                    'code_status': ev['code'],
                    'detail': ev['detail'],
                    'ticks': ev['ticks_reported'],
                    'rel_tick_start': max(0, ev['tick_start'] - demo_origin_tick),
                    'rel_tick_end': max(0, ev['tick_end'] - demo_origin_tick),
                    'ckpt_label': ev['ckpt_label'],
                    'ckpt_text': ev['ckpt_text'],
                    'ckpt_img': ckpt_img,
                }
            )
        else:
            src = code_lines[lineno - 1] if 1 <= lineno <= len(code_lines) else ''
            rel = max(0, entry_tick - demo_origin_tick)
            # Deduplicate multi-line expression bounces (Python 3.14 line trace)
            if (
                _is_notable_compute(src)
                and (lineno, rel) not in seen_compute
                and (not steps or steps[-1]['line'] != lineno or steps[-1]['turn'] != turn_idx)
            ):
                seen_compute.add((lineno, rel))
                steps.append(
                    {
                        'turn': turn_idx,
                        'line': lineno,
                        'code': src.strip(),
                        'kind': 'compute',
                        'method': 'python',
                        'args': '',
                        'ok': True,
                        'code_status': 'FROZEN',
                        'detail': 'world paused (0 ticks)',
                        'ticks': 0,
                        'rel_tick_start': rel,
                        'rel_tick_end': rel,
                        'ckpt_label': '',
                        'ckpt_text': '',
                        'ckpt_img': None,
                    }
                )

    return steps


def record_spec(harness: Any, physics: Any, spec: DemoSpec) -> dict[str, Any]:
    """Execute one DemoSpec live in Portal 2, saving .dem segments + raw metadata."""
    master_dir = MASTERS_ROOT / spec.slug
    web_dir = WEB_DEMOS_ROOT / spec.slug
    if master_dir.exists():
        shutil.rmtree(master_dir)
    master_dir.mkdir(parents=True)
    (master_dir / 'demos').mkdir()
    (master_dir / 'saves').mkdir()

    web_dir.mkdir(parents=True, exist_ok=True)
    frames_dir = web_dir / 'frames'
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir()

    bendy = Bendy(
        harness,
        save_dir=master_dir / 'saves',
        max_rollbacks=spec.max_rollbacks,
        physics=physics,
    )
    print(f'\n=== Recording [{spec.slug}] on {spec.map_name} (obs={spec.obs_mode}) ===')
    bendy.start_episode(
        map_name=spec.map_name,
        obs_mode=spec.obs_mode,
        copy_pixels=True,
        auto_save_start=True,
    )

    if spec.setup_bendy_code.strip():
        setup_rep = run_turn(bendy, spec.setup_bendy_code)
        print(f'  setup turn: {setup_rep.stop_reason} ({setup_rep.error_detail})')
        # Reset ledger counters cleanly after pre-positioning setup so demo ledger starts at 0.
        bendy.ledger.total_actions = 0
        bendy.ledger.total_ticks = 0
        bendy.ledger.rollbacks_used = 0
        bendy.ledger.total_turns = 0

    turn_records: list[dict[str, Any]] = []
    segment_metas: list[dict[str, Any]] = []

    def _raw_wait(ticks: int) -> None:
        """Advance engine ticks directly on harness without mutating Bendy's ledger or turn_stop."""
        harness.step_macro(
            harness_pb2.MacroRequest(wait=harness_pb2.WaitCmd(ticks=int(ticks))),
            copy_pixels=False,
        )

    for turn_idx, tspec in enumerate(spec.turns):
        for cmd in tspec.pre_setup_cmds:
            harness.execute_command(cmd, timeout=10.0)
            _raw_wait(4)

        seg_prefix = f'_tc_demo_{spec.slug}_t{turn_idx}_{os.getpid()}'
        demo_origin_tick = int(bendy.tick)
        harness.execute_command(f'sar_record_prefix ""; record {seg_prefix}', timeout=10.0)
        _raw_wait(2)

        report, events, visited_lines = _run_turn_traced(bendy, tspec.code)
        if tspec.pad_end_ticks > 0 and report.stop_reason not in ('DIED_ROLLBACK', 'DIED', 'SOLVED'):
            _raw_wait(tspec.pad_end_ticks)

        # Flush `stop` cleanly on raw transport (safe even right after DIED_ROLLBACK!).
        harness.execute_command('stop', timeout=10.0)
        _raw_wait(4)
        time.sleep(0.25)

        seg_dir = master_dir / 'demos' / f'turn_{turn_idx}'
        moved = collect_demos(seg_prefix, seg_dir)
        # Keep only non-empty .dem files (first segment is primary; on DIED_ROLLBACK
        # Portal 2 may also start a tiny post-reload stub that we inspect).
        seg_files: list[dict[str, Any]] = []
        for fname in moved:
            fpath = seg_dir / fname
            hdr = _read_demo_header(fpath)
            print(
                f'  turn {turn_idx} demo {fname}: '
                f'ticks={hdr["ticks"]} time={hdr["time_s"]}s size={fpath.stat().st_size}'
            )
            seg_files.append({'file': str(fpath.relative_to(master_dir)), **hdr})

        # Export authentic agent-eye obs_ckpt + zero-blind-turn final frames as WebP
        ckpt_frame_map: dict[int, str] = {}
        turn_frame_entries: list[dict[str, str]] = []
        for ci, ckpt in enumerate(report.ckpts):
            if ckpt.frame_png is not None:
                fname = f't{turn_idx}_c{ci:02d}_{ckpt.label or "ckpt"}.webp'
                (frames_dir / fname).write_bytes(_encode_webp(ckpt.frame_png))
                rel_path = f'frames/{fname}'
                ckpt_frame_map[ci] = rel_path
                turn_frame_entries.append({'label': ckpt.label or f'ckpt_{ci}', 'src': rel_path})
        if report.final_frame_png is not None:
            fname = f't{turn_idx}_final.webp'
            (frames_dir / fname).write_bytes(_encode_webp(report.final_frame_png))
            turn_frame_entries.append({'label': 'final (auto)', 'src': f'frames/{fname}'})

        steps = _build_turn_steps(
            code=tspec.code,
            events=events,
            visited_lines=visited_lines,
            turn_idx=turn_idx,
            demo_origin_tick=demo_origin_tick,
            ckpt_frame_map=ckpt_frame_map,
        )

        print(
            f'  turn {turn_idx} [{tspec.title}]: stop={report.stop_reason} '
            f'steps={len(steps)} actions={report.ledger.total_actions} '
            f'ticks={report.ledger.total_ticks} rollbacks={report.ledger.rollbacks_used}'
        )
        if report.error_detail:
            print(f'    detail: {report.error_detail}')

        # For DIED_ROLLBACK, keep only the first pre-death segment so Turn 2 starts cleanly on ledge.
        primary_seg = seg_files[0] if seg_files else None
        segment_metas.append(
            {
                'turn': turn_idx,
                'demo_origin_tick': demo_origin_tick,
                'primary_demo': primary_seg,
                'all_demos': seg_files,
                'ended_with_rollback': report.stop_reason == 'DIED_ROLLBACK',
            }
        )
        turn_records.append(
            {
                'turn': turn_idx,
                'title': tspec.title,
                'code': tspec.code.rstrip('\n'),
                'code_lines': tspec.code.rstrip('\n').splitlines(),
                'stop_reason': report.stop_reason,
                'stopped_at_line': report.stopped_at_line,
                'error_detail': report.error_detail,
                'stdout': report.stdout.strip(),
                'state_diff': report.state_diff.strip(),
                'turn_report_text': report.to_prompt_text(),
                'ledger': {
                    'total_actions': report.ledger.total_actions,
                    'total_ticks': report.ledger.total_ticks,
                    'rollbacks_used': report.ledger.rollbacks_used,
                    'max_rollbacks': report.ledger.max_rollbacks,
                    'total_turns': report.ledger.total_turns,
                },
                'frames': turn_frame_entries,
                'steps': steps,
            }
        )

    raw_meta = {
        'slug': spec.slug,
        'category': spec.category,
        'pair_group': spec.pair_group,
        'outcome': spec.outcome,
        'title': spec.title,
        'subtitle': spec.subtitle,
        'map_name': spec.map_name,
        'map_label': spec.map_label,
        'obs_mode': spec.obs_mode,
        'fps': RENDER_FPS,
        'width': RENDER_WIDTH,
        'height': RENDER_HEIGHT,
        'segments': segment_metas,
        'turns': turn_records,
    }
    (master_dir / 'raw_meta.json').write_text(json.dumps(raw_meta, indent=2), encoding='utf-8')
    return raw_meta


def _render_single_demo_tgas(dem_path: Path, out_tga_dir: Path, slug_tag: str) -> list[Path]:
    """Replay one .dem in Portal 2 at 1280x720 60Hz via startmovie and move TGA frames."""
    game_dir = portal2_game_dir()
    prefix = f'_tc_r_{slug_tag}'
    tmp_dem_name = f'_tc_tmp_{slug_tag}.dem'
    tmp_dem = game_dir / tmp_dem_name
    cfg_name = f'_tc_r_{slug_tag}'
    cfg_path = game_dir / 'cfg' / f'{cfg_name}.cfg'

    for f in game_dir.glob(f'{prefix}*'):
        f.unlink()
    shutil.copy2(dem_path, tmp_dem)

    cfg_path.write_text(
        '\n'.join(
            [
                'sv_cheats 1',
                'sar_demo_remove_broken 0',
                'sar_harness_annotate 0',
                'sar_harness_goto_debug 0',
                'sar_cheat_hud 0',
                'cl_drawhud 0',
                'closecaption 0',
                'cc_subtitles 0',
                'r_drawparticles 1',
                f'host_framerate {RENDER_FPS}',
                'hideconsole',
                f'mat_setvideomode {RENDER_WIDTH} {RENDER_HEIGHT} 0',
                f'sar_on_demo_start "sv_cheats 1; cl_drawhud 0; closecaption 0; cc_subtitles 0; startmovie {prefix}"',
                'sar_on_demo_stop "endmovie; quit"',
                f'playdemo {tmp_dem_name}',
            ]
        )
        + '\n',
        encoding='utf-8',
    )

    inst = GameInstance(
        instance_id=1,
        gamescope_args=[
            '-w',
            str(RENDER_WIDTH),
            '-h',
            str(RENDER_HEIGHT),
            '-W',
            str(RENDER_WIDTH),
            '-H',
            str(RENDER_HEIGHT),
            '-b',
        ],
        game_args=[a for a in DEFAULT_GAME_ARGS if a != '-windowed']
        + ['-fullscreen', '-w', str(RENDER_WIDTH), '-h', str(RENDER_HEIGHT), '+exec', cfg_name],
        log_file_path=str(out_tga_dir.parent / f'render_{slug_tag}.log'),
    )
    t0 = time.monotonic()
    inst.start()
    try:
        deadline = time.monotonic() + 120.0
        while time.monotonic() < deadline and inst.is_alive():
            time.sleep(0.4)
    finally:
        if inst.is_alive():
            print(f'  WARNING: render {slug_tag} timed out, stopping...')
            inst.stop()
        tmp_dem.unlink(missing_ok=True)
        cfg_path.unlink(missing_ok=True)

    tgas = sorted(game_dir.glob(f'{prefix}*.tga'))
    wavs = list(game_dir.glob(f'{prefix}*.wav')) + list(game_dir.glob(f'{prefix}*.WAV'))
    for w in wavs:
        w.unlink(missing_ok=True)

    if out_tga_dir.exists():
        shutil.rmtree(out_tga_dir)
    out_tga_dir.mkdir(parents=True)
    moved: list[Path] = []
    for idx, p in enumerate(tgas):
        dst = out_tga_dir / f'f_{idx:06d}.tga'
        shutil.move(str(p), str(dst))
        moved.append(dst)
    print(f'  rendered {slug_tag}: {len(moved)} frames @ 720p in {time.monotonic() - t0:.1f}s')
    return moved


def _make_rewind_flash_frames(
    last_frame_path: Path, next_frame_path: Path, out_dir: Path, count: int
) -> list[Path]:
    """Generate a crisp Aperture-blueprint rewind transition between rollback segments."""
    out_dir.mkdir(parents=True, exist_ok=True)
    with Image.open(last_frame_path) as im_a, Image.open(next_frame_path) as im_b:
        a = im_a.convert('RGB')
        b = im_b.convert('RGB')
        # Subtle dark Prussian navy tint overlay for rollback rewind cue
        tint = Image.new('RGB', a.size, (10, 28, 56))
        paths: list[Path] = []
        for i in range(count):
            u = i / max(1, count - 1)
            if u < 0.45:
                frame = Image.blend(a, tint, min(1.0, (u / 0.45) * 0.78))
            elif u < 0.55:
                frame = Image.blend(b, tint, 0.78)
            else:
                frame = Image.blend(tint, b, min(1.0, ((u - 0.55) / 0.45) * 0.95 + 0.05))
            p = out_dir / f'rw_{i:04d}.tga'
            frame.save(p, format='TGA')
            paths.append(p)
    return paths


def render_spec(slug: str) -> Path:
    """Render all recorded .dem segments for slug into master 720p60 + web 720p30 MP4 + timeline.json."""
    master_dir = MASTERS_ROOT / slug
    web_dir = WEB_DEMOS_ROOT / slug
    raw_meta = json.loads((master_dir / 'raw_meta.json').read_text(encoding='utf-8'))

    print(f'\n=== Rendering [{slug}] @ {RENDER_WIDTH}x{RENDER_HEIGHT} ===')
    seg_tgas: list[list[Path]] = []
    for seg in raw_meta['segments']:
        primary = seg.get('primary_demo')
        if not primary:
            seg_tgas.append([])
            continue
        dem_path = master_dir / primary['file']
        tga_dir = master_dir / f'tga_turn_{seg["turn"]}'
        frames = _render_single_demo_tgas(dem_path, tga_dir, f'{slug}_t{seg["turn"]}')
        seg_tgas.append(frames)

    # Assemble unified sequential frame directory + compute per-turn frame offsets
    stitched_dir = master_dir / 'stitched_tga'
    if stitched_dir.exists():
        shutil.rmtree(stitched_dir)
    stitched_dir.mkdir()

    turn_frame_offsets: dict[int, int] = {}
    turn_frame_counts: dict[int, int] = {}
    global_idx = 0

    for ti, frames in enumerate(seg_tgas):
        if ti > 0 and frames and seg_tgas[ti - 1]:
            if raw_meta['segments'][ti - 1].get('ended_with_rollback'):
                rw_dir = master_dir / f'rewind_t{ti}'
                rw_frames = _make_rewind_flash_frames(
                    seg_tgas[ti - 1][-1], frames[0], rw_dir, REWIND_TRANSITION_FRAMES
                )
                for p in rw_frames:
                    os.symlink(p, stitched_dir / f'f_{global_idx:06d}.tga')
                    global_idx += 1
        turn_frame_offsets[ti] = global_idx
        turn_frame_counts[ti] = len(frames)
        for p in frames:
            os.symlink(p, stitched_dir / f'f_{global_idx:06d}.tga')
            global_idx += 1

    if global_idx == 0:
        raise RuntimeError(f'No frames rendered for {slug}!')

    total_duration = round(global_idx / RENDER_FPS, 3)

    # 1. Encode high-res 720p 60fps master (kept locally in runs/demo_masters/)
    master_mp4 = master_dir / 'master_720p60.mp4'
    subprocess.run(
        [
            'ffmpeg',
            '-y',
            '-framerate',
            str(RENDER_FPS),
            '-i',
            str(stitched_dir / 'f_%06d.tga'),
            '-c:v',
            'libx264',
            '-pix_fmt',
            'yuv420p',
            '-crf',
            str(MASTER_CRF),
            '-preset',
            'medium',
            '-g',
            '15',
            '-movflags',
            '+faststart',
            str(master_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # 2. Encode web-ready 720p 30fps fast-seek MP4 into testchambers.github.io/assets/demos/
    web_dir.mkdir(parents=True, exist_ok=True)
    web_mp4 = web_dir / 'video.mp4'
    subprocess.run(
        [
            'ffmpeg',
            '-y',
            '-i',
            str(master_mp4),
            '-r',
            str(WEB_FPS),
            '-c:v',
            'libx264',
            '-pix_fmt',
            'yuv420p',
            '-crf',
            str(WEB_CRF),
            '-preset',
            'slow',
            '-g',
            '10',
            '-movflags',
            '+faststart',
            '-an',
            str(web_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # 3. Export poster WebP from a clean post-init frame (frame 15 or last) for instant page paint
    poster_webp = web_dir / 'poster.webp'
    poster_idx = min(15, max(0, global_idx - 1))
    poster_tga = stitched_dir / f'f_{poster_idx:06d}.tga'
    with Image.open(poster_tga) as im:
        im.save(poster_webp, format='WEBP', quality=85, method=4)

    # Clean bulky raw TGA folders now that master_720p60.mp4 + .dem files are archived!
    shutil.rmtree(stitched_dir)
    for seg in raw_meta['segments']:
        td = master_dir / f'tga_turn_{seg["turn"]}'
        if td.exists():
            shutil.rmtree(td)
        rw = master_dir / f'rewind_t{seg["turn"]}'
        if rw.exists():
            shutil.rmtree(rw)

    # 4. Compute exact video timestamps for every step and emit web timeline.json
    turns_out: list[dict[str, Any]] = []
    for t in raw_meta['turns']:
        ti = t['turn']
        off = turn_frame_offsets.get(ti, 0)
        cnt = max(1, turn_frame_counts.get(ti, 1))
        t_min = off / RENDER_FPS
        t_max = (off + cnt - 1) / RENDER_FPS
        steps_out: list[dict[str, Any]] = []
        for s in t['steps']:
            f0 = off + min(s['rel_tick_start'], cnt - 1)
            f1 = off + min(max(s['rel_tick_start'], s['rel_tick_end']), cnt - 1)
            # For 0-tick compute/error lines, keep t_start == t_end cleanly.
            if s['kind'] == 'compute' or (s['ticks'] == 0 and s['kind'] in ('error', 'raycast')):
                f1 = f0
            steps_out.append(
                {
                    **{k: v for k, v in s.items() if not k.startswith('rel_tick_')},
                    't_start': round(f0 / RENDER_FPS, 3),
                    't_end': round(f1 / RENDER_FPS, 3),
                }
            )
        turns_out.append(
            {
                **{k: v for k, v in t.items() if k != 'steps'},
                't_start': round(t_min, 3),
                't_end': round(t_max, 3),
                'steps': steps_out,
            }
        )

    timeline = {
        'slug': raw_meta['slug'],
        'category': raw_meta['category'],
        'pair_group': raw_meta['pair_group'],
        'outcome': raw_meta['outcome'],
        'title': raw_meta['title'],
        'subtitle': raw_meta['subtitle'],
        'map_name': raw_meta['map_name'],
        'map_label': raw_meta['map_label'],
        'obs_mode': raw_meta['obs_mode'],
        'width': RENDER_WIDTH,
        'height': RENDER_HEIGHT,
        'duration': total_duration,
        'video': 'video.mp4',
        'poster': 'poster.webp',
        'turns': turns_out,
    }
    tl_path = web_dir / 'timeline.json'
    tl_path.write_text(json.dumps(timeline, indent=2), encoding='utf-8')
    print(
        f'  DONE [{slug}]: duration={total_duration:.2f}s | '
        f'master={master_mp4.stat().st_size / 1024:.0f} KB | '
        f'web={web_mp4.stat().st_size / 1024:.0f} KB'
    )
    return tl_path


def main() -> int:
    parser = argparse.ArgumentParser(description='Record and render TestChamber docs demos.')
    parser.add_argument('--only', nargs='*', default=[], help='Subset of demo slugs to process.')
    parser.add_argument('--skip-render', action='store_true', help='Only record .dem + metadata.')
    parser.add_argument('--render-only', action='store_true', help='Only render existing .dem masters.')
    args = parser.parse_args()

    if args.only:
        unknown = [s for s in args.only if s not in SPECS_BY_SLUG]
        if unknown:
            raise SystemExit(f'Unknown demo slug(s): {unknown}. Known: {list(SPECS_BY_SLUG)}')
        specs = [SPECS_BY_SLUG[s] for s in args.only]
    else:
        specs = list(DEMO_SPECS)

    if not args.render_only:
        MASTERS_ROOT.mkdir(parents=True, exist_ok=True)
        with open_harness_session(
            instance_id=0,
            log_file_path=str(MASTERS_ROOT / 'record_session.log'),
        ) as (harness, physics, _hs):
            for spec in specs:
                record_spec(harness, physics, spec)

    if not args.skip_render:
        for spec in specs:
            render_spec(spec.slug)

    return 0


if __name__ == '__main__':
    raise SystemExit(main())
