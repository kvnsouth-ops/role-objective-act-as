#!/usr/bin/env python3
"""Lifestyle 9:16 reel for a young audience: "Noel ở Nhà thờ Lớn Hà Nội".

Mixes the phone clips in ./clips with the photos in ./photos, cut on the
beat of a 100 BPM soundtrack synthesised here (no copyrighted music).
24 s, 1080x1920, 30 fps.

Usage:  python3 make_video.py            -> out/nha-tho-lon-reel.mp4
Needs:  python3, numpy, Pillow, ffmpeg
"""
import os
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
W, H, FPS = 1080, 1920, 30
BPM = 100
BEAT = 60 / BPM            # 0.6 s
BAR = 4 * BEAT             # 2.4 s
XF = 0.2                   # short dissolve on each cut (s)
SR = 44100
F_BLACK = "/usr/share/fonts/opentype/inter/InterDisplay-Black.otf"
F_BOLD = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
F_MED = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"

# ---------------------------------------------------------------- timeline
# clip : ("clip",  file, start_in_clip, beats, caption)
# photo: ("photo", file, beats, zoom0, zoom1, (cx,cy)0, (cx,cy)1, caption)
Y, P, G = (255, 214, 92), (255, 128, 150), (150, 240, 180)      # highlight colours
PLAN = [
    ("clip", "push.mov", 0.15, 4, None),                                             # hook
    ("clip", "wide.mp4", 0.6, 4, ("📍 40 Nhà Chung", "HOÀN KIẾM", Y)),
    ("photo", "facade", 2, 1.00, 1.08, (0.50, 0.50), (0.50, 0.46), ("Noel đã", "LÊN ĐÈN ✨", Y)),
    ("photo", "nativity", 2, 1.10, 1.00, (0.48, 0.55), (0.48, 0.52), ("hang đá năm nay", "XINH XỈU 😍", P)),
    ("clip", "pan.mp4", 1.7, 4, ("hội bạn thân", "CHECK-IN 📸", G)),
    ("photo", "pink_dress", 2, 1.05, 1.15, (0.55, 0.58), (0.58, 0.62), ("lên đồ là", "CÓ ẢNH ĐẸP 💃", P)),
    ("photo", "wide_photographer", 2, 1.30, 1.18, (0.62, 0.66), (0.60, 0.62), ("+1 người chụp", "CÓ TÂM 🤍", Y)),
    ("clip", "pan.mp4", 4.1, 4, ("cây thông", "KHỔNG LỒ 🎄", G)),
    ("photo", "facade_girl", 2, 1.12, 1.02, (0.52, 0.52), (0.52, 0.50), ("góc nào cũng", "RA ẢNH 🤳", Y)),
    ("photo", "crowd", 2, 1.02, 1.12, (0.50, 0.58), (0.52, 0.62), ("càng tối càng", "ĐÔNG VUI 🎉", P)),
    ("clip", "wide.mp4", 8.4, 4, ("đi sớm trước 24/12", "CHO ĐỠ CHEN 😅", G)),
    ("photo", "facade", 8, 1.22, 1.00, (0.50, 0.44), (0.50, 0.50), None),            # outro
]
SEGMENTS, _t = [], 0.0
for p in PLAN:
    beats = p[3] if p[0] == "clip" else p[2]
    SEGMENTS.append({"plan": p, "start": _t, "dur": beats * BEAT, "caption": p[-1]})
    _t += beats * BEAT
DUR = _t                   # 24 s


def ease(u):
    return 0.5 - 0.5 * np.cos(np.pi * min(max(u, 0.0), 1.0))


def ease_out(u):
    u = min(max(u, 0.0), 1.0)
    return 1 - (1 - u) ** 3


def back_out(u):           # small overshoot, for sticker pop-ins
    u = min(max(u, 0.0), 1.0)
    return 1 + 2.2 * (u - 1) ** 3 + 1.2 * (u - 1) ** 2


