// Kioxia → Vietnam sales flow, with Tacoma as the hub. Built with the Anatomy kit.
// Usage: ANATOMY=/path/to/anatomy node build.mjs [--light]
import { writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const ROOT = process.env.ANATOMY;
if (!ROOT) throw new Error("Set ANATOMY to the unpacked anatomy skill folder");
const k = await import(pathToFileURL(join(ROOT, "kit/iso-kit.mjs")).href);
const { kitScript } = await import(pathToFileURL(join(ROOT, "scripts/inline-kit.mjs")).href);

const HERE = dirname(fileURLToPath(import.meta.url));
const theme = process.argv.includes("--light") ? "light" : "dark";
const WIDTH = 640, HEIGHT = 440;

// ---------- the model: who sits where in the chain ----------
const CHANNELS = [
  { n: 1, name: "MWG" },
  { n: 2, name: "Phong Vũ" },
  { n: 3, name: "Vinago" },
  { n: 4, name: "Đại lý khác" },
];
const STAGES = [
  "KISG xuất hàng",
  "Tacoma điều phối",
  "giao vào kênh",
  "lên kệ, bán ra",
  "sell-out, WOS về Tacoma",
  "Tacoma báo cáo, lên đơn",
];

// ---------- world layout (units ≈ px, z up) ----------
const PLATE = { x: -182, y: -100, w: 364, d: 200, r: 10 };
const PLATE_H = 12, FOOT_H = 5;
const RACK = { x: -168, y: -21, w: 42, d: 42, r: 3 };
const RACK_TOP = 74;
const GATE = { x: -126, y: -12, w: 14, d: 24, r: 2 };
const BELT = { x: -112, y: -11, w: 82, d: 22, r: 2 };
const BELT_Z = 10.5;
const HUB = [12, 0];
const HUB_R = 26, PED_R = 31, HUB_Z = 6, HUB_TOP = 14;
const GAUGE = [12, -66];
const GAUGE_Z = 36, GAUGE_R = 14, GAUGE_TOP = 41;
const BIN_X = 120, BIN_W = 32, BIN_D = 28, BIN_H = 12;
const BIN_Y = [-66, -22, 22, 66];
const CHUTE_Z = 12, CHUTE_HALF = 5;

const P = k.fitProjection(
  [...k.boxCorners(PLATE, -PLATE_H - FOOT_H, 0), [RACK.x, RACK.y, RACK_TOP + 4], [GAUGE[0], GAUGE[1], GAUGE_TOP + 2]],
  WIDTH, HEIGHT, { pad: 26, azimuth: 40 },
);
const at = (p) => k.iso(p, P);
const S = (paths, style) => k.solidSvg(paths, style);
const L = (d, style) => k.lineSvg(d, style);
const D = (points, style) => k.dotsSvg(points, style);
const depth = (x, y, z = 0) => k.depthOf([x, y, z], P);
const byDepth = (items, key) => [...items].sort((a, b) => key(a) - key(b));

// a flat strip between two floor points, as a convex ring
const strip = (a, b, half) => {
  const dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy);
  const nx = (-dy / len) * half, ny = (dx / len) * half;
  return [[a[0] + nx, a[1] + ny], [b[0] + nx, b[1] + ny], [b[0] - nx, b[1] - ny], [a[0] - nx, a[1] - ny]];
};

const chutes = BIN_Y.map((c) => {
  const end = [BIN_X + 3, c];
  const dir = Math.atan2(c - HUB[1], end[0] - HUB[0]);
  const start = [HUB[0] + Math.cos(dir) * (PED_R - 3), HUB[1] + Math.sin(dir) * (PED_R - 3)];
  return { c, start, end, dir };
});

