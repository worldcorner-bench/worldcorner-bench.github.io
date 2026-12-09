"""Render the WorldCorner overview video (1920x1080, 30 fps, no sound) from the clips on this site.

usage (from the repository root):
  python scripts/build_overview_video.py --ffmpeg FFMPEG [--encoder h264_nvenc] [--out static/videos]

Writes static/videos/overview.mp4 and static/images/overview_poster.jpg. Every frame is composed
with Pillow and piped raw into ffmpeg; the default encoder is NVENC on the GPU, --encoder libx264
works on any machine. Needs Pillow (with raqm), numpy, and fontTools + brotli to read the site's
.woff2 fonts. FFMPEG is any build with NVENC or libx264, e.g. the binary of `pip install imageio-ffmpeg`.

The story follows the paper: a world model renders a scene layout; CornerScenes rewrites the layout
into a corner case; four failure modes (the pairs of the Case Study section); seven models and four
dimensions; the title.

Type follows the page (static/css/site.css): DM Sans at 500 for running text, 600 for labels and 700
for the captions (the page's headings), tracked capitals for kickers, and EB Garamond 600 for the
title and the big number. Each scene's content and its caption form one block, centred vertically.
"""
import argparse
import io
import subprocess
from functools import lru_cache

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont

ap = argparse.ArgumentParser()
ap.add_argument("--ffmpeg", default="ffmpeg")
ap.add_argument("--encoder", default="h264_nvenc", choices=["h264_nvenc", "libx264"])
ap.add_argument("--out", default="static/videos")
ap.add_argument("--poster", default="static/images/overview_poster.jpg")
ap.add_argument("--only", type=float, nargs="*", help="render these times (s) to PNG instead")
args = ap.parse_args()

W, H, FPS = 1920, 1080, 30
BG = (11, 12, 16)
INK = (240, 241, 244)
SOFT = (160, 165, 175)
DARK = (12, 13, 17)
CYAN = (56, 189, 232)      # CornerScenes cyan, lifted for a dark ground
RED = (255, 77, 58)        # WorldCorner red, lifted
BRAND_RED = (254, 35, 7)
DIMS = [("Generation quality", (31, 119, 180)), ("Controllability", (44, 160, 44)),
        ("Critical event realization", (255, 127, 14)), ("ADS functional utility", (181, 119, 156))]
CASES = "static/cases/scene0104_ego2gt/"
CS = "static/images/case_study/"
MODELS = [("MagicDrive", "magicdrive-video"), ("MagicDrive-V2", "magicdrive-v2"),
          ("DriveDreamer-2", "drivedreamer2"), ("DreamForge-DiT", "dreamforge-dit"),
          ("DiST-T", "dist-t"), ("OpenDWM", "opendwm"), ("X-Scene", "x-scene")]


# ---------------------------------------------------------------- fonts
def _ttf(path):
    from fontTools.ttLib import TTFont
    f = TTFont(path)
    f.flavor = None
    buf = io.BytesIO()
    f.save(buf)
    return buf.getvalue()


SANS = _ttf("static/fonts/dmsans.woff2")
SERIF = _ttf("static/fonts/ebgaramond-600.woff2")
SHOWN = 1128 / W  # the page shows the video 1128 px wide; DM Sans takes its optical size from that


@lru_cache(maxsize=None)
def font(size, weight=500, serif=False):
    if serif:
        return ImageFont.truetype(io.BytesIO(SERIF), size)
    f = ImageFont.truetype(io.BytesIO(SANS), size)
    f.set_variation_by_axes([min(max(size * SHOWN, 9), 40), weight])
    return f