# ---------------------------------------------------------------- picture
def make_lut():
    x = np.arange(256, dtype=np.float32) / 255
    x = (x - 0.5) * 1.10 + 0.5
    x = np.clip(x, 0, 1) * 0.95 + 0.03
    r = x + 0.035 * x
    g = x + 0.010 * x
    b = x - 0.045 * x + 0.03 * (1 - x)
    return [(np.clip(c, 0, 1) * 255).astype(np.uint8) for c in (r, g, b)]


LUT = make_lut()


def photo_frames(name, n, z0, z1, c0, c1):
    im = Image.open(os.path.join(HERE, "photos", name + ".jpg")).convert("RGB")
    sw, sh = im.size
    k = max(W / sw, H / sh)
    for i in range(n):
        e = ease(i / max(n - 1, 1))
        z = z0 + (z1 - z0) * e
        vw, vh = W / (k * z), H / (k * z)
        x = min(max((c0[0] + (c1[0] - c0[0]) * e) * sw - vw / 2, 0), sw - vw)
        y = min(max((c0[1] + (c1[1] - c0[1]) * e) * sh - vh / 2, 0), sh - vh)
        yield im.transform((W, H), Image.EXTENT, (x, y, x + vw, y + vh), Image.BILINEAR)


def clip_frames(name, ss, n):
    """Decode n frames of a (portrait) clip, scaled to cover 1080x1920."""
    cmd = ["ffmpeg", "-loglevel", "error", "-ss", f"{ss:.3f}", "-i", os.path.join(HERE, "clips", name),
           "-vf", f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,"
                  f"crop={W}:{H},unsharp=5:5:0.5",
           "-frames:v", str(n), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    last = None
    try:
        for _ in range(n):
            buf = p.stdout.read(W * H * 3)
            if len(buf) == W * H * 3:
                last = Image.fromarray(np.frombuffer(buf, np.uint8).reshape(H, W, 3))
            yield last                               # hold last frame if the clip runs out
    finally:
        p.kill()
        p.stdout.close()
        p.wait()


def segment_iter(seg, last):
    n = int(round((seg["dur"] + (0 if last else XF)) * FPS)) + 1
    p = seg["plan"]
    if p[0] == "clip":
        return clip_frames(p[1], p[2], n)
    return photo_frames(p[1], n, p[3], p[4], p[5], p[6])


def punch(im, s):
    """Scale the frame about its centre by s (>1) — a soft bump on each cut."""
    if s <= 1.002:
        return im
    vw, vh = W / s, H / s
    return im.transform((W, H), Image.EXTENT, ((W - vw) / 2, (H - vh) / 2, (W + vw) / 2, (H + vh) / 2),
                        Image.BILINEAR)


# ---------------------------------------------------------------- overlays
def text_layer(lines, font_path, size, fill=(255, 255, 255), spacing=14, shadow=0.7):
    font = ImageFont.truetype(font_path, size)
    tmp = ImageDraw.Draw(Image.new("L", (1, 1)))
    bbs = [tmp.textbbox((0, 0), ln, font=font) for ln in lines]
    lw = max(b[2] - b[0] for b in bbs)
    lh = [b[3] - b[1] for b in bbs]
    pad = 40
    lay = Image.new("RGBA", (lw + 2 * pad, sum(lh) + spacing * (len(lines) - 1) + 2 * pad))
    d = ImageDraw.Draw(lay)
    y = pad
    for ln, b, h in zip(lines, bbs, lh):
        d.text((pad + (lw - (b[2] - b[0])) // 2 - b[0], y - b[1]), ln, font=font, fill=fill + (255,))
        y += h + spacing
    if shadow:
        sh = Image.new("RGBA", lay.size, (0, 0, 0, 0))
        sh.putalpha(lay.getchannel("A").filter(ImageFilter.GaussianBlur(16)).point(lambda v: int(v * shadow)))
        lay = Image.alpha_composite(sh, lay)
    return lay


def pill(text, size=46, bg=(255, 255, 255), fg=(24, 20, 18)):
    """Story-style caption sticker: rounded white pill, dark text."""
    font = ImageFont.truetype(F_BOLD, size)
    b = ImageDraw.Draw(Image.new("L", (1, 1))).textbbox((0, 0), text, font=font)
    tw, th = b[2] - b[0], b[3] - b[1]
    px, py, m = 34, 24, 24
    w, h = tw + 2 * px, size + 2 * py
    lay = Image.new("RGBA", (w + 2 * m, h + 2 * m))
    sh = Image.new("L", lay.size, 0)
    ImageDraw.Draw(sh).rounded_rectangle((m, m + 6, m + w, m + h + 6), radius=h // 2, fill=120)
    lay.putalpha(sh.filter(ImageFilter.GaussianBlur(10)))
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle((m, m, m + w, m + h), radius=h // 2, fill=bg + (255,))
    d.text((m + px - b[0], m + (h - th) // 2 - b[1]), text, font=font, fill=fg + (255,))
    return lay


F_EMOJI = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
_EMOJI_FONT = ImageFont.truetype(F_EMOJI, 109)       # the only size this bitmap font has


def is_emoji(ch):
    return ord(ch) >= 0x2600 and ch not in "\u200d\ufe0f"


def emoji_img(ch, px):
    im = Image.new("RGBA", (150, 150))
    ImageDraw.Draw(im).text((8, 8), ch, font=_EMOJI_FONT, embedded_color=True)
    im = im.crop(im.getbbox())
    return im.resize((max(1, int(im.width * px / im.height)), px), Image.LANCZOS)


def line_img(text, font_path, size, fill, stroke):
    """One line of outlined text; emoji characters are drawn in colour."""
    font = ImageFont.truetype(font_path, size)
    asc, desc = font.getmetrics()
    h = asc + desc + 2 * stroke
    runs, cur = [], ""
    for ch in text:
        if is_emoji(ch):
            if cur:
                runs.append(("t", cur))
            runs.append(("e", ch))
            cur = ""
        elif ch != "\ufe0f":
            cur += ch
    if cur:
        runs.append(("t", cur))
    parts = []
    for kind, val in runs:
        if kind == "e":
            parts.append(emoji_img(val, int(size * 0.95)))
        else:
            w = int(font.getlength(val)) + 2 * stroke
            im = Image.new("RGBA", (w, h))
            ImageDraw.Draw(im).text((stroke, stroke), val, font=font, fill=fill + (255,),
                                    stroke_width=stroke, stroke_fill=(18, 14, 12, 255))
            parts.append(im)
    out = Image.new("RGBA", (sum(p.width for p in parts), h))
    x = 0
    for p_ in parts:
        out.alpha_composite(p_, (x, (h - p_.height) // 2))
        x += p_.width
    return out


def stack(lines, gap=0, tilt=0, shadow=0.55):
    """Centre-stack line images, add a soft drop shadow, optionally tilt."""
    w = max(l.width for l in lines)
    h = sum(l.height for l in lines) + gap * (len(lines) - 1)
    pad = 50
    lay = Image.new("RGBA", (w + 2 * pad, h + 2 * pad))
    y = pad
    for l in lines:
        lay.alpha_composite(l, (pad + (w - l.width) // 2, y))
        y += l.height + gap
    sh = Image.new("RGBA", lay.size, (0, 0, 0, 0))
    sh.putalpha(lay.getchannel("A").filter(ImageFilter.GaussianBlur(18)).point(lambda v: int(v * shadow)))
    lay = Image.alpha_composite(sh, lay)
    if tilt:
        lay = lay.rotate(tilt, Image.BICUBIC, expand=True)
    return lay


def caption_layer(small, big, colour, tilt):
    return stack([line_img(small, F_BOLD, 58, (255, 255, 255), 7),
                  line_img(big, F_BLACK, 112, colour, 10)], gap=-6, tilt=tilt)


def paste(frame, layer, cx, cy, alpha=1.0, scale=1.0):
    if alpha <= 0.01 or scale <= 0.05:
        return
    if abs(scale - 1) > 0.005:
        layer = layer.resize((max(1, int(layer.width * scale)), max(1, int(layer.height * scale))),
                             Image.BILINEAR)
    if alpha < 0.999:
        layer = layer.copy()
        layer.putalpha(layer.getchannel("A").point(lambda v: int(v * alpha)))
    frame.alpha_composite(layer, (int(cx - layer.width / 2), int(cy - layer.height / 2)))


def vignette():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2)
    v = 1 - 0.45 * np.clip(r - 0.45, 0, 1) ** 1.6
    # darken the top a little so the hook/title text always reads
    v *= (0.78 + 0.22 * np.clip(yy / (H * 0.35), 0, 1))
    return (v[..., None] * 256).astype(np.uint16)


# ---------------------------------------------------------------- video
def build_frames(write):
    vig = vignette()
    rng = np.random.default_rng(7)
    grains = [rng.integers(-3, 4, (H // 2, W // 2, 1)).astype(np.int16) for _ in range(6)]
    hook1 = stack([line_img("NOEL NÀY 🎄", F_BLACK, 150, (255, 255, 255), 12)], tilt=3)
    hook2 = stack([line_img("đi Nhà thờ Lớn", F_BLACK, 96, Y, 10),
                   line_img("chưa?", F_BLACK, 96, Y, 10)], gap=-26, tilt=3)
    caps = {}
    for j, sg in enumerate(SEGMENTS):
        if sg["caption"]:
            caps[j] = caption_layer(*sg["caption"], tilt=-3 if j % 2 else 3)
    title = stack([line_img("NHÀ THỜ LỚN", F_BLACK, 138, (255, 255, 255), 12),
                   line_img("HÀ NỘI", F_BLACK, 176, Y, 12)], gap=-30)
    sub = stack([line_img("mùa Giáng sinh 2026 🎄", F_BOLD, 60, (255, 255, 255), 7)])
    cta = pill("tag ngay người sẽ đi cùng bạn", 52, bg=Y)
    cta_e = emoji_img("👇", 96)

    iters = [None] * len(SEGMENTS)
    total = int(round(DUR * FPS))
    for i in range(total):
        t = i / FPS
        idx = max(j for j, s in enumerate(SEGMENTS) if s["start"] <= t + 1e-9)
        seg = SEGMENTS[idx]
        last = idx == len(SEGMENTS) - 1
        ts = t - seg["start"]
        if iters[idx] is None:
            iters[idx] = segment_iter(seg, last)
        frame = next(iters[idx])
        if idx > 0:
            frame = punch(frame, 1 + 0.045 * (1 - ease_out(ts / 0.35)))   # bump on the beat
            if ts < XF:
                prev = next(iters[idx - 1], None)
                if prev is not None:
                    frame = Image.blend(prev, frame, float(ease(ts / XF)))
            elif iters[idx - 1] is not None:
                iters[idx - 1].close()
                iters[idx - 1] = None

        # look: LUT + vignette + grain
        a = np.asarray(frame)
        a = np.stack([LUT[c][a[..., c]] for c in range(3)], -1).astype(np.uint16)
        a = ((a * vig) >> 8).astype(np.int16)
        if last:                                                          # dim the outro so the title reads
            a = (a * (1 - 0.4 * ease_out(ts / 0.8))).astype(np.int16)
        a += np.repeat(np.repeat(grains[(i // 2) % len(grains)], 2, 0), 2, 1)
        frame = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")

        if idx == 0:                                                      # hook: word, then question
            out = 1 - ease_out((ts - seg["dur"] + 0.25) / 0.25)
            paste(frame, hook1, W / 2, 500, out if ts > 0.1 else 0, back_out((ts - 0.1) / 0.35))
            paste(frame, hook2, W / 2, 760, out if ts > 0.7 else 0, back_out((ts - 0.7) / 0.35))
        if idx in caps:                                                   # pop in on the beat, pulse on the next
            out = 1 - ease_out((ts - seg["dur"] + 0.15) / 0.15)
            pulse = 0.05 * np.exp(-((ts % BEAT) / 0.12)) if ts > BEAT else 0
            paste(frame, caps[idx], W / 2, 1320, out if ts > 0.1 else 0,
                  back_out((ts - 0.1) / 0.3) * (1 + pulse))
        if last:
            paste(frame, title, W / 2, 560, 1.0 if ts > 0.3 else 0, back_out((ts - 0.3) / 0.4))
            paste(frame, sub, W / 2, 800, ease_out((ts - 0.9) / 0.4))
            paste(frame, cta, W / 2, 1330, 1.0 if ts > 1.5 else 0, back_out((ts - 1.5) / 0.4))
            if ts > 1.9:
                bob = 14 * np.sin((ts - 1.9) * 2 * np.pi / BEAT)
                paste(frame, cta_e, W / 2, 1470 + bob, ease_out((ts - 1.9) / 0.3))
        write(frame.convert("RGB").tobytes())


# ---------------------------------------------------------------- audio
def lowpass(x, cutoff, order=4):
    L = 1 << int(np.ceil(np.log2(len(x) + 1)))
    f = np.fft.rfftfreq(L, 1 / SR)
    return np.fft.irfft(np.fft.rfft(x, L) / (1 + (f / cutoff) ** order), L)[: len(x)].astype(np.float32)


def highpass(x, cutoff):
    return x - lowpass(x, cutoff)


def synth_audio(path):
    n = int(DUR * SR)
    tt = np.arange(n) / SR
    rng = np.random.default_rng(3)
    music = np.zeros(n, np.float32)
    drums = np.zeros(n, np.float32)
    bells = np.zeros(n, np.float32)

    def add(buf, sig, at, gain=1.0):
        i = int(at * SR)
        if i >= n or i < 0:
            return
        sig = sig[: n - i]
        buf[i: i + len(sig)] += sig * gain

    def note(m):
        return 440 * 2 ** ((m - 69) / 12)

    def keys(freq, d):
        k = np.arange(int(d * SR)) / SR
        s = np.sin(2 * np.pi * freq * k + 0.5 * np.sin(2 * np.pi * freq * 2 * k) * np.exp(-k * 4))
        return s * np.exp(-k * 2.0) * np.minimum(k / 0.008, 1) * np.minimum((d - k) / 0.05, 1)

    def bell(freq, d=1.2):
        k = np.arange(int(d * SR)) / SR
        s = np.sin(2 * np.pi * freq * k) + 0.45 * np.sin(2 * np.pi * freq * 2.76 * k) * np.exp(-k * 6)
        s += 0.25 * np.sin(2 * np.pi * freq * 5.4 * k) * np.exp(-k * 12)
        return s * np.exp(-k * 4.5) * np.minimum(k / 0.002, 1)

    def kick():
        k = np.arange(int(0.3 * SR)) / SR
        return np.sin(2 * np.pi * np.cumsum(50 + 90 * np.exp(-k * 30)) / SR) * np.exp(-k * 11)

    def clap():
        k = np.arange(int(0.2 * SR)) / SR
        s = rng.normal(0, 1, len(k)) * (np.exp(-k / 0.04) + 0.5 * np.exp(-np.abs(k - 0.012) / 0.004))
        return highpass(lowpass(s.astype(np.float32), 6000), 900)

    def shaker(d=0.07):
        k = np.arange(int(d * SR)) / SR
        return np.diff(rng.normal(0, 1, len(k)), prepend=0) * np.exp(-k / 0.02)

    # C – Am7 – Fmaj7 – G  (bright, feel-good), one chord per bar
    chords = [[48, 60, 64, 67, 71], [45, 57, 60, 64, 67], [41, 57, 60, 64, 65], [43, 55, 59, 62, 67]]
    full_from, full_to = BAR, DUR - 2 * BAR             # drums in after the hook, out for the outro
    for b in range(int(round(DUR / BAR))):
        ch = chords[b % 4]
        at = b * BAR
        for hit, g in ((0, 1.0), (1.5, 0.7), (2.5, 0.8)):   # syncopated chord stabs
            for j, m in enumerate(ch[1:]):
                add(music, keys(note(m + 12), BEAT * 1.4), at + hit * BEAT + j * 0.012, 0.075 * g)
        for hit in (0, 1.5, 2, 3.5):                         # bouncy bass
            add(music, keys(note(ch[0]), BEAT * 0.9), at + hit * BEAT, 0.3)

    # glockenspiel hook (C major pentatonic) — a little Christmas sparkle
    mel = [84, None, 79, 81, None, 84, 88, None, 86, None, 84, 81, None, 79, 81, None]
    for i in range(int(DUR / (BEAT / 2))):
        at = i * BEAT / 2
        m = mel[i % len(mel)]
        if m is not None and (at >= BAR / 2):
            add(bells, bell(note(m)), at, 0.07 if at >= full_from else 0.05)

    for i in range(int(round(DUR / BEAT))):
        at = i * BEAT
        if full_from <= at < full_to:
            add(drums, kick(), at, 0.75)
            if i % 2 == 1:
                add(drums, clap(), at, 0.3)
        elif at >= full_to and i % 4 == 0:
            add(drums, kick(), at, 0.45)
    for i in range(int(DUR / (BEAT / 2))):
        at = i * BEAT / 2
        if full_from <= at < full_to:
            add(drums, shaker(), at + (0.03 if i % 2 else 0), 0.09 if i % 2 else 0.05)
    # sleigh-bell jingle on the off-beats
    for i in range(int(round(DUR / BEAT))):
        at = i * BEAT + BEAT / 2
        if full_from <= at < full_to:
            k = np.arange(int(0.12 * SR)) / SR
            j = sum(np.sin(2 * np.pi * f * k) for f in (5200, 6100, 7350, 8200)) * np.exp(-k / 0.03)
            add(drums, j.astype(np.float32), at, 0.012)
    # riser into the drop at bar 2
    k = tt[: int(BAR * SR)]
    riser = highpass((rng.normal(0, 1, len(k)) * (k / BAR) ** 3).astype(np.float32), 1500) * 0.12
    drums[: len(k)] += riser

    ph = (tt % BEAT) / BEAT
    duck = np.where((tt >= full_from) & (tt < full_to), 0.6 + 0.4 * np.clip(ph * 2.2, 0, 1), 1.0)
    mix = lowpass(music, 5000) * duck + drums + bells

    ir_len = int(1.5 * SR)
    ir = rng.normal(0, 1, ir_len) * np.exp(-np.arange(ir_len) / SR / 0.4)
    ir /= np.sqrt((ir ** 2).sum())
    L = 1 << int(np.ceil(np.log2(n + ir_len)))
    wet = np.fft.irfft(np.fft.rfft(mix + bells, L) * np.fft.rfft(ir, L), L)[:n]
    out = mix + wet * 0.22
    out *= np.clip(tt / 0.3, 0, 1) * np.clip((DUR - tt) / 1.5, 0, 1)
    out = np.tanh(out * 1.3)
    out /= np.abs(out).max() * 1.1
    stereo = np.stack([out, np.roll(out, 350) * 0.97], 1)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes((stereo * 32767).astype(np.int16).tobytes())


def main():
    os.makedirs(OUT, exist_ok=True)
    wav = os.path.join(OUT, "soundtrack.wav")
    mp4 = os.path.join(OUT, "nha-tho-lon-reel.mp4")
    synth_audio(wav)
    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", wav, "-c:v", "libx264", "-preset", "medium", "-crf", "22",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
           "-movflags", "+faststart", "-shortest", mp4]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    build_frames(p.stdin.write)
    p.stdin.close()
    p.wait()
    os.remove(wav)
    print("wrote", mp4)


if __name__ == "__main__":
    main()
