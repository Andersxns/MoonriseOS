#!/usr/bin/env python3
"""Render the 10-second MoonriseOS preview video.

Run from anywhere:  python3 -I branding/video/make-preview.py [output.mp4]

Needs: Python 3 with Pillow and numpy, ffmpeg with libx264, and the
Adwaita Sans font (GNOME's system sans, based on Inter). Uses only real
assets from this repository: the logo, and screenshots from tests/vm/shots.

Storyboard (seconds):
  0.0-2.0  night blue; the half-moon logo fades in and rises a little,
           the wordmark fades in under it
  2.2-5.0  fade to the desktop (moon wallpaper and dock), slow push in
  5.0-8.4  a framed window: Welcome, then App Library
  8.4-10   back to the logo with one quiet line, then fade out
"""

import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
SHOTS = ROOT / "tests" / "vm" / "shots"

W, H, FPS, SECONDS = 1920, 1080, 30, 10
FRAMES = FPS * SECONDS

NIGHT = (17, 22, 48)      # same night blue as branding/make-assets.py
TEAL = (43, 179, 192)     # brand accent #2BB3C0
WHITE = (255, 255, 255)

LOGO = ROOT / "branding" / "logo" / "moonrise-logo-white.png"
DESKTOP = SHOTS / "s8-welcome-first.png"        # desktop with the dock, 1366x768
SCREENS = [                                     # 2560x1344 screenshots, same layout
    (SHOTS / "s7-w-hello.png", "Welcome"),
    (SHOTS / "s7-lib-teal.png", "App Library"),
]
# The same desktop with no window open: the frame passes through it between
# the two windows, so the wallpaper stays still and only the window changes.
BARE = SHOTS / "s7-lib-teal-a.png"
# Region of the 2560x1344 screenshots shown in the frame: the app window with
# the moon above it, no top bar. 5:3.
SCREEN_CROP = (330, 40, 2230, 1180)
FRAME_W, FRAME_H, FRAME_R = 1440, 864, 18
LINE = "Arch-based. Calm GNOME."


# ---------------------------------------------------------------- helpers

def font_path():
    """Adwaita Sans if fontconfig knows it, else Inter, else the default sans."""
    for name in ("Adwaita Sans", "Inter", "sans-serif"):
        try:
            out = subprocess.run(["fc-match", "-f", "%{file}", name],
                                 capture_output=True, text=True, check=True).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            continue
        if out and Path(out).is_file() and (name == "sans-serif" or name.split()[0].lower() in out.lower()):
            return out
    sys.exit("No sans font found (install Adwaita Sans or Inter).")


def load_font(size, weight):
    f = ImageFont.truetype(font_path(), size)
    try:
        f.set_variation_by_name(weight)
    except (OSError, ValueError):
        pass  # not a variable font: use it as it is
    return f