// ---------- parts ----------
function plate() {
  const out = [`<path class="iso-halo" d="${k.haloOf(PLATE, -PLATE_H - FOOT_H, PLATE_H, P)}"/>`];
  for (const [x, y] of byDepth(k.corners(PLATE, 24), ([x, y]) => depth(x, y))) {
    out.push(S(k.cylinder(x, y, 8, -PLATE_H - FOOT_H, 1.6, P, 28), { tone: "lo" }));
    out.push(S(k.cylinder(x, y, 6, -PLATE_H - FOOT_H + 1.6, FOOT_H - 1.6, P, 28), { tone: "mid" }));
  }
  out.push(S(k.slabOf(PLATE, -PLATE_H, PLATE_H, P, 8, 1.6), { tone: "mid" }));
  out.push(L(k.planOutline(k.insetPlan(PLATE, 6), 0, P), { tone: "lo" }));
  const screws = k.corners(PLATE, 11);
  out.push(L(screws.map(([x, y]) => k.ring(x, y, 2.4, 0, P, 16)).join(""), { tone: "lo" }));
  out.push(D(screws.map(([x, y]) => at([x, y, 0])), { size: 0.5 }));
  // ruler strip along the front edge
  const rule = { x: -150, y: PLATE.y + PLATE.d - 16, w: 250, d: 7, r: 1 };
  out.push(S(k.slabOf(rule, 0, 0.6, P, 3), { tone: "lo", crease: "none" }));
  const ticks = k.topTicks(rule.x + 4, rule.x + rule.w - 4, 5, 5, rule.y + 0.8, 0.6, [2, 3.8], P);
  out.push(L(ticks.minor, { tone: "lo" }), L(ticks.major, { tone: "mid" }));
  out.push(D([at([rule.x + 2, rule.y + 3.5, 0.6]), at([rule.x + rule.w - 2, rule.y + 3.5, 0.6])], { size: 0.45 }));
  // label plate with three rule lines, front-left
  const tag = { x: -160, y: 46, w: 44, d: 26, r: 2 };
  out.push(S(k.slabOf(tag, 0, 1.2, P, 3, 0.4), { tone: "mid" }));
  out.push(D(k.corners(tag, 3).map(([x, y]) => at([x, y, 1.2])), { size: 0.4 }));
  out.push(k.faceTextSvg(k.topMatrix([tag.x + 6, tag.y + 9], 1.2, P, "x"), "KIOXIA · VN", { size: 4, tone: "mid" }));
  for (const [i, w] of [[0, 30], [1, 24], [2, 18]]) {
    out.push(L(k.lineOnTop([tag.x + 6, tag.y + 14 + i * 3.6], [tag.x + 6 + w, tag.y + 14 + i * 3.6], 1.2, P), { tone: "faint", free: true }));
  }
  return out.join("");
}

// floor cables: data back from each channel to the gauge, and the order line to KISG
const lane = (i) => 98 - i * 5;
const dataRoute = (i) => {
  const c = BIN_Y[i];
  const endA = -Math.PI / 2 + 0.55 + i * 0.32;
  return [
    [BIN_X, c + 8, 0.2],
    [lane(i), c + 8, 0.2],
    [lane(i), GAUGE[1] + 4 + i * 1.6, 0.2],
    [GAUGE[0] + Math.cos(endA + Math.PI) * -9, GAUGE[1] + 4 + i * 1.6, 0.2],
  ];
};
const orderRoute = [
  [GAUGE[0] - 9, GAUGE[1], 0.2],
  [RACK.x + 22, GAUGE[1], 0.2],
  [RACK.x + 22, RACK.y, 0.2],
];
function cables() {
  const out = [];
  BIN_Y.forEach((_, i) => {
    const pts = dataRoute(i).map(at);
    out.push(`<g data-part="data-${i}">${k.wireSvg(pts[0], pts[pts.length - 1], { via: pts.slice(1, -1), tone: "lo", dotted: true })}</g>`);
  });
  const o = orderRoute.map(at);
  out.push(`<g data-part="order">${k.wireSvg(o[0], o[o.length - 1], { via: o.slice(1, -1), tone: "lo", dashed: true })}</g>`);
  return out.join("");
}

