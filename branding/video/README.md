# Preview video

`moonrise-preview.mp4` is a 10-second preview of MoonriseOS: H.264, 1920x1080,
30 fps, no audio.

## How it was made

`make-preview.py` draws every frame with Pillow and numpy and pipes the frames
to ffmpeg (libx264, CRF 18, yuv420p, BT.709). Nothing in it is invented: it uses
only assets from this repository.

- Logo: `branding/logo/moonrise-logo-white.png`
- Desktop with the dock: `tests/vm/shots/s8-welcome-first.png`
- Welcome, first page: `tests/vm/shots/s7-w-hello.png`
- App Library: `tests/vm/shots/s7-lib-teal.png`
- The same desktop with no window open: `tests/vm/shots/s7-lib-teal-a.png`

The text is set in Adwaita Sans, GNOME's system font, which is based on Inter.
The colours are night blue `#111630`, white and the teal accent `#2BB3C0`.

| Time (s)  | What happens |
|-----------|--------------|
| 0 – 2.2   | Night blue. The half-moon logo fades in and rises slightly, and the wordmark fades in under it. |
| 2.2 – 5.0 | The desktop fades in, with a slow push in toward the moon (1.00 to 1.06). |
| 5.0 – 8.4 | A rounded frame with a small shadow shows Welcome. The Welcome window fades out to the bare wallpaper, then the App Library window fades in. |
| 8.4 – 10  | Back to the logo with one line, "Arch-based. Calm GNOME.", then a fade to night blue. |

The only motion is slow fades and small slides. There are no gradients, glows,
particles or fast cuts.

## Rebuild

Needs Python 3 with Pillow and numpy, ffmpeg with libx264, and the Adwaita Sans
font (the script falls back to Inter or the default sans):

```bash
python3 -I branding/video/make-preview.py
```

To write the video somewhere else, pass a path:
`python3 -I branding/video/make-preview.py /path/out.mp4`.