# ---------------------------------------------------------------- clips
@lru_cache(maxsize=None)
def clip(path, w, h, fit="cover"):
    """All frames of a clip scaled to w x h, plus its frame rate."""
    probe = subprocess.run([args.ffmpeg, "-hide_banner", "-i", path], capture_output=True, text=True).stderr
    fps = float(probe.split(" fps")[0].split(",")[-1])
    if fit == "cover":
        vf = f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h}"
    else:
        vf = f"scale={w}:{h}:flags=lanczos"
    raw = subprocess.run([args.ffmpeg, "-hide_banner", "-loglevel", "error", "-i", path, "-vf", vf,
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    frames = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)
    return [Image.fromarray(f) for f in frames], fps


# Every clip plays once and then holds its last frame; nothing loops. The clips are short, so they
# play slowed down: the failure cases (12 fps) at 0.6, about 7 fps; the layouts and the model grid at 0.8.
CASE_SPEED, SCENE_SPEED = 0.6, 0.8


def once(path, w, h, t, speed, fit="cover"):
    """Frame of the clip at t seconds after it starts; before t=0 its first frame, after its end its last."""
    frames, fps = clip(path, w, h, fit)
    return frames[min(len(frames) - 1, int(max(t, 0) * fps * speed))]


def length(path, speed):
    """Seconds the clip takes to play once at this speed."""
    frames, fps = clip(path, 16, 16)
    return len(frames) / fps / speed


# ---------------------------------------------------------------- drawing
def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def fade(t, start, dur=0.45):
    return ease((t - start) / dur)


def lerp(a, b, p):
    return a + (b - a) * p


@lru_cache(maxsize=None)
def rounded_mask(w, h, r):
    m = Image.new("L", (w * 2, h * 2), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), r * 2, fill=255)
    return m.resize((w, h), Image.LANCZOS)


def scaled(mask, a):
    return mask if a >= 0.999 else mask.point(lambda v: int(v * a))


def put(cv, img, x, y, a=1.0, r=16, rise=14, edge=26, edge_w=1):
    if a <= 0.003:
        return
    y = int(y + (1 - a) * rise)
    w, h = img.size
    m = rounded_mask(w, h, r) if r else Image.new("L", (w, h), 255)
    if img.mode == "RGBA":
        m = ImageChops.multiply(m, img.getchannel("A"))
        img = img.convert("RGB")
    cv.paste(img, (int(x), y), scaled(m, a))
    # hairline frame, as on the page's media
    if r and edge:
        ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(ov).rounded_rectangle((0, 0, w - 1, h - 1), r, outline=(255, 255, 255, int(edge * a)),
                                             width=edge_w)
        cv.alpha_composite(ov, (int(x), y))