def ease_in_out(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def ease_out(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def ramp(t, start, end, fn=ease_in_out):
    """0 before start, 1 after end, eased in between."""
    return fn((t - start) / (end - start))


def premul(im):
    """RGBA Pillow image -> premultiplied float32 array (h, w, 4), 0..1."""
    a = np.asarray(im.convert("RGBA"), dtype=np.float32) / 255.0
    a[..., :3] *= a[..., 3:4]
    return a


def text_layer(parts, font):
    """Render [(text, rgb), ...] on one baseline, tightly cropped, as RGBA."""
    widths = [font.getlength(t) for t, _ in parts]
    asc, desc = font.getmetrics()
    im = Image.new("RGBA", (int(sum(widths)) + 8, asc + desc + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = 4
    for (t, rgb), w in zip(parts, widths):
        d.text((x, 4), t, font=font, fill=rgb + (255,))
        x += w
    return im.crop(im.getbbox())


def rounded_mask(size, radius, scale=4):
    """Anti-aliased rounded-rectangle mask."""
    w, h = size
    m = Image.new("L", (w * scale, h * scale), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * scale - 1, h * scale - 1),
                                        radius=radius * scale, fill=255)
    return m.resize(size, Image.LANCZOS)


def shift(layer, fx, fy):
    """Move a premultiplied layer by a sub-pixel amount (0 <= fx, fy < 1)."""
    if fx < 1e-3 and fy < 1e-3:
        return layer
    p = np.pad(layer, ((1, 0), (1, 0), (0, 0)))
    a, b = p[1:, 1:], p[1:, :-1]
    c, d = p[:-1, 1:], p[:-1, :-1]
    return ((1 - fx) * (1 - fy) * a + fx * (1 - fy) * b
            + (1 - fx) * fy * c + fx * fy * d)


def over(dst, layer, x, y, alpha=1.0):
    """Composite a premultiplied layer onto dst (h, w, 3) at float x, y."""
    if alpha <= 0.0:
        return
    ix, iy = int(np.floor(x)), int(np.floor(y))
    src = shift(layer, x - ix, y - iy)
    h, w = src.shape[:2]
    x0, y0 = max(ix, 0), max(iy, 0)
    x1, y1 = min(ix + w, dst.shape[1]), min(iy + h, dst.shape[0])
    if x0 >= x1 or y0 >= y1:
        return
    s = src[y0 - iy:y1 - iy, x0 - ix:x1 - ix] * alpha
    region = dst[y0:y1, x0:x1]
    region *= 1.0 - s[..., 3:4]
    region += s[..., :3]


# ---------------------------------------------------------------- layers

def build_layers():
    for p in [LOGO, DESKTOP, BARE] + [s for s, _ in SCREENS]:
        if not p.is_file():
            sys.exit(f"Missing asset: {p}")

    logo = Image.open(LOGO).convert("RGBA")
    logo = logo.crop(logo.getbbox())
    logo_w = 200
    logo = logo.resize((logo_w, round(logo.height * logo_w / logo.width)), Image.LANCZOS)

    wordmark = text_layer([("Moonrise", WHITE), ("OS", TEAL)], load_font(64, "SemiBold"))
    line = text_layer([(LINE, (200, 204, 220))], load_font(30, "Regular"))

    frames = []
    shadow_pad = 40
    for path, caption in SCREENS + [(BARE, "")]:
        shot = Image.open(path).convert("RGB").crop(SCREEN_CROP)
        shot = shot.resize((FRAME_W, FRAME_H), Image.LANCZOS)
        card = Image.new("RGBA", (FRAME_W + 2 * shadow_pad, FRAME_H + 2 * shadow_pad), (0, 0, 0, 0))
        # Very small shadow: soft, low opacity, a few pixels down.
        sh = Image.new("L", card.size, 0)
        sh.paste(rounded_mask((FRAME_W, FRAME_H), FRAME_R), (shadow_pad, shadow_pad + 6))
        sh = sh.filter(ImageFilter.GaussianBlur(12)).point(lambda v: v * 0.35)
        card = Image.composite(Image.new("RGBA", card.size, (0, 0, 0, 255)), card, sh)
        win = shot.convert("RGBA")
        win.putalpha(rounded_mask((FRAME_W, FRAME_H), FRAME_R))
        card.alpha_composite(win, (shadow_pad, shadow_pad))
        cap = text_layer([(caption, (200, 204, 220))], load_font(28, "Medium")) if caption else None
        frames.append((premul(card), premul(cap) if cap else None))

    desktop = Image.open(DESKTOP).convert("RGB")
    return {
        "logo": premul(logo),
        "wordmark": premul(wordmark),
        "line": premul(line),
        "frames": frames,
        "shadow_pad": shadow_pad,
        "desktop": desktop,
    }


# ---------------------------------------------------------------- scenes

def draw_logo_block(dst, L, alpha_logo, rise_logo, alpha_word, rise_word,
                    alpha_line=0.0, rise_line=0.0, lift=0.0):
    """Logo, wordmark and optional line, centred as one block."""
    logo, word, line = L["logo"], L["wordmark"], L["line"]
    gap1, gap2 = 44, 30
    block_h = logo.shape[0] + gap1 + word.shape[0]
    top = (H - block_h) / 2 - 20 - lift
    over(dst, logo, (W - logo.shape[1]) / 2, top + rise_logo, alpha_logo)
    wy = top + logo.shape[0] + gap1
    over(dst, word, (W - word.shape[1]) / 2, wy + rise_word, alpha_word)
    ly = wy + word.shape[0] + gap2
    over(dst, line, (W - line.shape[1]) / 2, ly + rise_line, alpha_line)


def draw_desktop(dst, L, t, alpha):
    if alpha <= 0.0:
        return
    im = L["desktop"]
    sw, sh = im.size
    # Slow push from 1.00 to 1.06, anchored at the bottom edge so the dock stays whole.
    z = 1.0 + 0.06 * ramp(t, 2.2, 5.0, lambda x: x)
    cx = sw / 2
    bw, bh = sw / z, sh / z
    x0 = min(max(cx - bw / 2, 0), sw - bw)
    y0 = sh - bh
    frame = im.resize((W, H), Image.LANCZOS, box=(x0, y0, x0 + bw, y0 + bh))
    rgb = np.asarray(frame, dtype=np.float32) / 255.0
    dst *= 1.0 - alpha
    dst += rgb * alpha


def draw_screens(dst, L, t, alpha, rise):
    if alpha <= 0.0:
        return
    (card_a, cap_a), (card_b, cap_b), (card_w, _) = L["frames"]
    pad = L["shadow_pad"]
    fx = (W - FRAME_W) / 2 - pad
    fy = 72 - pad + rise
    cap_y = 72 + FRAME_H + 34 + rise
    # Welcome fades out to the bare wallpaper, then App Library fades in.
    # The frames line up exactly, so each one is faded in on top.
    out_a = ramp(t, 5.85, 6.2)
    in_b = ramp(t, 6.15, 6.5)
    over(dst, card_a, fx, fy, alpha)
    over(dst, card_w, fx, fy, alpha * out_a)
    over(dst, card_b, fx, fy, alpha * in_b)
    over(dst, cap_a, (W - cap_a.shape[1]) / 2, cap_y, alpha * (1 - out_a))
    over(dst, cap_b, (W - cap_b.shape[1]) / 2, cap_y, alpha * in_b)


def render(t, L):
    dst = np.empty((H, W, 3), dtype=np.float32)
    dst[:] = np.array(NIGHT, dtype=np.float32) / 255.0

    # 1. Opening logo, then fade-push away as the desktop comes in.
    if t < 2.3:
        out = ramp(t, 1.8, 2.25)
        draw_logo_block(
            dst, L,
            alpha_logo=ramp(t, 0.15, 1.1) * (1 - out),
            rise_logo=24 * (1 - ramp(t, 0.15, 1.4, ease_out)),
            alpha_word=ramp(t, 0.6, 1.5) * (1 - out),
            rise_word=14 * (1 - ramp(t, 0.6, 1.7, ease_out)),
            lift=30 * out,
        )

    # 2. Desktop, slow push in; fades back to night blue before the frame.
    desk = ramp(t, 2.2, 2.8) * (1 - ramp(t, 4.6, 5.1))
    draw_desktop(dst, L, t, desk)

    # 3. Framed window: Welcome, then App Library.
    if 4.9 <= t < 8.45:
        a = ramp(t, 4.95, 5.55) * (1 - ramp(t, 7.9, 8.4))
        rise = 24 * (1 - ramp(t, 4.95, 5.7, ease_out)) - 24 * ramp(t, 7.9, 8.4)
        draw_screens(dst, L, t, a, rise)

    # 4. Back to the logo with one quiet line, then fade out.
    if t >= 8.3:
        fade = 1 - ramp(t, 9.45, 9.95)
        draw_logo_block(
            dst, L,
            alpha_logo=ramp(t, 8.35, 8.9) * fade,
            rise_logo=20 * (1 - ramp(t, 8.35, 9.05, ease_out)),
            alpha_word=ramp(t, 8.5, 9.05) * fade,
            rise_word=12 * (1 - ramp(t, 8.5, 9.15, ease_out)),
            alpha_line=ramp(t, 8.7, 9.2) * fade,
            rise_line=8 * (1 - ramp(t, 8.7, 9.3, ease_out)),
        )

    return (np.clip(dst, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)


# ---------------------------------------------------------------- main

def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "moonrise-preview.mp4"
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        sys.exit("ffmpeg not found")
    L = build_layers()
    cmd = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-an",
        "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
        "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-profile:v", "high",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-color_range", "tv", "-movflags", "+faststart",
        str(out),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for i in range(FRAMES):
            proc.stdin.write(render(i / FPS, L).tobytes())
            if i % FPS == 0:
                print(f"  {i // FPS:2d} s", file=sys.stderr, flush=True)
    finally:
        proc.stdin.close()
    if proc.wait() != 0:
        sys.exit("ffmpeg failed")
    print(out)


if __name__ == "__main__":
    main()