function rack() {
  const out = [`<path class="iso-halo" d="${k.haloOf(RACK, 0, 6, P)}"/>`];
  out.push(S(k.slabOf(RACK, 0, 6, P, 4, 0.6), { tone: "mid" }));
  out.push(D(k.corners(RACK, 3).map(([x, y]) => at([x, y, 6])), { size: 0.45 }));
  const posts = k.corners(RACK, 4);
  const sorted = byDepth(posts, ([x, y]) => depth(x, y));
  const post = ([x, y]) => S(k.cylinder(x, y, 2.2, 6, RACK_TOP - 6, P, 16), { tone: "mid", crease: "none" });
  out.push(post(sorted[0]), post(sorted[1]));
  // the stack of product cards (microSD · USB · pSSD), back to front = bottom to top
  const card = { x: RACK.x + 8, y: RACK.y + 7, w: RACK.w - 16, d: RACK.d - 14, r: 1.5 };
  for (let i = 0; i < 12; i++) {
    const z = 8 + i * 5.2;
    out.push(S(k.slabOf(card, z, 3.4, P, 3, 0.4), { tone: i === 11 ? "hi" : "mid", crease: "lo" }));
    out.push(L(k.planOutline(k.insetPlan(card, 3), z + 3.4, P, 3), { tone: "faint" }));
  }
  out.push(post(sorted[2]), post(sorted[3]));
  out.push(S(k.slabOf(k.insetPlan(RACK, 1), RACK_TOP, 4, P, 4, 0.6), { tone: "mid" }));
  out.push(D(k.corners(RACK, 4).map(([x, y]) => at([x, y, RACK_TOP + 4])), { size: 0.45 }));
  out.push(k.faceTextSvg(k.topMatrix([RACK.x + 21, RACK.y + 24], RACK_TOP + 4, P, "x"), "KIOXIA", { size: 4.2, tone: "hi", anchor: "middle" }));
  return out.join("");
}

function gate() {
  const out = [];
  out.push(S(k.slabOf(GATE, 0, 16, P, 3, 0.6), { tone: "mid" }));
  out.push(L(k.planOutline(k.insetPlan(GATE, 2.5), 16, P, 3), { tone: "faint" }));
  const knob = [GATE.x + 7, GATE.y + 12];
  out.push(S(k.cylinder(knob[0], knob[1], 4.5, 16, 4, P, 28), { tone: "mid" }));
  out.push(L(k.knurl(knob[0], knob[1], 4.5, 16, 20, 30, P), { tone: "lo" }));
  out.push(L(k.lineOnTop(knob, [knob[0] + 4.5, knob[1]], 20, P), { tone: "hi" }));
  out.push(k.faceTextSvg(k.topMatrix([GATE.x + 7, GATE.y + 4.5], 16, P, "x"), "KISG", { size: 2.6, tone: "lo", anchor: "middle" }));
  return out.join("");
}

function belt() {
  const out = [];
  out.push(S(k.slabOf(BELT, 0, 9, P, 3, 0.5), { tone: "mid" }));
  out.push(D([BELT.x + 4, BELT.x + BELT.w - 4].flatMap((x) => [at([x, BELT.y + 3, 9]), at([x, BELT.y + BELT.d - 3, 9])]), { size: 0.4 }));
  const top = { x: BELT.x + 2, y: -8, w: BELT.w - 4, d: 16, r: 1 };
  out.push(S(k.slabOf(top, 9, 1.5, P, 3), { tone: "lo", crease: "none" }));
  const cleats = [];
  for (let x = top.x + 4; x < top.x + top.w - 2; x += 6) cleats.push(k.lineOnTop([x, top.y], [x, top.y + top.d], BELT_Z, P));
  out.push(L(cleats.join(""), { tone: "faint" }));
  for (const y of [-11, 9]) out.push(S(k.slabOf({ x: BELT.x, y, w: BELT.w, d: 2, r: 0.6 }, 9, 4, P, 2), { tone: "mid", crease: "none" }));
  return out.join("");
}

function gauge() {
  const out = [];
  const [x, y] = GAUGE;
  out.push(S(k.cylinder(x, y, 10, 0, 4, P, 36, 0.6), { tone: "mid" }));
  out.push(D(k.circleRing(x, y, 7.4, 6).map(([a, b]) => at([a, b, 4])), { size: 0.4 }));
  out.push(S(k.cylinder(x, y, 2.6, 4, GAUGE_Z - 4, P, 18), { tone: "mid", crease: "none" }));
  out.push(L(k.sideArc(x, y, 2.6, 14, P, 12), { tone: "lo" }));
  out.push(S(k.cylinder(x, y, GAUGE_R, GAUGE_Z, GAUGE_TOP - GAUGE_Z, P, 60, 0.8), { tone: "hi", crease: "lo" }));
  out.push(L(k.knurl(x, y, GAUGE_R, GAUGE_TOP - 2.6, GAUGE_TOP, 70, P, 0.3), { tone: "lo" }));
  out.push(L(k.ring(x, y, GAUGE_R - 1.8, GAUGE_TOP, P, 60), { tone: "lo" }));
  const t = k.radialTicks(x, y, GAUGE_R - 2.4, 40, 5, GAUGE_TOP, [1.1, 2.4], P, -Math.PI * 0.75, Math.PI * 1.5);
  out.push(L(t.minor, { tone: "lo" }), L(t.major, { tone: "mid" }));
  out.push(L(k.ring(x, y, 1.4, GAUGE_TOP, P, 14), { tone: "mid" }));
  return out.join("");
}
const needleAt = (v) => {
  const a = -Math.PI * 0.75 + v * Math.PI * 1.5;
  const [x, y] = GAUGE;
  return k.lineOnTop([x - Math.sin(a) * 2.6, y + Math.cos(a) * 2.6], [x + Math.sin(a) * (GAUGE_R - 4), y - Math.cos(a) * (GAUGE_R - 4)], GAUGE_TOP + 0.2, P);
};