@lru_cache(maxsize=None)
def text_img(segments, size, weight, serif=False, track=0.0):
    """segments: tuple of (text, rgb). Returns an RGBA image of the line.
    track is letter-spacing in em, as in CSS, for the sans kickers only: it places glyphs one by one,
    which would break EB Garamond's contextual forms (its W changes shape before o)."""
    f = font(size, weight, serif)
    if serif:
        track = 0.0
    feats = ["tnum"] if serif else None   # the page sets its numbers tabular
    asc, desc = f.getmetrics()
    line = "".join(s for s, _ in segments)
    ts = track * size
    width = int(f.getlength(line, features=feats) + ts * max(len(line) - 1, 0)) + 4
    im = Image.new("RGBA", (width, asc + desc + 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if not ts:
        x = 2
        for s, c in segments:
            d.text((x, 2), s, font=f, fill=c + (255,), features=feats)
            x += f.getlength(s, features=feats)
        return im
    i = 0
    for s, c in segments:
        for ch in s:
            d.text((2 + f.getlength(line[:i], features=feats) + ts * i, 2), ch, font=f, fill=c + (255,),
                   features=feats)
            i += 1
    return im


def text(cv, segments, x, y, size=40, weight=600, a=1.0, anchor="c", rise=10, serif=False, track=0.0):
    if a <= 0.003:
        return
    if isinstance(segments, str):
        segments = ((segments, INK),)
    im = text_img(tuple(segments), size, weight, serif, track)
    if anchor == "c":
        x -= im.width / 2
    elif anchor == "r":
        x -= im.width
    if a < 0.999:
        im = im.copy()
        im.putalpha(scaled(im.getchannel("A"), a))
    cv.alpha_composite(im, (int(x), int(y + (1 - a) * rise)))


def kicker(cv, s, x, y, a=1.0, anchor="c", color=SOFT):
    """The page's .kicker: small tracked capitals."""
    text(cv, ((s.upper(), color),), x, y, size=22, weight=600, a=a, anchor=anchor, rise=6, track=0.14)


def pill(cv, label, x, y, bg, fg=INK, a=1.0, size=24, weight=600, dot=None, pad=16, anchor="l"):
    if a <= 0.003:
        return
    im = text_img(((label, fg),), size, weight)
    dw = 22 if dot else 0
    w, h = im.width + pad * 2 + dw, int(size * 1.7)
    if anchor == "c":
        x -= w / 2
    elif anchor == "r":
        x -= w
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.rounded_rectangle((0, 0, w - 1, h - 1), h // 2, fill=bg)
    if dot:
        cy = h // 2
        d.ellipse((pad, cy - 6, pad + 12, cy + 6), fill=dot + (255,))
    ov.alpha_composite(im, (pad + dw, (h - im.height) // 2 - 1))
    ov.putalpha(scaled(ov.getchannel("A"), a))
    cv.alpha_composite(ov, (int(x), int(y)))
    return w


CAP_SIZE, CAP_GAP, CAP_H = 44, 56, 58


def block(content_h):
    """Centre content of this height plus its caption on the frame: (content top, caption y)."""
    top = (H - (content_h + CAP_GAP + CAP_H)) // 2
    return top, top + content_h + CAP_GAP


def caption(cv, segments, t, start, end, y):
    a = fade(t, start, 0.4) * (1 - fade(t, end - 0.35, 0.35))
    caption_at(cv, segments, y, a)


def caption_at(cv, segments, y, a):
    text(cv, segments, W / 2, y - 10, size=CAP_SIZE, weight=700, a=a, rise=12)


def legend_box(cv, x, y, a):
    if a <= 0.003:
        return
    ov = Image.new("RGBA", (30, 6), (46, 204, 113, int(255 * a)))
    cv.alpha_composite(ov, (int(x), int(y + 16)))
    text(cv, (("control box the model was given", SOFT),), x + 42, y, size=22, weight=500, a=a, anchor="l", rise=0)


# ---------------------------------------------------------------- scenes
# Each scene draws itself at local time t (seconds) and has a fixed length.

def s_intro(cv, t, d):
    """The layout appears alone, then docks into the corner of the video the model renders from it."""
    gw, gh = 1200, 675
    top, cy = block(gh)
    vx, vy = (W - gw) // 2, top
    big, small, m = 540, 270, 24
    p = fade(t, 1.15, 1.0)
    # the generated camera, under the layout
    av = fade(t, 1.2, 0.8)
    put(cv, once(CASES + "gt/opendwm_plain.mp4", gw, gh, t - 1.2, SCENE_SPEED), vx, vy, av, rise=0)
    pill(cv, "Generated by OpenDWM", vx + 20, vy + 20, (18, 20, 24, 210), a=fade(t, 2.0), size=22)
    # the layout, centred, then docked bottom-left
    s = int(lerp(big, small, p))
    x = lerp(vx + (gw - big) / 2, vx + m, p)
    y = lerp(vy + (gh - big) / 2, vy + gh - m - small, p)
    bev = once(CASES + "gt/bev.mp4", big, big, t - 1.2, SCENE_SPEED)  # in step with the video it drives
    if s != big:
        bev = bev.resize((s, s), Image.LANCZOS)
    put(cv, bev, x, y, fade(t, 0.15, 0.5), r=int(lerp(16, 12, p)), edge=int(lerp(26, 150, p)), edge_w=2)
    kicker(cv, "Input · scene layout, bird's-eye view", W / 2, vy + (gh - big) / 2 - 46,
           a=fade(t, 0.3) * (1 - fade(t, 1.0, 0.3)))
    pill(cv, "Scene layout", vx + m, vy + gh - m - small - 46, (18, 20, 24, 210), a=fade(t, 2.1), size=22)
    caption(cv, (("Driving world models turn a scene layout into ", INK), ("realistic driving video", CYAN)),
            t, 0.3, d, cy)


def arrow(cv, x1, x2, y, a=1.0, color=SOFT, w=4, head=18):
    """A plain line arrow from x1 to x2, drawn at 4x and scaled down for clean edges."""
    if a <= 0.003:
        return
    k = 4
    L, Hh = int(x2 - x1), head * 2 + w * 2
    ov = Image.new("RGBA", (L * k, Hh * k), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)
    c, cy = color + (255,), Hh * k // 2
    dr.line((0, cy, L * k - w * k, cy), fill=c, width=w * k)
    tip = L * k - w * k // 2
    for dy in (-1, 1):
        dr.line((tip - head * k, cy + dy * head * k, tip, cy), fill=c, width=w * k, joint="curve")
    ov = ov.resize((L, Hh), Image.LANCZOS)
    ov.putalpha(scaled(ov.getchannel("A"), a))
    cv.alpha_composite(ov, (int(x1 - (1 - a) * 12), int(y - Hh / 2)))


CORNER_PLAY = 0.4  # both layouts start together


def s_corner(cv, t, d):
    """The normal scene and its corner case side by side, played together once; the dataset in one number."""
    bw, ag, sg, sw = 500, 120, 96, 400
    kick_h, lab_h = 30, 40
    top, cy = block(kick_h + 22 + lab_h + bw)
    x0 = (W - (bw * 2 + ag + sg + sw)) // 2
    by = top + kick_h + 22 + lab_h
    bx = x0 + bw + ag
    a1 = fade(t, 0.1)
    kicker(cv, "CornerScenes · adversarial generation", (x0 + bx + bw) / 2, top, a=a1)
    text(cv, (("Normal scene from nuScenes", SOFT),), x0, by - lab_h, size=26, weight=600, a=a1, anchor="l", rise=6)
    text(cv, (("Safety-critical corner case", RED),), bx, by - lab_h, size=26, weight=600, a=a1, anchor="l", rise=6)
    put(cv, once(CASES + "gt/bev.mp4", bw, bw, t - CORNER_PLAY, SCENE_SPEED), x0, by, a1)
    put(cv, once(CASES + "cornercase/bev.mp4", bw, bw, t - CORNER_PLAY, SCENE_SPEED), bx, by, a1)
    arrow(cv, x0 + bw + 28, bx - 28, by + bw / 2, a1)
    sx, mid = bx + bw + sg, by + bw / 2
    text(cv, (("1,271", INK),), sx - 6, mid - 196, size=168, weight=600, a=fade(t, 0.9), anchor="l", serif=True)
    text(cv, (("safety-critical scenes", INK),), sx, mid + 8, size=34, weight=600, a=fade(t, 1.1), anchor="l")
    text(cv, (("each paired with its original", SOFT),), sx, mid + 62, size=28, weight=500, a=fade(t, 1.3),
         anchor="l")
    text(cv, (("normal scene from nuScenes", SOFT),), sx, mid + 100, size=28, weight=500, a=fade(t, 1.3),
         anchor="l")
    caption(cv, (("CornerScenes", CYAN), (" rewrites real driving scenes into ", INK),
                 ("safety-critical corner cases", RED)), t, 0.3, d, cy)


CW, CH, CGAP = 880, 495, 40


def pair(cv, t, y0, left, right, lab_l, lab_r, a_l, a_r):
    """Two clips side by side, started together and played once."""
    x0 = (W - (CW * 2 + CGAP)) // 2
    put(cv, once(left, CW, CH, t, CASE_SPEED), x0, y0, a_l)
    put(cv, once(right, CW, CH, t, CASE_SPEED), x0 + CW + CGAP, y0, a_r)
    lab_l(x0 + 18, y0 + 18, a_l)
    lab_r(x0 + CW + CGAP + 18, y0 + 18, a_r)
    return x0


MODES = [
    ("Vehicle collapse", "scene-0104_31__adv_13__ego2gt__opendwm_vs_x-scene", "X-Scene",
     (("The adversarial truck ", INK), ("falls apart", RED), (" as it swerves in", INK))),
    ("Adversary missing", "scene-0018_31__adv_6__other2gt__opendwm_vs_dist-t", "DiST-T",
     (("The control box stays ", INK), ("empty", RED), (": the adversary is never generated", INK))),
    ("Fails to behave", "scene-0103_31__adv_3__ego2gt__opendwm_vs_magicdrive-video", "MagicDrive",
     (("The vehicle is there, but it ", INK), ("never makes the manoeuvre", RED))),
    ("Identity switch", "scene-0103_31__adv_4__other2gt__opendwm_vs_magicdrive-v2", "MagicDrive-V2",
     (("The adversarial car ", INK), ("changes identity", RED), (" mid-event", INK))),
]
MODE_LEAD, MODE_HOLD = 0.3, 0.8   # before a pair starts, and on its last frame
MODE_LEN = [MODE_LEAD + length(CS + m[1] + "_bad.mp4", CASE_SPEED) + MODE_HOLD for m in MODES]


def s_modes(cv, t, d):
    k, lt = 0, t
    while k < len(MODES) - 1 and lt >= MODE_LEN[k]:
        lt -= MODE_LEN[k]
        k += 1
    L = MODE_LEN[k]
    name, stem, bad_model, cap = MODES[k]
    strip_h = int(26 * 1.7)
    top, cy = block(strip_h + 44 + CH + 20 + 30)
    y0 = top + strip_h + 44
    # clips cross-fade between modes; the frame around them stays
    a_in = 1.0 if k > 0 else fade(t, 0.1)
    a_sw = fade(lt, 0.0, 0.2) if k > 0 else 1.0
    a_out = 1 - fade(lt, L - 0.2, 0.2) if k < len(MODES) - 1 else 1.0
    a = a_in * a_sw * a_out
    good = lambda x, y, al: pill(cv, "Faithful  ·  OpenDWM", x, y, CYAN + (235,), (8, 22, 30), a=al)
    bad = lambda x, y, al: pill(cv, "Failure  ·  " + bad_model, x, y, RED + (235,), (255, 255, 255), a=al)
    x0 = pair(cv, lt - MODE_LEAD, y0, CS + stem + "_good.mp4", CS + stem + "_bad.mp4", good, bad, a, a)
    # chapter strip: the four failure modes, the current one lit
    ws = [text_img(((m[0], INK),), 26, 600).width + 44 for m in MODES]
    x = W / 2 - (sum(ws) + 14 * 3) / 2
    for i, (m, w) in enumerate(zip(MODES, ws)):
        on = i == k
        pill(cv, m[0], x, top, (240, 241, 244, 235) if on else (255, 255, 255, 18),
             DARK if on else SOFT, a=a_in, size=26, pad=22)
        x += w + 14
    legend_box(cv, x0, y0 + CH + 20, a_in)
    if k == 0:
        ca = fade(t, 0.4) * (1 - fade(lt, L - 0.3, 0.3))
    elif k < len(MODES) - 1:
        ca = fade(lt, 0.15, 0.3) * (1 - fade(lt, L - 0.3, 0.3))
    else:
        ca = fade(lt, 0.15, 0.3) * (1 - fade(t, d - 0.35, 0.35))
    caption_at(cv, cap, cy, ca)


def s_bench(cv, t, d):
    tw, th, g = 440, 248, 14
    chip_h = int(26 * 1.7)
    top, cy = block(2 * th + g + 40 + chip_h)
    x0, y0 = (W - (tw * 4 + g * 3)) // 2, top
    tiles = [("Control condition", None)] + MODELS
    for i, (lab, key) in enumerate(tiles):
        r, c = divmod(i, 4)
        x, y = x0 + c * (tw + g), y0 + r * (th + g)
        t0 = 0.1 + i * 0.07
        a = fade(t, t0, 0.4)
        if key is None:
            panel = Image.new("RGB", (tw, th), (20, 22, 27))
            panel.paste(once(CASES + "cornercase/bev.mp4", th, th, t - t0, SCENE_SPEED), ((tw - th) // 2, 0))
            put(cv, panel, x, y, a, r=12)
            pill(cv, lab, x + 10, y + 10, CYAN + (235,), (8, 22, 30), a=a, size=19, pad=12)
        else:
            put(cv, once(CASES + "cornercase/" + key + "_gt.mp4", tw, th, t - t0, SCENE_SPEED), x, y, a, r=12)
            pill(cv, lab, x + 10, y + 10, (18, 20, 24, 205), a=a, size=19, pad=12)
    # the four dimensions
    yd = y0 + 2 * th + g + 40
    ws = [text_img(((n, INK),), 26, 600).width + 16 * 2 + 22 for n, _ in DIMS]
    x = W / 2 - (sum(ws) + 16 * 3) / 2
    for i, ((n, col), w) in enumerate(zip(DIMS, ws)):
        pill(cv, n, x, yd, (255, 255, 255, 20), INK, a=fade(t, 1.4 + i * 0.18), size=26, dot=col)
        x += w + 16
    caption(cv, (("World", INK), ("Corner", RED), (" benchmarks ", INK), ("7 world models", CYAN),
                 (" across ", INK), ("4 dimensions and 12 metrics", CYAN)), t, 0.3, d, cy)


LOGO = Image.open("static/images/logo_icon.png").convert("RGBA").resize((168, 168), Image.LANCZOS)


def s_title(cv, t, d):
    """The page's header: the wordmark and the title in EB Garamond."""
    a1, a2 = fade(t, 0.15, 0.6), fade(t, 0.55, 0.6)
    word = (("World", INK), ("Corner", BRAND_RED))
    name = text_img(word, 150, 600, True)
    total = LOGO.width + 22 + name.width
    x = (W - total) / 2
    ly = 386  # logo row plus title line, centred
    if a1 > 0.003:
        lg = LOGO.copy()
        lg.putalpha(scaled(lg.getchannel("A"), a1))
        cv.alpha_composite(lg, (int(x), int(ly + (1 - a1) * 14)))
    text(cv, word, x + LOGO.width + 22, ly + (LOGO.height - name.height) / 2 + 6, size=150, weight=600,
         a=a1, anchor="l", serif=True)
    text(cv, (("Evaluating Driving World Models for Safety-Critical Event Generation", SOFT),),
         W / 2, ly + 248, size=50, weight=600, a=a2, serif=True)


# Scene lengths follow the clips: each plays once, then holds its last frame a moment before the cut.
BENCH_CLIPS = [CASES + "cornercase/bev.mp4"] + [CASES + "cornercase/" + k + "_gt.mp4" for _, k in MODELS]
SCENES = [(s_intro, 1.2 + length(CASES + "gt/opendwm_plain.mp4", SCENE_SPEED) + 0.7),
          (s_corner, CORNER_PLAY + length(CASES + "cornercase/bev.mp4", SCENE_SPEED) + 0.8),
          (s_modes, sum(MODE_LEN)),
          (s_bench, 0.1 + 0.07 * len(MODELS) + max(length(c, SCENE_SPEED) for c in BENCH_CLIPS) + 0.8),
          (s_title, 3.6)]
XF = 0.35  # whole-scene fade at each cut


def render(T):
    cv = Image.new("RGBA", (W, H), BG + (255,))
    t0 = 0.0
    for fn, d in SCENES:
        if t0 <= T < t0 + d:
            lt = T - t0
            layer = Image.new("RGBA", (W, H), BG + (255,))
            fn(layer, lt, d)
            last = fn is SCENES[-1][0]
            a = 1.0 if last else 1 - fade(lt, d - XF, XF)
            if a < 0.999:
                layer = Image.blend(cv, layer, a)
            return layer.convert("RGB")
        t0 += d
    return cv.convert("RGB")


TOTAL = sum(d for _, d in SCENES)

if args.only:
    for T in args.only:
        render(T).save(f"{args.out}/still_{T:05.2f}.png")
        print("still", T)
    raise SystemExit

out = f"{args.out}/overview.mp4"
enc = (["-c:v", "h264_nvenc", "-preset", "p7", "-tune", "hq", "-rc", "vbr", "-cq", "27", "-b:v", "0",
        "-maxrate", "9M", "-bufsize", "18M", "-profile:v", "high", "-spatial-aq", "1", "-bf", "3"]
       if args.encoder == "h264_nvenc" else ["-c:v", "libx264", "-preset", "slow", "-crf", "22"])
ff = subprocess.Popen([args.ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo",
                       "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", *enc,
                       "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", out], stdin=subprocess.PIPE)
n = int(round(TOTAL * FPS))
poster_t = sum(d for _, d in SCENES[:3]) + 2.6  # the model grid
for i in range(n):
    T = i / FPS
    im = render(T)
    ff.stdin.write(im.tobytes())
    if abs(T - poster_t) < 0.5 / FPS:
        im.save(args.poster, quality=86)
    if i % 150 == 0:
        print(f"{T:5.1f}s / {TOTAL:.1f}s", flush=True)
ff.stdin.close()
ff.wait()
print("->", out, f"{TOTAL:.1f}s", "poster ->", args.poster)
