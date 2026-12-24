"""Render the baked Aperture-Blueprint Flagship GIF & looping MP4 from timeline.json + video.mp4.

Reads the exact recorded ``timeline.json``, ``video.mp4``, and agent-eye ``obs_ckpt``
WebP frames for ``flagship_dual_role`` (or any single-turn demo slug) and composites a
crisp 960x450 side-by-side animation:
  - Left: syntax-highlighted bendycode with moving active-line bar & status dot
  - Right-top: synced 16:9 Portal 2 viewport (2x speedup on long walks, frozen holds on 0-tick lines)
  - Right-bottom: live Step Impact + obs_ckpt Set-of-Mark thumbnail -> final TurnReport summary card

Usage:
    uv run python scripts/demos/render_flagship_gif.py
    uv run python scripts/demos/render_flagship_gif.py --slug flagship_dual_role
"""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont
from pygments.lexers import PythonLexer
from pygments.token import Token

HUB_ROOT = Path(__file__).resolve().parents[2]
WEB_DEMOS_ROOT = HUB_ROOT / 'assets' / 'demos'

CANVAS_W = 960
CANVAS_H = 460
LEFT_W = 440
RIGHT_X = LEFT_W
RIGHT_W = CANVAS_W - LEFT_W  # 520
VIDEO_H = 292  # 520x292 ~ 16:9
IMPACT_Y = VIDEO_H
IMPACT_H = CANVAS_H - VIDEO_H  # 168
OUT_FPS = 12

# Aperture Blueprint (Deep Space Navy) palette
BG_DARK = (7, 18, 34)
BG_CODE = (3, 10, 20)
BG_HEAD = (11, 26, 48)
BG_IMPACT = (8, 20, 38)
BORDER = (38, 62, 94)
GRID_MINOR = (16, 33, 58)
FG_MAIN = (232, 240, 249)
FG_MUTED = (126, 152, 180)
FG_LNUM = (82, 108, 138)

ACCENT_CYAN = (57, 208, 216)
ACCENT_OK = (63, 185, 80)
ACCENT_ERR = (255, 123, 114)
ACCENT_AMBER = (240, 198, 116)
ACCENT_BLUE = (121, 192, 255)

TOK_COLORS = {
    Token.Keyword: (121, 192, 255),
    Token.Name.Builtin: (180, 218, 255),
    Token.String: (126, 224, 148),
    Token.Literal.String: (126, 224, 148),
    Token.Number: (240, 198, 116),
    Token.Comment: (102, 128, 156),
    Token.Operator: (170, 198, 226),
}


def _load_font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont:
    for path in candidates:
        p = Path(path).expanduser()
        if p.is_file():
            try:
                return ImageFont.truetype(str(p), size)
            except OSError:
                continue
    return ImageFont.load_default()


def _mono_font(size: int) -> ImageFont.FreeTypeFont:
    return _load_font(
        [
            '~/.local/share/fonts/JetBrains Mono Nerd.ttf',
            '/usr/share/fonts/TTF/DejaVuSansMono.ttf',
            '/usr/share/fonts/liberation/LiberationMono-Regular.ttf',
        ],
        size,
    )


def _sans_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    if bold:
        return _load_font(
            [
                '/usr/share/fonts/TTF/DejaVuSans-Bold.ttf',
                '/usr/share/fonts/inter/Inter.ttc',
                '/usr/share/fonts/TTF/DejaVuSans.ttf',
            ],
            size,
        )
    return _load_font(
        [
            '/usr/share/fonts/TTF/DejaVuSans.ttf',
            '/usr/share/fonts/inter/Inter.ttc',
        ],
        size,
    )


def _token_color(ttype: Any, value: str) -> tuple[int, int, int]:
    if value in ('bendy', 'np', 'math'):
        return ACCENT_CYAN
    if value == 'ActionError':
        return ACCENT_ERR
    cur = ttype
    while cur is not None:
        if cur in TOK_COLORS:
            return TOK_COLORS[cur]
        cur = cur.parent
    return FG_MAIN