function hub() {
  const out = [`<path class="iso-halo" d="${k.haloOf({ x: HUB[0] - PED_R, y: HUB[1] - PED_R, w: PED_R * 2, d: PED_R * 2, r: PED_R }, 0, HUB_Z, P)}"/>`];
  const [x, y] = HUB;
  out.push(S(k.cylinder(x, y, PED_R, 0, HUB_Z, P, 72, 0.8), { tone: "mid" }));
  out.push(D(k.circleRing(x, y, PED_R - 2.6, 12).map(([a, b]) => at([a, b, HUB_Z])), { size: 0.45 }));
  out.push(S(k.cylinder(x, y, HUB_R, HUB_Z, HUB_TOP - HUB_Z, P, 72, 1), { tone: "hi", crease: "lo" }));
  out.push(L(k.knurl(x, y, HUB_R, HUB_Z, HUB_TOP, 96, P, 0.3), { tone: "lo" }));
  out.push(L(k.ring(x, y, HUB_R - 3, HUB_TOP, P, 72), { tone: "lo" }));
  const t = k.radialTicks(x, y, HUB_R - 3.6, 48, 6, HUB_TOP, [1.2, 2.6], P);
  out.push(L(t.minor, { tone: "lo" }), L(t.major, { tone: "mid" }));
  out.push(L(k.ring(x, y, 12, HUB_TOP, P, 48), { tone: "faint" }));
  out.push(k.faceTextSvg(k.topMatrix([x, y + 18], HUB_TOP, P, "x"), "TACOMA", { size: 5, tone: "hi", anchor: "middle" }));
  return out.join("");
}
// the diverter arm: the lit part, rebuilt per frame as it turns
const armRing = (angle) => {
  const pts = [[-5, -3.2], [HUB_R - 1, -2.4], [HUB_R - 1, 2.4], [-5, 3.2]];
  const c = Math.cos(angle), s = Math.sin(angle);
  return pts.map(([u, v]) => [HUB[0] + u * c - v * s, HUB[1] + u * s + v * c]);
};
const armSvg = (angle) =>
  k.solidSvg(k.extrude(armRing(angle), HUB_TOP, 3, P), { tone: "hi", lit: true }) +
  k.solidSvg(k.cylinder(HUB[0], HUB[1], 5, HUB_TOP, 5, P, 28, 0.5), { tone: "hi", lit: true }) +
  k.dotsSvg([k.iso([HUB[0], HUB[1], HUB_TOP + 5], P)], { size: 0.6, tone: "hi" });

