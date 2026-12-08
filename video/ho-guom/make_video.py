#!/usr/bin/env python3
"""Chill 9:16 short video: "Hồ Gươm về đêm".

Builds a ~28 s, 1080x1920, 30 fps video from the photos in ./photos and an
80 BPM lofi soundtrack synthesised here (no copyrighted music). Each photo
holds for one bar (3 s) with a slow Ken Burns move and a soft cross-dissolve
that starts on the downbeat. The last frame equals the first -> seamless loop.

Usage:  python3 make_video.py            -> out/ho-guom-reel.mp4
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
BPM = 80
BEAT = 60 / BPM            # 0.75 s
BAR = 4 * BEAT             # 3 s
XF = 1.0                   # cross-dissolve length (s)
SR = 44100
FONT_BLACK = "/usr/share/fonts/opentype/inter/InterDisplay-Bold.otf"
FONT_BOLD = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
FONT_MED = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"

# ---------------------------------------------------------------- timeline
# (photo, bars, zoom_from, zoom_to, (cx,cy) from, (cx,cy) to, label)
PLAN = [
    ("IMG_1107", 1.0, 1.00, 1.08, (0.40, 0.62), (0.40, 0.63), None),            # hook
    ("IMG_1089", 1.0, 1.04, 1.10, (0.40, 0.56), (0.56, 0.56), "Cầu Thê Húc"),
    ("IMG_1112", 1.0, 1.10, 1.02, (0.50, 0.55), (0.50, 0.53), "Cổng đền Ngọc Sơn"),
    ("IMG_1097", 1.0, 1.25, 1.38, (0.56, 0.70), (0.61, 0.71), "Tháp Rùa giữa lòng hồ"),
    ("IMG_1101", 1.0, 1.04, 1.08, (0.52, 0.55), (0.70, 0.55), "Đền Ngọc Sơn"),
    ("IMG_1105", 1.0, 1.10, 1.02, (0.42, 0.55), (0.42, 0.53), "Ven hồ lên đèn"),
    ("IMG_1110", 1.0, 1.02, 1.10, (0.50, 0.50), (0.47, 0.54), "Cây cổ thụ soi bóng"),
    ("IMG_1106", 1.0, 1.08, 1.00, (0.46, 0.62), (0.46, 0.61), "Tháp Rùa dưới tán lá"),
    ("IMG_1107", 1.5, 1.14, 1.00, (0.40, 0.64), (0.40, 0.62), None),            # outro -> loop
]
SEGMENTS, _t = [], 0.0
for name, bars, z0, z1, c0, c1, label in PLAN:
    SEGMENTS.append((name, _t, bars * BAR, z0, z1, c0, c1, label))
    _t += bars * BAR
DUR = _t                   # 28.5 s


def ease(u):  # easeInOutSine
    return 0.5 - 0.5 * np.cos(np.pi * min(max(u, 0.0), 1.0))


def ease_out(u):
    u = min(max(u, 0.0), 1.0)
    return 1 - (1 - u) ** 3


# ---------------------------------------------------------------- photos
def grade(im):
    """Soft warm/teal night grade, done once per photo."""
    a = np.asarray(im).astype(np.float32) / 255.0
    lum = a @ np.array([0.299, 0.587, 0.114], np.float32)
    a = (a - 0.5) * 1.05 + 0.5
    shadow = np.clip(1 - lum * 2.2, 0, 1)[..., None]
    high = np.clip(lum * 1.6 - 0.6, 0, 1)[..., None]
    a += shadow * np.array([-0.015, 0.01, 0.04], np.float32)
    a += high * np.array([0.045, 0.02, -0.025], np.float32)
    a = a * 0.96 + 0.02                                         # lifted blacks, faded look
    g = a.mean(axis=2, keepdims=True)
    a = g + (a - g) * 1.08
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))


def load_photos():
    out = {}
    for name in {s[0] for s in SEGMENTS}:
        im = Image.open(os.path.join(HERE, "photos", name + ".jpg")).convert("RGB")
        out[name] = grade(im)
    return out


def render_photo(im, zoom, cx, cy):
    sw, sh = im.size
    k = max(W / sw, H / sh)
    vw, vh = W / (k * zoom), H / (k * zoom)
    x = min(max(cx * sw - vw / 2, 0), sw - vw)
    y = min(max(cy * sh - vh / 2, 0), sh - vh)
    return im.transform((W, H), Image.EXTENT, (x, y, x + vw, y + vh), Image.BILINEAR)


def segment_frame(photos, seg, t, last):
    name, st, du, z0, z1, c0, c1, _ = seg
    span = du if last else du + XF     # motion continues through the dissolve
    e = ease((t - st) / span)
    return render_photo(photos[name], z0 + (z1 - z0) * e,
                        c0[0] + (c1[0] - c0[0]) * e, c0[1] + (c1[1] - c0[1]) * e)


# ---------------------------------------------------------------- overlays
def text_layer(lines, font_path, size, fill=(255, 255, 255), spacing=12, tracking=0):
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
        x = pad + (lw - (b[2] - b[0])) // 2
        d.text((x - b[0], y - b[1]), ln, font=font, fill=fill + (255,))
        y += h + spacing
    sh = Image.new("RGBA", lay.size, (0, 0, 0, 0))
    sh.putalpha(lay.getchannel("A").filter(ImageFilter.GaussianBlur(16)).point(lambda v: int(v * 0.7)))
    return Image.alpha_composite(sh, lay)


def paste(frame, layer, cx, cy, alpha=1.0, scale=1.0):
    if alpha <= 0.01:
        return
    if abs(scale - 1) > 0.005:
        layer = layer.resize((max(1, int(layer.width * scale)), max(1, int(layer.height * scale))),
                             Image.BILINEAR)
    if alpha < 0.999:
        layer = layer.copy()
        layer.putalpha(layer.getchannel("A").point(lambda v: int(v * alpha)))
    frame.alpha_composite(layer, (int(cx - layer.width / 2), int(cy - layer.height / 2)))


def label_layer(text):
    t = text_layer([text], FONT_BOLD, 52)
    lay = Image.new("RGBA", (t.width + 50, t.height))
    d = ImageDraw.Draw(lay)
    cy = t.height // 2
    d.ellipse((30, cy - 9, 48, cy + 9), fill=(255, 190, 110, 255))
    lay.alpha_composite(t, (40, 0))
    return lay


def vignette():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2)
    v = 1 - 0.5 * np.clip(r - 0.45, 0, 1) ** 1.6
    return v[..., None].astype(np.float32)


# ---------------------------------------------------------------- video
def build_frames(photos, write):
    vig = vignette()
    rng = np.random.default_rng(7)
    grains = [rng.normal(0, 1.5, (H // 2, W // 2, 1)).astype(np.float32) for _ in range(6)]
    hook = text_layer(["POV: một tối", "chậm lại ở Hồ Gươm"], FONT_BLACK, 88, spacing=20)
    labels = {s[7]: label_layer(s[7]) for s in SEGMENTS if s[7]}
    title = text_layer(["Hồ Hoàn Kiếm"], FONT_BLACK, 112)
    sub = text_layer(["Hà Nội · về đêm"], FONT_MED, 58, fill=(255, 214, 150))
    cta = text_layer(["Lưu lại cho chuyến đi Hà Nội nhé"], FONT_BOLD, 48)
    out_seg = SEGMENTS[-1]

    for i in range(int(round(DUR * FPS))):
        t = i / FPS
        idx = next(j for j, s in enumerate(SEGMENTS) if t < s[1] + s[2] or j == len(SEGMENTS) - 1)
        seg = SEGMENTS[idx]
        last = idx == len(SEGMENTS) - 1
        ts = t - seg[1]
        frame = segment_frame(photos, seg, t, last)
        if idx > 0 and ts < XF:                        # soft dissolve from previous photo
            prev = segment_frame(photos, SEGMENTS[idx - 1], t, False)
            frame = Image.blend(prev, frame, float(ease(ts / XF)))

        a = np.asarray(frame).astype(np.float32) * vig
        a += np.repeat(np.repeat(grains[(i // 2) % len(grains)], 2, 0), 2, 1)
        frame = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")

        if t < BAR:                                    # hook text
            al = ease_out((t - 0.4) / 0.8) * (1 - ease_out((t - BAR + 0.6) / 0.6))
            paste(frame, hook, W / 2, 520 - 20 * ease_out((t - 0.4) / 1.0), al)
        label = seg[7]
        if label:
            al = ease_out((ts - 0.7) / 0.7) * (1 - ease_out((ts - seg[2] + 0.5) / 0.5))
            lay = labels[label]
            paste(frame, lay, 70 + lay.width / 2, 1330 + 18 * (1 - ease_out((ts - 0.7) / 1.0)), al)
        if idx == len(SEGMENTS) - 1:                   # outro text, gone before the loop point
            fade = 1 - ease_out((t - (DUR - 1.2)) / 0.8)
            paste(frame, title, W / 2, 470, ease_out((ts - 0.6) / 0.9) * fade)
            paste(frame, sub, W / 2, 590, ease_out((ts - 1.0) / 0.9) * fade)
            paste(frame, cta, W / 2, 1330, ease_out((ts - 1.5) / 0.9) * fade)
        write(frame.convert("RGB").tobytes())


# ---------------------------------------------------------------- audio
def lowpass(x, cutoff):
    """Gentle 2-pole-like low-pass done in the frequency domain."""
    L = 1 << int(np.ceil(np.log2(len(x) + 1)))
    f = np.fft.rfftfreq(L, 1 / SR)
    g = 1 / (1 + (f / cutoff) ** 4)
    return np.fft.irfft(np.fft.rfft(x, L) * g, L)[: len(x)].astype(np.float32)


def synth_audio(path):
    n = int(DUR * SR)
    tt = np.arange(n) / SR
    mix = np.zeros(n, np.float32)
    rng = np.random.default_rng(1)

    def add(sig, at, gain=1.0, buf=None):
        buf = mix if buf is None else buf
        i = int(at * SR)
        if i >= n:
            return
        sig = sig[: n - i]
        buf[i: i + len(sig)] += sig * gain

    def kick():
        k = np.arange(int(0.4 * SR)) / SR
        f = 48 + 70 * np.exp(-k * 22)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-k * 8)

    def snare():
        d = 0.25
        k = np.arange(int(d * SR)) / SR
        s = rng.normal(0, 1, len(k)) * np.exp(-k / 0.05)
        return lowpass(s, 3500) * 1.6 + np.sin(2 * np.pi * 190 * k) * np.exp(-k / 0.03) * 0.4

    def hat():
        d = 0.06
        k = np.arange(int(d * SR)) / SR
        s = np.diff(rng.normal(0, 1, len(k)), prepend=0)
        return s * np.exp(-k / 0.015)

    def keys(freq, d):
        """Soft electric-piano-like tone."""
        k = np.arange(int(d * SR)) / SR
        s = np.sin(2 * np.pi * freq * k + 0.6 * np.sin(2 * np.pi * freq * 2 * k) * np.exp(-k * 3))
        s += 0.25 * np.sin(2 * np.pi * freq * 2 * k) * np.exp(-k * 4)
        return s * np.exp(-k * 1.3) * np.minimum(k / 0.01, 1) * np.minimum((d - k) / 0.1, 1)

    def note(m):
        return 440 * 2 ** ((m - 69) / 12)

    # Fmaj7 - Em7 - Dm7 - Cmaj7, one chord per bar
    chords = [[53, 57, 60, 64], [52, 55, 59, 62], [50, 53, 57, 60], [48, 52, 55, 59]]
    bars = int(np.ceil(DUR / BAR))
    music = np.zeros(n, np.float32)
    for b in range(bars):
        ch = chords[b % 4]
        at = b * BAR
        for j, m in enumerate(ch):                     # gently strummed chord
            add(keys(note(m + 12), BAR + 0.3), at + j * 0.025, 0.09, music)
        add(keys(note(ch[0] - 12), BAR), at, 0.22, music)          # bass
        add(keys(note(ch[0] - 12 + 7), BEAT * 1.5), at + BEAT * 2.5, 0.12, music)

    # sparse pentatonic melody (C D E G A), with rests
    mel = [None, 76, 79, 81, None, 79, 76, 74, None, 72, 74, 76, None, None, 79, 76]
    for i in range(int(DUR / (BEAT / 2))):
        at = i * BEAT / 2 + (0.04 if i % 2 else 0)    # lazy swing
        m = mel[i % len(mel)]
        if m is None or at < BAR or at > DUR - BAR:
            continue
        add(keys(note(m), 0.9), at, 0.06, music)

    # drums: start after the hook, drop out for the outro
    drums = np.zeros(n, np.float32)
    for i in range(int(DUR / BEAT)):
        at = i * BEAT
        if not (BAR <= at < DUR - 1.5 * BAR):
            continue
        b = i % 4
        if b == 0 or (b == 2 and i % 8 == 6):
            add(kick(), at, 0.55, drums)
        if b == 3 and i % 8 == 7:
            add(kick(), at + BEAT / 2 + 0.04, 0.35, drums)
        if b in (1, 3):
            add(snare(), at + 0.02, 0.22, drums)
    for i in range(int(DUR / (BEAT / 2))):
        at = i * BEAT / 2 + (0.05 if i % 2 else 0)
        if BAR <= at < DUR - 1.5 * BAR:
            add(hat(), at, 0.06 if i % 2 else 0.1, drums)

    # side-chain-ish breathing on the music
    ph = (tt % BEAT) / BEAT
    breathe = np.where((tt >= BAR) & (tt < DUR - 1.5 * BAR), 0.75 + 0.25 * np.clip(ph * 2, 0, 1), 1.0)
    mix += lowpass(music * breathe, 3200)
    mix += drums

    # vinyl crackle + soft noise bed
    crackle = np.zeros(n, np.float32)
    pops = rng.integers(0, n, int(DUR * 12))
    crackle[pops] = rng.normal(0, 1, len(pops))
    mix += lowpass(crackle, 4000) * 0.5 + lowpass(rng.normal(0, 1, n), 1200) * 0.012

    # reverb (FFT conv with decaying noise)
    ir_len = int(2.0 * SR)
    ir = rng.normal(0, 1, ir_len) * np.exp(-np.arange(ir_len) / SR / 0.6)
    ir /= np.sqrt((ir ** 2).sum())
    L = 1 << int(np.ceil(np.log2(n + ir_len)))
    wet = np.fft.irfft(np.fft.rfft(mix, L) * np.fft.rfft(ir, L), L)[:n]
    out = mix + wet * 0.3
    out *= np.clip(tt / 0.8, 0, 1) * np.clip((DUR - tt) / 1.5, 0, 1) * 0.7 + 0.3
    out = np.tanh(out * 1.2)
    out /= np.abs(out).max() * 1.1
    stereo = np.stack([out, np.roll(out, 400) * 0.97], 1)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes((stereo * 32767).astype(np.int16).tobytes())


def main():
    os.makedirs(OUT, exist_ok=True)
    wav = os.path.join(OUT, "soundtrack.wav")
    mp4 = os.path.join(OUT, "ho-guom-reel.mp4")
    synth_audio(wav)
    photos = load_photos()
    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", wav, "-c:v", "libx264", "-preset", "medium", "-crf", "23",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
           "-movflags", "+faststart", "-shortest", mp4]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    build_frames(photos, p.stdin.write)
    p.stdin.close()
    p.wait()
    os.remove(wav)
    print("wrote", mp4)


if __name__ == "__main__":
    main()
