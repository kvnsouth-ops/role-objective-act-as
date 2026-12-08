#!/usr/bin/env python3
"""Beat-synced 9:16 short video: "Hồ Gươm về đêm".

Builds a 16 s, 1080x1920, 30 fps video from the photos in ./photos and a
120 BPM soundtrack synthesised here (no copyrighted music), so every cut,
zoom punch and flash lands exactly on a beat.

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
BPM = 120
BEAT = 60 / BPM            # 0.5 s
DUR = 16.0                 # 8 bars of 4/4
SR = 44100
FONT_BLACK = "/usr/share/fonts/opentype/inter/InterDisplay-Black.otf"
FONT_BOLD = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
FONT_MED = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"

# ---------------------------------------------------------------- timeline
# (photo, start, dur, zoom_from, zoom_to, (cx,cy) from, (cx,cy) to, label, punch)
SEGMENTS = [
    # Hook: build-up, slow push in (frame 0 == last frame -> seamless loop)
    ("IMG_1107", 0.0, 2.0, 1.00, 1.12, (0.40, 0.62), (0.40, 0.64), None, False),
    # Drop: one photo per 2 beats, zoom punch on every beat
    ("IMG_1089", 2.0, 1.0, 1.05, 1.15, (0.38, 0.55), (0.58, 0.55), "Cầu Thê Húc", True),
    ("IMG_1112", 3.0, 1.0, 1.18, 1.05, (0.50, 0.55), (0.50, 0.52), "Cổng đền Ngọc Sơn", True),
    ("IMG_1097", 4.0, 1.0, 1.25, 1.45, (0.55, 0.70), (0.62, 0.72), "Tháp Rùa giữa lòng hồ", True),
    ("IMG_1101", 5.0, 1.0, 1.05, 1.12, (0.50, 0.55), (0.72, 0.55), "Đền Ngọc Sơn", True),
    ("IMG_1105", 6.0, 1.0, 1.15, 1.03, (0.42, 0.55), (0.42, 0.52), "Ven hồ lên đèn", True),
    ("IMG_1110", 7.0, 1.0, 1.03, 1.15, (0.50, 0.50), (0.45, 0.55), "Cây cổ thụ soi bóng", True),
    ("IMG_1106", 8.0, 1.0, 1.12, 1.02, (0.46, 0.62), (0.46, 0.60), "Tháp Rùa dưới tán lá", True),
    # Speed section: cut every beat with a big word
    ("IMG_1089", 9.0, 0.5, 1.25, 1.10, (0.50, 0.55), (0.50, 0.55), None, True),
    ("IMG_1097", 9.5, 0.5, 1.50, 1.35, (0.62, 0.72), (0.62, 0.72), None, True),
    ("IMG_1101", 10.0, 0.5, 1.25, 1.10, (0.70, 0.55), (0.70, 0.55), None, True),
    ("IMG_1106", 10.5, 0.5, 1.25, 1.10, (0.46, 0.62), (0.46, 0.62), None, True),
    # Outro: pull back to exactly the first frame
    ("IMG_1107", 11.0, 5.0, 1.30, 1.00, (0.40, 0.66), (0.40, 0.62), None, False),
]
BIG_WORDS = [(9.0, "HỒ"), (9.5, "HOÀN"), (10.0, "KIẾM"), (10.5, "HÀ NỘI")]


def ease(u):  # easeInOutSine
    return 0.5 - 0.5 * np.cos(np.pi * min(max(u, 0.0), 1.0))


def ease_out(u):
    u = min(max(u, 0.0), 1.0)
    return 1 - (1 - u) ** 3


# ---------------------------------------------------------------- photos
def grade(im):
    """Warm/teal night grade + contrast, done once per photo."""
    a = np.asarray(im).astype(np.float32) / 255.0
    lum = a @ np.array([0.299, 0.587, 0.114], np.float32)
    a = (a - 0.5) * 1.12 + 0.5                                   # contrast
    shadow = np.clip(1 - lum * 2.2, 0, 1)[..., None]
    high = np.clip(lum * 1.6 - 0.6, 0, 1)[..., None]
    a += shadow * np.array([-0.02, 0.01, 0.045], np.float32)    # teal shadows
    a += high * np.array([0.05, 0.02, -0.03], np.float32)       # amber highlights
    g = a.mean(axis=2, keepdims=True)
    a = g + (a - g) * 1.15                                      # saturation
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))


def load_photos():
    out = {}
    for name in {s[0] for s in SEGMENTS}:
        im = Image.open(os.path.join(HERE, "photos", name + ".jpg")).convert("RGB")
        out[name] = grade(im)
    return out


def render_photo(im, zoom, cx, cy, shake=(0, 0)):
    sw, sh = im.size
    k = max(W / sw, H / sh)
    vw, vh = W / (k * zoom), H / (k * zoom)
    x = min(max(cx * sw + shake[0] - vw / 2, 0), sw - vw)
    y = min(max(cy * sh + shake[1] - vh / 2, 0), sh - vh)
    return im.transform((W, H), Image.EXTENT, (x, y, x + vw, y + vh), Image.BILINEAR)


# ---------------------------------------------------------------- overlays
def text_layer(lines, font_path, size, fill=(255, 255, 255), stroke=0, shadow=True,
               spacing=12, align="center"):
    font = ImageFont.truetype(font_path, size)
    tmp = ImageDraw.Draw(Image.new("L", (1, 1)))
    bbs = [tmp.textbbox((0, 0), ln, font=font, stroke_width=stroke) for ln in lines]
    lw = max(b[2] - b[0] for b in bbs)
    lh = [b[3] - b[1] for b in bbs]
    pad = 40
    lay = Image.new("RGBA", (lw + 2 * pad, sum(lh) + spacing * (len(lines) - 1) + 2 * pad))
    d = ImageDraw.Draw(lay)
    y = pad
    for ln, b, h in zip(lines, bbs, lh):
        w = b[2] - b[0]
        x = pad + ((lw - w) // 2 if align == "center" else 0)
        d.text((x - b[0], y - b[1]), ln, font=font, fill=fill + (255,),
               stroke_width=stroke, stroke_fill=(0, 0, 0, 255))
        y += h + spacing
    if shadow:
        sh = Image.new("RGBA", lay.size, (0, 0, 0, 0))
        sh.putalpha(lay.getchannel("A").filter(ImageFilter.GaussianBlur(14)).point(lambda v: int(v * 0.75)))
        lay = Image.alpha_composite(sh, lay)
    return lay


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
    """Location tag: amber pin dot + text, left aligned."""
    t = text_layer([text], FONT_BOLD, 58)
    lay = Image.new("RGBA", (t.width + 60, t.height))
    d = ImageDraw.Draw(lay)
    cy = t.height // 2
    d.ellipse((30, cy - 16, 62, cy + 16), fill=(255, 176, 64, 255))
    d.ellipse((40, cy - 6, 52, cy + 6), fill=(30, 20, 10, 255))
    lay.alpha_composite(t, (50, 0))
    return lay


def vignette():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2)
    v = 1 - 0.55 * np.clip(r - 0.45, 0, 1) ** 1.6
    return v[..., None].astype(np.float32)


# ---------------------------------------------------------------- video
def build_frames(photos, write):
    vig = vignette()
    rng = np.random.default_rng(7)
    grains = [rng.normal(0, 2.5, (H // 2, W // 2, 1)).astype(np.float32) for _ in range(6)]
    hook = text_layer(["POV: một tối", "lang thang", "quanh Hồ Gươm"], FONT_BLACK, 92, spacing=18)
    labels = {s[7]: label_layer(s[7]) for s in SEGMENTS if s[7]}
    words = {t: text_layer([w], FONT_BLACK, 230, stroke=0) for t, w in BIG_WORDS}
    title = text_layer(["Hồ Hoàn Kiếm"], FONT_BLACK, 120)
    sub = text_layer(["Hà Nội · về đêm"], FONT_MED, 60, fill=(255, 214, 150))
    cta = text_layer(["Lưu lại cho chuyến đi Hà Nội nhé"], FONT_BOLD, 50)

    n = int(DUR * FPS)
    for i in range(n):
        t = i / FPS
        seg = next(s for s in SEGMENTS if s[1] <= t < s[1] + s[2] + 1e-9) if t < DUR else SEGMENTS[-1]
        name, st, du, z0, z1, c0, c1, label, punch = seg
        u = (t - st) / du
        e = ease(u)
        zoom = z0 + (z1 - z0) * e
        cx = c0[0] + (c1[0] - c0[0]) * e
        cy = c0[1] + (c1[1] - c0[1]) * e
        tb = t % BEAT                                  # time since last beat
        shake = (0, 0)
        if punch:
            zoom *= 1 + 0.07 * np.exp(-tb / 0.09)      # zoom punch on every beat
            if tb < 0.1:
                shake = tuple(rng.normal(0, 10, 2))
        frame = render_photo(photos[name], zoom, cx, cy, shake)

        # tone: vignette + grain + beat-flash
        a = np.asarray(frame).astype(np.float32)
        a *= vig
        g = grains[i % len(grains)]
        a += np.repeat(np.repeat(g, 2, 0), 2, 1)
        ts = t - st
        if punch and ts < 0.1:                         # white flash on each cut
            a += (1 - ts / 0.1) * (110 if t >= 9 else 70)
        if 1.6 <= t < 2.0:                             # build-up: dim + flash into drop
            a *= 1 - 0.35 * (t - 1.6) / 0.4
        frame = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")

        # text
        if t < 2.0:
            al = ease_out((t - 0.15) / 0.3) * (1 - ease_out((t - 1.75) / 0.2))
            sc = 0.9 + 0.1 * ease_out((t - 0.15) / 0.35)
            paste(frame, hook, W / 2, 520, al, sc)
        if label:
            al = ease_out(ts / 0.18) * (1 - ease_out((ts - 0.85) / 0.15))
            lay = labels[label]
            x = 70 + lay.width / 2 - 40 * (1 - ease_out(ts / 0.25))
            paste(frame, lay, x, 1330, al)
        for wt, _ in BIG_WORDS:
            if wt <= t < wt + BEAT:
                k = (t - wt) / BEAT
                paste(frame, words[wt], W / 2, H * 0.44, 1.0, 1.25 - 0.25 * ease_out(k * 3))
        if t >= 11.0:
            to = t - 11.0
            fade = 1 - ease_out((t - 15.0) / 0.6)      # clean frame at the end -> loop
            paste(frame, title, W / 2, 470, ease_out((to - 0.3) / 0.5) * fade,
                  0.92 + 0.08 * ease_out((to - 0.3) / 0.6))
            paste(frame, sub, W / 2, 590, ease_out((to - 0.7) / 0.5) * fade)
            paste(frame, cta, W / 2, 1330, ease_out((to - 1.6) / 0.5) * fade)
        write(frame.convert("RGB").tobytes())


# ---------------------------------------------------------------- audio
def synth_audio(path):
    n = int(DUR * SR)
    tt = np.arange(n) / SR
    mix = np.zeros(n, np.float32)
    rng = np.random.default_rng(1)

    def add(sig, at, gain=1.0):
        i = int(at * SR)
        if i >= n:
            return
        sig = sig[: n - i]
        mix[i: i + len(sig)] += sig * gain

    def env(d, a=0.005, r=None):
        k = np.arange(int(d * SR)) / SR
        e = np.minimum(k / a, 1)
        return e * np.exp(-k / (r or d / 4))

    def kick():
        k = np.arange(int(0.35 * SR)) / SR
        f = 45 + 110 * np.exp(-k * 28)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-k * 9)

    def clap():
        d = 0.22
        return rng.normal(0, 1, int(d * SR)) * env(d, 0.002, 0.045)

    def hat(d=0.05):
        s = rng.normal(0, 1, int(d * SR))
        s = np.diff(s, prepend=0)                     # crude high-pass
        return s * env(d, 0.001, 0.012)

    def pluck(freq, d=0.6):
        k = np.arange(int(d * SR)) / SR
        s = sum(np.sin(2 * np.pi * freq * h * k) / h ** 1.3 for h in range(1, 6))
        return s * np.exp(-k * 6) * np.minimum(k / 0.003, 1)

    def note(m):
        return 440 * 2 ** ((m - 69) / 12)

    chords = [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]]   # Am F C G
    bars = int(DUR / (4 * BEAT))
    pad = np.zeros(n, np.float32)
    bass = np.zeros(n, np.float32)
    for b in range(bars):
        ch = chords[b % 4]
        s0, s1 = int(b * 2 * SR), int((b + 1) * 2 * SR)
        k = tt[s0:s1]
        for m in ch:
            for det in (-0.12, 0.12):
                pad[s0:s1] += np.sin(2 * np.pi * note(m + 12 + det) * k) * 0.08
        bass[s0:s1] = np.sin(2 * np.pi * note(ch[0] - 12) * k) * 0.35
    # sidechain pumping in the drop
    beat_ph = (tt % BEAT) / BEAT
    pump = np.where((tt >= 2) & (tt < 11), 0.35 + 0.65 * np.clip(beat_ph * 2.5, 0, 1), 1.0)
    fade_in = np.clip(tt / 1.5, 0, 1)
    mix += pad * pump * fade_in
    mix += bass * pump * ((tt >= 2) & (tt < 11))

    # pentatonic pluck melody (A C D E G), 8th notes
    mel = [69, 72, 76, 74, 72, 69, 67, 69, 72, 74, 76, 79, 76, 74, 72, 74]
    for i in range(int(DUR / (BEAT / 2))):
        at = i * BEAT / 2
        if (at < 2 and i % 2) or (at >= 11 and i % 2):
            continue
        add(pluck(note(mel[i % len(mel)])), at, 0.12 if at >= 2 else 0.07)

    # drums
    for i in range(int(DUR / BEAT)):
        at = i * BEAT
        if 2 <= at < 11:
            add(kick(), at, 0.9)
            if i % 2 == 1:
                add(clap(), at, 0.35)
        if 11 <= at < 15 and i % 4 == 0:
            add(kick(), at, 0.5)
    for i in range(int(DUR / (BEAT / 2))):
        at = i * BEAT / 2
        if 2 <= at < 9:
            add(hat(), at + (0.02 if i % 2 else 0), 0.18 if i % 2 else 0.1)
    for i in range(int(2 / (BEAT / 4))):            # 16th roll in speed section
        at = 9 + i * BEAT / 4
        add(hat(), at, 0.15)
        add(clap()[: int(0.08 * SR)], at, 0.05 + 0.25 * i / 16)
    # riser into the drop + reverse-cymbal swell
    k = tt[: int(2 * SR)]
    riser = rng.normal(0, 1, len(k)) * (k / 2) ** 3 * 0.25
    riser += np.sin(2 * np.pi * np.cumsum(200 + 900 * (k / 2) ** 2) / SR) * (k / 2) ** 2 * 0.06
    mix[: len(k)] += riser
    add(rng.normal(0, 1, int(0.4 * SR)) * np.linspace(0, 1, int(0.4 * SR)) ** 3 * 0.2, 10.6)
    add(kick() * 1.2, 11.0)                          # impact on the outro

    # cheap reverb (FFT conv with decaying noise)
    ir_len = int(1.2 * SR)
    ir = rng.normal(0, 1, ir_len) * np.exp(-np.arange(ir_len) / SR / 0.35)
    ir /= np.sqrt((ir ** 2).sum())
    L = 1 << int(np.ceil(np.log2(n + ir_len)))
    wet = np.fft.irfft(np.fft.rfft(mix, L) * np.fft.rfft(ir, L), L)[:n]
    out = mix + wet * 0.25
    out *= np.clip((DUR - tt) / 0.6, 0, 1) * 0.6 + 0.4   # soft tail so the loop stays smooth
    out = np.tanh(out * 1.4)
    out /= np.abs(out).max() * 1.05
    stereo = np.stack([out, np.roll(out, 300) * 0.98], 1)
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
           "-i", wav, "-c:v", "libx264", "-preset", "medium", "-crf", "21",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
           "-movflags", "+faststart", "-shortest", mp4]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    build_frames(photos, p.stdin.write)
    p.stdin.close()
    p.wait()
    print("wrote", mp4)


if __name__ == "__main__":
    main()