function chute({ start, end, c }) {
  const out = [];
  const mid = [(start[0] + end[0]) / 2, (start[1] + end[1]) / 2];
  for (const p of [mid, [end[0] - 6 * Math.cos(Math.atan2(end[1] - start[1], end[0] - start[0])), end[1] - 6 * Math.sin(Math.atan2(end[1] - start[1], end[0] - start[0]))]]) {
    out.push(S(k.cylinder(p[0], p[1], 2, 0, CHUTE_Z - 1, P, 16), { tone: "mid", crease: "none" }));
  }
  out.push(S(k.extrude(strip(start, end, CHUTE_HALF), CHUTE_Z - 1, 1.6, P, { bevel: 0.4 }), { tone: "mid" }));
  const walls = [CHUTE_HALF - 0.6, -(CHUTE_HALF - 0.6)].map((off) => {
    const dx = end[0] - start[0], dy = end[1] - start[1], len = Math.hypot(dx, dy);
    const nx = (-dy / len) * off, ny = (dx / len) * off;
    return [[start[0] + nx, start[1] + ny], [end[0] + nx, end[1] + ny]];
  });
  for (const [a, b] of byDepth(walls, ([a, b]) => depth((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))) {
    out.push(S(k.extrude(strip(a, b, 0.6), CHUTE_Z + 0.6, 3, P), { tone: "mid", crease: "none" }));
  }
  return out.join("");
}

function bin(c, i) {
  const out = [];
  const plan = { x: BIN_X, y: c - BIN_D / 2, w: BIN_W, d: BIN_D, r: 3 };
  out.push(`<path class="iso-halo" d="${k.haloOf(plan, 0, BIN_H, P)}"/>`);
  out.push(S(k.slabOf(plan, 0, BIN_H, P, 4, 0.6), { tone: "mid" }));
  const mouth = k.insetPlan(plan, 2.4);
  out.push(S(k.slabOf(mouth, BIN_H - 0.01, 0.01, P, 4), { tone: "lo", flat: true, crease: "none" }));
  // stock already in the bin: three cards lying in the mouth
  for (let j = 0; j < 3; j++) {
    const cp = { x: mouth.x + 3 + j * 8.4, y: mouth.y + 5, w: 6.4, d: mouth.d - 10, r: 1 };
    out.push(S(k.slabOf(cp, BIN_H - 2.2, 1.6, P, 2), { tone: "mid", crease: "none" }));
  }
  out.push(D(k.corners(plan, 2.2).map(([x, y]) => at([x, y, BIN_H])), { size: 0.4 }));
  // number tag beside the bin
  const tag = { x: BIN_X + BIN_W + 4, y: c - 6, w: 12, d: 12, r: 1.5 };
  out.push(S(k.slabOf(tag, 0, 3, P, 3, 0.4), { tone: "mid" }));
  out.push(k.faceTextSvg(k.topMatrix([tag.x + 6, tag.y + 8.4], 3, P, "x"), String(i + 1), { size: 6, tone: "hi", anchor: "middle" }));
  return out.join("");
}

// the moving card (token), built at the origin
const TOKEN = { x: -5, y: -3.6, w: 10, d: 7.2, r: 1.2 };
const tokenSvg = k.solidSvg(k.slabOf(TOKEN, 0, 2, P, 3, 0.4), { tone: "hi", lit: true });

// ---------- painter's order ----------
const backChutes = chutes.filter((ch) => ch.c < 0);
const frontChutes = chutes.filter((ch) => ch.c >= 0);
const pieces = [
  plate(),
  cables(),
  rack(),
  gate(),
  belt(),
  gauge(),
  `<path data-part="needle" class="iso-line" data-tone="lit" data-free="start" d="${needleAt(0.05)}" style="stroke-width:1.1"/>`,
  ...byDepth(backChutes, (ch) => depth(...ch.end)).map(chute),
  hub(),
  `<g data-part="arm">${armSvg(chutes[0].dir)}</g>`,
  ...byDepth(frontChutes, (ch) => depth(...ch.end)).map(chute),
  ...byDepth(BIN_Y.map((c, i) => [c, i]), ([c]) => depth(BIN_X, c)).map(([c, i]) => `<g data-part="bin-${i}" style="cursor:pointer">${bin(c, i)}</g>`),
  `<g data-part="token" transform="${k.translateAlong(P, [RACK.x + 21, 0, 8])}">${tokenSvg}</g>`,
];

const svg = k.figureSvg({
  width: WIDTH,
  height: HEIGHT,
  label:
    "Quy trình bán hàng KIOXIA vào Việt Nam vẽ thành một cỗ máy phân phối. Bên trái là giá chứa thẻ nhớ KIOXIA với cổng KISG; băng tải đưa hàng tới bàn xoay Tacoma ở giữa. Tay gạt của bàn xoay chọn một trong bốn máng dẫn tới bốn thùng kênh: MWG, Phong Vũ, Vinago, đại lý và kênh khác. Dây dữ liệu chạy từ mỗi thùng về đồng hồ sell-out của Tacoma, và dây đặt hàng chạy từ Tacoma về KISG.",
  body: pieces,
});

// ---------- live ----------
const live = `
const P = ${JSON.stringify(P)};
const HUB = ${JSON.stringify(HUB)}, HUB_R = ${HUB_R}, HUB_TOP = ${HUB_TOP};
const GAUGE = ${JSON.stringify(GAUGE)}, GAUGE_R = ${GAUGE_R}, GAUGE_TOP = ${GAUGE_TOP};
const CHUTES = ${JSON.stringify(chutes)};
const CHANNELS = ${JSON.stringify(CHANNELS)};
const STAGES = ${JSON.stringify(STAGES)};
const RACK_X = ${RACK.x + 21}, BELT_END = ${BELT.x + BELT.w}, BELT_Z = ${BELT_Z}, BIN_X = ${BIN_X}, BIN_W = ${BIN_W}, BIN_H = ${BIN_H}, CHUTE_Z = ${CHUTE_Z};
const armRing = ${armRing.toString()};
const armSvg = ${armSvg.toString().replace(/k\./g, "")};
const needleAt = ${needleAt.toString().replace(/k\./g, "")};
const stage = document.querySelector(".iso-stage");
const svg = stage.querySelector("svg");
const q = (n) => svg.querySelector('[data-part="' + n + '"]');
const token = q("token"), arm = q("arm"), needle = q("needle"), order = q("order");
const data = CHANNELS.map((_, i) => q("data-" + i));
const readout = document.querySelector("[data-readout]");
const still = matchMedia("(prefers-reduced-motion: reduce)");
// timeline of one delivery (seconds)
const T = [0, 1.4, 2.6, 3.8, 4.6, 6.4, 8.2];
const lerp = (a, b, t) => a + (b - a) * t;
const ease = (t) => t < 0 ? 0 : t > 1 ? 1 : t * t * (3 - 2 * t);
let channel = 0, clock = 0, last = 0, frame = 0, visible = false;
let angle = CHUTES[0].dir, needleV = 0.05, needleRate = 0, shownStage = -1;
const restAngle = Math.PI;
function setWire(group, on) {
  group.setAttribute("data-tone", on ? "lit" : "lo");
  group.querySelectorAll(".iso-line").forEach((l) => { l.setAttribute("data-tone", on ? "lit" : "lo"); if (on) l.setAttribute("data-flow", ""); else l.removeAttribute("data-flow"); });
}
function place(t) {
  const ch = CHUTES[channel];
  let p, alpha = 1, stageIdx;
  if (t < T[1]) { const u = ease(t / T[1]); p = [lerp(RACK_X, BELT_END, u), 0, u < 0.15 ? lerp(8, BELT_Z, u / 0.15) : BELT_Z]; stageIdx = 0; }
  else if (t < T[2]) { const u = ease((t - T[1]) / (T[2] - T[1])); p = [lerp(BELT_END, HUB[0], u), 0, lerp(BELT_Z, HUB_TOP + 5, Math.min(1, u * 1.4))]; stageIdx = 1; }
  else if (t < T[3]) { const u = ease((t - T[2]) / (T[3] - T[2])); p = [lerp(HUB[0], ch.end[0] + 8, u), lerp(HUB[1], ch.end[1], u), lerp(HUB_TOP + 5, CHUTE_Z + 1.4, Math.min(1, u * 1.6))]; stageIdx = 2; }
  else if (t < T[4]) { const u = ease((t - T[3]) / (T[4] - T[3])); p = [ch.end[0] + 8 + u * 6, ch.end[1], lerp(CHUTE_Z + 1.4, BIN_H - 4, u)]; alpha = 1 - u; stageIdx = 3; }
  else { p = [ch.end[0] + 14, ch.end[1], BIN_H - 4]; alpha = 0; stageIdx = t < T[5] ? 4 : 5; }
  token.setAttribute("transform", translateAlong(P, p));
  token.style.opacity = String(alpha);
  return stageIdx;
}
function draw(t, dt, calm) {
  const s = place(t);
  // arm turns to the chosen chute while the card crosses the hub, then holds
  const want = t < T[1] * 0.6 ? angle : CHUTES[channel].dir;
  let diff = want - angle; while (diff > Math.PI) diff -= 2 * Math.PI; while (diff < -Math.PI) diff += 2 * Math.PI;
  angle = calm ? want : angle + diff * (1 - Math.exp(-dt / 0.22));
  arm.innerHTML = armSvg(angle);
  // gauge: rises while sell-out data arrives, eases back otherwise
  const target = s === 4 ? 0.35 + 0.15 * channel : s === 5 ? 0.25 : 0.05;
  for (let i = 0; i < 4; i++) { needleRate += ((target - needleV) * 160 - needleRate * 18) * dt / 4; needleV += needleRate * dt / 4; }
  if (calm) needleV = target;
  needle.setAttribute("d", needleAt(needleV));
  if (s !== shownStage) {
    shownStage = s;
    data.forEach((g, i) => setWire(g, s === 4 && i === channel));
    setWire(order, s === 5);
    const text = CHANNELS[channel].n + " · " + CHANNELS[channel].name + " · " + STAGES[s];
    readout.textContent = text;
    stage.setAttribute("aria-valuetext", text);
  }
}
let auto = true, idle = 0;
function tick(now) {
  const dt = last ? Math.min((now - last) / 1000, 1 / 30) : 1 / 60;
  last = now;
  const calm = still.matches;
  clock += dt;
  if (clock > T[6]) { clock = 0; if (auto) channel = (channel + 1) % CHANNELS.length; }
  draw(clock, dt, calm);
  frame = visible ? requestAnimationFrame(tick) : 0;
}
const run = () => { if (!frame && visible) { last = 0; frame = requestAnimationFrame(tick); } };
function choose(i) {
  channel = (i + CHANNELS.length) % CHANNELS.length; clock = 0; auto = false; shownStage = -1;
  clearTimeout(idle); idle = setTimeout(() => { auto = true; }, 12000);
  if (still.matches) { draw(T[4] + 0.1, 1 / 60, true); return; }
  run();
}
CHANNELS.forEach((_, i) => q("bin-" + i).addEventListener("click", () => choose(i)));
stage.addEventListener("keydown", (e) => {
  if (/^[1-4]$/.test(e.key)) { choose(Number(e.key) - 1); e.preventDefault(); }
  if (e.key === "ArrowDown" || e.key === "ArrowRight") { choose(channel + 1); e.preventDefault(); }
  if (e.key === "ArrowUp" || e.key === "ArrowLeft") { choose(channel - 1); e.preventDefault(); }
});
new IntersectionObserver((en) => { visible = en[en.length - 1].isIntersecting; if (visible && !still.matches) run(); }, { rootMargin: "120px 0px" }).observe(stage);
if (still.matches) { draw(T[4] + 0.1, 1 / 60, true); }
else draw(0, 1 / 60, false);
`;

const body = k.plateHtml({
  fig: "Fig 1",
  title: "KIOXIA → Việt Nam",
  hint: "Chạm thùng · phím 1–4",
  readout: `1 · ${CHANNELS[0].name} · ${STAGES[0]}`,
  keys: [
    { mark: "lit", label: "Tay gạt Tacoma và lô hàng: Tacoma quyết định hàng đi kênh nào" },
    { mark: "raised", label: "Giá KIOXIA và cổng KISG (Singapore), nơi hàng xuất ra" },
    { mark: "dotted", label: "Dây dữ liệu: sell-out, tồn kho/WOS từ kênh về Tacoma" },
    { mark: "dashed", label: "Dây đặt hàng: Tacoma báo cáo và lên đơn với KISG" },
    { mark: "flat", label: "Thùng 1 MWG (TGDĐ · ĐMX) · 2 Phong Vũ · 3 Vinago · 4 Đại lý & kênh khác" },
  ],
  caption:
    "Hàng thật đi một chiều, dữ liệu đi chiều ngược lại, và cả hai đều đi qua Tacoma. KIOXIA xuất hàng qua KISG. Tacoma (bàn xoay) phân hàng cho từng kênh bằng đơn hàng, giá và chương trình. Mỗi tuần, sell-out và tồn kho/WOS của kênh chạy về đồng hồ của Tacoma, rồi Tacoma báo cáo KISG và lên đơn kế tiếp.",
  body: `<div class="iso-stage" tabindex="0" role="group" aria-label="Quy trình bán hàng KIOXIA tại Việt Nam: phím 1–4 chọn kênh">${svg}</div>`,
});

const file = theme === "light" ? "kioxia-vn-light.html" : "kioxia-vn.html";
writeFileSync(join(HERE, file), k.pageHtml({ title: "KIOXIA → Việt Nam: Tacoma là trung tâm", theme, body, script: kitScript() + live }));
console.log("wrote", file);
