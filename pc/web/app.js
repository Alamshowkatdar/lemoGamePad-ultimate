/* Browser pad for lemoGamePad ultimate. No external requests, no analytics. */
(() => {
  "use strict";

  const BITS = {
    select: 0,
    l3: 1,
    r3: 2,
    start: 3,
    up: 4,
    right: 5,
    down: 6,
    left: 7,
    l2: 8,
    r2: 9,
    l1: 10,
    r1: 11,
    triangle: 12,
    circle: 13,
    cross: 14,
    square: 15,
    ps: 16,
  };

  const K_DPAD = 0;
  const K_STICK_L = 1;
  const K_STICK_R = 2;
  const K_FACE = 3;
  const K_PILL = 4;
  const K_PS = 5;
  const K_SHOULDER = 6;

  const STATUS_IDLE = 0;
  const STATUS_OK = 1;
  const STATUS_WARN = 2;
  const FACE_SPREAD = 0.115;
  const PRESS_STIFFNESS = 0.3;
  const PRESS_DAMPING = 0.7;
  const MAX_PLAYERS = 8;
  const RTT_HISTORY = 60;
  const BRAND_MARK = "LEMOGAMEPAD ULTIMATE \u00b7 ALAM SHOWKAT";

  const $ = (selector) => document.querySelector(selector);
  const app = $("#app");
  const canvas = $("#pad-canvas");
  const ctx = canvas.getContext("2d");
  // Reduce or remove decorative movement when the OS asks for it.
  const REDUCED_MOTION = !!(
    window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches
  );

  // ------------------------------------------------------------------ themes
  // Keep this catalogue in step with `Themes` in Android/Theme.kt. Old browser
  // ids are mapped below so a saved palette still opens as the same-looking
  // theme after the Android catalogue was refreshed.
  const THEMES = [
    {
      id: "midnight", name: "Midnight Black", dark: true, motion: "wave",
      bgTop: "#101A2B", bgMid: "#0A1120", bgBottom: "#05080F",
      surface: "#101A29", surfaceAlt: "#172741",
      text: "#E8EEF9", textDim: "#C3CEDF", muted: "#7E8CA3",
      accent: "#4EA8FF", accent2: "#7C6CFF", ok: "#45DFA5", warn: "#FFC46B",
      cross: "#4C8DFF", circle: "#E5484D", square: "#E77FB3", triangle: "#3DBE7A",
      border: 1, shadow: 1, tracking: 1, backdrop: "glow",
      mood: "Deep blue glass with a quiet key light.",
    },
    {
      id: "cyberpunk", name: "Cyberpunk", dark: true, motion: "shock",
      bgTop: "#140628", bgMid: "#0B0320", bgBottom: "#04010D",
      surface: "#150B2C", surfaceAlt: "#251148",
      text: "#F5EAFF", textDim: "#D4BDF0", muted: "#8D74AD",
      accent: "#FF3BD6", accent2: "#38E8FF", ok: "#4CFFB0", warn: "#FFE14D",
      cross: "#4C8DFF", circle: "#E5484D", square: "#E77FB3", triangle: "#3DBE7A",
      border: 1.35, shadow: 1.35, tracking: 1.12, backdrop: "grid",
      mood: "Neon pink and cyan over a midnight grid.",
    },
    {
      id: "arctic", name: "Arctic", dark: false, motion: "ripple",
      bgTop: "#F4F9FD", bgMid: "#E4EDF5", bgBottom: "#CCDAE7",
      surface: "#FFFFFF", surfaceAlt: "#EAF2F9",
      text: "#16202B", textDim: "#3E4C5C", muted: "#6C7C8C",
      accent: "#0E9F8F", accent2: "#2C7BE5", ok: "#0E9F63", warn: "#C77A12",
      cross: "#4C8DFF", circle: "#E5484D", square: "#E77FB3", triangle: "#3DBE7A",
      border: 0.8, shadow: 0.65, tracking: 1.08, backdrop: "frost",
      mood: "Frosted glass, icy blue and soft daylight.",
    },
    {
      // True black pixels save power on OLED panels; LCDs see no saving.
      id: "amoled", name: "AMOLED", dark: true, motion: "void",
      pitchBlack: true, glow: 0,
      bgTop: "#000000", bgMid: "#000000", bgBottom: "#000000",
      surface: "#040404", surfaceAlt: "#0C0C0C",
      text: "#F5F7FA", textDim: "#C2C8D0", muted: "#707880",
      accent: "#FFB52E", accent2: "#FF5B45", ok: "#7DFFB0", warn: "#FFD166",
      cross: "#4C8DFF", circle: "#E5484D", square: "#E77FB3", triangle: "#3DBE7A",
      border: 0.9, shadow: 0, tracking: 1.05, backdrop: "none",
      mood: "True black pixels with a single warm accent.",
    },
    {
      id: "racingred", name: "Racing Red", dark: true, motion: "burst",
      bgTop: "#1B1B1E", bgMid: "#111114", bgBottom: "#070708",
      surface: "#17181B", surfaceAlt: "#24262A",
      text: "#FFF2F3", textDim: "#E3C3C6", muted: "#A08084",
      accent: "#FF2D3D", accent2: "#FF8A1F", ok: "#5CE39A", warn: "#FFC857",
      cross: "#4C8DFF", circle: "#E5484D", square: "#E77FB3", triangle: "#3DBE7A",
      border: 1.15, shadow: 1.2, tracking: 1.04, backdrop: "speed",
      mood: "Carbon fibre, telemetry red and a fast horizon.",
    },
    {
      id: "xbox", name: "Xbox", dark: true, motion: "halo",
      bgTop: "#0C1A10", bgMid: "#08120B", bgBottom: "#040805",
      surface: "#0F1C12", surfaceAlt: "#1A2E1E",
      text: "#F1FBEF", textDim: "#C7E0C4", muted: "#7F9C7E",
      accent: "#7CDB2F", accent2: "#107C10", ok: "#7CDB2F", warn: "#FFC857",
      cross: "#4C8DFF", circle: "#E5484D", square: "#E77FB3", triangle: "#3DBE7A",
      border: 1.05, shadow: 1.15, tracking: 1, backdrop: "glow",
      mood: "Xbox green, dark carbon and a soft central light.",
    },
    {
      id: "playstation", name: "PlayStation", dark: true, motion: "wave",
      bgTop: "#111B3A", bgMid: "#0A1128", bgBottom: "#040713",
      surface: "#0F1730", surfaceAlt: "#1A2648",
      text: "#F2F6FF", textDim: "#C3D0EA", muted: "#7E8FB3",
      accent: "#4C8DFF", accent2: "#B6C9FF", ok: "#4FD8A4", warn: "#FFC857",
      cross: "#4C8DFF", circle: "#E5484D", square: "#E77FB3", triangle: "#3DBE7A",
      border: 1.05, shadow: 1.1, tracking: 1.06, backdrop: "glow",
      mood: "PlayStation blue, white type and a deep navy field.",
    },
    {
      id: "minimal", name: "Minimal", dark: false, motion: "line",
      bgTop: "#F7F8FA", bgMid: "#EFF1F4", bgBottom: "#E3E6EB",
      surface: "#FFFFFF", surfaceAlt: "#F2F4F7",
      text: "#15171C", textDim: "#3C414B", muted: "#7A8291",
      accent: "#2B6CF6", accent2: "#15171C", ok: "#14935C", warn: "#B8730A",
      cross: "#4C8DFF", circle: "#E5484D", square: "#E77FB3", triangle: "#3DBE7A",
      border: 0.8, shadow: 0.5, tracking: 1.02, backdrop: "none",
      mood: "Paper white, one blue accent and no distractions.",
    },
    {
      id: "retroarcade", name: "Retro Arcade", dark: true, motion: "step",
      bgTop: "#1D0B33", bgMid: "#120722", bgBottom: "#070310",
      surface: "#1D0F35", surfaceAlt: "#2E1A52",
      text: "#FFF4DA", textDim: "#E6D3AE", muted: "#A08BB5",
      accent: "#FFD23F", accent2: "#FF4FD8", ok: "#6BFFB8", warn: "#FFB347",
      cross: "#4C8DFF", circle: "#E5484D", square: "#E77FB3", triangle: "#3DBE7A",
      border: 1.25, shadow: 1.1, tracking: 1.16, backdrop: "scan",
      mood: "Cabinet purple, coin-op yellow and CRT scanlines.",
    },
    {
      id: "stealth", name: "Stealth", dark: true, motion: "pulse",
      glow: 0.45,
      bgTop: "#1A1D21", bgMid: "#101215", bgBottom: "#070809",
      surface: "#141619", surfaceAlt: "#1F2328",
      text: "#DDE2E8", textDim: "#B2BAC4", muted: "#6F7782",
      accent: "#8FA3B8", accent2: "#5A697A", ok: "#6FE3B0", warn: "#D9B26B",
      cross: "#4C8DFF", circle: "#E5484D", square: "#E77FB3", triangle: "#3DBE7A",
      border: 0.9, shadow: 0.8, tracking: 1.02, backdrop: "none",
      mood: "Graphite, low light and no wasted colour.",
    },
  ];
  // One press animation per palette. The style is drawn on the pad, while the
  // ms/spread values also pace the DOM feedback in style.css.
  const MOTIONS = {
    pulse: { style: "pulse", ms: 460, spread: 1.70 },
    wave: { style: "wave", ms: 600, spread: 1.90 },
    halo: { style: "halo", ms: 700, spread: 1.50 },
    shock: { style: "shock", ms: 390, spread: 2.00 },
    burst: { style: "burst", ms: 500, spread: 1.85 },
    step: { style: "step", ms: 480, spread: 1.70 },
    ripple: { style: "ripple", ms: 720, spread: 2.10 },
    line: { style: "line", ms: 420, spread: 1.55 },
    void: { style: "void", ms: 340, spread: 1.40 },
  };

  function motionOf(theme) {
    return MOTIONS[theme.motion] || MOTIONS.pulse;
  }

  const THEME_KEYS = [
    "bgTop", "bgMid", "bgBottom", "surface", "surfaceAlt",
    "text", "textDim", "muted", "accent", "accent2", "ok", "warn",
    "cross", "circle", "square", "triangle",
  ];
  const MIDNIGHT = THEMES[0];
  // Older Android/browser builds shipped these ids. Map them to the current
  // palettes so a saved preference keeps its look instead of falling back.
  const LEGACY_THEMES = {
    neon: "cyberpunk",
    violet: "cyberpunk",
    crimson: "racingred",
    solar: "retroarcade",
    retro: "retroarcade",
    mono: "minimal",
  };

  function canonicalThemeId(id) {
    const mapped = LEGACY_THEMES[id] || id;
    return THEMES.some((theme) => theme.id === mapped) ? mapped : MIDNIGHT.id;
  }

  function themeById(id) {
    return THEMES.find((theme) => theme.id === canonicalThemeId(id)) || MIDNIGHT;
  }

  // ------------------------------------------------------------------ colour
  function rgbOf(hex) {
    const clean = hex.replace("#", "");
    return [
      parseInt(clean.slice(0, 2), 16),
      parseInt(clean.slice(2, 4), 16),
      parseInt(clean.slice(4, 6), 16),
    ];
  }

  function hexOf(rgb) {
    const part = (value) =>
      Math.max(0, Math.min(255, Math.round(value))).toString(16).padStart(2, "0");
    return "#" + part(rgb[0]) + part(rgb[1]) + part(rgb[2]);
  }

  function blendHex(from, to, t) {
    const k = Math.max(0, Math.min(1, t));
    const a = rgbOf(from);
    const b = rgbOf(to);
    return hexOf([
      a[0] + (b[0] - a[0]) * k,
      a[1] + (b[1] - a[1]) * k,
      a[2] + (b[2] - a[2]) * k,
    ]);
  }

  function alpha(hex, value) {
    const rgb = rgbOf(hex);
    return `rgba(${rgb[0]},${rgb[1]},${rgb[2]},${Math.max(0, Math.min(1, value))})`;
  }

  function onColor(hex) {
    const [r, g, b] = rgbOf(hex);
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255 > 0.62 ? "#08110c" : "#f7fffb";
  }

  function blendThemes(a, b, t) {
    const out = {
      id: t < 0.5 ? a.id : b.id,
      name: t < 0.5 ? a.name : b.name,
      dark: t < 0.5 ? a.dark : b.dark,
      motion: t < 0.5 ? a.motion : b.motion,
      pitchBlack: t < 0.5 ? !!a.pitchBlack : !!b.pitchBlack,
      glow: (a.glow ?? 1) + ((b.glow ?? 1) - (a.glow ?? 1)) * t,
      border: (a.border ?? 1) + ((b.border ?? 1) - (a.border ?? 1)) * t,
      shadow: (a.shadow ?? 1) + ((b.shadow ?? 1) - (a.shadow ?? 1)) * t,
      tracking: (a.tracking ?? 1) + ((b.tracking ?? 1) - (a.tracking ?? 1)) * t,
      backdrop: t < 0.5 ? (a.backdrop || "glow") : (b.backdrop || "glow"),
      mood: t < 0.5 ? (a.mood || "") : (b.mood || ""),
    };
    for (const key of THEME_KEYS) out[key] = blendHex(a[key], b[key], t);
    return out;
  }

  // ------------------------------------------------------------------- prefs
  const PREF = {
    theme: "lmgb.theme",
    faces: "lmgb.faces",
    deadzone: "lmgb.deadzone",
    curve: "lmgb.curve",
    haptics: "lmgb.haptics",
    gameRumble: "lmgb.gameRumble",
    soundCue: "lmgb.soundCue",
    motion: "lmgb.motion",
    strength: "lmgb.strength",
    rate: "lmgb.rate",
    slot: "lmgb.slot",
    layout: "lmgb.layout",
    layouts: "lmgb.layouts",
    layoutActive: "lmgb.layoutActive",
    screen: "lmgb.screen",
    screenSmall: "lmgb.screenSmall",
    screenQuality: "lmgb.screenQuality",
    screenX: "lmgb.screenX",
    screenY: "lmgb.screenY",
    sheetGroup: "lmgb.sheetGroup",
    sheetScroll: "lmgb.sheetScroll",
    dense: "lmgb.dense",
    batterySaver: "lmgb.batterySaver",
    uiNote: "lmgb.uiNote",
    iosHome: "lmgb.iosHome",
    pairKey: "lmgb.pairKey",
  };

  function readPref(key, fallback) {
    try {
      const value = localStorage.getItem(key);
      return value === null ? fallback : value;
    } catch (_error) {
      return fallback;
    }
  }

  function writePref(key, value) {
    try {
      localStorage.setItem(key, String(value));
    } catch (_error) {
      /* private mode: keep the session value only */
    }
  }

  function readNumber(key, fallback) {
    const value = Number(readPref(key, ""));
    return Number.isFinite(value) ? value : fallback;
  }

  function readBool(key, fallback) {
    const value = readPref(key, "");
    if (value === "1" || value === "true") return true;
    if (value === "0" || value === "false") return false;
    return fallback;
  }

  const RATE_INFO = {
    eco: { hint: "Only send when something moves \u2014 best battery" },
    standard: { hint: "Wake instantly on change \u2014 recommended" },
    turbo: { hint: "Continuous ~60 Hz \u2014 lowest browser latency, more battery" },
  };

  // The key is also cached so a saved Home Screen icon (whose start_url has no
  // query string) can still open the pad when the PC is offline.
  const JOIN_PARAMS = new URLSearchParams(location.search);
  const URL_KEY = JOIN_PARAMS.get("k") || "";
  const PAIR_KEY = /^[A-Za-z0-9_-]{8,64}$/.test(URL_KEY)
    ? URL_KEY
    : readPref(PREF.pairKey, "");
  if (URL_KEY && URL_KEY === PAIR_KEY) savePref(PREF.pairKey, PAIR_KEY);

  const prefs = {
    theme: themeById(readPref(PREF.theme, MIDNIGHT.id)).id,
    faces: readPref(PREF.faces, "ps") === "xbox" ? "xbox" : "ps",
    deadzone: Math.max(0, Math.min(40, readNumber(PREF.deadzone, 12))),
    curve: Math.max(0, Math.min(100, readNumber(PREF.curve, 0))),
    haptics: readBool(PREF.haptics, true),
    gameRumble: readBool(PREF.gameRumble, true),
    soundCue: readBool(PREF.soundCue, true),
    motion: readBool(PREF.motion, !REDUCED_MOTION),
    strength: Math.max(0, Math.min(100, readNumber(PREF.strength, 100))),
    rate: ["eco", "standard", "turbo"].includes(readPref(PREF.rate, ""))
      ? readPref(PREF.rate, "standard")
      : "standard",
    slot: Math.max(0, Math.min(MAX_PLAYERS, readNumber(PREF.slot, 0))),
    screen: readBool(PREF.screen, false),
    screenSmall: readBool(PREF.screenSmall, true),
    screenQuality: Math.max(0, Math.min(2, readNumber(PREF.screenQuality, 1))),
    screenX: readNumber(PREF.screenX, 0.5),
    screenY: readNumber(PREF.screenY, 0.3),
    sheetGroup: Math.max(0, Math.min(4, readNumber(PREF.sheetGroup, 0))),
    dense: readBool(PREF.dense, false),
    batterySaver: readBool(PREF.batterySaver, false),
    iosHome: readBool(PREF.iosHome, false),
  };

  function savePref(key, value) {
    writePref(key, typeof value === "boolean" ? (value ? "1" : "0") : value);
  }

  // ------------------------------------------------------------------- state
  let W = 0;
  let H = 0;
  let DPR = 1;
  let themeFrom = themeById(prefs.theme);
  let themeTarget = themeFrom;
  let themeNow = themeFrom;
  let themeT = 1;
  let statusText = "CONNECTING\u2026";
  let statusKind = STATUS_WARN;
  let statusPulse = 0;
  let enterT = 0;
  let entered = false;
  let dirty = true;
  let frameHandle = 0;
  let lastFrameAt = 0;
  let editMode = false;

  function setStatus(text, kind) {
    if (text === statusText && kind === statusKind) return;
    const stateChanged = kind !== statusKind;
    statusText = text;
    statusKind = kind;
    if (stateChanged) {
      statusPulse = 1;
      if (editMode) hideEditBar();
    }
    dirty = true;
    requestFrame();
  }

  // ------------------------------------------------------------ theme to CSS
  function applyCssTheme(theme) {
    const root = document.documentElement;
    const sheet = theme.dark ? alpha(theme.surface, 0.98) : alpha(theme.surface, 0.99);
    const card = theme.dark ? alpha(theme.surfaceAlt, 0.78) : alpha(theme.surfaceAlt, 0.92);
    const line = theme.dark ? alpha(theme.text, 0.14) : alpha(theme.text, 0.16);
    const lineStrong = theme.dark ? alpha(theme.text, 0.24) : alpha(theme.text, 0.28);
    const vars = {
      "--bg-bottom": theme.bgBottom,
      "--surface": theme.surface,
      "--surface-alt": theme.surfaceAlt,
      "--text": theme.text,
      "--text-dim": theme.textDim,
      "--muted": theme.muted,
      "--accent": theme.accent,
      "--accent-2": theme.accent2,
      "--ok": theme.ok,
      "--warn": theme.warn,
      "--on-accent": onColor(theme.accent),
      "--surface-sheet": sheet,
      "--surface-alt-sheet": alpha(theme.surfaceAlt, theme.dark ? 0.96 : 0.98),
      "--card-bg": card,
      "--card-line": alpha(theme.accent, (theme.dark ? 0.16 : 0.24) * (theme.border ?? 1)),
      "--card-shadow": alpha(theme.accent, (theme.dark ? 0.12 : 0.16) * (theme.shadow ?? 1)),
      "--tracking-scale": String(theme.tracking ?? 1),
      "--line": line,
      "--line-strong": lineStrong,
      "--text-soft": alpha(theme.text, 0.14),
      "--accent-soft": alpha(theme.accent, 0.18),
      "--accent-2-soft": alpha(theme.accent2, 0.14),
      "--accent-sheen": alpha(theme.accent, theme.dark ? 0.10 : 0.07),
      "--accent-line": alpha(theme.accent, 0.55),
      "--scrim": theme.dark ? "rgba(0,0,0,0.66)" : "rgba(0,0,0,0.42)",
    };
    for (const [name, value] of Object.entries(vars)) {
      root.style.setProperty(name, value);
    }
    root.dataset.motion = theme.motion;
    root.style.setProperty("--press-ms", `${motionOf(theme).ms}ms`);
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", theme.bgTop);
  }

  function applyMotionPref() {
    document.documentElement.classList.toggle("no-motion", !prefs.motion);
  }

  function setTheme(id) {
    const next = themeById(id);
    if (next.id === themeTarget.id) return;
    prefs.theme = next.id;
    savePref(PREF.theme, next.id);
    themeFrom = themeNow;
    themeTarget = next;
    themeT = 0;
    requestFrame();
  }

  // ------------------------------------------------------------------ frames
  const nodes = [];
  const faceNodes = [];
  const playOrder = [];
  let dpadNode = null;
  let leftStick = null;
  let rightStick = null;
  const hud = { x: 0, y: 0, w: 0, h: 0 };
  let hudPressed = false;

  // ------------------------------------------------------------------ toast
  const toastEl = $("#toast");
  let toastTimer = 0;

  function toast(message) {
    toastEl.textContent = message;
    toastEl.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove("show"), 2400);
  }

  // ------------------------------------------------------------------ nodes
  function makeNode(key, kind, bit, label, fx, fy, faceIdx = -1, homeDx = 0, homeDy = 0) {
    return {
      key, kind, bit, label, fx, fy, faceIdx, homeDx, homeDy,
      defFx: fx, defFy: fy, scale: 1, hidden: false, customized: false,
      cx: 0, cy: 0, hw: 0, hh: 0, r: 0,
      pressed: false, pointer: null, up: false, down: false, left: false, right: false,
      kx: 0, ky: 0, pressT: 0, pressVel: 0, bw: 0, bh: 0, ripple: 0,
      // Up/down/left/right each get their own press spring so releasing one
      // direction eases out instead of snapping while the others stay down.
      armT: [0, 0, 0, 0], armVel: [0, 0, 0, 0],
    };
  }

  function buildNodes() {
    dpadNode = makeNode("dpad", K_DPAD, -1, "D-PAD", 0.115, 0.585);
    leftStick = makeNode("ls", K_STICK_L, -1, "LEFT STICK", 0.265, 0.75);
    rightStick = makeNode("rs", K_STICK_R, -1, "RIGHT STICK", 0.705, 0.75);

    const tri = makeNode("tri", K_FACE, BITS.triangle, "TRIANGLE", 0.855, 0.470, 0, 0, -FACE_SPREAD);
    const cir = makeNode("cir", K_FACE, BITS.circle, "CIRCLE", 0.913, 0.585, 1, FACE_SPREAD, 0);
    const cro = makeNode("cro", K_FACE, BITS.cross, "CROSS", 0.855, 0.700, 2, 0, FACE_SPREAD);
    const squ = makeNode("squ", K_FACE, BITS.square, "SQUARE", 0.797, 0.585, 3, -FACE_SPREAD, 0);

    const l2 = makeNode("l2", K_SHOULDER, BITS.l2, "L2", 0.115, 0.105);
    const l1 = makeNode("l1", K_SHOULDER, BITS.l1, "L1", 0.115, 0.2475);
    const r2 = makeNode("r2", K_SHOULDER, BITS.r2, "R2", 0.885, 0.105);
    const r1 = makeNode("r1", K_SHOULDER, BITS.r1, "R1", 0.885, 0.2475);
    const select = makeNode("select", K_PILL, BITS.select, "SELECT", 0.435, 0.935);
    select.bw = 0.078; select.bh = 0.042;
    const start = makeNode("start", K_PILL, BITS.start, "START", 0.565, 0.935);
    start.bw = 0.078; start.bh = 0.042;
    const ps = makeNode("ps", K_PS, BITS.ps, "PS", 0.5, 0.80);
    ps.bw = 0.05; ps.bh = 0.05;
    const l3 = makeNode("l3", K_PILL, BITS.l3, "L3", 0.265, 0.955);
    l3.bw = 0.055; l3.bh = 0.033;
    const r3 = makeNode("r3", K_PILL, BITS.r3, "R3", 0.705, 0.955);
    r3.bw = 0.055; r3.bh = 0.033;

    nodes.length = 0;
    faceNodes.length = 0;
    nodes.push(dpadNode, leftStick, rightStick, tri, cir, cro, squ);
    faceNodes.push(tri, cir, cro, squ);
    nodes.push(l2, l1, r2, r1, select, start, ps, l3, r3);
    rebuildPlayOrder();
  }

  function rebuildPlayOrder() {
    playOrder.length = 0;
    playOrder.push(dpadNode);
    for (const node of nodes) {
      if (node.kind === K_SHOULDER || node.kind === K_PILL || node.kind === K_PS) {
        playOrder.push(node);
      }
    }
    for (const node of faceNodes) playOrder.push(node);
    playOrder.push(leftStick, rightStick);
  }

  function extW(node) {
    return node.kind === K_PILL || node.kind === K_PS || node.kind === K_SHOULDER
      ? node.hw : node.r;
  }

  function extH(node) {
    return node.kind === K_PILL || node.kind === K_PS || node.kind === K_SHOULDER
      ? node.hh : node.r;
  }

  function aspectScale() {
    return Math.min(1, (W / H) / 1.75);
  }

  function px(value) {
    return value * Math.max(0.75, Math.min(2.4, H / 800));
  }

  function layoutControls() {
    if (W <= 0 || H <= 0) return;
    const a = aspectScale();
    const baseX = Math.min(W * 0.855, W - H * 0.20);
    const baseY = H * 0.585;

    for (const node of nodes) {
      const s = node.scale;
      switch (node.kind) {
        case K_DPAD:
          node.r = H * 0.145 * a * s;
          break;
        case K_STICK_L:
        case K_STICK_R:
          node.r = H * 0.14 * a * s;
          break;
        case K_FACE:
          node.r = H * 0.058 * a * s;
          if (!node.customized) {
            node.fx = (baseX + node.homeDx * H * a) / W;
            node.fy = (baseY + node.homeDy * H * a) / H;
            node.defFx = node.fx;
            node.defFy = node.fy;
          }
          break;
        case K_PILL:
          node.hw = H * node.bw * s;
          node.hh = H * node.bh * s;
          break;
        case K_PS:
          node.r = H * node.bw * s;
          node.hw = node.r;
          node.hh = node.r;
          break;
        case K_SHOULDER:
          node.hw = W * 0.0975 * s;
          node.hh = H * 0.0625 * s;
          break;
      }

      const pad = H * 0.012;
      const ex = extW(node) + pad;
      const ey = extH(node) + pad;
      node.cx = Math.max(ex, Math.min(node.fx * W, W - ex));
      node.cy = Math.max(ey, Math.min(node.fy * H, H - ey));
    }
  }

  // ---------------------------------------------------------------- drawing
  function roundRectPath(x, y, w, h, r) {
    const radius = Math.max(0, Math.min(r, Math.min(Math.abs(w), Math.abs(h)) / 2));
    ctx.beginPath();
    ctx.moveTo(x + radius, y);
    ctx.lineTo(x + w - radius, y);
    ctx.arcTo(x + w, y, x + w, y + radius, radius);
    ctx.lineTo(x + w, y + h - radius);
    ctx.arcTo(x + w, y + h, x + w - radius, y + h, radius);
    ctx.lineTo(x + radius, y + h);
    ctx.arcTo(x, y + h, x, y + h - radius, radius);
    ctx.lineTo(x, y + radius);
    ctx.arcTo(x, y, x + radius, y, radius);
    ctx.closePath();
  }

  function fontFor(size, bold) {
    const weight = bold ? 700 : 500;
    return `${weight} ${Math.max(1, size)}px system-ui, -apple-system, "Segoe UI", Roboto, Ubuntu, sans-serif`;
  }

  function trackedWidth(text, size, tracking, bold) {
    ctx.font = fontFor(size, bold);
    let width = 0;
    for (let i = 0; i < text.length; i++) {
      width += ctx.measureText(text[i]).width;
      if (i < text.length - 1) width += tracking;
    }
    return width;
  }

  function fitTrackedSize(text, maxWidth, maxHeight) {
    if (!text) return maxHeight;
    const width = trackedWidth(text, maxHeight, maxHeight * 0.09, true);
    if (width <= maxWidth || width <= 0) return maxHeight;
    return Math.max(1, (maxHeight * maxWidth) / width);
  }

  function drawTracked(text, cx, cy, size, color, tracking, bold) {
    if (!text || size <= 0) return;
    ctx.font = fontFor(size, bold);
    ctx.fillStyle = color;
    ctx.textAlign = "left";
    ctx.textBaseline = "alphabetic";
    const metrics = ctx.measureText(text);
    const ascent = metrics.actualBoundingBoxAscent || size * 0.72;
    const descent = metrics.actualBoundingBoxDescent || size * 0.22;
    const baseline = cy + (ascent - descent) / 2;
    let x = cx - trackedWidth(text, size, tracking, bold) / 2;
    for (let i = 0; i < text.length; i++) {
      const char = text[i];
      ctx.fillText(char, x, baseline);
      x += ctx.measureText(char).width + tracking;
    }
  }

  function drawWatermark() {
    const size = H * 0.0132;
    const tracking = size * 0.18 * (themeNow.tracking ?? 1);
    const width = trackedWidth(BRAND_MARK, size, tracking, true);
    drawTracked(BRAND_MARK, W * 0.018 + width / 2, H - size * 1.7, size, alpha(themeNow.muted, 0.59), tracking, true);
  }

  function drawPlaceholder(node) {
    const ex = extW(node) + px(7);
    const ey = extH(node) + px(7);
    ctx.fillStyle = alpha(themeNow.surfaceAlt, 0.22);
    roundRectPath(node.cx - ex, node.cy - ey, ex * 2, ey * 2, px(12));
    ctx.fill();
    ctx.strokeStyle = alpha(themeNow.muted, 0.63);
    ctx.lineWidth = px(1.2);
    ctx.setLineDash([px(7), px(5)]);
    roundRectPath(node.cx - ex, node.cy - ey, ex * 2, ey * 2, px(12));
    ctx.stroke();
    ctx.setLineDash([]);
    drawTracked(displayLabel(node), node.cx, node.cy, Math.min(H * 0.019, ey * 0.6), alpha(themeNow.muted, 0.86), H * 0.0035, true);
  }

  /**
   * One-shot press ripple. Each palette owns a motion style, so the same
   * press reads differently without adding a second theme system.
   */
  function drawPressFx(node, cx, cy, radius, accent) {
    const t = node.ripple;
    if (!prefs.motion || t <= 0) return;
    const m = motionOf(themeNow);
    const ease = 1 - Math.pow(1 - t, 3);
    const fade = Math.max(0, 1 - t);
    const reach = radius + radius * (m.spread - 1) * ease;
    const thin = px(1.4);

    ctx.save();
    ctx.lineCap = "round";
    ctx.lineJoin = "round";

    if (m.style === "pulse") {
      ctx.strokeStyle = alpha(accent, 0.24 * fade);
      ctx.lineWidth = px(1 + 5 * fade);
      ctx.beginPath();
      ctx.arc(cx, cy, radius + (reach - radius) * 0.55, 0, Math.PI * 2);
      ctx.stroke();
      ctx.strokeStyle = alpha(accent, 0.66 * fade);
      ctx.lineWidth = px(1.2 + 2.2 * fade);
      ctx.beginPath();
      ctx.arc(cx, cy, reach, 0, Math.PI * 2);
      ctx.stroke();
    } else if (m.style === "wave") {
      const spin = Math.PI * 2 * ease;
      ctx.strokeStyle = alpha(accent, 0.54 * fade);
      ctx.lineWidth = px(1.2 + 2.0 * fade);
      ctx.beginPath();
      ctx.arc(cx, cy, reach, Math.PI * -0.35 + spin, Math.PI * 1.0 + spin);
      ctx.stroke();
      ctx.strokeStyle = alpha(accent, 0.33 * fade);
      ctx.lineWidth = thin;
      ctx.beginPath();
      ctx.arc(cx, cy, reach * 0.82, Math.PI * 0.20 - spin, Math.PI * 1.5 - spin);
      ctx.stroke();
    } else if (m.style === "halo") {
      const grd = ctx.createRadialGradient(cx, cy, radius * 0.72, cx, cy, reach);
      grd.addColorStop(0, alpha(accent, 0.30 * fade));
      grd.addColorStop(0.62, alpha(accent, 0.16 * fade));
      grd.addColorStop(1, alpha(accent, 0));
      ctx.fillStyle = grd;
      ctx.beginPath();
      ctx.arc(cx, cy, reach, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = alpha(accent, 0.34 * fade);
      ctx.lineWidth = thin;
      ctx.beginPath();
      ctx.arc(cx, cy, reach * 0.94, 0, Math.PI * 2);
      ctx.stroke();
      const spin = Math.PI * 2.3 * ease;
      ctx.strokeStyle = alpha(themeNow.accent2, 0.44 * fade);
      ctx.lineWidth = px(1.6);
      ctx.beginPath();
      ctx.arc(cx, cy, reach * 1.06, spin, spin + 0.34 * Math.PI);
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(cx, cy, reach * 1.06, spin + Math.PI, spin + 1.34 * Math.PI);
      ctx.stroke();
    } else if (m.style === "shock") {
      ctx.strokeStyle = alpha(accent, 0.62 * fade);
      ctx.lineWidth = px(0.6 + 2.0 * fade);
      ctx.beginPath();
      ctx.arc(cx, cy, reach, 0, Math.PI * 2);
      ctx.stroke();
      ctx.strokeStyle = alpha(accent, 0.30 * fade);
      ctx.lineWidth = thin;
      ctx.beginPath();
      ctx.arc(cx, cy, reach * 0.74, 0, Math.PI * 2);
      ctx.stroke();
      ctx.strokeStyle = alpha(accent, 0.22 * fade);
      const spin = 0.55 * ease;
      for (let i = 0; i < 4; i++) {
        const a = Math.PI / 4 + spin + (i * Math.PI) / 2;
        const c = Math.cos(a);
        const s = Math.sin(a);
        ctx.beginPath();
        ctx.moveTo(cx + c * radius * 0.92, cy + s * radius * 0.92);
        ctx.lineTo(cx + c * reach * 1.06, cy + s * reach * 1.06);
        ctx.stroke();
      }
    } else if (m.style === "burst") {
      ctx.strokeStyle = alpha(accent, 0.52 * fade);
      ctx.lineWidth = px(1.6);
      const spin = 0.38 * ease;
      for (let i = 0; i < 8; i++) {
        const a = spin + (i * Math.PI) / 4;
        const c = Math.cos(a);
        const s = Math.sin(a);
        const inner = radius * (0.72 + 0.16 * ease);
        ctx.beginPath();
        ctx.moveTo(cx + c * inner, cy + s * inner);
        ctx.lineTo(cx + c * reach * 1.08, cy + s * reach * 1.08);
        ctx.stroke();
      }
    } else if (m.style === "step") {
      // Quantised growth: the ring advances in four chunky retro steps.
      const stepped = Math.ceil(ease * 4) / 4;
      const box = radius * (0.86 + (m.spread - 0.86) * stepped);
      ctx.strokeStyle = alpha(accent, 0.52 * fade);
      ctx.lineWidth = px(2.4);
      ctx.strokeRect(cx - box, cy - box, box * 2, box * 2);
    } else if (m.style === "ripple") {
      for (let i = 0; i < 3; i++) {
        const local = t - i * 0.20;
        if (local <= 0) continue;
        const k = Math.min(1, local);
        const r = radius * (0.9 + (m.spread - 0.9) * (1 - Math.pow(1 - k, 3)));
        ctx.strokeStyle = alpha(accent, 0.42 * (1 - k));
        ctx.lineWidth = thin;
        ctx.beginPath();
        ctx.arc(cx, cy, r, 0, Math.PI * 2);
        ctx.stroke();
      }
    } else if (m.style === "void") {
      // AMOLED: one hairline ring that snaps outward and vanishes into the
      // black, with a faint second edge so it still reads on a dark panel.
      ctx.strokeStyle = alpha(accent, 0.78 * fade);
      ctx.lineWidth = px(1);
      ctx.beginPath();
      ctx.arc(cx, cy, reach, 0, Math.PI * 2);
      ctx.stroke();
      ctx.strokeStyle = alpha(themeNow.text, 0.20 * fade);
      ctx.lineWidth = px(1);
      ctx.beginPath();
      ctx.arc(cx, cy, reach + px(2.6), 0, Math.PI * 2);
      ctx.stroke();
      ctx.strokeStyle = alpha(accent, 0.42 * fade);
      for (let i = 0; i < 4; i++) {
        const a = (i * Math.PI) / 2;
        const c = Math.cos(a);
        const s = Math.sin(a);
        ctx.beginPath();
        ctx.moveTo(cx + c * (reach + px(4)), cy + s * (reach + px(4)));
        ctx.lineTo(cx + c * (reach + px(8)), cy + s * (reach + px(8)));
        ctx.stroke();
      }
    } else {
      // mono: a precise underline that shoots out from the centre.
      const y = cy + radius * 0.86;
      const half = radius * (0.35 + (m.spread - 0.35) * ease);
      ctx.strokeStyle = alpha(accent, 0.62 * fade);
      ctx.lineWidth = px(2);
      ctx.beginPath();
      ctx.moveTo(cx - half, y);
      ctx.lineTo(cx + half, y);
      ctx.stroke();
      ctx.fillStyle = alpha(accent, 0.66 * fade);
      ctx.beginPath();
      ctx.arc(cx - half, y, px(1.6), 0, Math.PI * 2);
      ctx.arc(cx + half, y, px(1.6), 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();
  }

  function drawDpad(node) {
    const r = node.r;
    const accent = themeNow.accent;

    ctx.fillStyle = themeNow.surface;
    ctx.beginPath();
    ctx.arc(node.cx, node.cy, r, 0, Math.PI * 2);
    ctx.fill();

    ctx.strokeStyle = alpha(themeNow.text, 0.12);
    ctx.lineWidth = px(1.2);
    ctx.beginPath();
    ctx.arc(node.cx, node.cy, r - px(0.6), 0, Math.PI * 2);
    ctx.stroke();

    ctx.strokeStyle = alpha(accent, 0.31);
    ctx.lineWidth = px(2);
    ctx.beginPath();
    ctx.arc(node.cx, node.cy, r - px(2), (205 * Math.PI) / 180, (335 * Math.PI) / 180);
    ctx.stroke();

    drawPressFx(node, node.cx, node.cy, r, accent);

    const armT = r * 0.30;
    const arm = (cx, cy, hw, hh, press, dx, dy) => {
      const k = Math.min(1, Math.max(0, press));
      const held = k > 0.01;
      if (held) {
        ctx.fillStyle = alpha(accent, 0.10 + 0.14 * k);
        roundRectPath(cx - hw - px(4), cy - hh - px(4), (hw + px(4)) * 2, (hh + px(4)) * 2, r * 0.2);
        ctx.fill();
      }
      const inset = 1 - 0.02 * k;
      const ahw = hw * inset;
      const ahh = hh * inset;
      ctx.fillStyle = held ? blendHex(themeNow.surfaceAlt, accent, 0.35 + 0.65 * k) : themeNow.surfaceAlt;
      roundRectPath(cx - ahw, cy - ahh, ahw * 2, ahh * 2, r * 0.16);
      ctx.fill();
      ctx.strokeStyle = held ? alpha(accent, 0.45 + 0.41 * k) : alpha(themeNow.text, 0.10);
      ctx.lineWidth = px(1);
      roundRectPath(cx - ahw, cy - ahh, ahw * 2, ahh * 2, r * 0.16);
      ctx.stroke();
      drawArrow(cx, cy, r, dx, dy, k > 0.55 ? themeNow.bgBottom : held ? alpha(themeNow.bgBottom, 0.4 + 0.6 * k) : alpha(themeNow.text, 0.59));
    };

    arm(node.cx, node.cy - r * 0.55, armT, r * 0.36, node.armT[0], 0, -1);
    arm(node.cx, node.cy + r * 0.55, armT, r * 0.36, node.armT[1], 0, 1);
    arm(node.cx - r * 0.55, node.cy, r * 0.36, armT, node.armT[2], -1, 0);
    arm(node.cx + r * 0.55, node.cy, r * 0.36, armT, node.armT[3], 1, 0);

    ctx.fillStyle = themeNow.surfaceAlt;
    ctx.beginPath();
    ctx.arc(node.cx, node.cy, r * 0.19, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = node.pointer !== null ? accent : alpha(accent, 0.51);
    ctx.beginPath();
    ctx.arc(node.cx, node.cy, r * 0.055, 0, Math.PI * 2);
    ctx.fill();
  }

  function drawArrow(cx, cy, r, dx, dy, color) {
    const ax = cx + dx * r * 0.1;
    const ay = cy + dy * r * 0.1;
    const s = r * 0.11;
    ctx.beginPath();
    if (dy !== 0) {
      const dir = dy < 0 ? -1 : 1;
      ctx.moveTo(ax, ay + s * dir * 1.2);
      ctx.lineTo(ax - s, ay - s * dir * 0.5);
      ctx.lineTo(ax + s, ay - s * dir * 0.5);
    } else {
      const dir = dx < 0 ? -1 : 1;
      ctx.moveTo(ax + s * dir * 1.2, ay);
      ctx.lineTo(ax - s * dir * 0.5, ay - s);
      ctx.lineTo(ax - s * dir * 0.5, ay + s);
    }
    ctx.closePath();
    ctx.fillStyle = color;
    ctx.fill();
  }

  function drawStick(node) {
    const active = node.pointer !== null;
    const accent = node.kind === K_STICK_L ? themeNow.accent : themeNow.accent2;
    const r = node.r;

    ctx.fillStyle = themeNow.surface;
    ctx.beginPath();
    ctx.arc(node.cx, node.cy, r, 0, Math.PI * 2);
    ctx.fill();

    if (active) {
      ctx.strokeStyle = alpha(accent, 0.16);
      ctx.lineWidth = px(7);
      ctx.beginPath();
      ctx.arc(node.cx, node.cy, r - px(3), 0, Math.PI * 2);
      ctx.stroke();
    }
    ctx.strokeStyle = alpha(accent, active ? 0.90 : 0.27);
    ctx.lineWidth = active ? px(2.4) : px(1.3);
    ctx.beginPath();
    ctx.arc(node.cx, node.cy, r - px(1), 0, Math.PI * 2);
    ctx.stroke();

    ctx.strokeStyle = alpha(themeNow.text, 0.10);
    ctx.lineWidth = px(1);
    for (let i = 0; i < 4; i++) {
      const angle = ((45 + i * 90) * Math.PI) / 180;
      const c = Math.cos(angle);
      const s = Math.sin(angle);
      ctx.beginPath();
      ctx.moveTo(node.cx + c * r * 0.82, node.cy + s * r * 0.82);
      ctx.lineTo(node.cx + c * r * 0.93, node.cy + s * r * 0.93);
      ctx.stroke();
    }

    ctx.strokeStyle = alpha(themeNow.text, 0.07);
    ctx.lineWidth = px(1);
    ctx.beginPath();
    ctx.moveTo(node.cx - r * 0.92, node.cy);
    ctx.lineTo(node.cx + r * 0.92, node.cy);
    ctx.moveTo(node.cx, node.cy - r * 0.92);
    ctx.lineTo(node.cx, node.cy + r * 0.92);
    ctx.stroke();

    const kx = node.cx + node.kx * r;
    const ky = node.cy + node.ky * r;
    const kr = r * 0.52;

    if (active) {
      ctx.fillStyle = alpha(accent, 0.20);
      ctx.beginPath();
      ctx.arc(kx, ky, kr * 1.3, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.fillStyle = active ? blendHex(themeNow.surfaceAlt, accent, 0.2) : themeNow.surfaceAlt;
    ctx.beginPath();
    ctx.arc(kx, ky, kr, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = active ? alpha(accent, 0.94) : alpha(themeNow.text, 0.22);
    ctx.lineWidth = active ? px(2.2) : px(1.3);
    ctx.beginPath();
    ctx.arc(kx, ky, kr, 0, Math.PI * 2);
    ctx.stroke();

    ctx.fillStyle = active ? accent : alpha(accent, 0.67);
    ctx.beginPath();
    ctx.arc(kx, ky, kr * 0.16, 0, Math.PI * 2);
    ctx.fill();

    if (!active) {
      drawTracked(
        node.kind === K_STICK_L ? "L STICK" : "R STICK",
        node.cx, node.cy + r * 0.72, r * 0.105,
        alpha(themeNow.text, 0.37), r * 0.028, false,
      );
    }
  }

  function faceColor(index) {
    if (index === 0) return themeNow.triangle;
    if (index === 1) return themeNow.circle;
    if (index === 2) return themeNow.cross;
    return themeNow.square;
  }

  function drawFace(node) {
    const accent = faceColor(node.faceIdx);
    const p = node.pressT;
    const r = node.r * (1 + 0.055 * p);
    const cx = node.cx;
    const cy = node.cy;

    if (p > 0.01) {
      ctx.fillStyle = alpha(accent, (70 * p) / 255);
      ctx.beginPath();
      ctx.arc(cx, cy, node.r * (1.10 + 0.22 * p), 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.fillStyle = blendHex(themeNow.surface, accent, 0.30 * p);
    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, Math.PI * 2);
    ctx.fill();

    ctx.strokeStyle = alpha(accent, (150 + 105 * p) / 255);
    ctx.lineWidth = px(1.6 + 1.2 * p);
    ctx.beginPath();
    ctx.arc(cx, cy, r - px(0.7), 0, Math.PI * 2);
    ctx.stroke();

    ctx.strokeStyle = alpha(themeNow.text, (18 + 24 * p) / 255);
    ctx.lineWidth = px(1);
    ctx.beginPath();
    ctx.arc(cx, cy, r * 0.80, 0, Math.PI * 2);
    ctx.stroke();

    drawPressFx(node, cx, cy, node.r, accent);

    const ink = p > 0.55 ? themeNow.bgBottom : accent;
    if (prefs.faces === "ps") {
      drawGlyph(node.faceIdx, cx, cy, r, ink);
    } else {
      const letter = node.faceIdx === 0 ? "Y" : node.faceIdx === 1 ? "B" : node.faceIdx === 2 ? "A" : "X";
      drawTracked(letter, cx, cy, r * 0.95, ink, 0, true);
    }
  }

  function drawGlyph(index, cx, cy, r, color) {
    ctx.strokeStyle = color;
    ctx.lineWidth = r * 0.20;
    ctx.lineJoin = "round";
    ctx.lineCap = "round";
    const g = r * 0.40;
    if (index === 0) {
      ctx.beginPath();
      ctx.moveTo(cx, cy - g * 1.12);
      ctx.lineTo(cx + g * 1.02, cy + g * 0.72);
      ctx.lineTo(cx - g * 1.02, cy + g * 0.72);
      ctx.closePath();
      ctx.stroke();
    } else if (index === 1) {
      ctx.beginPath();
      ctx.arc(cx, cy, g, 0, Math.PI * 2);
      ctx.stroke();
    } else if (index === 2) {
      ctx.beginPath();
      ctx.moveTo(cx - g, cy - g);
      ctx.lineTo(cx + g, cy + g);
      ctx.moveTo(cx + g, cy - g);
      ctx.lineTo(cx - g, cy + g);
      ctx.stroke();
    } else {
      ctx.beginPath();
      ctx.rect(cx - g, cy - g, g * 2, g * 2);
      ctx.stroke();
    }
  }

  function displayLabel(node) {
    if (prefs.faces === "xbox") {
      if (node.key === "l1") return "LB";
      if (node.key === "l2") return "LT";
      if (node.key === "r1") return "RB";
      if (node.key === "r2") return "RT";
    }
    return node.label;
  }

  function drawPill(node) {
    const accent = themeNow.accent;
    const pressed = node.pressed;
    const p = Math.min(1, Math.max(0, node.pressT));

    if (node.kind === K_PS) {
      if (p > 0.01) {
        ctx.fillStyle = alpha(accent, 0.27 * p);
        ctx.beginPath();
        ctx.arc(node.cx, node.cy, node.r * (1.08 + 0.14 * p), 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.fillStyle = pressed ? blendHex(themeNow.surface, accent, 0.45 * p) : themeNow.surface;
      ctx.beginPath();
      ctx.arc(node.cx, node.cy, node.r * (1 - 0.02 * p), 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = pressed ? alpha(accent, 0.55 + 0.45 * p) : alpha(themeNow.text, 0.19);
      ctx.lineWidth = px(1.3 + 0.9 * p);
      ctx.beginPath();
      ctx.arc(node.cx, node.cy, node.r - px(0.6), 0, Math.PI * 2);
      ctx.stroke();
      drawPressFx(node, node.cx, node.cy, node.r, accent);
      drawTracked(node.label, node.cx, node.cy, node.r * 0.60, p > 0.55 ? themeNow.bgBottom : themeNow.textDim, node.r * 0.08, true);
      return;
    }

    const radius = node.hh > node.hw ? Math.min(node.hw, node.hh) * 0.55 : node.hh * 0.55;
    const hw = node.hw * (1 - 0.018 * p);
    const hh = node.hh * (1 - 0.018 * p);
    if (p > 0.01) {
      ctx.fillStyle = alpha(accent, 0.22 * p);
      roundRectPath(node.cx - node.hw - px(3), node.cy - node.hh - px(3), (node.hw + px(3)) * 2, (node.hh + px(3)) * 2, radius + px(3));
      ctx.fill();
    }
    ctx.fillStyle = pressed ? blendHex(themeNow.surface, accent, 0.42 * p) : themeNow.surface;
    roundRectPath(node.cx - hw, node.cy - hh, hw * 2, hh * 2, radius);
    ctx.fill();
    ctx.strokeStyle = pressed ? alpha(accent, 0.55 + 0.45 * p) : alpha(themeNow.text, 0.16);
    ctx.lineWidth = px(1.2 + 0.8 * p);
    roundRectPath(node.cx - hw, node.cy - hh, hw * 2, hh * 2, radius);
    ctx.stroke();

    drawPressFx(node, node.cx, node.cy, Math.max(node.hw, node.hh), accent);

    const label = displayLabel(node);
    const size = fitTrackedSize(label, node.hw * 1.6, Math.min(node.hh * 1.05, node.hw * 0.60));
    drawTracked(label, node.cx, node.cy, size, p > 0.55 ? themeNow.bgBottom : themeNow.textDim, size * 0.09, true);
  }

  function statusColor() {
    if (statusKind === STATUS_OK) return themeNow.ok;
    if (statusKind === STATUS_WARN) return themeNow.warn;
    return themeNow.muted;
  }

  function drawGear(cx, cy, r, color) {
    ctx.strokeStyle = color;
    ctx.lineWidth = px(1.2);
    ctx.beginPath();
    ctx.arc(cx, cy, r * 0.55, 0, Math.PI * 2);
    ctx.stroke();
    for (let i = 0; i < 6; i++) {
      const angle = (Math.PI / 3) * i;
      const c = Math.cos(angle);
      const s = Math.sin(angle);
      ctx.beginPath();
      ctx.moveTo(cx + c * r * 0.75, cy + s * r * 0.75);
      ctx.lineTo(cx + c * r * 1.05, cy + s * r * 1.05);
      ctx.stroke();
    }
  }

  function drawHud() {
    const h = H * 0.066;
    let textSize = H * 0.026;
    let tracking = textSize * 0.10;
    let tw = trackedWidth(statusText, textSize, tracking, true);

    const maxText = W * 0.82 - h * 1.42;
    if (tw > maxText && tw > 0) {
      textSize *= maxText / tw;
      tracking = textSize * 0.10;
      tw = trackedWidth(statusText, textSize, tracking, true);
    }

    const w = h * 0.62 + tw + h * 0.80;
    const x = W / 2 - w / 2;
    const y = H * 0.030;
    hud.x = x;
    hud.y = y;
    hud.w = w;
    hud.h = h;

    if (hudPressed) {
      ctx.fillStyle = alpha(themeNow.accent, 0.20);
      roundRectPath(x - px(4), y - px(4), w + px(8), h + px(8), h / 2);
      ctx.fill();
    }
    ctx.fillStyle = alpha(themeNow.surface, 0.91);
    roundRectPath(x, y, w, h, h / 2);
    ctx.fill();
    ctx.strokeStyle = hudPressed ? alpha(themeNow.accent, 0.86) : alpha(themeNow.text, 0.13);
    ctx.lineWidth = px(1.2);
    roundRectPath(x, y, w, h, h / 2);
    ctx.stroke();

    const dotX = x + h * 0.38;
    const dotR = h * 0.10;
    const color = statusColor();
    ctx.fillStyle = alpha(color, 0.27);
    ctx.beginPath();
    ctx.arc(dotX, y + h / 2, dotR * 1.9, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.arc(dotX, y + h / 2, dotR, 0, Math.PI * 2);
    ctx.fill();

    if (statusPulse > 0) {
      ctx.strokeStyle = alpha(color, (170 * statusPulse) / 255);
      ctx.lineWidth = px(1.2);
      ctx.beginPath();
      ctx.arc(dotX, y + h / 2, dotR * (1.3 + 3.0 * (1 - statusPulse)), 0, Math.PI * 2);
      ctx.stroke();
    }

    drawTracked(statusText, x + h * 0.62 + tw / 2, y + h / 2, textSize, themeNow.text, tracking, true);
    drawGear(x + w - h * 0.40, y + h / 2, h * 0.19, alpha(themeNow.text, 0.59));

  }

  function drawEditOverlay() {
    for (const node of nodes) {
      if (node.hidden) continue;
      const ex = extW(node) + px(7);
      const ey = extH(node) + px(7);
      const selected = node === editNode;
      if (selected) {
        ctx.fillStyle = alpha(themeNow.accent, 0.09);
        roundRectPath(node.cx - ex, node.cy - ey, ex * 2, ey * 2, px(12));
        ctx.fill();
      }
      ctx.strokeStyle = alpha(selected ? themeNow.accent : themeNow.muted, selected ? 0.90 : 0.41);
      ctx.lineWidth = selected ? px(1.8) : px(1.1);
      ctx.setLineDash([px(7), px(5)]);
      roundRectPath(node.cx - ex, node.cy - ey, ex * 2, ey * 2, px(12));
      ctx.stroke();
      ctx.setLineDash([]);

      const label = `${node.label}  ${Math.round(node.scale * 100)}%`;
      const size = H * 0.017;
      const tracking = size * 0.09;
      const textWidth = trackedWidth(label, size, tracking, true);
      const lx = Math.max(textWidth / 2 + px(4), Math.min(node.cx, W - textWidth / 2 - px(4)));
      const ly = node.cy - ey > H * 0.10 ? node.cy - ey - px(10) : node.cy + ey + px(14);
      drawTracked(label, lx, ly, size, alpha(themeNow.text, 0.76), tracking, true);
    }

    drawTracked(
      "DRAG TO MOVE   \u00b7   PINCH TO RESIZE   \u00b7   HOLD TO HIDE",
      W / 2, H * 0.44, H * 0.019, alpha(themeNow.muted, 0.88), H * 0.0048, true,
    );
  }

  // Mirrors GamepadView.drawBackdrop() in the Android app: static, cheap
  // decoration selected by the palette, with no particles to animate.
  function drawBackdrop() {
    const style = themeNow.backdrop;
    if (!style || style === "none" || style === "glow") return;
    ctx.save();
    if (style === "grid") {
      const step = H * 0.13;
      ctx.strokeStyle = alpha(themeNow.accent, 13 / 255);
      ctx.lineWidth = 1;
      ctx.beginPath();
      for (let x = W * 0.06; x < W; x += step) {
        ctx.moveTo(x, H * 0.10);
        ctx.lineTo(x, H * 0.94);
      }
      for (let y = H * 0.12; y < H * 0.94; y += step) {
        ctx.moveTo(W * 0.02, y);
        ctx.lineTo(W * 0.98, y);
      }
      ctx.stroke();
    } else if (style === "scan") {
      ctx.strokeStyle = alpha(themeNow.text, 8 / 255);
      ctx.lineWidth = 1;
      ctx.beginPath();
      for (let y = 0; y < H; y += 6) {
        ctx.moveTo(0, y);
        ctx.lineTo(W, y);
      }
      ctx.stroke();
    } else if (style === "speed") {
      ctx.lineWidth = 1.4;
      for (let i = 0; i < 7; i++) {
        const y = H * (0.22 + i * 0.108);
        const left = W * (0.04 + (i % 3) * 0.03);
        const len = W * (0.10 + (i % 4) * 0.035);
        ctx.strokeStyle = alpha(
          i % 2 === 0 ? themeNow.accent : themeNow.accent2,
          (15 + (i % 3) * 5) / 255,
        );
        ctx.beginPath();
        ctx.moveTo(left, y);
        ctx.lineTo(left + len, y);
        ctx.moveTo(W - left, y);
        ctx.lineTo(W - left - len, y);
        ctx.stroke();
      }
    } else if (style === "frost") {
      const frost = ctx.createLinearGradient(0, 0, W * 0.9, H * 0.85);
      frost.addColorStop(0, "rgba(255,255,255,0.18)");
      frost.addColorStop(1, "rgba(255,255,255,0)");
      ctx.fillStyle = frost;
      ctx.fillRect(0, 0, W, H);
    }
    ctx.restore();
  }

  function render() {
    if (W <= 0 || H <= 0) return;
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    ctx.globalAlpha = 1;

    const bg = ctx.createLinearGradient(0, 0, 0, H);
    bg.addColorStop(0, themeNow.bgTop);
    bg.addColorStop(0.58, themeNow.bgMid);
    bg.addColorStop(1, themeNow.bgBottom);
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, W, H);

    // AMOLED themes drop the decorative glow so every background pixel is
    // genuinely black; the value blends in over the theme cross-fade.
    const glowStrength = themeNow.glow ?? 1;
    if (glowStrength > 0.001) {
      const glow = ctx.createRadialGradient(W * 0.5, -H * 0.04, 0, W * 0.5, -H * 0.04, H * 1.05);
      glow.addColorStop(0, alpha(themeNow.accent, ((themeNow.dark ? 40 : 20) / 255) * glowStrength));
      glow.addColorStop(1, alpha(themeNow.accent2, 0));
      ctx.fillStyle = glow;
      ctx.fillRect(0, 0, W, H);
    }
    drawBackdrop();

    const entryAlpha = enterT < 1 ? 1 - Math.pow(1 - enterT, 3) : 1;
    ctx.save();
    if (enterT < 1) {
      ctx.globalAlpha = entryAlpha;
      ctx.translate(W / 2, H / 2);
      const scale = 0.982 + 0.018 * entryAlpha;
      ctx.scale(scale, scale);
      ctx.translate(-W / 2, -H / 2);
    }

    for (const node of nodes) {
      if (node.hidden) {
        ctx.globalAlpha = entryAlpha;
        if (editMode) drawPlaceholder(node);
        continue;
      }
      ctx.globalAlpha = entryAlpha;
      if (node.kind === K_DPAD) drawDpad(node);
      else if (node.kind === K_STICK_L || node.kind === K_STICK_R) drawStick(node);
      else if (node.kind === K_FACE) drawFace(node);
      else drawPill(node);
    }
    ctx.restore();
    ctx.globalAlpha = 1;

    if (editMode) {
      drawEditOverlay();
    } else {
      drawHud();
      drawWatermark();
    }
  }

  // --------------------------------------------------------------- animation
  function requestFrame() {
    if (frameHandle) return;
    frameHandle = requestAnimationFrame(frame);
  }

  function stepAnimations(dt) {
    const step = Math.max(0.25, Math.min(3, dt / 16.667));
    let active = false;

    for (const node of nodes) {
      if (node.ripple > 0) {
        if (prefs.motion) {
          node.ripple += dt / motionOf(themeNow).ms;
          if (node.ripple >= 1) node.ripple = 0;
          active = true;
        } else {
          node.ripple = 0;
        }
      }

      if (node.kind === K_DPAD) {
        const armTargets = [
          node.up || keyDpad.up ? 1 : 0,
          node.down || keyDpad.down ? 1 : 0,
          node.left || keyDpad.left ? 1 : 0,
          node.right || keyDpad.right ? 1 : 0,
        ];
        for (let i = 0; i < 4; i++) {
          const armDelta = armTargets[i] - node.armT[i];
          if (Math.abs(armDelta) < 0.003 && Math.abs(node.armVel[i]) < 0.003) {
            node.armT[i] = armTargets[i];
            node.armVel[i] = 0;
            continue;
          }
          node.armVel[i] += (armDelta * PRESS_STIFFNESS - node.armVel[i] * PRESS_DAMPING) * step;
          node.armT[i] = Math.max(-0.02, Math.min(1.15, node.armT[i] + node.armVel[i] * step));
          active = true;
        }
      }

      const target = node.pressed || node.pointer !== null ? 1 : 0;
      const delta = target - node.pressT;
      if (Math.abs(delta) < 0.003 && Math.abs(node.pressVel) < 0.003) {
        node.pressT = target;
        node.pressVel = 0;
        continue;
      }
      node.pressVel += (delta * PRESS_STIFFNESS - node.pressVel * PRESS_DAMPING) * step;
      node.pressT = Math.max(-0.02, Math.min(1.15, node.pressT + node.pressVel * step));
      active = true;
    }

    if (themeT < 1) {
      themeT = Math.min(1, themeT + dt / 300);
      const e = themeT * themeT * themeT * (themeT * (themeT * 6 - 15) + 10);
      themeNow = themeT >= 1 ? themeTarget : blendThemes(themeFrom, themeTarget, e);
      applyCssTheme(themeNow);
      active = true;
    }

    if (enterT < 1) {
      enterT = Math.min(1, enterT + dt / 460);
      active = true;
    }

    if (statusPulse > 0) {
      statusPulse = Math.max(0, statusPulse - dt / 620);
      active = true;
    }
    return active;
  }

  function frame(now) {
    frameHandle = 0;
    const dt = lastFrameAt === 0 ? 16 : Math.max(1, Math.min(48, now - lastFrameAt));
    lastFrameAt = now;
    const active = stepAnimations(dt);
    if (dirty || active) {
      render();
      dirty = false;
    }
    if (active) requestFrame();
    else lastFrameAt = 0;
  }

  function safeInsets() {
    const style = getComputedStyle(document.documentElement);
    const read = (name) => {
      const value = parseFloat(style.getPropertyValue(name));
      return Number.isFinite(value) ? Math.max(0, value) : 0;
    };
    return {
      top: read("--safe-top"),
      right: read("--safe-right"),
      bottom: read("--safe-bottom"),
      left: read("--safe-left"),
    };
  }

  let layoutKey = "";
  function resize() {
    const rect = canvas.getBoundingClientRect();
    const width = Math.max(1, rect.width);
    const height = Math.max(1, rect.height);
    const dpr = Math.max(1, Math.min(3, window.devicePixelRatio || 1));
    const key = `${width}|${height}|${dpr}`;
    const changed = key !== layoutKey;
    layoutKey = key;
    W = width;
    H = height;
    DPR = dpr;
    // Reassigning canvas.width/height clears the bitmap. Only do it when the
    // geometry actually changed; the repeated iOS rechecks are cheap then.
    if (changed) {
      canvas.width = Math.round(W * DPR);
      canvas.height = Math.round(H * DPR);
    }
    layoutControls();
    dirty = true;
    requestFrame();
    if (pip && !pip.hidden) placePip();
    if (!entered) {
      entered = true;
      enterT = 0;
    }
  }

  // iOS standalone (Home Screen web app) can apply its final viewport and
  // safe-area geometry after the first paint and never fire resize. Watch the
  // canvas box itself, and recheck briefly on launch/wake/rotation so a late
  // layout change cannot leave the bitmap stretched into the new box.
  if (window.ResizeObserver) new ResizeObserver(resize).observe(canvas);
  function remeasureSoon() {
    for (const delay of [0, 100, 300, 700, 1400]) window.setTimeout(resize, delay);
  }
  window.addEventListener("orientationchange", remeasureSoon);
  window.addEventListener("focus", resize);

  buildNodes();
  applyCssTheme(themeNow);
  window.addEventListener("resize", resize);
  if (window.visualViewport) window.visualViewport.addEventListener("resize", resize);

  // ------------------------------------------------------------------- input
  const holds = new Map(); // node key -> Set of source ids ("p1", "kKeyQ")
  const keys = new Set();
  const keyDpad = { up: false, down: false, left: false, right: false };
  let hudPointer = null;
  let lastRumbleAt = 0;
  let lastRumbleLevel = -1;

  function cancelRumble() {
    lastRumbleLevel = -1;
    try {
      if ("vibrate" in navigator) navigator.vibrate(0);
    } catch (_error) {
      /* ignore */
    }
  }

  let editNode = null;
  let editPointer = null;
  let pinchPointer = null;
  const editPoints = new Map(); // pointer id -> { x, y }
  let dragOffX = 0;
  let dragOffY = 0;
  let downX = 0;
  let downY = 0;
  let moved = false;
  let pinchStartDist = 1;
  let pinchStartScale = 1;
  let longPressTimer = 0;

  function nodeByKey(key) {
    return nodes.find((node) => node.key === key) || null;
  }

  function localPoint(event) {
    const rect = canvas.getBoundingClientRect();
    return { x: event.clientX - rect.left, y: event.clientY - rect.top };
  }

  function triggerHaptic(ms) {
    if (!prefs.haptics || prefs.strength <= 0) return;
    if (!("vibrate" in navigator)) return;
    try {
      navigator.vibrate(Math.max(1, Math.round((ms * prefs.strength) / 100)));
    } catch (_error) {
      /* some browsers block vibration without a gesture */
    }
  }

  function sourceSet(node) {
    let set = holds.get(node.key);
    if (!set) {
      set = new Set();
      holds.set(node.key, set);
    }
    return set;
  }

  function pressFx(node) {
    if (!prefs.motion) return;
    node.ripple = 0.0001;
    dirty = true;
    requestFrame();
  }

  function hold(node, source) {
    if (!node) return;
    const wasPressed = node.pressed;
    sourceSet(node).add(source);
    node.pressed = true;
    if (!wasPressed) pressFx(node);
    dirty = true;
    requestFrame();
  }

  function unhook(node, source) {
    if (!node) return;
    const set = holds.get(node.key);
    if (set) {
      set.delete(source);
      if (set.size === 0) holds.delete(node.key);
    }
    node.pressed = holds.has(node.key);
    dirty = true;
    requestFrame();
  }

  function hitNode(node, x, y) {
    if (node.kind === K_PILL || node.kind === K_PS || node.kind === K_SHOULDER) {
      return x >= node.cx - node.hw * 1.1 && x <= node.cx + node.hw * 1.1
        && y >= node.cy - node.hh * 1.15 && y <= node.cy + node.hh * 1.15;
    }
    if (node.kind === K_FACE) {
      return Math.hypot(x - node.cx, y - node.cy) <= node.r * 1.4;
    }
    return Math.hypot(x - node.cx, y - node.cy) <= node.r * 1.5;
  }

  function nearestFace(x, y, except) {
    let best = null;
    let bestDistance = Infinity;
    for (const node of faceNodes) {
      if (node.hidden) continue;
      if (node.pointer !== null && node !== except) continue;
      const distance = Math.hypot(x - node.cx, y - node.cy);
      if (distance <= node.r * 1.55 && distance < bestDistance) {
        bestDistance = distance;
        best = node;
      }
    }
    return best;
  }

  function moveStick(node, x, y) {
    let dx = x - node.cx;
    let dy = y - node.cy;
    const distance = Math.hypot(dx, dy);
    if (distance > node.r) {
      dx = (dx / distance) * node.r;
      dy = (dy / distance) * node.r;
    }
    node.kx = dx / node.r;
    node.ky = dy / node.r;
    dirty = true;
    requestFrame();
  }

  function moveDpad(node, x, y) {
    const dx = x - node.cx;
    const dy = y - node.cy;
    const threshold = node.r * 0.33;
    const up = dy < -threshold;
    const down = dy > threshold;
    const left = dx < -threshold;
    const right = dx > threshold;
    if (up !== node.up || down !== node.down || left !== node.left || right !== node.right) {
      const wasActive = node.up || node.down || node.left || node.right;
      node.up = up;
      node.down = down;
      node.left = left;
      node.right = right;
      if (!wasActive && (up || down || left || right)) pressFx(node);
      dirty = true;
      requestFrame();
    }
  }

  function padDown(event) {
    const { x, y } = localPoint(event);
    const id = event.pointerId;
    const source = "p" + id;

    if (hudPointer === null
      && x >= hud.x && x <= hud.x + hud.w
      && y >= hud.y && y <= hud.y + hud.h) {
      hudPointer = id;
      hudPressed = true;
      triggerHaptic(8);
      dirty = true;
      requestFrame();
      return;
    }

    const face = nearestFace(x, y, null);
    if (face && face.pointer === null) {
      face.pointer = id;
      hold(face, source);
      triggerHaptic(12);
      return;
    }

    for (const node of playOrder) {
      if (node.kind === K_FACE) continue;
      if (node.hidden || node.pointer !== null || !hitNode(node, x, y)) continue;
      node.pointer = id;
      if (node.kind === K_DPAD) {
        moveDpad(node, x, y);
        triggerHaptic(10);
      } else if (node.kind === K_STICK_L || node.kind === K_STICK_R) {
        moveStick(node, x, y);
        triggerHaptic(10);
      } else {
        hold(node, source);
        triggerHaptic(12);
      }
      return;
    }
  }

  function padMove(event) {
    const { x, y } = localPoint(event);
    const id = event.pointerId;

    if (hudPointer === id) {
      hudPressed = x >= hud.x && x <= hud.x + hud.w && y >= hud.y && y <= hud.y + hud.h;
      dirty = true;
      requestFrame();
      return;
    }

    for (const node of playOrder) {
      if (node.pointer !== id) continue;
      if (node.kind === K_DPAD) moveDpad(node, x, y);
      else if (node.kind === K_STICK_L || node.kind === K_STICK_R) moveStick(node, x, y);
      else if (node.kind === K_FACE) rollFace(node, id, x, y);
      else {
        const inside = hitNode(node, x, y);
        if (inside) hold(node, "p" + id);
        else unhook(node, "p" + id);
      }
      return;
    }
  }

  function rollFace(node, id, x, y) {
    const target = nearestFace(x, y, node);
    if (target === node) {
      hold(node, "p" + id);
      return;
    }
    if (target) {
      unhook(node, "p" + id);
      node.pointer = null;
      target.pointer = id;
      hold(target, "p" + id);
      triggerHaptic(12);
    } else {
      unhook(node, "p" + id);
    }
  }

  function padUp(event, cancelled = false) {
    const { x, y } = localPoint(event);
    const id = event.pointerId;

    if (hudPointer === id) {
      hudPointer = null;
      hudPressed = false;
      dirty = true;
      requestFrame();
      // An iOS interruption sends pointercancel, not a completed tap. Never
      // treat that as the user opening CONTROL CENTRE.
      if (!cancelled && x >= hud.x && x <= hud.x + hud.w && y >= hud.y && y <= hud.y + hud.h) {
        openSettings();
      }
      return;
    }

    for (const node of playOrder) {
      if (node.pointer !== id) continue;
      node.pointer = null;
      if (node.kind === K_STICK_L || node.kind === K_STICK_R) {
        node.kx = 0;
        node.ky = 0;
      } else if (node.kind === K_DPAD) {
        node.up = false;
        node.down = false;
        node.left = false;
        node.right = false;
      }
      unhook(node, "p" + id);
      return;
    }
  }

  function resetInputs() {
    holds.clear();
    keys.clear();
    keyDpad.up = false;
    keyDpad.down = false;
    keyDpad.left = false;
    keyDpad.right = false;
    for (const node of nodes) {
      node.pressed = false;
      node.pointer = null;
      node.up = false;
      node.down = false;
      node.left = false;
      node.right = false;
      node.kx = 0;
      node.ky = 0;
    }
    hudPointer = null;
    hudPressed = false;
    dirty = true;
    requestFrame();
  }

  function keyboardAxis(side) {
    let x = 0;
    let y = 0;
    if (side === "l") {
      if (keys.has("KeyA")) x -= 1;
      if (keys.has("KeyD")) x += 1;
      if (keys.has("KeyW")) y -= 1;
      if (keys.has("KeyS")) y += 1;
    } else {
      if (keys.has("KeyJ")) x -= 1;
      if (keys.has("KeyL")) x += 1;
      if (keys.has("KeyI")) y -= 1;
      if (keys.has("KeyK")) y += 1;
    }
    const length = Math.hypot(x, y);
    if (length > 1) {
      x /= length;
      y /= length;
    }
    return { x, y };
  }

  function axes(node) {
    let kx = node.kx;
    let ky = node.ky;
    if (node.pointer === null) {
      const keyboard = keyboardAxis(node.kind === K_STICK_L ? "l" : "r");
      kx = keyboard.x;
      ky = keyboard.y;
    }
    const magnitude = Math.hypot(kx, ky);
    const deadzone = prefs.deadzone / 100;
    if (magnitude <= deadzone) return [0, 0];
    const scaled = Math.min(1, (magnitude - deadzone) / Math.max(0.0001, 1 - deadzone));
    const curve = prefs.curve / 100;
    const shaped = curve <= 0.001 ? scaled : scaled * (1 - curve + curve * scaled * scaled);
    const ux = (kx / magnitude) * shaped;
    const uy = (ky / magnitude) * shaped;
    return [Math.trunc(ux * 32767), Math.trunc(-uy * 32767)];
  }

  function snapshot() {
    let buttons = 0;
    for (const node of nodes) {
      if (node.kind === K_DPAD) {
        if (node.up || keyDpad.up) buttons |= 1 << BITS.up;
        if (node.down || keyDpad.down) buttons |= 1 << BITS.down;
        if (node.left || keyDpad.left) buttons |= 1 << BITS.left;
        if (node.right || keyDpad.right) buttons |= 1 << BITS.right;
      } else if (node.pressed) {
        buttons |= 1 << node.bit;
      }
    }
    const [lx, ly] = axes(leftStick);
    const [rx, ry] = axes(rightStick);
    return {
      b: buttons,
      lx, ly, rx, ry,
      l2: buttons & (1 << BITS.l2) ? 255 : 0,
      r2: buttons & (1 << BITS.r2) ? 255 : 0,
      w: prefs.slot,
    };
  }

  // --------------------------------------------------------------- edit mode
  function nodeAt(x, y) {
    for (let i = nodes.length - 1; i >= 0; i--) {
      const node = nodes[i];
      const ex = extW(node) + px(10);
      const ey = extH(node) + px(10);
      if (x >= node.cx - ex && x <= node.cx + ex && y >= node.cy - ey && y <= node.cy + ey) {
        return node;
      }
    }
    return null;
  }

  function editDown(event) {
    const { x, y } = localPoint(event);
    const id = event.pointerId;
    editPoints.set(id, { x, y });
    if (editNode === null) {
      const node = nodeAt(x, y);
      if (!node) return;
      editNode = node;
      editPointer = id;
      if (node.hidden) {
        node.hidden = false;
        toast(`${node.label} restored`);
      }
      dragOffX = node.cx - x;
      dragOffY = node.cy - y;
      downX = x;
      downY = y;
      moved = false;
      clearTimeout(longPressTimer);
      longPressTimer = setTimeout(() => {
        const target = editNode;
        if (!target || moved) return;
        target.hidden = true;
        triggerHaptic(20);
        toast(`${target.label} hidden \u00b7 SHOW ALL restores it`);
        dirty = true;
        requestFrame();
      }, 520);
      triggerHaptic(8);
      dirty = true;
      requestFrame();
      return;
    }

    if (pinchPointer === null) {
      pinchPointer = id;
      const primary = editPoints.get(editPointer) || { x: editNode.cx - dragOffX, y: editNode.cy - dragOffY };
      pinchStartDist = Math.max(1, Math.hypot(x - primary.x, y - primary.y));
      pinchStartScale = editNode.scale;
      moved = true;
      clearTimeout(longPressTimer);
    }
  }

  function editMove(event) {
    const node = editNode;
    if (!node) return;
    const id = event.pointerId;
    const { x, y } = localPoint(event);
    if (editPoints.has(id)) editPoints.set(id, { x, y });

    if (pinchPointer !== null) {
      if (id !== pinchPointer && id !== editPointer) return;
      const primary = editPoints.get(editPointer);
      const second = editPoints.get(pinchPointer);
      if (!primary || !second) return;
      const distance = Math.max(1, Math.hypot(second.x - primary.x, second.y - primary.y));
      node.scale = Math.max(0.55, Math.min(1.9, pinchStartScale * (distance / pinchStartDist)));
      if (node.kind === K_FACE) node.customized = true;
      layoutControls();
      dirty = true;
      requestFrame();
      return;
    }

    if (id !== editPointer) return;
    if (!moved && Math.hypot(x - downX, y - downY) > px(10)) {
      moved = true;
      clearTimeout(longPressTimer);
    }
    if (!moved) return;
    node.fx = Math.max(0, Math.min(1, (x + dragOffX) / W));
    node.fy = Math.max(0, Math.min(1, (y + dragOffY) / H));
    if (node.kind === K_FACE) node.customized = true;
    layoutControls();
    dirty = true;
    requestFrame();
  }

  function editUp(event) {
    const id = event.pointerId;
    editPoints.delete(id);
    if (id === pinchPointer) {
      pinchPointer = null;
      return;
    }
    if (id === editPointer) finishEdit();
  }

  function finishEdit() {
    clearTimeout(longPressTimer);
    editNode = null;
    editPointer = null;
    pinchPointer = null;
    editPoints.clear();
    moved = false;
    layoutControls();
    persistLayout();
    dirty = true;
    requestFrame();
  }

  function enterEditMode() {
    if (editMode) return;
    editMode = true;
    resetInputs();
    clearTimeout(longPressTimer);
    editNode = null;
    editPointer = null;
    pinchPointer = null;
    editPoints.clear();
    hudPressed = false;
    hudPointer = null;
    if (pipVisible()) setPipVisible(false);
    showEditBar();
    toast("Drag to move \u00b7 pinch to resize \u00b7 hold to hide");
    dirty = true;
    requestFrame();
  }

  function exitEditMode(save) {
    if (!editMode) return;
    if (save) persistLayout();
    editMode = false;
    clearTimeout(longPressTimer);
    editNode = null;
    hideEditBar();
    if (prefs.screen) setPipVisible(true);
    dirty = true;
    requestFrame();
  }

  function resetLayout() {
    for (const node of nodes) {
      node.scale = 1;
      node.hidden = false;
      node.customized = false;
      node.fx = node.defFx;
      node.fy = node.defFy;
    }
    layoutControls();
    dirty = true;
    requestFrame();
  }

  function showAll() {
    for (const node of nodes) node.hidden = false;
    dirty = true;
    requestFrame();
  }

  // ------------------------------------------------------------------ events
  canvas.addEventListener("pointerdown", (event) => {
    event.preventDefault();
    try {
      canvas.setPointerCapture(event.pointerId);
    } catch (_error) {
      /* older browsers */
    }
    if (editMode) editDown(event);
    else padDown(event);
  });

  canvas.addEventListener("pointermove", (event) => {
    event.preventDefault();
    if (editMode) editMove(event);
    else padMove(event);
  });

  const finishPointer = (event) => {
    if (editMode) editUp(event);
    else padUp(event, event.type === "pointercancel");
  };
  canvas.addEventListener("pointerup", finishPointer);
  canvas.addEventListener("pointercancel", finishPointer);
  canvas.addEventListener("lostpointercapture", finishPointer);
  canvas.addEventListener("contextmenu", (event) => event.preventDefault());

  // iOS 12 and older have no Pointer Events. Translate native touch events
  // into the same small shape the pointer handlers use so the pad, stick
  // dragging and layout editing still work. Newer Safari uses the pointer path
  // above; registering both there would apply every touch twice.
  if (!window.PointerEvent) {
    const asPointer = (touch, type) => ({
      pointerId: touch.identifier,
      clientX: touch.clientX,
      clientY: touch.clientY,
      type,
      preventDefault() {},
    });
    const dispatch = (handler) => (event) => {
      event.preventDefault();
      for (const touch of Array.from(event.changedTouches || [])) {
        handler(asPointer(touch, event.type), event.type);
      }
    };
    const down = (point) => (editMode ? editDown(point) : padDown(point));
    const move = (point) => (editMode ? editMove(point) : padMove(point));
    const up = (point, type) => (editMode ? editUp(point) : padUp(point, type === "touchcancel"));
    canvas.addEventListener("touchstart", dispatch(down), { passive: false });
    canvas.addEventListener("touchmove", dispatch(move), { passive: false });
    canvas.addEventListener("touchend", dispatch(up), { passive: false });
    canvas.addEventListener("touchcancel", dispatch(up), { passive: false });
  }

  // ----------------------------------------------------------------- keyboard
  const keyButtons = {
    ArrowUp: "@dpad-up",
    ArrowRight: "@dpad-right",
    ArrowDown: "@dpad-down",
    ArrowLeft: "@dpad-left",
    KeyQ: "l1",
    KeyE: "r1",
    Digit1: "l2",
    Digit2: "r2",
    Numpad1: "l2",
    Numpad2: "cro",
    Numpad4: "squ",
    Numpad6: "cir",
    Numpad8: "tri",
    Enter: "start",
    NumpadEnter: "start",
    ShiftLeft: "select",
    ShiftRight: "select",
    Backquote: "ps",
    KeyZ: "l3",
    KeyC: "r3",
  };
  const axisKeys = new Set(["KeyW", "KeyA", "KeyS", "KeyD", "KeyI", "KeyJ", "KeyK", "KeyL"]);

  function typingTarget(target) {
    const tag = (target && target.tagName ? target.tagName : "").toLowerCase();
    return tag === "input" || tag === "textarea" || tag === "select";
  }

  window.addEventListener("keydown", (event) => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    if (typingTarget(event.target)) return;
    if (!dialogScrim.hidden || sheetOpen) return;
    if (editMode) {
      if (event.code === "Escape") {
        event.preventDefault();
        exitEditMode(true);
      }
      return;
    }
    const target = keyButtons[event.code];
    if (target) {
      event.preventDefault();
      if (target.startsWith("@dpad-")) {
        const dir = target.slice(6);
        if (!keyDpad[dir]) pressFx(dpadNode);
        keyDpad[dir] = true;
        dirty = true;
        requestFrame();
      } else if (!event.repeat) {
        hold(nodeByKey(target), "k" + event.code);
      }
      return;
    }
    if (axisKeys.has(event.code)) {
      event.preventDefault();
      keys.add(event.code);
      dirty = true;
      requestFrame();
    }
  });

  window.addEventListener("keyup", (event) => {
    const target = keyButtons[event.code];
    if (target) {
      event.preventDefault();
      if (target.startsWith("@dpad-")) {
        keyDpad[target.slice(6)] = false;
        dirty = true;
        requestFrame();
      } else {
        unhook(nodeByKey(target), "k" + event.code);
      }
      return;
    }
    if (axisKeys.has(event.code)) {
      event.preventDefault();
      keys.delete(event.code);
      dirty = true;
      requestFrame();
    }
  });

  window.addEventListener("blur", resetInputs);
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) resetInputs();
    else {
      wakeSocket();
      remeasureSoon();
    }
  });

  // ------------------------------------------------------------------ network
  const VERSION = "2.2.11";
  let socket = null;
  let connected = false;
  let manualOffline = false;
  let retry = 0;
  let reconnectTimer = 0;
  // A restarted receiver issues a new browser key. An already-open tab keeps
  // the old one, so detect the 401 instead of showing CONNECTING forever.
  let linkStale = false;
  let linkCheckPending = false;
  let serverName = "lemoGamePad";
  let maxPlayers = MAX_PLAYERS;
  let screenAvailable = false;
  let assignedSlot = 0;
  let partyLocked = false;
  let isHost = false;
  let lastSnapshot = "";
  let lastSentAt = 0;
  let lastPingAt = 0;
  let lastPongAt = 0;
  let lastRtt = -1;
  let rttHistory = [];
  // Pad swap: pendingSwap is the pad we asked for, swapPromptId the request
  // currently on screen, lastSwapResultId dedupes redundant result packets.
  let pendingSwap = 0;
  let pendingSwapTimer = 0;
  let swapPromptId = 0;
  let swapPromptFrom = 0;
  let swapPromptTimer = 0;
  let answeredSwapId = 0;
  let lastAskId = 0;
  let lastSwapResultId = 0;

  // Home Screen URLs may have no query string, so both the page probe and the
  // WebSocket use the cached key when the URL does not carry one.
  function pageUrl(path = location.pathname) {
    const params = new URLSearchParams(location.search);
    if (!params.get("k") && PAIR_KEY) params.set("k", PAIR_KEY);
    const query = params.toString();
    return `${path}${query ? `?${query}` : ""}`;
  }

  function socketUrl(path) {
    const scheme = location.protocol === "https:" ? "wss:" : "ws:";
    return `${scheme}//${location.host}${pageUrl(path)}`;
  }

  function updateStatus() {
    syncOfflineBanner();
    if (!connected) {
      if (manualOffline) setStatus("OFFLINE", STATUS_IDLE);
      else if (linkStale) setStatus("LINK EXPIRED \u2014 RESCAN QR", STATUS_WARN);
      else setStatus("CONNECTING\u2026", STATUS_WARN);
      return;
    }
    if (assignedSlot <= 0) {
      setStatus("WAITING FOR A PAD", STATUS_WARN);
      return;
    }
    const name = serverName || location.hostname;
    const rtt = lastRtt >= 0 ? `  \u00b7  ${lastRtt} ms` : "";
    const party = partyLocked
      ? (isHost ? "  \u00b7  HOST \u00b7 LOCK" : "  \u00b7  LOCK")
      : (isHost ? "  \u00b7  HOST" : "");
    setStatus(`${name}  \u00b7  P${assignedSlot}${party}${rtt}`, STATUS_OK);
  }

  function openSocket() {
    clearTimeout(reconnectTimer);
    reconnectTimer = 0;
    if (manualOffline) return;
    if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) return;

    updateStatus();
    let ws;
    try {
      ws = new WebSocket(socketUrl("/ws"));
    } catch (_error) {
      scheduleReconnect();
      return;
    }
    socket = ws;

    ws.addEventListener("open", () => {
      if (ws !== socket) return;
      connected = true;
      everConnected = true;
      linkStale = false;
      retry = 0;
      lastSnapshot = "";
      lastSentAt = 0;
      lastPingAt = 0;
      lastPongAt = Date.now();
      updateStatus();
      syncSheet();
    });

    ws.addEventListener("message", (event) => {
      if (ws !== socket) return;
      if (typeof event.data !== "string") return;
      let message;
      try {
        message = JSON.parse(event.data);
      } catch (_error) {
        return;
      }
      if (!message || typeof message !== "object") return;
      if (message.t === "h") {
        serverName = String(message.n || "lemoGamePad").slice(0, 32);
        maxPlayers = Math.max(1, Math.min(MAX_PLAYERS, Number(message.max) || MAX_PLAYERS));
        screenAvailable = Boolean(message.screen);
        partyLocked = Boolean(message.locked);
        isHost = Boolean(message.host);
        const lanIps = Array.isArray(message.ips) ? message.ips.map(String) : [];
        const currentHost = location.hostname;
        const localTest = currentHost === "localhost" || currentHost === "127.0.0.1" || currentHost === "::1";
        if (
          lanIps.length &&
          typeof message.url === "string" &&
          currentHost &&
          !localTest &&
          !lanIps.includes(currentHost)
        ) {
          let label = currentHost;
          try {
            label = new URL(message.url).host;
          } catch (_error) {
            /* keep the address from the current page */
          }
          showNetworkNotice(message.url, label);
        }
        updateStatus();
        syncSheet();
        syncSlotChips();
      } else if (message.t === "net") {
        let label = location.host;
        if (typeof message.u === "string") {
          try {
            label = new URL(message.u).host;
          } catch (_error) {
            /* show the current host when the hint is malformed */
          }
        }
        showNetworkNotice(message.u, label);
      } else if (message.t === "s") {
        assignedSlot = Math.max(0, Number(message.n) || 0);
        updateStatus();
        refreshSlotChips();
        syncStatus();
      } else if (message.t === "q") {
        lastPongAt = Date.now();
        if (typeof message.c === "number") {
          const sample = Math.max(0, Date.now() - message.c);
          if (sample < 60000) {
            lastRtt = sample;
            rttHistory.push(sample);
            if (rttHistory.length > RTT_HISTORY) rttHistory.shift();
          }
        }
        if (message.n) {
          const slot = Math.max(0, Number(message.n) || 0);
          if (slot !== assignedSlot) {
            assignedSlot = slot;
            refreshSlotChips();
            syncStatus();
          }
        }
        if (typeof message.lock === "boolean" || typeof message.host === "boolean") {
          const nextLocked = Boolean(message.lock);
          const nextHost = Boolean(message.host);
          if (nextLocked !== partyLocked || nextHost !== isHost) {
            partyLocked = nextLocked;
            isHost = nextHost;
            syncSlotChips();
          }
        }
        updateStatus();
        syncStatus();
      } else if (message.t === "r") {
        vibrateRumble(Number(message.s) || 0, Number(message.l) || 0);
      } else if (message.t === "ask") {
        showSwapPrompt(Number(message.id) || 0, Number(message.f) || 0);
      } else if (message.t === "sr") {
        handleSwapResult(message);
      } else if (message.t === "ps") {
        const nextLocked = Boolean(message.on);
        const nextHost = Boolean(message.host);
        const changed = nextLocked !== partyLocked || nextHost !== isHost;
        partyLocked = nextLocked;
        isHost = nextHost;
        if (changed) {
          if (!partyLocked) clearPendingSwap();
          updateStatus();
          syncSlotChips();
          if (partyLocked && !isHost) hideSwapPrompt();
        }
      }
    });

    ws.addEventListener("close", () => {
      if (ws !== socket) return;
      socket = null;
      connected = false;
      assignedSlot = 0;
      partyLocked = false;
      isHost = false;
      lastSnapshot = "";
      resetSwapState();
      updateStatus();
      refreshSlotChips();
      syncSheet();
      if (!manualOffline) {
        checkPairingLink();
        scheduleReconnect();
      }
    });

    ws.addEventListener("error", () => {
      /* the close event carries the retry */
    });
  }

  function dropSocket() {
    const ws = socket;
    socket = null;
    connected = false;
    assignedSlot = 0;
    lastSnapshot = "";
    resetSwapState();
    if (ws) {
      ws.onclose = null;
      try {
        ws.close(1000, "client disconnect");
      } catch (_error) {
        /* already closed */
      }
    }
    updateStatus();
    refreshSlotChips();
    syncSheet();
  }

  function scheduleReconnect() {
    if (manualOffline || reconnectTimer) return;
    const delay = Math.min(5000, 300 * Math.pow(1.6, retry));
    retry = Math.min(retry + 1, 8);
    reconnectTimer = setTimeout(() => {
      reconnectTimer = 0;
      openSocket();
    }, delay);
  }

  // The WebSocket API hides HTTP handshake failures, so probe the page with the
  // same query string. A 401 means this tab's key belongs to an old server.
  function checkPairingLink() {
    if (manualOffline || connected || linkCheckPending) return;
    linkCheckPending = true;
    // A custom header lets the Service Worker send this probe to the network;
    // cache: "no-store" alone does not bypass a Service Worker.
    fetch(pageUrl(), { cache: "no-store", headers: { "x-lmgb-probe": "1" } })
      .then((response) => {
        if (response.status === 401 && !connected) {
          linkStale = true;
          updateStatus();
          syncSheet();
        }
      })
      .catch(() => {})
      .finally(() => {
        linkCheckPending = false;
      });
  }

  // A sleeping iPhone can freeze the WebSocket without a close event. When the
  // page wakes, reconnect if pings stopped arriving a while ago.
  function wakeSocket() {
    if (manualOffline) return;
    if (!connected) {
      openSocket();
    } else if (Date.now() - lastPongAt > 12000) {
      dropSocket();
      openSocket();
    }
  }

  window.addEventListener("pageshow", (event) => {
    // pagehide marks the tab offline; a BFCache restore is still a live page.
    if (event.persisted) manualOffline = false;
    wakeSocket();
    remeasureSoon();
  });
  window.addEventListener("online", wakeSocket);

  // iPhone Safari has no Vibration API. A quiet Web Audio cue keeps rumble
  // meaningful there. Safari only allows audio after a gesture, so the context
  // is created/resumed from the first real tap or key press.
  let rumbleAudio = null;

  function soundCueAvailable() {
    return prefs.haptics && prefs.gameRumble && prefs.soundCue && !("vibrate" in navigator);
  }

  function unlockRumbleAudio() {
    if (!soundCueAvailable()) return;
    try {
      const Audio = window.AudioContext || window.webkitAudioContext;
      if (!Audio) return;
      if (!rumbleAudio) rumbleAudio = new Audio();
      if (rumbleAudio.state === "suspended") rumbleAudio.resume();
    } catch (_error) {
      rumbleAudio = null;
    }
  }

  function playRumbleCue(level) {
    if (!soundCueAvailable() || !rumbleAudio || rumbleAudio.state !== "running") return;
    try {
      const now = rumbleAudio.currentTime;
      const duration = 0.045 + level * 0.075;
      const osc = rumbleAudio.createOscillator();
      const gain = rumbleAudio.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(80 + level * 45, now);
      gain.gain.setValueAtTime(0.0001, now);
      gain.gain.exponentialRampToValueAtTime(0.02 + level * 0.05, now + 0.008);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + duration);
      osc.connect(gain);
      gain.connect(rumbleAudio.destination);
      osc.start(now);
      osc.stop(now + duration + 0.02);
    } catch (_error) {
      /* audio is a nicety; never let a failed cue break input */
    }
  }

  document.addEventListener("pointerdown", unlockRumbleAudio, { capture: true });
  document.addEventListener("keydown", unlockRumbleAudio, { capture: true });

  function vibrateRumble(small, large) {
    if (!prefs.haptics || !prefs.gameRumble || prefs.strength <= 0) {
      cancelRumble();
      return;
    }
    // XInput has a light and a heavy motor; a phone has one. Combine both so a
    // two-motor game effect does not get flattened into whichever is louder.
    const s = Math.min(255, Math.max(0, Number(small) || 0));
    const l = Math.min(255, Math.max(0, Number(large) || 0));
    const amp = Math.min(255, Math.max(s, l) + Math.floor(Math.min(s, l) / 2));
    const level = (amp / 255) * (prefs.strength / 100);
    if (level <= 0) {
      cancelRumble();
      return;
    }
    const now = Date.now();
    const changed = Math.abs(level - lastRumbleLevel) >= 0.04;
    lastRumbleLevel = level;
    if (!("vibrate" in navigator)) {
      // Repeating the same tone on every keepalive would be a beep storm.
      if (changed || now - lastRumbleAt >= 400) {
        playRumbleCue(level);
        lastRumbleAt = now;
      }
      return;
    }
    // The server refreshes a live level every 500 ms. Extending a single
    // vibration past that gap keeps it smooth instead of pulsing twice a second.
    if (!changed && now - lastRumbleAt < 400) return;
    lastRumbleAt = now;
    try {
      navigator.vibrate(Math.max(120, Math.round(level * 700)));
    } catch (_error) {
      /* ignore */
    }
  }

  function inputTick() {
    const now = performance.now();
    const state = snapshot();
    if (!socket || socket.readyState !== WebSocket.OPEN) return;
    const payload = JSON.stringify({ t: "i", ...state });
    const interval = prefs.rate === "turbo" ? 16 : prefs.rate === "standard" ? 250 : 1000;
    if (payload !== lastSnapshot || now - lastSentAt >= interval) {
      lastSnapshot = payload;
      lastSentAt = now;
      try {
        socket.send(payload);
      } catch (_error) {
        /* the close handler reconnects */
      }
    }
    if (now - lastPingAt >= 1000) {
      lastPingAt = now;
      try {
        socket.send(JSON.stringify({ t: "p", c: Date.now() }));
      } catch (_error) {
        /* the close handler reconnects */
      }
    }
  }

  setInterval(inputTick, 16);

  // -------------------------------------------------------------------- sheet
  const scrim = $("#settings-scrim");
  const sheetDot = $("#sheet-dot");
  const sheetTitle = $("#sheet-status-title");
  const sheetSub = $("#sheet-status-sub");
  const sheetDetail = $("#sheet-detail");
  const latencyGraph = $("#latency-graph");
  const latencyStats = $("#latency-stats");
  const connectBtn = $("#connect-btn");
  const reconnectBtn = $("#reconnect-btn");
  const disconnectBtn = $("#disconnect-btn");
  const serverLine = $("#server-line");
  const slotRow = $("#slot-row");
  const slotLine = $("#slot-line");
  const partyLockBtn = $("#party-lock-btn");
  const themeGrid = $("#theme-grid");
  const layoutList = $("#layout-list");
  const layoutSummary = $("#layout-summary");
  const screenToggle = $("#screen-toggle");
  const screenHint = $("#screen-hint");
  const fullscreenToggle = $("#fullscreen-toggle");
  const fullscreenHint = $("#fullscreen-hint");
  const rateHint = $("#rate-hint");
  const pip = $("#screen-pip");
  const pipHint = $("#pip-hint");
  const pipBadge = $("#pip-badge");
  const pipCanvas = $("#screen-canvas");
  const swapCard = $("#swap-card");
  const swapText = $("#swap-text");
  const swapAccept = $("#swap-accept");
  const swapDecline = $("#swap-decline");

  let sheetOpen = false;
  let sheetCloseTimer = 0;

  // Same card guidance as the Android Control Centre, written for the browser
  // pad so a phone user gets the same explanation for every control.
  const CARD_HELP = {
    status: ["CONNECTION STATUS",
      "The pill on the pad opens this panel. CONNECTED means the PC is answering pings; LINKING means the QR key is set but no reply has arrived yet. The graph and stats show RTT, jitter and loss. Battery saver pauses those live stats while connection state and the buttons keep working."],
    connection: ["CONNECTION",
      "This page is served by the PC, so no network scan is needed. Open the QR link on a device on the same Wi-Fi. Browser input uses the WebSocket on the page port; the PC still relays it as the normal 17-button pad. Connection Doctor shows the current link, address and live RTT."],
    controls: ["CONTROLS",
      "Deadzone and curve shape the analog sticks. Haptic strength scales touch vibration; vibration from games can be switched off separately. ECO only sends input when something moves, STANDARD wakes on change, and TURBO sends continuously at about 60 Hz."],
    appearance: ["APPEARANCE",
      "The ten palettes match the Android catalogue. Tap a swatch to preview it, then APPLY THEME; CANCEL keeps the current pad. LOW/BALANCED/HIGH only change PC screen sharpness; smoothness is always prioritised."],
    layouts: ["LAYOUTS",
      "Named layouts are manual quick-switches. SHARE CODE gives Android the same text it turns into a QR, and IMPORT CODE reads it back. Every control's position, size and visibility is remembered in this browser."],
    screen: ["PC SCREEN",
      "The small window streams JPEG frames relayed by the PC. Dragging moves it; the close button only hides it, it does not disconnect input. LOW sends less data and HIGH is sharper; live FPS appears on the preview."],
  };

  // iOS Safari has no beforeinstallprompt event. A custom card gives the same
  // guidance Android shows in-app, while the manifest/meta tags make the saved
  // icon open standalone. The offline shell itself is a Service Worker, which
  // Safari only allows on HTTPS — plain LAN http:// stays online-only.
  const offlineBanner = $("#offline-banner");
  const offlineLabel = $("#offline-label");
  const networkCard = $("#network-card");
  const networkText = $("#network-text");
  const iosHomeCard = $("#ios-home-card");
  let networkNoticeUrl = "";
  let everConnected = false;
  let iosHomeShown = false;
  let iosHomeTimer = 0;

  function syncOfflineBanner() {
    if (connected) {
      offlineBanner.hidden = true;
      return;
    }
    offlineLabel.textContent = !PAIR_KEY
      ? "NO PAIRING KEY \u00b7 RESCAN QR"
      : manualOffline
        ? "DISCONNECTED \u00b7 PAD READY"
        : linkStale
          ? "LINK EXPIRED \u00b7 PAD READY"
          : everConnected
            ? "PC OFFLINE \u00b7 RECONNECTING"
            : "WAITING FOR PC \u00b7 PAD READY";
    offlineBanner.hidden = false;
  }

  function showNetworkNotice(url, host) {
    if (typeof url !== "string" || !/^http:\/\/\S+/i.test(url)) return;
    networkNoticeUrl = url;
    const label = host || location.host;
    networkText.textContent =
      `The PC is now at ${label}. Copy the new link and add it to Home Screen again.`;
    networkCard.hidden = false;
  }

  function dismissNetworkNotice() {
    networkCard.hidden = true;
    networkNoticeUrl = "";
  }

  function registerServiceWorker() {
    if (location.protocol !== "https:" || !PAIR_KEY) return;
    if (!("serviceWorker" in navigator)) return;
    navigator.serviceWorker
      .register(`sw.js?k=${encodeURIComponent(PAIR_KEY)}`, { scope: "./" })
      .catch(() => {});
  }

  function dismissIosHome(remember) {
    iosHomeCard.hidden = true;
    clearTimeout(iosHomeTimer);
    if (remember) {
      prefs.iosHome = true;
      savePref(PREF.iosHome, true);
    }
  }

  function maybeShowIosHome() {
    const ios = /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
    if (!ios || navigator.standalone === true || prefs.iosHome || iosHomeShown) return;
    iosHomeShown = true;
    iosHomeCard.hidden = false;
    iosHomeTimer = setTimeout(() => dismissIosHome(false), 12000);
  }

  function showUiNote() {
    if (readPref(PREF.uiNote, "") === "1") return;
    $("#ui-note").hidden = false;
    toast("New Control Centre \u2014 open the pad pill to see what changed.");
  }

  // Control Centre navigation. Groups stay mounted (live controls keep their
  // callbacks); only visibility changes, and each group remembers its scroll.
  const sheetBody = $("#settings .sheet-body");
  const sheetGroups = Array.from(document.querySelectorAll(".sheet-group"));
  const jumpButtons = Array.from(document.querySelectorAll("#sheet-jump button[data-group]"));
  const densityToggle = $("#density-toggle");
  const batterySaverToggle = $("#battery-saver-toggle");
  const sheetScrollMemory = new Array(5).fill(0);
  let activeGroup = prefs.sheetGroup;
  try {
    const saved = JSON.parse(readPref(PREF.sheetScroll, "[]"));
    if (Array.isArray(saved)) {
      saved.slice(0, sheetScrollMemory.length).forEach((value, index) => {
        if (Number.isFinite(Number(value))) sheetScrollMemory[index] = Math.max(0, Number(value));
      });
    }
  } catch (_error) {
    /* a corrupt scroll cache is not worth resetting the whole sheet */
  }

  function rememberSheetScroll() {
    sheetScrollMemory[activeGroup] = sheetBody.scrollTop;
  }

  function applyDense() {
    sheetBody.classList.toggle("dense", prefs.dense);
    densityToggle.textContent = prefs.dense ? "FULL" : "DENSE";
    densityToggle.classList.toggle("on", prefs.dense);
    densityToggle.setAttribute("aria-pressed", prefs.dense ? "true" : "false");
  }

  function syncBatterySaver() {
    batterySaverToggle.textContent = prefs.batterySaver ? "ON" : "OFF";
    batterySaverToggle.classList.toggle("on", prefs.batterySaver);
    batterySaverToggle.setAttribute("aria-pressed", prefs.batterySaver ? "true" : "false");
  }

  function showCardHelp(key) {
    const entry = CARD_HELP[key];
    if (!entry) return;
    showDialog({
      eyebrow: "HELP",
      title: entry[0],
      message: entry[1],
      ok: "GOT IT",
      hideCancel: true,
    });
  }

  function showHelpCentre() {
    const message = Object.keys(CARD_HELP)
      .map((key) => `${CARD_HELP[key][0]} — ${CARD_HELP[key][1]}`)
      .join("\n\n");
    showDialog({
      eyebrow: "HELP",
      title: "HELP & GUIDES",
      message,
      ok: "GOT IT",
      hideCancel: true,
    });
  }

  function showSetupGuide() {
    quickJump(0, "card-connection");
    showDialog({
      eyebrow: "SETUP",
      title: "CONNECT A PC",
      message: CARD_HELP.connection[1]
        + "\n\nThe PC prints the QR code in its window. Pair once; after that this page link keeps working while the receiver runs.",
      ok: "GOT IT",
      hideCancel: true,
    });
  }

  function showConnectionDoctor() {
    const state = connected
      ? "CONNECTED"
      : manualOffline
        ? "OFFLINE"
        : linkStale
          ? "LINK EXPIRED"
          : "LINKING";
    const rtt = lastRtt >= 0 ? `${lastRtt} ms` : "no pong yet";
    const samples = rttHistory.length;
    const message = [
      `LINK: ${state}`,
      `PAGE: ${location.host}`,
      `INPUT: ${socketUrl("/ws")}`,
      `SERVER: ${serverName}`,
      `SLOT: ${assignedSlot > 0 ? `P${assignedSlot}` : "unassigned"}`,
      `RTT: ${rtt}  ·  ${samples} samples`,
      `ALLOWED PADS: ${maxPlayers}`,
    ].join("\n");
    showDialog({
      eyebrow: "DOCTOR",
      title: "CONNECTION DOCTOR",
      message,
      ok: "CLOSE",
      hideCancel: true,
    });
  }

  function selectSheetGroup(index) {
    if (!sheetGroups.length) return;
    rememberSheetScroll();
    try {
      writePref(PREF.sheetScroll, JSON.stringify(sheetScrollMemory));
    } catch (_error) {
      /* private mode: keep the session cache only */
    }
    activeGroup = Math.max(0, Math.min(sheetGroups.length - 1, Number(index) || 0));
    sheetGroups.forEach((group, i) => {
      group.hidden = i !== activeGroup;
    });
    jumpButtons.forEach((button) => {
      const on = Number(button.dataset.group) === activeGroup;
      button.classList.toggle("on", on);
      button.setAttribute("aria-pressed", on ? "true" : "false");
    });
    // Restart the short entrance on the newly visible group. The cards stay
    // mounted; only the wrapper animates, so controls and scroll state survive.
    const visibleGroup = sheetGroups[activeGroup];
    visibleGroup.classList.remove("enter");
    void visibleGroup.offsetWidth;
    visibleGroup.classList.add("enter");
    prefs.sheetGroup = activeGroup;
    savePref(PREF.sheetGroup, activeGroup);
    requestAnimationFrame(() => {
      sheetBody.scrollTop = sheetScrollMemory[activeGroup] || 0;
    });
  }

  function quickJump(group, cardId) {
    selectSheetGroup(group);
    requestAnimationFrame(() => {
      const card = document.getElementById(cardId);
      if (card) card.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  }

  function openSettings() {
    clearTimeout(sheetCloseTimer);
    sheetOpen = true;
    applyDense();
    syncBatterySaver();
    selectSheetGroup(activeGroup);
    syncSheet();
    scrim.hidden = false;
    requestAnimationFrame(() => scrim.classList.add("show"));
  }

  function closeSettings() {
    if (!sheetOpen) return;
    sheetOpen = false;
    scrim.classList.remove("show");
    clearTimeout(sheetCloseTimer);
    sheetCloseTimer = setTimeout(() => {
      if (!sheetOpen) scrim.hidden = true;
    }, 230);
  }

  function syncStatus() {
    if (!sheetOpen) return;
    const ok = connected;
    sheetDot.classList.toggle("ok", ok);
    sheetDot.classList.toggle("warn", !ok && !manualOffline);
    sheetTitle.textContent = connected
      ? "CONNECTED"
      : manualOffline
        ? "OFFLINE"
        : linkStale
          ? "LINK EXPIRED"
          : "LINKING\u2026";
    const parts = ["WEB"];
    if (connected && assignedSlot > 0) parts.push(`P${assignedSlot}`);
    if (connected && lastRtt >= 0) parts.push(`${lastRtt} ms`);
    parts.push(location.hostname);
    sheetSub.textContent = parts.join("  \u00b7  ");
    sheetDetail.textContent = `${serverName}\n${location.host}  \u00b7  browser pad  \u00b7  ${maxPlayers} pads`;

    const showStats = connected && rttHistory.length > 0 && !prefs.batterySaver;
    latencyGraph.hidden = !showStats;
    latencyStats.hidden = !showStats;
    if (showStats) {
      drawLatencyGraph();
      const avg = rttHistory.reduce((sum, value) => sum + value, 0) / rttHistory.length;
      const min = Math.min(...rttHistory);
      const max = Math.max(...rttHistory);
      let jitter = 0;
      for (let i = 1; i < rttHistory.length; i++) {
        jitter += Math.abs(rttHistory[i] - rttHistory[i - 1]);
      }
      jitter = rttHistory.length > 1 ? Math.round(jitter / (rttHistory.length - 1)) : 0;
      latencyStats.textContent = `avg ${Math.round(avg)} ms  \u00b7  min ${min}  \u00b7  max ${max}`
        + (jitter > 0 ? `  \u00b7  \u00b1${jitter} jitter` : "");
    }
  }

  function drawLatencyGraph() {
    const rect = latencyGraph.getBoundingClientRect();
    const cssWidth = Math.max(40, rect.width || 260);
    const cssHeight = 44;
    const dpr = Math.max(1, Math.min(3, window.devicePixelRatio || 1));
    if (latencyGraph.width !== Math.round(cssWidth * dpr)) {
      latencyGraph.width = Math.round(cssWidth * dpr);
      latencyGraph.height = Math.round(cssHeight * dpr);
    }
    const g = latencyGraph.getContext("2d");
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, cssWidth, cssHeight);
    const samples = rttHistory;
    if (samples.length < 1) return;

    const min = Math.min(...samples);
    const max = Math.max(...samples);
    const span = Math.max(1, max - min);
    const left = 3;
    const right = cssWidth - 3;
    const top = 6;
    const bottom = cssHeight - 6;
    g.strokeStyle = alpha(themeNow.text, 0.10);
    g.lineWidth = 1;
    g.beginPath();
    g.moveTo(left, bottom);
    g.lineTo(right, bottom);
    g.stroke();

    const points = samples.map((value, index) => {
      const x = samples.length === 1 ? right : left + ((right - left) * index) / (samples.length - 1);
      const y = bottom - ((bottom - top) * (value - min)) / span;
      return [x, y];
    });
    g.strokeStyle = themeNow.accent;
    g.lineWidth = 1.5;
    g.lineJoin = "round";
    g.beginPath();
    g.moveTo(points[0][0], points[0][1]);
    for (let i = 1; i < points.length; i++) g.lineTo(points[i][0], points[i][1]);
    g.stroke();
    const last = points[points.length - 1];
    g.fillStyle = themeNow.accent;
    g.beginPath();
    g.arc(last[0], last[1], 2.4, 0, Math.PI * 2);
    g.fill();
  }

  function syncSheet() {
    if (!sheetOpen) return;
    syncStatus();
    serverLine.textContent = `${serverName}  \u00b7  ${location.host}  \u00b7  up to ${maxPlayers} pads`;
    connectBtn.disabled = connected;
    reconnectBtn.disabled = false;
    disconnectBtn.disabled = manualOffline && !connected;
    syncSlotChips();
    syncThemeGrid();
    syncFaces();
    syncControls();
    syncLayouts();
    syncScreen();
    syncFullscreen();
  }

  // ----------------------------------------------------------------- pad swap
  function clearPendingSwap() {
    pendingSwap = 0;
    clearTimeout(pendingSwapTimer);
    pendingSwapTimer = 0;
  }

  function requestSwap(target) {
    if (!socket || socket.readyState !== WebSocket.OPEN) {
      toast("Connect before changing another player's pad");
      return;
    }
    if (pendingSwap === target) {
      refreshSlotChips();
      syncSlotChips();
      return;
    }
    pendingSwap = target;
    clearTimeout(pendingSwapTimer);
    // The PC stops waiting after 10 s. This local guard only covers a lost
    // socket or a page that never hears back, and never pauses input.
    pendingSwapTimer = setTimeout(() => {
      if (pendingSwap !== target) return;
      clearPendingSwap();
      refreshSlotChips();
      syncSlotChips();
      toast(`P${target} did not answer \u2014 staying on P${assignedSlot}`);
    }, 12000);
    try {
      socket.send(JSON.stringify({ t: "swap", w: target }));
    } catch (_error) {
      /* the close handler reconnects */
    }
    refreshSlotChips();
    syncSlotChips();
    toast(`Asked P${target} to swap`);
  }

  function showSwapPrompt(id, from) {
    if (!id || id === answeredSwapId) return;
    // The PC resends the ask until it is answered. Request ids only grow, so a
    // repeat (or a delayed older ask) must not rebuild or reopen the card.
    if (id <= lastAskId) return;
    lastAskId = id;
    swapPromptId = id;
    swapPromptFrom = from;
    swapText.textContent = from > 0
      ? `P${from} wants to swap pads with you.`
      : "Another player wants to swap pads with you.";
    swapCard.hidden = false;
    requestAnimationFrame(() => swapCard.classList.add("show"));
    clearTimeout(swapPromptTimer);
    // Slightly longer than the PC's timeout so its own result normally wins.
    swapPromptTimer = setTimeout(hideSwapPrompt, 11000);
  }

  function hideSwapPrompt() {
    clearTimeout(swapPromptTimer);
    swapPromptTimer = 0;
    swapPromptId = 0;
    swapPromptFrom = 0;
    if (swapCard.hidden) return;
    swapCard.classList.remove("show");
    setTimeout(() => {
      if (!swapPromptId) swapCard.hidden = true;
    }, 180);
  }

  function answerSwap(accept) {
    const id = swapPromptId;
    if (!id) return;
    answeredSwapId = id;
    hideSwapPrompt();
    if (socket && socket.readyState === WebSocket.OPEN) {
      try {
        socket.send(JSON.stringify({ t: "vote", id, ok: accept ? 1 : 0 }));
      } catch (_error) {
        /* the close handler reconnects */
      }
    }
    toast(accept ? "Swap accepted" : "Swap declined");
  }

  function resetSwapState() {
    // A new connection means a fresh server, so its request ids start over.
    // Clear the guards or a restarted PC's first ask would look "old".
    clearPendingSwap();
    hideSwapPrompt();
    answeredSwapId = 0;
    lastAskId = 0;
    lastSwapResultId = 0;
  }

  function handleSwapResult(message) {
    const id = Number(message.id) || 0;
    const code = Number(message.c) || 0;
    const slot = Math.max(0, Math.min(MAX_PLAYERS, Number(message.n) || 0));
    // UDP results are sent three times, and a late older outcome can arrive
    // after a newer one. Request ids only grow, so ignore anything at or below
    // the last id: applying it would drag this tab back to an old pad.
    if (id && id <= lastSwapResultId) return;
    if (id) lastSwapResultId = id;
    if (id && id === swapPromptId) hideSwapPrompt();
    const asked = pendingSwap;
    clearPendingSwap();
    if (code === 1) {
      if (slot > 0) {
        // Keep the new seat in the live status so the next input frame cannot
        // claim the old pad, and remember it for the next visit.
        prefs.slot = slot;
        savePref(PREF.slot, slot);
        assignedSlot = slot;
        lastSnapshot = "";
        toast(`Swapped \u2014 now P${slot}`);
      } else {
        toast("Swap accepted");
      }
    } else if (code === 2) {
      toast(asked > 0
        ? `P${asked} declined \u2014 staying on P${assignedSlot}`
        : "Swap declined");
    } else if (code === 3) {
      toast(`No answer \u2014 staying on P${assignedSlot}`);
    } else if (code === 4) {
      toast(`Seat unavailable \u2014 party may be locked`);
    }
    refreshSlotChips();
    syncSlotChips();
    updateStatus();
  }

  // --------------------------------------------------------------- slot chips
  function buildSlotRow() {
    slotRow.textContent = "";
    for (let slot = 0; slot <= MAX_PLAYERS; slot++) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "chip";
      button.dataset.slot = String(slot);
      button.textContent = slot === 0 ? "AUTO" : `P${slot}`;
      button.addEventListener("click", () => chooseSlot(slot));
      slotRow.appendChild(button);
    }
    refreshSlotChips();
  }

  function refreshSlotChips() {
    const lockedForOther = partyLocked && !isHost;
    for (const button of slotRow.querySelectorAll("[data-slot]")) {
      const slot = Number(button.dataset.slot);
      const selected = slot === prefs.slot;
      const isAssigned = slot !== 0 && slot === assignedSlot;
      const isPending = slot !== 0 && slot === pendingSwap;
      button.classList.toggle("on", selected);
      button.classList.toggle("assigned", isAssigned && !selected);
      button.classList.toggle("pending", isPending && !selected);
      button.classList.toggle("locked", lockedForOther);
      button.setAttribute("aria-pressed", selected ? "true" : "false");
      button.setAttribute("aria-disabled", lockedForOther ? "true" : "false");
    }
  }

  function syncSlotChips() {
    refreshSlotChips();
    partyLockBtn.hidden = !connected || !isHost;
    partyLockBtn.textContent = partyLocked ? "UNLOCK PARTY" : "LOCK PARTY";
    if (!connected) {
      slotLine.textContent = "Waiting for the PC\u2026";
    } else if (partyLocked && !isHost) {
      slotLine.textContent = "Party locked \u2014 your seat is frozen.";
    } else if (partyLocked && isHost) {
      slotLine.textContent = "Party locked \u2014 you can still change seats.";
    } else if (assignedSlot <= 0) {
      slotLine.textContent = "Waiting for the PC to assign a pad\u2026";
    } else if (pendingSwap > 0) {
      slotLine.textContent = `Asked P${pendingSwap} \u2014 waiting for their answer\u2026`;
    } else if (prefs.slot === 0) {
      slotLine.textContent = `Using P${assignedSlot} (AUTO).`;
    } else if (prefs.slot === assignedSlot) {
      slotLine.textContent = `Using P${assignedSlot}.`;
    } else {
      slotLine.textContent = `P${prefs.slot} is busy \u2014 using P${assignedSlot} until it frees up.`;
    }
  }

  function chooseSlot(slot) {
    const wanted = Math.max(0, Math.min(MAX_PLAYERS, slot));
    if (connected && partyLocked && !isHost) {
      toast("Party locked by the host");
      return;
    }
    // Moving onto another player's pad needs their consent. Do not change the
    // preference yet: a decline must leave this tab exactly where it was.
    if (connected && assignedSlot > 0 && wanted !== 0 && wanted !== assignedSlot) {
      requestSwap(wanted);
      return;
    }
    if (pendingSwap) {
      clearPendingSwap();
      if (socket && socket.readyState === WebSocket.OPEN) {
        try {
          socket.send(JSON.stringify({ t: "swap", w: 0 }));
        } catch (_error) {
          /* the close handler reconnects */
        }
      }
    }
    prefs.slot = wanted;
    savePref(PREF.slot, wanted);
    lastSnapshot = "";
    refreshSlotChips();
    syncSlotChips();
    toast(wanted === 0 ? "Player slot: automatic" : `Requesting P${wanted}`);
  }

  // ------------------------------------------------------------------ themes
  const previewScrim = $("#theme-preview-scrim");
  const themePreview = $("#theme-preview");
  const previewTitle = $("#theme-preview-title");
  const previewMood = $("#theme-preview-mood");
  const previewFaces = Array.from(themePreview.querySelectorAll(".mock-face"));
  let previewThemeId = null;

  function buildThemeGrid() {
    themeGrid.textContent = "";
    for (const theme of THEMES) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "swatch";
      button.dataset.theme = theme.id;
      button.setAttribute("aria-pressed", "false");

      const preview = document.createElement("span");
      preview.className = "swatch-preview";
      const bg = document.createElement("span");
      bg.className = "swatch-bg";
      bg.style.background = `linear-gradient(180deg, ${theme.bgTop}, ${theme.bgBottom})`;
      bg.style.border = `1px solid ${alpha(theme.text, 0.18)}`;
      const bar = document.createElement("span");
      bar.className = "swatch-bar";
      bar.style.background = theme.accent;
      preview.append(bg, bar);

      const name = document.createElement("span");
      name.className = "swatch-name";
      name.textContent = theme.name;
      const mood = document.createElement("span");
      mood.className = "swatch-mood";
      mood.textContent = theme.mood;
      button.append(preview, name, mood);
      button.addEventListener("click", () => previewTheme(theme.id));
      themeGrid.appendChild(button);
    }
    syncThemeGrid();
  }

  function previewTheme(id) {
    const theme = themeById(id);
    previewThemeId = theme.id;
    previewTitle.textContent = theme.name.toUpperCase();
    previewMood.textContent = theme.mood || "";
    const vars = {
      "--preview-top": theme.bgTop,
      "--preview-bottom": theme.bgBottom,
      "--preview-surface": alpha(theme.surface, theme.dark ? 0.98 : 0.99),
      "--preview-surface-alt": alpha(theme.surfaceAlt, 0.96),
      "--preview-text": theme.text,
      "--preview-muted": theme.muted,
      "--preview-accent": theme.accent,
      "--preview-accent-2": theme.accent2,
      "--preview-line": alpha(theme.text, theme.dark ? 0.24 : 0.28),
      "--preview-glow": alpha(theme.accent, 0.24 * (theme.glow ?? 1)),
    };
    for (const [key, value] of Object.entries(vars)) themePreview.style.setProperty(key, value);
    [theme.triangle, theme.circle, theme.cross, theme.square].forEach((color, index) => {
      if (previewFaces[index]) previewFaces[index].style.background = color;
    });
    previewScrim.hidden = false;
    setTimeout(() => $("#theme-preview-apply").focus(), 40);
  }

  function closeThemePreview() {
    previewScrim.hidden = true;
    previewThemeId = null;
  }

  function applyThemePreview() {
    if (previewThemeId) {
      setTheme(previewThemeId);
      syncThemeGrid();
      dirty = true;
      requestFrame();
    }
    closeThemePreview();
  }

  function syncThemeGrid() {
    for (const button of themeGrid.querySelectorAll("[data-theme]")) {
      const selected = button.dataset.theme === themeTarget.id;
      button.classList.toggle("on", selected);
      button.setAttribute("aria-pressed", selected ? "true" : "false");
    }
  }

  function syncFaces() {
    for (const button of document.querySelectorAll("[data-faces]")) {
      const selected = button.dataset.faces === prefs.faces;
      button.classList.toggle("on", selected);
      button.setAttribute("aria-pressed", selected ? "true" : "false");
    }
  }

  // ---------------------------------------------------------------- controls
  const deadzoneEl = $("#deadzone");
  const deadzoneLabel = $("#deadzone-label");
  const curveEl = $("#curve");
  const curveLabel = $("#curve-label");
  const hapticsToggle = $("#haptics-toggle");
  const gameRumbleToggle = $("#game-rumble-toggle");
  const soundCueToggle = $("#sound-cue-toggle");
  const motionToggle = $("#motion-toggle");
  const strengthEl = $("#strength");
  const strengthLabel = $("#strength-label");

  function syncControls() {
    deadzoneEl.value = String(Math.round(prefs.deadzone));
    deadzoneLabel.textContent = `STICK DEADZONE  \u00b7  ${Math.round(prefs.deadzone)}%`;
    curveEl.value = String(Math.round(prefs.curve));
    curveLabel.textContent = `STICK CURVE  \u00b7  ${Math.round(prefs.curve)}%`;
    hapticsToggle.textContent = prefs.haptics ? "ON" : "OFF";
    hapticsToggle.classList.toggle("on", prefs.haptics);
    hapticsToggle.setAttribute("aria-pressed", prefs.haptics ? "true" : "false");
    gameRumbleToggle.textContent = prefs.gameRumble ? "ON" : "OFF";
    gameRumbleToggle.classList.toggle("on", prefs.gameRumble);
    gameRumbleToggle.setAttribute("aria-pressed", prefs.gameRumble ? "true" : "false");
    soundCueToggle.textContent = prefs.soundCue ? "ON" : "OFF";
    soundCueToggle.classList.toggle("on", prefs.soundCue);
    soundCueToggle.setAttribute("aria-pressed", prefs.soundCue ? "true" : "false");
    motionToggle.textContent = prefs.motion ? "ON" : "OFF";
    motionToggle.classList.toggle("on", prefs.motion);
    motionToggle.setAttribute("aria-pressed", prefs.motion ? "true" : "false");
    strengthEl.value = String(Math.round(prefs.strength));
    strengthLabel.textContent = `VIBRATION STRENGTH  \u00b7  ${Math.round(prefs.strength)}%`;
    for (const button of document.querySelectorAll("[data-rate]")) {
      const selected = button.dataset.rate === prefs.rate;
      button.classList.toggle("on", selected);
      button.setAttribute("aria-pressed", selected ? "true" : "false");
    }
    rateHint.textContent = RATE_INFO[prefs.rate].hint;
  }

  function bindMotionFeedback() {
    const selector = ".action, .chip, .toggle, .round, .swatch, .pip-close";
    document.addEventListener("pointerdown", (event) => {
      if (!prefs.motion) return;
      const target = event.target.closest(selector);
      if (!target) return;
      target.classList.remove("press-anim");
      void target.offsetWidth;
      target.classList.add("press-anim");
      const clear = () => target.classList.remove("press-anim");
      target.addEventListener("animationend", clear, { once: true });
      setTimeout(clear, 900);
    }, true);
  }

  function bindControls() {
    deadzoneEl.addEventListener("input", () => {
      prefs.deadzone = Number(deadzoneEl.value) || 0;
      deadzoneLabel.textContent = `STICK DEADZONE  \u00b7  ${Math.round(prefs.deadzone)}%`;
      dirty = true;
      requestFrame();
    });
    deadzoneEl.addEventListener("change", () => savePref(PREF.deadzone, Math.round(prefs.deadzone)));

    curveEl.addEventListener("input", () => {
      prefs.curve = Number(curveEl.value) || 0;
      curveLabel.textContent = `STICK CURVE  \u00b7  ${Math.round(prefs.curve)}%`;
      dirty = true;
      requestFrame();
    });
    curveEl.addEventListener("change", () => savePref(PREF.curve, Math.round(prefs.curve)));

    hapticsToggle.addEventListener("click", () => {
      prefs.haptics = !prefs.haptics;
      savePref(PREF.haptics, prefs.haptics);
      if (!prefs.haptics) cancelRumble();
      syncControls();
    });

    gameRumbleToggle.addEventListener("click", () => {
      prefs.gameRumble = !prefs.gameRumble;
      savePref(PREF.gameRumble, prefs.gameRumble);
      if (!prefs.gameRumble) cancelRumble();
      else unlockRumbleAudio();
      syncControls();
    });

    soundCueToggle.addEventListener("click", () => {
      prefs.soundCue = !prefs.soundCue;
      savePref(PREF.soundCue, prefs.soundCue);
      unlockRumbleAudio();
      syncControls();
    });

    motionToggle.addEventListener("click", () => {
      prefs.motion = !prefs.motion;
      savePref(PREF.motion, prefs.motion);
      applyMotionPref();
      syncControls();
      dirty = true;
      requestFrame();
    });

    strengthEl.addEventListener("input", () => {
      prefs.strength = Number(strengthEl.value) || 0;
      strengthLabel.textContent = `VIBRATION STRENGTH  \u00b7  ${Math.round(prefs.strength)}%`;
    });
    strengthEl.addEventListener("change", () => savePref(PREF.strength, Math.round(prefs.strength)));

    for (const button of document.querySelectorAll("[data-rate]")) {
      button.addEventListener("click", () => {
        prefs.rate = button.dataset.rate;
        savePref(PREF.rate, prefs.rate);
        syncControls();
      });
    }

    for (const button of document.querySelectorAll("[data-faces]")) {
      button.addEventListener("click", () => {
        prefs.faces = button.dataset.faces;
        savePref(PREF.faces, prefs.faces);
        syncFaces();
        dirty = true;
        requestFrame();
      });
    }
  }

  // ------------------------------------------------------------------ layouts
  let layouts = [];
  let activeLayout = "";

  function loadLayoutStore() {
    layouts = [];
    try {
      const parsed = JSON.parse(readPref(PREF.layouts, ""));
      if (Array.isArray(parsed)) {
        for (const entry of parsed) {
          if (!entry || typeof entry !== "object") continue;
          const name = String(entry.name || "").trim();
          const data = String(entry.data || "");
          if (name && data.trim()) layouts.push({ name, data });
        }
      }
    } catch (_error) {
      layouts = [];
    }
    activeLayout = readPref(PREF.layoutActive, "").trim();
    if (activeLayout && !layouts.some((entry) => entry.name === activeLayout)) {
      activeLayout = "";
    }
  }

  function saveLayoutStore() {
    writePref(PREF.layouts, JSON.stringify(layouts));
    writePref(PREF.layoutActive, activeLayout);
  }

  function layoutSnapshot() {
    return nodes.map((node) => {
      const fx = Math.trunc(node.fx * 10000);
      const fy = Math.trunc(node.fy * 10000);
      const scale = Math.trunc(node.scale * 1000);
      return `${node.key}:${fx},${fy},${scale},${node.hidden ? 1 : 0}`;
    }).join(";");
  }

  // Same three-line payload Android renders as a QR. Keeping the format shared
  // means a browser code scans on a phone and a phone QR pastes into the pad.
  const LAYOUT_SHARE_PREFIX = "LMGB-LAYOUT-1";

  function buildLayoutShare() {
    const name = (activeLayout || "SHARED").replace(/\n/g, " ").trim().slice(0, 40) || "SHARED";
    return `${LAYOUT_SHARE_PREFIX}\n${name}\n${layoutSnapshot()}`;
  }

  function parseLayoutShare(text) {
    const parts = String(text || "").trim().split("\n", 3);
    if (parts.length !== 3 || parts[0] !== LAYOUT_SHARE_PREFIX) return null;
    const name = parts[1].trim().slice(0, 40) || "SHARED";
    const data = parts[2].trim();
    if (!data.includes(":") || !data.includes(",")) return null;
    return { name, data };
  }

  function importSharedLayout(shared) {
    const index = layouts.findIndex((entry) => entry.name.toLowerCase() === shared.name.toLowerCase());
    const entry = {
      name: index >= 0 ? layouts[index].name : shared.name,
      data: shared.data,
    };
    if (index >= 0) layouts[index] = entry;
    else layouts.push(entry);
    activeLayout = entry.name;
    saveLayoutStore();
    writePref(PREF.layout, entry.data);
    applyLayout(entry.data);
    syncLayouts();
    return index >= 0;
  }

  function consumeLayoutLink() {
    if (!location.hash.startsWith("#layout=")) return;
    let shared = null;
    try {
      shared = parseLayoutShare(decodeURIComponent(location.hash.slice(8)));
    } catch (_error) {
      shared = null;
    }
    try {
      history.replaceState(null, "", location.pathname + location.search);
    } catch (_error) {
      /* some embedded webviews disallow history edits; the import still worked */
    }
    if (!shared) {
      toast("That layout link is invalid");
      return;
    }
    const replaced = importSharedLayout(shared);
    toast(replaced ? `Layout "${shared.name}" updated` : `Layout "${shared.name}" imported`);
  }

  function applyLayout(data) {
    if (!data || !data.trim()) return;
    const parsed = new Map();
    for (const chunk of data.split(";")) {
      const pair = chunk.split(":", 2);
      if (pair.length !== 2) continue;
      const values = pair[1].split(",");
      if (values.length < 3) continue;
      parsed.set(pair[0], values);
    }
    for (const [key, values] of parsed) {
      if (key === "face") continue;
      const node = nodeByKey(key);
      if (!node) continue;
      const fx = Number(values[0]);
      const fy = Number(values[1]);
      const scale = Number(values[2]);
      node.fx = Math.max(0, Math.min(1, Number.isFinite(fx) ? fx / 10000 : node.fx));
      node.fy = Math.max(0, Math.min(1, Number.isFinite(fy) ? fy / 10000 : node.fy));
      node.scale = Math.max(0.55, Math.min(1.9, Number.isFinite(scale) ? scale / 1000 : 1));
      node.hidden = values[3] === "1";
      node.customized = true;
    }
    layoutControls();
    dirty = true;
    requestFrame();
  }

  function persistLayout() {
    const data = layoutSnapshot();
    writePref(PREF.layout, data);
    if (!activeLayout) return;
    const entry = layouts.find((item) => item.name === activeLayout);
    if (!entry) return;
    entry.data = data;
    saveLayoutStore();
  }

  function syncLayouts() {
    layoutList.textContent = "";

    const addRow = (name, label, deletable) => {
      const row = document.createElement("div");
      row.className = "layout-row";

      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "chip";
      chip.textContent = label;
      if (name !== null && name === activeLayout) chip.classList.add("on");
      chip.addEventListener("click", () => {
        if (name === null) {
          resetLayout();
          activeLayout = "";
          saveLayoutStore();
          persistLayout();
          syncLayouts();
          toast("Default layout restored");
          return;
        }
        const entry = layouts.find((item) => item.name === name);
        if (!entry) {
          syncLayouts();
          toast("That layout no longer exists");
          return;
        }
        applyLayout(entry.data);
        writePref(PREF.layout, entry.data);
        activeLayout = entry.name;
        saveLayoutStore();
        syncLayouts();
        toast(`Layout: ${entry.name}`);
      });
      row.appendChild(chip);

      if (deletable) {
        const remove = document.createElement("button");
        remove.type = "button";
        remove.className = "delete";
        remove.textContent = "DELETE";
        remove.setAttribute("aria-label", `Delete layout ${name}`);
        remove.addEventListener("click", () => {
          confirmDialog(
            "DELETE LAYOUT",
            `Delete "${name}"? The current pad keeps its positions but is no longer saved under that name.`,
            "DELETE",
            () => {
              layouts = layouts.filter((item) => item.name !== name);
              if (activeLayout === name) activeLayout = "";
              saveLayoutStore();
              syncLayouts();
              toast("Layout deleted");
            },
          );
        });
        row.appendChild(remove);
      }
      layoutList.appendChild(row);
    };

    addRow(null, "DEFAULT", false);
    for (const entry of layouts) addRow(entry.name, entry.name, true);
    layoutSummary.textContent = activeLayout
      ? `Current: ${activeLayout}`
      : "Current: unsaved arrangement";
  }

  function saveLayoutAs() {
    showDialog({
      eyebrow: "LAYOUT",
      title: "SAVE LAYOUT",
      message: "Name this arrangement. An existing name is replaced.",
      input: true,
      value: "",
      ok: "SAVE",
      onOk: (raw) => {
        const name = String(raw || "").trim().slice(0, 28);
        if (!name) return;
        const index = layouts.findIndex((entry) => entry.name.toLowerCase() === name.toLowerCase());
        const replaced = index >= 0;
        const entry = { name: replaced ? layouts[index].name : name, data: layoutSnapshot() };
        if (replaced) layouts[index] = entry;
        else layouts.push(entry);
        activeLayout = entry.name;
        saveLayoutStore();
        writePref(PREF.layout, entry.data);
        syncLayouts();
        toast(replaced ? `Layout "${entry.name}" updated` : `Layout "${entry.name}" saved`);
      },
    });
  }

  function bindLayouts() {
    $("#edit-layout").addEventListener("click", () => {
      closeSettings();
      enterEditMode();
    });
    $("#save-layout").addEventListener("click", saveLayoutAs);

    $("#share-layout-code").addEventListener("click", () => {
      const code = buildLayoutShare();
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(code).catch(() => {});
      }
      showDialog({
        eyebrow: "LAYOUT",
        title: "SHARE LAYOUT",
        message: "Copy this code, or paste it into another browser. Android can scan the same text as a QR.",
        input: true,
        value: code,
        ok: "DONE",
      });
    });

    $("#import-layout-code").addEventListener("click", () => {
      showDialog({
        eyebrow: "LAYOUT",
        title: "IMPORT LAYOUT",
        message: "Paste a SHARE CODE or a layout QR's text.",
        input: true,
        value: "",
        ok: "IMPORT",
        onOk: (raw) => {
          const shared = parseLayoutShare(raw);
          if (!shared) {
            toast("That is not a layout code");
            return;
          }
          const replaced = importSharedLayout(shared);
          toast(replaced ? `Layout "${shared.name}" updated` : `Layout "${shared.name}" imported`);
        },
      });
    });

    for (const button of document.querySelectorAll("[data-edit]")) {
      button.addEventListener("click", () => {
        const action = button.dataset.edit;
        if (action === "done") exitEditMode(true);
        else if (action === "save") saveLayoutAs();
        else if (action === "reset") {
          resetLayout();
          persistLayout();
        } else if (action === "show") showAll();
      });
    }
  }

  function showEditBar() {
    $("#edit-bar").hidden = false;
  }

  function hideEditBar() {
    $("#edit-bar").hidden = true;
  }

  // ------------------------------------------------------------------- screen
  let screenSocket = null;
  let screenDecoding = false;
  let pendingScreenBlob = null;
  let screenRetryTimer = 0;
  let screenEnded = false;

  function qualityShort(value) {
    return value === 0 ? "LOW" : value === 2 ? "HIGH" : "BAL";
  }

  function pipVisible() {
    return !pip.hidden;
  }

  function clearPipCanvas() {
    const g = pipCanvas.getContext("2d");
    g.clearRect(0, 0, pipCanvas.width, pipCanvas.height);
  }

  function setPipVisible(show) {
    if (show) {
      screenEnded = false;
      pip.hidden = false;
      pip.classList.toggle("small", prefs.screenSmall);
      pipBadge.textContent = qualityShort(prefs.screenQuality);
      requestAnimationFrame(() => {
        placePip();
        connectScreen();
      });
    } else {
      pip.hidden = true;
      stopScreen();
      clearPipCanvas();
    }
  }

  function placePip() {
    if (pip.hidden || W <= 0 || H <= 0) return;
    const width = pip.offsetWidth;
    const height = pip.offsetHeight;
    if (!width || !height) {
      requestAnimationFrame(placePip);
      return;
    }
    const safe = safeInsets();
    const fx = Number.isFinite(prefs.screenX) ? prefs.screenX : 0.5;
    const fy = Number.isFinite(prefs.screenY) ? prefs.screenY : 0.3;
    // W/H describe the safe-area canvas; the preview is positioned in the
    // full viewport, so add the origin back before clamping.
    const minLeft = 4 + safe.left;
    const minTop = 4 + safe.top;
    const maxLeft = Math.max(minLeft, W + safe.left - width - 4 - safe.right);
    const maxTop = Math.max(minTop, H + safe.top - height - 4 - safe.bottom);
    const left = Math.max(minLeft, Math.min(maxLeft, safe.left + fx * W - width / 2));
    const top = Math.max(minTop, Math.min(maxTop, safe.top + fy * H - height / 2));
    pip.style.left = `${Math.round(left)}px`;
    pip.style.top = `${Math.round(top)}px`;
  }

  function stopScreen() {
    clearTimeout(screenRetryTimer);
    screenRetryTimer = 0;
    pendingScreenBlob = null;
    const ws = screenSocket;
    screenSocket = null;
    if (ws) {
      ws.onclose = null;
      ws.onmessage = null;
      try {
        ws.close(1000, "preview off");
      } catch (_error) {
        /* already closed */
      }
    }
    pip.classList.remove("live");
    pipHint.style.display = "flex";
    pipHint.textContent = "PC SCREEN";
    pipBadge.textContent = qualityShort(prefs.screenQuality);
  }

  function scheduleScreenRetry() {
    if (screenRetryTimer || pip.hidden || !prefs.screen) return;
    screenRetryTimer = setTimeout(() => {
      screenRetryTimer = 0;
      if (!pip.hidden && prefs.screen && !screenSocket) connectScreen();
    }, 1600);
  }

  function connectScreen() {
    stopScreen();
    if (!prefs.screen || pip.hidden) return;
    const separator = location.search ? "&" : "?";
    let ws;
    try {
      ws = new WebSocket(`${socketUrl("/screen")}${separator}q=${prefs.screenQuality}`);
    } catch (_error) {
      pipHint.textContent = "RETRYING";
      scheduleScreenRetry();
      return;
    }
    screenSocket = ws;
    ws.binaryType = "blob";
    pipHint.style.display = "flex";
    pipHint.textContent = "CONNECTING";
    pipBadge.textContent = qualityShort(prefs.screenQuality);

    ws.addEventListener("message", (event) => {
      if (ws !== screenSocket) return;
      if (typeof event.data === "string") {
        let message;
        try {
          message = JSON.parse(event.data);
        } catch (_error) {
          return;
        }
        if (!message || typeof message !== "object") return;
        if (message.t === "v") {
          const state = message.s || "";
          if (state === "live") {
            pip.classList.add("live");
            pipHint.style.display = "none";
            pipBadge.textContent = qualityShort(Number(message.q));
            const details = [];
            if (message.w) details.push(`${message.w}px`);
            if (message.fps) details.push(`${message.fps} fps`);
            pip.title = details.join(" \u00b7 ");
          } else {
            pip.classList.remove("live");
            pipHint.style.display = "flex";
            pipHint.textContent = state === "retry" ? "RETRYING" : "CONNECTING";
          }
        } else if (message.t === "e") {
          pip.classList.remove("live");
          pipHint.style.display = "flex";
          pipHint.textContent = "SCREEN OFF";
          pipBadge.textContent = "OFF";
          toast(String(message.m || "PC screen preview is not available"));
        }
      } else {
        queueScreenFrame(event.data);
      }
    });

    ws.addEventListener("close", () => {
      if (ws !== screenSocket) return;
      screenSocket = null;
      pip.classList.remove("live");
      if (!screenEnded && prefs.screen && !pip.hidden) {
        pipHint.style.display = "flex";
        pipHint.textContent = "RETRYING";
        scheduleScreenRetry();
      }
    });

    ws.addEventListener("error", () => {
      /* the close event schedules the retry */
    });
  }

  function queueScreenFrame(blob) {
    pendingScreenBlob = blob;
    if (screenDecoding) return;
    screenDecoding = true;
    (async () => {
      while (pendingScreenBlob) {
        const current = pendingScreenBlob;
        pendingScreenBlob = null;
        try {
          const image = await decodeBlob(current);
          if (!pip.hidden) drawScreenFrame(image);
          if (image.close) image.close();
        } catch (_error) {
          /* skip a corrupt frame */
        }
      }
      screenDecoding = false;
    })();
  }

  function decodeBlob(blob) {
    if (typeof createImageBitmap === "function") return createImageBitmap(blob);
    return new Promise((resolve, reject) => {
      const url = URL.createObjectURL(blob);
      const image = new Image();
      image.onload = () => {
        URL.revokeObjectURL(url);
        resolve(image);
      };
      image.onerror = () => {
        URL.revokeObjectURL(url);
        reject(new Error("frame decode failed"));
      };
      image.src = url;
    });
  }

  function drawScreenFrame(image) {
    const width = image.width || image.naturalWidth || 0;
    const height = image.height || image.naturalHeight || 0;
    if (!width || !height) return;
    if (pipCanvas.width !== width || pipCanvas.height !== height) {
      pipCanvas.width = width;
      pipCanvas.height = height;
    }
    const g = pipCanvas.getContext("2d");
    g.drawImage(image, 0, 0, width, height);
    pip.classList.add("live");
    pipHint.style.display = "none";
  }

  function syncScreen() {
    const enabled = prefs.screen;
    screenToggle.textContent = enabled ? "ON" : "OFF";
    screenToggle.classList.toggle("on", enabled);
    screenToggle.setAttribute("aria-pressed", enabled ? "true" : "false");
    pipBadge.textContent = qualityShort(prefs.screenQuality);

    for (const button of document.querySelectorAll("[data-size]")) {
      const selected = (button.dataset.size === "small") === prefs.screenSmall;
      button.classList.toggle("on", selected);
      button.disabled = !enabled;
    }
    for (const button of document.querySelectorAll("[data-quality]")) {
      const selected = Number(button.dataset.quality) === prefs.screenQuality;
      button.classList.toggle("on", selected);
      button.disabled = !enabled;
    }
    if (!screenAvailable) {
      screenHint.textContent = "The PC screen stream is off or still starting. Start the server without --no-video to use the preview.";
    } else if (!enabled) {
      screenHint.textContent = "Turn the preview on to show the PC screen in the corner.";
    } else {
      screenHint.textContent = "Drag to move \u00b7 tap to resize \u00b7 \u00d7 closes the preview.";
    }
  }

  function toggleScreenSize() {
    prefs.screenSmall = !prefs.screenSmall;
    savePref(PREF.screenSmall, prefs.screenSmall);
    pip.classList.toggle("small", prefs.screenSmall);
    placePip();
    setTimeout(placePip, 280);
    syncScreen();
  }

  function selectQuality(value) {
    if (!prefs.screen) return;
    prefs.screenQuality = Math.max(0, Math.min(2, value));
    savePref(PREF.screenQuality, prefs.screenQuality);
    pipBadge.textContent = qualityShort(prefs.screenQuality);
    if (screenSocket && screenSocket.readyState === WebSocket.OPEN) {
      try {
        screenSocket.send(JSON.stringify({ t: "q", q: prefs.screenQuality }));
      } catch (_error) {
        /* the close handler retries */
      }
    }
    syncScreen();
  }

  // --------------------------------------------------------------- fullscreen
  function fullscreenElement() {
    return document.fullscreenElement || document.webkitFullscreenElement || null;
  }

  function fullscreenSupported() {
    const root = document.documentElement;
    return Boolean(
      document.fullscreenEnabled
      || document.webkitFullscreenEnabled
      || (root && (root.requestFullscreen || root.webkitRequestFullscreen)),
    );
  }

  function syncFullscreen() {
    if (!fullscreenToggle) return;
    const supported = fullscreenSupported();
    const active = Boolean(fullscreenElement());
    fullscreenToggle.disabled = !supported;
    fullscreenToggle.textContent = supported ? (active ? "ON" : "OFF") : "N/A";
    fullscreenToggle.classList.toggle("on", active);
    fullscreenToggle.setAttribute("aria-pressed", active ? "true" : "false");
    if (fullscreenHint) {
      fullscreenHint.textContent = !supported
        ? "This browser does not allow full screen. On iPhone, add the page to the Home Screen first."
        : active
          ? "Tap OFF to show the browser bars again."
          : "Hide the browser bars and use the whole display.";
    }
  }

  function toggleFullscreen() {
    if (!fullscreenSupported()) {
      toast("Full screen is not available in this browser");
      return;
    }
    const root = document.documentElement;
    try {
      let result = null;
      if (fullscreenElement()) {
        const exit = document.exitFullscreen || document.webkitExitFullscreen;
        if (exit) result = exit.call(document);
      } else {
        const enter = root.requestFullscreen || root.webkitRequestFullscreen;
        if (enter) result = enter.call(root);
      }
      if (result && typeof result.catch === "function") {
        result.catch(() => {
          toast("The browser blocked full screen");
          syncFullscreen();
        });
      }
    } catch (_error) {
      toast("The browser blocked full screen");
    }
    // A denied request may not fire fullscreenchange; never leave a stale label.
    setTimeout(syncFullscreen, 150);
  }

  function bindFullscreen() {
    if (!fullscreenToggle) return;
    fullscreenToggle.addEventListener("click", toggleFullscreen);
    for (const name of ["fullscreenchange", "webkitfullscreenchange"]) {
      document.addEventListener(name, () => {
        syncFullscreen();
        requestAnimationFrame(() => {
          resize();
          if (!pip.hidden) placePip();
        });
      });
    }
    syncFullscreen();
  }

  let pipDrag = null;

  function bindScreen() {
    screenToggle.addEventListener("click", () => {
      prefs.screen = !prefs.screen;
      savePref(PREF.screen, prefs.screen);
      if (prefs.screen) setPipVisible(true);
      else setPipVisible(false);
      syncScreen();
    });

    for (const button of document.querySelectorAll("[data-size]")) {
      button.addEventListener("click", () => {
        if (!prefs.screen) return;
        prefs.screenSmall = button.dataset.size === "small";
        savePref(PREF.screenSmall, prefs.screenSmall);
        pip.classList.toggle("small", prefs.screenSmall);
        placePip();
        setTimeout(placePip, 280);
        syncScreen();
      });
    }

    for (const button of document.querySelectorAll("[data-quality]")) {
      button.addEventListener("click", () => selectQuality(Number(button.dataset.quality)));
    }

    $("#pip-close").addEventListener("pointerdown", (event) => event.stopPropagation());
    $("#pip-close").addEventListener("click", (event) => {
      event.stopPropagation();
      prefs.screen = false;
      savePref(PREF.screen, false);
      screenEnded = true;
      setPipVisible(false);
      syncScreen();
      toast("Screen preview off \u2014 re-enable it in settings");
    });

    swapAccept.addEventListener("click", (event) => {
      event.stopPropagation();
      answerSwap(true);
    });
    swapDecline.addEventListener("click", (event) => {
      event.stopPropagation();
      answerSwap(false);
    });
    partyLockBtn.addEventListener("click", () => {
      if (!isHost || !socket || socket.readyState !== WebSocket.OPEN) return;
      try {
        socket.send(JSON.stringify({ t: "lock", on: partyLocked ? 0 : 1 }));
      } catch (_error) {
        /* the close handler reconnects */
      }
    });

    pip.addEventListener("pointerdown", (event) => {
      if (event.target.closest("#pip-close")) return;
      event.preventDefault();
      event.stopPropagation();
      const rect = pip.getBoundingClientRect();
      pipDrag = {
        id: event.pointerId,
        dx: event.clientX - rect.left,
        dy: event.clientY - rect.top,
        width: rect.width,
        height: rect.height,
        moved: false,
      };
      try {
        pip.setPointerCapture(event.pointerId);
      } catch (_error) {
        /* older browsers */
      }
    });

    pip.addEventListener("pointermove", (event) => {
      if (!pipDrag || event.pointerId !== pipDrag.id) return;
      event.preventDefault();
      const width = pipDrag.width;
      const height = pipDrag.height;
      const left = Math.max(4, Math.min(W - width - 4, event.clientX - pipDrag.dx));
      const top = Math.max(4, Math.min(H - height - 4, event.clientY - pipDrag.dy));
      if (!pipDrag.moved && Math.hypot(left - parseFloat(pip.style.left || "0"), top - parseFloat(pip.style.top || "0")) > 6) {
        pipDrag.moved = true;
      }
      pip.style.left = `${Math.round(left)}px`;
      pip.style.top = `${Math.round(top)}px`;
    });

    const pipUp = (event) => {
      if (!pipDrag || event.pointerId !== pipDrag.id) return;
      const wasMoved = pipDrag.moved;
      const width = pipDrag.width;
      const height = pipDrag.height;
      pipDrag = null;
      prefs.screenX = (parseFloat(pip.style.left || "0") + width / 2) / Math.max(1, W);
      prefs.screenY = (parseFloat(pip.style.top || "0") + height / 2) / Math.max(1, H);
      savePref(PREF.screenX, prefs.screenX);
      savePref(PREF.screenY, prefs.screenY);
      if (!wasMoved) toggleScreenSize();
    };
    pip.addEventListener("pointerup", pipUp);
    pip.addEventListener("pointercancel", pipUp);

    window.addEventListener("resize", () => {
      if (!pip.hidden) placePip();
    });
  }

  // ------------------------------------------------------------------ dialogs
  const dialogScrim = $("#dialog-scrim");
  const dialogEyebrow = $("#dialog-eyebrow");
  const dialogTitle = $("#dialog-title");
  const dialogMessage = $("#dialog-message");
  const dialogInput = $("#dialog-input");
  const dialogOk = $("#dialog-ok");
  const dialogCancel = $("#dialog-cancel");
  let dialogOnOk = null;

  function showDialog(options) {
    dialogEyebrow.textContent = options.eyebrow || "LAYOUT";
    dialogTitle.textContent = options.title || "";
    dialogMessage.textContent = options.message || "";
    dialogInput.hidden = !options.input;
    dialogInput.value = options.value || "";
    dialogOk.textContent = options.ok || "OK";
    dialogCancel.hidden = options.hideCancel === true;
    dialogOnOk = options.onOk || null;
    dialogScrim.hidden = false;
    requestAnimationFrame(() => dialogScrim.classList.add("show"));
    if (options.input) {
      setTimeout(() => {
        dialogInput.focus();
        dialogInput.select();
      }, 60);
    } else {
      setTimeout(() => dialogOk.focus(), 60);
    }
  }

  function closeDialog() {
    dialogScrim.classList.remove("show");
    dialogOnOk = null;
    setTimeout(() => {
      if (!dialogScrim.classList.contains("show")) dialogScrim.hidden = true;
    }, 170);
  }

  function confirmDialog(title, message, ok, onOk) {
    showDialog({ eyebrow: "LAYOUT", title, message, ok, onOk });
  }

  function bindDialogs() {
    $("#settings-close").addEventListener("click", closeSettings);

    jumpButtons.forEach((button) => {
      button.addEventListener("click", () => selectSheetGroup(Number(button.dataset.group)));
    });
    $("#setup-open").addEventListener("click", showSetupGuide);
    $("#help-open").addEventListener("click", showHelpCentre);
    $("#connection-doctor").addEventListener("click", showConnectionDoctor);
    $("#offline-reconnect").addEventListener("click", () => reconnectBtn.click());
    $("#network-copy").addEventListener("click", async () => {
      if (!networkNoticeUrl) return;
      const ok = await copyText(networkNoticeUrl);
      toast(ok ? "New pad link copied" : "Could not copy automatically — select the address bar");
    });
    $("#network-later").addEventListener("click", dismissNetworkNotice);
    $("#network-close").addEventListener("click", dismissNetworkNotice);
    $("#ios-home-got-it").addEventListener("click", () => dismissIosHome(true));
    $("#ios-home-later").addEventListener("click", () => dismissIosHome(false));
    $("#ios-home-close").addEventListener("click", () => dismissIosHome(false));
    const dismissNote = () => {
      $("#ui-note").hidden = true;
      savePref(PREF.uiNote, "1");
    };
    $("#ui-note-got-it").addEventListener("click", dismissNote);
    $("#ui-note-close").addEventListener("click", dismissNote);
    document.querySelectorAll("[data-help]").forEach((button) => {
      button.addEventListener("click", () => showCardHelp(button.dataset.help));
    });
    batterySaverToggle.addEventListener("click", () => {
      prefs.batterySaver = !prefs.batterySaver;
      savePref(PREF.batterySaver, prefs.batterySaver);
      syncBatterySaver();
      syncStatus();
    });
    $("#theme-preview-cancel").addEventListener("click", closeThemePreview);
    $("#theme-preview-apply").addEventListener("click", applyThemePreview);
    previewScrim.addEventListener("pointerdown", (event) => {
      if (event.target === previewScrim) closeThemePreview();
    });
    densityToggle.addEventListener("click", () => {
      prefs.dense = !prefs.dense;
      savePref(PREF.dense, prefs.dense);
      applyDense();
    });
    sheetBody.addEventListener("scroll", rememberSheetScroll, { passive: true });
    applyDense();
    syncBatterySaver();
    selectSheetGroup(activeGroup);

    // Close on pointerdown, not click. The sheet is opened from the pad's
    // pointerup handler, and the browser dispatches a compatibility click for
    // that same tap afterwards. By then the scrim is visible but the sheet is
    // still sliding in, so a click listener hit the scrim and closed the sheet
    // instantly. A pointerdown can only happen on the next gesture.
    scrim.addEventListener("pointerdown", (event) => {
      if (event.target === scrim) closeSettings();
    });

    connectBtn.addEventListener("click", () => {
      manualOffline = false;
      linkStale = false;
      openSocket();
      syncSheet();
    });

    reconnectBtn.addEventListener("click", () => {
      manualOffline = false;
      linkStale = false;
      clearTimeout(reconnectTimer);
      reconnectTimer = 0;
      dropSocket();
      openSocket();
      toast("Reconnecting\u2026");
    });

    disconnectBtn.addEventListener("click", () => {
      manualOffline = true;
      linkStale = false;
      clearTimeout(reconnectTimer);
      reconnectTimer = 0;
      dropSocket();
      setStatus("OFFLINE", STATUS_IDLE);
      toast("Disconnected. Tap CONNECT to rejoin.");
      syncSheet();
    });

    $("#copy-link").addEventListener("click", async () => {
      const ok = await copyText(location.href);
      toast(ok ? "Page link copied" : "Could not copy automatically \u2014 select the address bar");
    });

    $("#key-help").addEventListener("click", () => {
      showDialog({
        eyebrow: "KEYBOARD",
        title: "KEYBOARD MAP",
        message: [
          "Arrows \u2014 D-pad",
          "W A S D \u2014 left stick",
          "I J K L \u2014 right stick",
          "Q / E \u2014 L1 / R1",
          "1 / 2 \u2014 L2 / R2",
          "Z / C \u2014 L3 / R3",
          "Numpad 8 / 6 / 2 / 4 \u2014 triangle / circle / cross / square",
          "Enter \u2014 start",
          "Shift \u2014 select",
          "\u0060 \u2014 PS",
        ].join("\n"),
        ok: "CLOSE",
        hideCancel: true,
      });
    });

    dialogOk.addEventListener("click", () => {
      if (!dialogInput.hidden) {
        const value = dialogInput.value.trim();
        if (!value) {
          dialogInput.focus();
          toast("Enter a name first");
          return;
        }
        const callback = dialogOnOk;
        closeDialog();
        if (callback) callback(value);
        return;
      }
      const callback = dialogOnOk;
      closeDialog();
      if (callback) callback("");
    });

    dialogCancel.addEventListener("click", closeDialog);
    dialogScrim.addEventListener("click", (event) => {
      if (event.target === dialogScrim) closeDialog();
    });
    dialogInput.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        dialogOk.click();
      }
    });

    window.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        if (!dialogScrim.hidden) {
          event.stopImmediatePropagation();
          event.preventDefault();
          closeDialog();
        } else if (sheetOpen) {
          event.preventDefault();
          closeSettings();
        }
      }
    }, true);
  }

  async function copyText(text) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch (_error) {
      /* fall through to the selection trick */
    }
    const area = document.createElement("textarea");
    area.value = text;
    area.style.position = "fixed";
    area.style.opacity = "0";
    area.style.fontSize = "16px"; // iOS zooms the page for smaller inputs
    area.readOnly = true;
    document.body.appendChild(area);
    area.select();
    let ok = false;
    try {
      ok = document.execCommand("copy");
    } catch (_error) {
      ok = false;
    }
    area.remove();
    return ok;
  }

  // --------------------------------------------------------------------- boot
  function boot() {
    $("#app-version").textContent = `v${VERSION}`;
    $("#footer-version").textContent = `v${VERSION}`;
    loadLayoutStore();
    const storedLayout = readPref(PREF.layout, "");
    if (storedLayout) applyLayout(storedLayout);

    buildThemeGrid();
    buildSlotRow();
    bindControls();
    bindMotionFeedback();
    bindLayouts();
    bindScreen();
    bindFullscreen();
    bindDialogs();
    applyCssTheme(themeNow);
    applyMotionPref();
    consumeLayoutLink();
    resize();
    remeasureSoon();
    syncScreen();

    if (prefs.screen) setPipVisible(true);
    else pip.hidden = true;

    updateStatus();
    openSocket();
    registerServiceWorker();
    showUiNote();
    maybeShowIosHome();

    window.addEventListener("pagehide", () => {
      manualOffline = true;
      dropSocket();
      stopScreen();
    });
  }

  boot();
})();
