#!/usr/bin/env python3
"""Generate every Moonrise image from the sources in branding/src/.

    python3 -I branding/make-assets.py            everything
    python3 -I branding/make-assets.py --icons    only the app icons

Sources (supplied by the project owner, 2026-12-14):
  src/logo-on-light.png            logo on the light background
  src/logo-black-transparent.png   black logo, transparent background
  src/wallpaper-*.png              desktop wallpapers (1920x1080)

Outputs:
  logo/        black, white and on-light logos, trimmed, plus square icons
  wallpapers/  JPEG wallpapers for /usr/share/backgrounds/moonrise (3840x2160, cleaned up)
  installer/   Calamares branding images (logo, icon, welcome banner,
               sidebar art, slideshow banners)
"""
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "src")
NIGHT = (17, 22, 48)      # deep night blue, sampled from the moon wallpaper's shadows
TEAL = (43, 179, 192)     # brand accent (teal), brightened for dark backgrounds
FONT = "/usr/share/fonts/Adwaita/AdwaitaSans-Regular.ttf"

WALLPAPERS = {
    # name in /usr/share/backgrounds/moonrise : source file
    "moon-dusk": "wallpaper-moon-dusk.png",
    "autumn-leaf": "wallpaper-autumn-leaf.png",
    "flow": "wallpaper-flow.png",
    "amethyst": "wallpaper-amethyst.png",
}


def out(*parts):
    path = os.path.join(HERE, *parts)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return path


def trim(im):
    """Crop to the logo's visible pixels with a small even margin."""
    box = im.getchannel("A").getbbox()
    im = im.crop(box)
    pad = max(im.size) // 20
    canvas = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad), (0, 0, 0, 0))
    canvas.paste(im, (pad, pad))
    return canvas


def recolour(im, rgb):
    """Same shape (alpha), new solid colour."""
    solid = Image.new("RGBA", im.size, rgb + (255,))
    solid.putalpha(im.getchannel("A"))
    return solid


def fit_width(im, width):
    return im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)


def cover(im, size, focus=(0.5, 0.5)):
    """Scale and crop to fill SIZE, keeping FOCUS (fractions) in view."""
    return ImageOps.fit(im, size, Image.LANCZOS, centering=focus)


def shade(im, top=0.15, bottom=0.65, colour=NIGHT):
    """Vertical gradient overlay so white text and logos stay readable."""
    w, h = im.size
    grad = Image.new("L", (1, h))
    for y in range(h):
        grad.putpixel((0, y), int(255 * (top + (bottom - top) * y / max(h - 1, 1))))
    overlay = Image.new("RGB", (w, h), colour)
    return Image.composite(overlay, im.convert("RGB"), grad.resize((w, h)))