def _extract_video_frames(video_path: Path, tmp_dir: Path, fps: int = 30) -> list[Image.Image]:
    """Extract all frames of video_path scaled cleanly to (RIGHT_W, VIDEO_H)."""
    pat = tmp_dir / 'vf_%05d.png'
    subprocess.run(
        [
            'ffmpeg',
            '-y',
            '-i',
            str(video_path),
            '-vf',
            f'fps={fps},scale={RIGHT_W}:{VIDEO_H}:flags=lanczos',
            str(pat),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    frames: list[Image.Image] = []
    for p in sorted(tmp_dir.glob('vf_*.png')):
        with Image.open(p) as im:
            frames.append(im.convert('RGB'))
    return frames


def _render_base_code_pane(
    code_lines: list[str], title: str, font_code: ImageFont.FreeTypeFont, font_hdr: ImageFont.FreeTypeFont
) -> tuple[Image.Image, list[list[tuple[str, tuple[int, int, int]]]], int, int]:
    """Pre-tokenize code lines and build static code pane backdrop."""
    lexer = PythonLexer()
    tokenized: list[list[tuple[str, tuple[int, int, int]]]] = []
    for raw in code_lines:
        toks = [(val, _token_color(tt, val)) for tt, val in lexer.get_tokens(raw) if val != '\n']
        tokenized.append(toks)

    base = Image.new('RGB', (LEFT_W, CANVAS_H), BG_CODE)
    draw = ImageDraw.Draw(base)
    # Subtle blueprint grid on left pane
    for gx in range(0, LEFT_W, 28):
        draw.line([(gx, 32), (gx, CANVAS_H)], fill=GRID_MINOR, width=1)
    for gy in range(32, CANVAS_H, 28):
        draw.line([(0, gy), (LEFT_W, gy)], fill=GRID_MINOR, width=1)

    # Header bar
    draw.rectangle([0, 0, LEFT_W, 32], fill=BG_HEAD)
    draw.line([(0, 32), (LEFT_W, 32)], fill=BORDER, width=1)
    draw.text((12, 8), f'bendycode  ·  {title}', font=font_hdr, fill=FG_MAIN)

    header_h = 38
    avail_h = CANVAS_H - header_h - 10
    line_h = max(16, min(20, avail_h // max(1, len(code_lines))))
    return base, tokenized, header_h, line_h


def _draw_code_pane(
    base: Image.Image,
    tokenized: list[list[tuple[str, tuple[int, int, int]]]],
    active_line: int | None,
    active_kind: str,
    header_h: int,
    line_h: int,
    font_code: ImageFont.FreeTypeFont,
) -> Image.Image:
    im = base.copy()
    draw = ImageDraw.Draw(im)

    for idx, toks in enumerate(tokenized):
        lineno = idx + 1
        y = header_h + idx * line_h
        is_active = active_line == lineno
        if is_active:
            if active_kind == 'error':
                hl_bg, bar_col = (56, 20, 26), ACCENT_ERR
            elif active_kind == 'ckpt':
                hl_bg, bar_col = (14, 48, 62), ACCENT_CYAN
            elif active_kind == 'compute':
                hl_bg, bar_col = (48, 38, 16), ACCENT_AMBER
            else:
                hl_bg, bar_col = (18, 42, 74), ACCENT_BLUE
            draw.rectangle([0, y - 1, LEFT_W - 1, y + line_h - 2], fill=hl_bg)
            draw.rectangle([0, y - 1, 4, y + line_h - 2], fill=bar_col)

        lnum_col = FG_MAIN if is_active else FG_LNUM
        draw.text((10, y + 1), f'{lineno:2d}', font=font_code, fill=lnum_col)

        x = 34
        for text, col in toks:
            if not text:
                continue
            draw.text((x, y + 1), text, font=font_code, fill=col)
            bbox = draw.textbbox((x, y + 1), text, font=font_code)
            x = bbox[2]
            if x > LEFT_W - 8:
                break

    draw.line([(LEFT_W - 1, 0), (LEFT_W - 1, CANVAS_H)], fill=BORDER, width=1)
    return im


def _draw_pill(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    text: str,
    bg: tuple[int, int, int],
    fg: tuple[int, int, int],
    font: ImageFont.FreeTypeFont,
) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y = 8, 4
    draw.rounded_rectangle(
        [x, y, x + tw + 2 * pad_x, y + th + 2 * pad_y],
        radius=3,
        fill=bg,
        outline=fg,
        width=1,
    )
    draw.text((x + pad_x, y + pad_y - 1), text, font=font, fill=fg)
    return x + tw + 2 * pad_x


def _compose_frame(
    code_pane: Image.Image,
    video_frame: Image.Image,
    step: dict[str, Any] | None,
    turn: dict[str, Any],
    ckpt_thumbs: dict[str, Image.Image],
    *,
    shutter_alpha: float = 0.0,
    show_final_report: bool = False,
    fonts: dict[str, ImageFont.FreeTypeFont],
) -> Image.Image:
    canvas = Image.new('RGB', (CANVAS_W, CANVAS_H), BG_DARK)
    canvas.paste(code_pane, (0, 0))

    vf = video_frame
    if shutter_alpha > 0.01:
        white = Image.new('RGB', vf.size, (220, 245, 255))
        vf = Image.blend(vf, white, shutter_alpha)
    canvas.paste(vf, (RIGHT_X, 0))

    draw = ImageDraw.Draw(canvas)
    # HUD badge overlaid cleanly on top-left of Portal 2 viewport
    if show_final_report:
        _draw_pill(
            draw,
            RIGHT_X + 12,
            10,
            f'TURN 1 COMPLETE  ·  {turn["ledger"]["total_ticks"]} ticks',
            (10, 38, 22),
            ACCENT_OK,
            fonts['pill'],
        )
    elif step is not None:
        kind = step['kind']
        if kind == 'error' or not step['ok']:
            p_bg, p_fg = (58, 16, 20), ACCENT_ERR
            p_txt = f'L{step["line"]}  ERR {step["code_status"]}'
        elif kind == 'compute':
            p_bg, p_fg = (48, 36, 12), ACCENT_AMBER
            p_txt = f'L{step["line"]}  WORLD FROZEN · 0t'
        elif kind == 'ckpt':
            p_bg, p_fg = (10, 42, 54), ACCENT_CYAN
            p_txt = f'L{step["line"]}  obs_ckpt("{step["ckpt_label"]}")'
        else:
            p_bg, p_fg = (10, 28, 52), ACCENT_BLUE
            p_txt = f'L{step["line"]}  {step["method"]}() · {step["ticks"]}t'
        _draw_pill(draw, RIGHT_X + 12, 10, p_txt, p_bg, p_fg, fonts['pill'])

    # Bottom right: Impact / Next Turn Input panel
    draw.rectangle([RIGHT_X, IMPACT_Y, CANVAS_W, CANVAS_H], fill=BG_IMPACT)
    draw.line([(RIGHT_X, IMPACT_Y), (CANVAS_W, IMPACT_Y)], fill=BORDER, width=1)

    if show_final_report:
        led = turn['ledger']
        draw.text(
            (RIGHT_X + 14, IMPACT_Y + 10),
            f'NEXT TURN INPUT (TurnReport)  ·  actions={led["total_actions"]}  ticks={led["total_ticks"]}  rollbacks={led["rollbacks_used"]}/{led["max_rollbacks"]}',
            font=fonts['label'],
            fill=ACCENT_CYAN,
        )
        # Concise state_diff lines kept strictly clear of right-side thumbnails
        raw_diffs = [
            ln.strip()
            for ln in turn.get('state_diff', '').splitlines()
            if 'pressed:' in ln or 'powered:' in ln or 'on_button:' in ln or 'player moved' in ln
        ][:4]
        if not raw_diffs:
            raw_diffs = turn.get('state_diff', '').splitlines()[:4]
        y_txt = IMPACT_Y + 34
        for dl in raw_diffs:
            clean = (
                dl.replace('prop_floor_button', 'floor_btn')
                .replace('point_laser_target', 'laser_recv')
                .replace('prop_weighted_cube', 'cube')
            )
            short = clean if len(clean) <= 38 else clean[:35] + '...'
            col = ACCENT_OK if 'False->True' in dl else FG_MAIN
            draw.text((RIGHT_X + 14, y_txt), short, font=fonts['small'], fill=col)
            y_txt += 22

        # Show up to 2 agent-eye obs_ckpt thumbnails on right side with clean labels
        thumb_items = list(ckpt_thumbs.values())[-2:]
        tx = CANVAS_W - 14
        for lbl, th in reversed(thumb_items):
            small_th = th.resize((104, 78), Image.Resampling.LANCZOS)
            tw, th_h = small_th.size
            tx -= tw
            canvas.paste(small_th, (tx, IMPACT_Y + 34))
            draw.rectangle([tx, IMPACT_Y + 34, tx + tw, IMPACT_Y + 34 + th_h], outline=ACCENT_CYAN, width=1)
            draw.text((tx + 2, IMPACT_Y + 34 + th_h + 5), lbl[:14], font=fonts['tiny'], fill=ACCENT_CYAN)
            tx -= 10
    elif step is not None:
        hdr = 'STEP IMPACT' if step['ok'] else 'CATCHABLE ACTIONERROR'
        hdr_col = ACCENT_CYAN if step['ok'] else ACCENT_ERR
        draw.text((RIGHT_X + 14, IMPACT_Y + 10), hdr, font=fonts['label'], fill=hdr_col)

        detail_lines: list[tuple[str, tuple[int, int, int]]] = []
        detail_lines.append((step['code'][:58], FG_MAIN))
        if step['detail']:
            detail_lines.append(
                (f'-> {step["code_status"]}: {step["detail"]}'[:60], ACCENT_ERR if not step['ok'] else ACCENT_OK)
            )
        if step['kind'] == 'compute' and 'yaw' in step['code']:
            for sl in turn.get('stdout', '').splitlines():
                if 'yaw' in sl.lower() or 'caught' in sl.lower():
                    detail_lines.append((f'stdout: {sl}'[:60], ACCENT_AMBER))

        y_txt = IMPACT_Y + 34
        for txt, col in detail_lines[:4]:
            draw.text((RIGHT_X + 14, y_txt), txt, font=fonts['small'], fill=col)
            y_txt += 20

        # Show captured Set-of-Mark frame thumbnail if obs_ckpt fired
        if step.get('ckpt_img') and step['ckpt_img'] in ckpt_thumbs:
            lbl, th = ckpt_thumbs[step['ckpt_img']]
            tw, th_h = th.size
            tx = CANVAS_W - 14 - tw
            ty = IMPACT_Y + 32
            canvas.paste(th, (tx, ty))
            draw.rectangle([tx, ty, tx + tw, ty + th_h], outline=ACCENT_CYAN, width=2)
            draw.text((tx, ty + th_h + 4), f'obs_ckpt: {lbl[:12]}', font=fonts['tiny'], fill=ACCENT_CYAN)

    return canvas


def render_gif(slug: str) -> None:
    demo_dir = WEB_DEMOS_ROOT / slug
    tl = json.loads((demo_dir / 'timeline.json').read_text(encoding='utf-8'))
    turn = tl['turns'][0]
    steps = turn['steps']

    fonts = {
        'code': _mono_font(12),
        'hdr': _sans_font(13, bold=True),
        'pill': _mono_font(11),
        'label': _sans_font(11, bold=True),
        'small': _mono_font(11),
        'tiny': _mono_font(10),
    }

    # Pre-load obs_ckpt Set-of-Mark thumbnails scaled cleanly to 120x90
    ckpt_thumbs: dict[str, tuple[str, Image.Image]] = {}
    for s in steps:
        rel = s.get('ckpt_img')
        if rel and (demo_dir / rel).is_file():
            with Image.open(demo_dir / rel) as im:
                ckpt_thumbs[rel] = (
                    s.get('ckpt_label') or 'ckpt',
                    im.convert('RGB').resize((120, 90), Image.Resampling.LANCZOS),
                )

    base_code, tokenized, header_h, line_h = _render_base_code_pane(
        turn['code_lines'], tl['map_label'], fonts['code'], fonts['hdr']
    )

    with tempfile.TemporaryDirectory() as td:
        tmp_dir = Path(td)
        src_fps = 30
        vframes = _extract_video_frames(demo_dir / tl['video'], tmp_dir, fps=src_fps)
        if not vframes:
            raise RuntimeError(f'No frames extracted from {demo_dir / tl["video"]}')

        def _vframe_at(t_sec: float) -> Image.Image:
            idx = max(0, min(len(vframes) - 1, int(round(t_sec * src_fps))))
            return vframes[idx]

        # Build output frame sequence at OUT_FPS (20fps) with smart pacing:
        # - 0-tick lines hold ~0.85s so viewer can read error/NumPy math
        # - long goto (>2.5s) plays at 2.2x so total GIF stays punchy (~11-12s)
        # - final TurnReport card holds 2.0s at the end before looping cleanly
        out_frames_dir = tmp_dir / 'out'
        out_frames_dir.mkdir()
        out_idx = 0

        def _emit(img: Image.Image) -> None:
            nonlocal out_idx
            img.save(out_frames_dir / f'f_{out_idx:05d}.png', format='PNG')
            out_idx += 1

        for step in steps:
            code_pane = _draw_code_pane(
                base_code, tokenized, step['line'], step['kind'], header_h, line_h, fonts['code']
            )
            dur = max(0.0, step['t_end'] - step['t_start'])
            if dur < 0.08 or step['kind'] == 'compute':
                hold_s = 1.05 if not step['ok'] else (0.95 if step['kind'] == 'ckpt' else 0.55)
                n_frames = max(5, int(round(hold_s * OUT_FPS)))
                vf = _vframe_at(step['t_end'])
                for fi in range(n_frames):
                    shutter = max(0.0, 0.55 * (1.0 - fi / 3.0)) if step['kind'] == 'ckpt' and fi < 3 else 0.0
                    _emit(
                        _compose_frame(
                            code_pane, vf, step, turn, ckpt_thumbs, shutter_alpha=shutter, fonts=fonts
                        )
                    )
            else:
                speed = 3.2 if step['method'] == 'goto' and dur > 2.0 else 1.5
                play_s = max(0.35, dur / speed)
                n_frames = max(5, int(round(play_s * OUT_FPS)))
                for fi in range(n_frames):
                    u = fi / max(1, n_frames - 1)
                    t_cur = step['t_start'] + u * dur
                    _emit(
                        _compose_frame(
                            code_pane, _vframe_at(t_cur), step, turn, ckpt_thumbs, fonts=fonts
                        )
                    )
                if step['kind'] == 'ckpt':
                    vf = _vframe_at(step['t_end'])
                    for fi in range(int(0.8 * OUT_FPS)):
                        shutter = max(0.0, 0.55 * (1.0 - fi / 4.0)) if fi < 4 else 0.0
                        _emit(
                            _compose_frame(
                                code_pane, vf, step, turn, ckpt_thumbs, shutter_alpha=shutter, fonts=fonts
                            )
                        )

        # Hold final Next Turn Input (TurnReport) summary card for 2.2 seconds
        final_code_pane = _draw_code_pane(
            base_code, tokenized, None, 'ok', header_h, line_h, fonts['code']
        )
        final_vf = vframes[-1]
        for _ in range(int(2.2 * OUT_FPS)):
            _emit(
                _compose_frame(
                    final_code_pane,
                    final_vf,
                    None,
                    turn,
                    ckpt_thumbs,
                    show_final_report=True,
                    fonts=fonts,
                )
            )

        # Two-pass high-quality palettegen GIF (compact & razor-sharp!)
        palette = tmp_dir / 'palette.png'
        gif_path = demo_dir / 'flagship.gif'
        card_mp4 = demo_dir / 'flagship_card.mp4'

        subprocess.run(
            [
                'ffmpeg',
                '-y',
                '-framerate',
                str(OUT_FPS),
                '-i',
                str(out_frames_dir / 'f_%05d.png'),
                '-vf',
                'scale=860:-1:flags=lanczos,palettegen=max_colors=128:stats_mode=diff',
                str(palette),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        subprocess.run(
            [
                'ffmpeg',
                '-y',
                '-framerate',
                str(OUT_FPS),
                '-i',
                str(out_frames_dir / 'f_%05d.png'),
                '-i',
                str(palette),
                '-lavfi',
                'scale=860:-1:flags=lanczos[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle',
                str(gif_path),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        subprocess.run(
            [
                'ffmpeg',
                '-y',
                '-framerate',
                str(OUT_FPS),
                '-i',
                str(out_frames_dir / 'f_%05d.png'),
                '-c:v',
                'libx264',
                '-pix_fmt',
                'yuv420p',
                '-crf',
                '22',
                '-preset',
                'slow',
                '-movflags',
                '+faststart',
                str(card_mp4),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        print(
            f'Rendered flagship GIF: {gif_path} '
            f'({out_idx} frames = {out_idx / OUT_FPS:.1f}s, '
            f'GIF={gif_path.stat().st_size / 1024:.0f} KB, '
            f'MP4={card_mp4.stat().st_size / 1024:.0f} KB)'
        )


def main() -> int:
    parser = argparse.ArgumentParser(description='Render flagship bendycode GIF.')
    parser.add_argument('--slug', default='flagship_dual_role')
    args = parser.parse_args()
    render_gif(args.slug)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