def upscale_clean(im, size=(3840, 2160)):
    """The source photos are 1920x1080, grainy and over-sharpened, so on a 1440p or
    4K screen they looked pixelated. Take the grain off (median keeps edges),
    upscale, soften the resize ringing, sharpen gently, and add a very fine
    dither so the smooth skies do not band. Cannot add detail the photo lacks."""
    im = im.filter(ImageFilter.MedianFilter(3))
    im = im.resize(size, Image.Resampling.LANCZOS)
    im = im.filter(ImageFilter.GaussianBlur(0.6))
    im = im.filter(ImageFilter.UnsharpMask(radius=2.5, percent=45, threshold=2))
    a = np.asarray(im).astype(np.float32)
    a += np.random.default_rng(7).normal(0, 0.6, a.shape)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def app_icons():
    """Icons for our apps: the night-blue tile with a white symbol and one teal part."""
    # App Library icon: same night-blue tile, four rounded squares (a grid of apps),
    # one in the teal accent.
    for size in (64, 128, 256, 512):
        s = size * 4
        tile = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        d = ImageDraw.Draw(tile)
        d.rounded_rectangle((0, 0, s - 1, s - 1), radius=s // 5, fill=NIGHT + (255,))
        cell, gap = int(s * 0.26), int(s * 0.07)
        x0 = (s - 2 * cell - gap) // 2
        for i in range(4):
            x, y = x0 + (i % 2) * (cell + gap), x0 + (i // 2) * (cell + gap)
            colour = TEAL if i == 1 else (255, 255, 255)
            d.rounded_rectangle((x, y, x + cell, y + cell), radius=cell // 4, fill=colour + (255,))
        tile.resize((size, size), Image.LANCZOS).save(out("logo", "app-library-%d.png" % size), optimize=True)

    # Updater icon: white circular arrow (refresh) around a teal arrow pointing down.
    import math
    for size in (64, 128, 256, 512):
        s = size * 4
        tile = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        d = ImageDraw.Draw(tile)
        d.rounded_rectangle((0, 0, s - 1, s - 1), radius=s // 5, fill=NIGHT + (255,))
        c, r, w = s / 2, s * 0.30, int(s * 0.07)
        d.arc((c - r, c - r, c + r, c + r), start=-60, end=230, fill=(255, 255, 255, 255), width=w)
        # Arrowhead at the arc's end (230 degrees), pointing along the circle.
        a = math.radians(230)
        ex, ey = c + (r - w / 2) * math.cos(a), c + (r - w / 2) * math.sin(a)
        tx, ty = -math.sin(a), math.cos(a)  # tangent, clockwise in screen coordinates
        nx, ny = math.cos(a), math.sin(a)
        h = w * 1.9
        d.polygon([(ex + tx * h, ey + ty * h), (ex + nx * h * 0.75, ey + ny * h * 0.75),
                   (ex - nx * h * 0.75, ey - ny * h * 0.75)], fill=(255, 255, 255, 255))
        # Teal arrow down in the middle.
        sw, sh = s * 0.075, s * 0.16
        d.rounded_rectangle((c - sw / 2, c - sh, c + sw / 2, c + sh * 0.35), radius=int(sw / 3), fill=TEAL + (255,))
        d.polygon([(c - s * 0.13, c + sh * 0.05), (c + s * 0.13, c + sh * 0.05), (c, c + s * 0.17)], fill=TEAL + (255,))
        tile.resize((size, size), Image.LANCZOS).save(out("logo", "updater-%d.png" % size), optimize=True)


def main():
    black = trim(Image.open(os.path.join(SRC, "logo-black-transparent.png")).convert("RGBA"))
    white = recolour(black, (255, 255, 255))

    # Logos
    black.save(out("logo", "moonrise-logo-black.png"), optimize=True)
    white.save(out("logo", "moonrise-logo-white.png"), optimize=True)
    on_light = Image.new("RGBA", black.size, (242, 241, 239, 255))
    on_light.alpha_composite(black)
    on_light.save(out("logo", "moonrise-logo-on-light.png"), optimize=True)

    # Wordmark (mark + "Moonrise") for the login screen, white and black.
    # Font: Adwaita Sans (SIL Open Font License, already in the image).
    font = ImageFont.truetype(FONT, 132)
    try:
        font.set_variation_by_name("SemiBold")
    except (OSError, ValueError):
        pass
    for name, rgb in (("white", (255, 255, 255)), ("black", (0, 0, 0))):
        mark = fit_width(recolour(black, rgb), 220)
        left, top, right, bottom = font.getbbox("Moonrise")
        w = mark.width + 40 + (right - left)
        h = max(mark.height, bottom - top) + 20
        word = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        word.alpha_composite(mark, (0, h - mark.height - 10))
        ImageDraw.Draw(word).text((mark.width + 40 - left, h - 10 - bottom), "Moonrise", font=font, fill=rgb + (255,))
        fit_width(word, 480).save(out("logo", "moonrise-wordmark-%s.png" % name), optimize=True)

    # Square app icon: white half-circle on a rounded night-blue tile.
    for size in (64, 128, 256, 512):
        s = size * 4
        tile = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        ImageDraw.Draw(tile).rounded_rectangle((0, 0, s - 1, s - 1), radius=s // 5, fill=NIGHT + (255,))
        mark = fit_width(white, int(s * 0.72))
        tile.alpha_composite(mark, ((s - mark.width) // 2, (s - mark.height) // 2 + s // 40))
        tile.resize((size, size), Image.LANCZOS).save(out("logo", "moonrise-icon-%d.png" % size), optimize=True)

    app_icons()

    # Wallpapers
    srcs = {}
    for name, f in WALLPAPERS.items():
        im = Image.open(os.path.join(SRC, f)).convert("RGB")
        srcs[name] = im
        # Full chroma (4:4:4) and high quality: 4:2:0 made blotchy blocks in the skies.
        upscale_clean(im).save(out("wallpapers", "moonrise-%s.jpg" % name),
                               quality=94, subsampling=0, optimize=True, progressive=True)

    # Installer (Calamares) images
    inst = lambda f: out("installer", f)  # noqa: E731
    fit_width(white, 240).save(inst("logo.png"), optimize=True)
    Image.open(out("logo", "moonrise-icon-128.png")).save(inst("icon.png"), optimize=True)

    # Sidebar: tall crop of the dusk clouds (no moon behind the step list),
    # darkened towards the bottom.
    side = cover(srcs["moon-dusk"], (440, 1240), focus=(0.86, 1.0))
    shade(side, top=0.25, bottom=0.80).save(inst("sidebar.jpg"), quality=88, optimize=True)

    # Welcome banner: amethyst flow with the white logo in the centre.
    # 2.25:1 is the box Calamares gives it at our window size (it stretches to fit).
    banner = cover(srcs["amethyst"], (1440, 640), focus=(0.5, 0.45))
    banner = shade(banner, top=0.10, bottom=0.45).convert("RGBA")
    glow = Image.new("RGBA", banner.size, (0, 0, 0, 0))
    mark = fit_width(white, 300)
    pos = ((banner.width - mark.width) // 2, (banner.height - mark.height) // 2)
    glow.paste(recolour(mark, (255, 255, 255)).filter(ImageFilter.GaussianBlur(0)), pos)
    halo = glow.filter(ImageFilter.GaussianBlur(28))
    halo.putalpha(halo.getchannel("A").point(lambda a: a * 0.55))
    banner.alpha_composite(halo)
    banner.alpha_composite(mark, pos)
    rounded = Image.new("L", banner.size, 0)
    ImageDraw.Draw(rounded).rounded_rectangle((0, 0, banner.width - 1, banner.height - 1), radius=36, fill=255)
    banner.putalpha(rounded)
    banner.save(inst("welcome.png"), optimize=True)

    # Slideshow banners (shown while installing), one per wallpaper.
    for i, (name, focus) in enumerate([("moon-dusk", (0.53, 0.1)), ("amethyst", (0.5, 0.5)),
                                       ("flow", (0.4, 0.5)), ("autumn-leaf", (0.52, 0.45))], 1):
        # 2:1 with rounded corners baked in (WebP with alpha): Qt Quick cannot
        # clip an Image to a rounded rectangle without an extra effects module.
        slide = shade(cover(srcs[name], (1500, 750), focus=focus), top=0.05, bottom=0.70).convert("RGBA")
        corner = Image.new("L", slide.size, 0)
        ImageDraw.Draw(corner).rounded_rectangle((0, 0, slide.width - 1, slide.height - 1), radius=40, fill=255)
        slide.putalpha(corner)
        slide.save(inst("slide-%d.webp" % i), quality=84, method=6)

    print("assets written to", HERE)


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["--icons"]:
        app_icons()  # only the app icons (fast)
    else:
        main()
