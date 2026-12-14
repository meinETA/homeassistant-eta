// Winter effect of the plant card: snow falls in gusts, settles on the parts of the
// plant and on the floor (also under parts standing above it) and slides off edges.
// Loaded by eta-plant-card.js only when the card setting "snow" is on.
//
// The scene comes from the card: every plant part as {key, x, y, w, h, img, bare} in
// page coordinates (the plant page, 1600 px wide), the floor line and the weather.

const MAX_FLAKES = 650;
const SNOW_MAX_PART = 20; // px of snow on a part
const SNOW_MAX_FLOOR = 19; // px, the height varies in waves along the floor (floorMax)
const REPOSE = 0.5; // steepest slope of the snow surface (px per px)
const ALPHA_SOLID = 150; // alpha from which a pixel of an icon counts as solid
const THIN_PIPE = 18; // px: thinner parts of an icon (with nothing right below) are pipe ends
// a landing flake spreads over 7 columns
const KERNEL = [0.05, 0.1, 0.2, 0.3, 0.2, 0.1, 0.05];
// colours of the lying snow, top to bottom
const SNOW_TOP = "rgba(255,255,255,0.98)";
const SNOW_LOW = "rgba(212,224,242,0.95)";

const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

// top and bottom outline of an icon: first and last solid row per column (-1: none);
// the top is -1 over the pipe ends of the icon too, they keep no snow
function outline(img, w, h) {
  const c = document.createElement("canvas");
  c.width = w;
  c.height = h;
  const g = c.getContext("2d", { willReadFrequently: true });
  g.drawImage(img, 0, 0, w, h);
  let data;
  try {
    data = g.getImageData(0, 0, w, h).data;
  } catch (_e) {
    return null; // not readable (cross origin): no snow on this part
  }
  const top = new Float32Array(w).fill(-1);
  const bottom = new Float32Array(w).fill(-1);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      if (data[(y * w + x) * 4 + 3] < ALPHA_SOLID) continue;
      if (top[x] < 0) top[x] = y;
      bottom[x] = y;
    }
  }
  // a thin solid run at the top with nothing below it is a pipe end, not the device
  for (let x = 0; x < w; x++) {
    if (top[x] < 0) continue;
    let y = top[x];
    while (y < h && data[(y * w + x) * 4 + 3] >= ALPHA_SOLID) y++;
    if (y - top[x] >= THIN_PIPE) continue;
    let below = false;
    for (let k = y; k < Math.min(h, y + 40) && !below; k++) below = data[(k * w + x) * 4 + 3] >= ALPHA_SOLID;
    if (!below) top[x] = -1;
  }
  return { top, bottom };
}

export class Snow {
  constructor(host) {
    this.host = host;
    this.canvas = document.createElement("canvas");
    this.canvas.className = "snow";
    this.canvas.style.cssText = "position:absolute;left:0;top:0;width:100%;height:100%;pointer-events:none;z-index:5;display:none";
    // next to the page, not in it: a shifted page (sidebar) is a layer of its own and the
    // snow would fall behind the header; shown only while it runs
    (host.parentNode || host).appendChild(this.canvas);
    // background: hills with fir trees on the horizon and a few stars, behind the plant
    this.bg = document.createElement("canvas");
    this.bg.className = "snow-bg";
    this.bg.style.cssText = "position:absolute;left:0;top:0;width:100%;height:100%;pointer-events:none;z-index:0";
    host.insertBefore(this.bg, host.firstChild);
    this.ctx = this.canvas.getContext("2d");
    this.flakes = [];
    this.lift = 0;
    this.crumbs = [];
    this.parts = [];
    this.intensity = 0;
    this.wind = 0;
    this.time = 0;
    this.running = false;
    this.reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    this._frame = (t) => this._step(t);
  }

  // parts: [{key, x, y, w, h, img, bare}], floor: y of the floor line, size: page size,
  // lift: visible room above the page (sidebar: the page is shifted down), snow falls there too
  setScene(parts, floor, width, height, lift = 0) {
    this.lift = Math.max(0, Math.round(lift));
    const resized = width !== this.width || height !== this.height;
    this.width = Math.round(width);
    this.height = Math.round(height);
    this.floor = floor;
    if (resized || !this.ground) {
      this.ground = new Float32Array(this.width).fill(floor);
      this.owner = new Int16Array(this.width).fill(-1);
      this.snow = this.snow && this.snow.length === this.width ? this.snow : new Float32Array(this.width);
      // floor snow under parts that stand above the floor (blown in from the sides)
      this.under = new Float32Array(this.width);
      this.gap = new Float32Array(this.width);
      // the floor cover is not flat: long gentle waves, like snow blown over open ground
      this.floorMax = new Float64Array(this.width);
      for (let x = 0; x < this.width; x++) {
        this.floorMax[x] = SNOW_MAX_FLOOR * (0.66 + 0.16 * Math.sin(x * 0.034 + 1.3) + 0.12 * Math.sin(x * 0.0145 + 4.1) + 0.08 * Math.sin(x * 0.0061 + 2.2));
      }
    }
    const known = new Map(this.parts.map((p) => [p.key, p]));
    this.parts = parts.map((p) => {
      const old = known.get(p.key);
      const same = old && old.img === p.img && old.w === Math.round(p.w) && old.h === Math.round(p.h);
      const shape = same ? old.shape : (p.img.complete && p.img.naturalWidth ? outline(p.img, Math.round(p.w), Math.round(p.h)) : null);
      return { ...p, w: Math.round(p.w), h: Math.round(p.h), shape };
    });
    // the surface snow lands on: the top outline of the parts, else the floor; and the
    // free space between the floor and the lowest part above it (Infinity: no part)
    const before = Float32Array.from(this.ground);
    this.ground.fill(floor);
    this.owner.fill(-1);
    this.gap.fill(Infinity);
    this.parts.forEach((p, i) => {
      // the store keeps no snow: flakes fall past it and settle on the floor around it
      if (!p.shape || p.bare) return;
      for (let dx = 0; dx < p.w; dx++) {
        const x = Math.round(p.x + dx);
        if (x < 0 || x >= this.width) continue;
        const t = p.shape.top[dx];
        if (t >= 0 && p.y + t < this.ground[x]) {
          this.ground[x] = p.y + t;
          this.owner[x] = i;
        }
        const b = p.shape.bottom[dx];
        if (b >= 0) this.gap[x] = Math.min(this.gap[x], floor - (p.y + b) - 1);
      }
    });
    // a part moved or appeared: the snow that lay there before is gone
    for (let x = 0; x < this.width; x++) {
      if (Math.abs(before[x] - this.ground[x]) > 2) {
        this.snow[x] = 0;
        this.under[x] = 0;
      }
    }
    this._resize();
  }

  // intensity 0..1 (flakes), wind in px/s
  setWeather(intensity, wind) {
    this.intensity = clamp(intensity, 0, 1);
    this.wind = wind || 0;
  }

  setScale(scale) {
    this.scale = scale;
    this._resize();
  }

  _resize() {
    if (!this.width) return;
    const k = clamp((this.scale || 1) * (window.devicePixelRatio || 1), 1, 2.5);
    const w = Math.round(this.width * k);
    const h = Math.round(this.height * k);
    // the falling snow reaches up into the room above the page
    const lift = this.lift || 0;
    const hl = Math.round((this.height + lift) * k);
    if (this.canvas.width !== w || this.canvas.height !== hl) {
      this.canvas.width = w;
      this.canvas.height = hl;
    }
    this.canvas.style.height = `${this.height + lift}px`;
    this.k = k;
    if (this.bg.width !== w || this.bg.height !== h || this._bgFloor !== this.floor || this._bgLift !== lift) {
      this.bg.width = w;
      this.bg.height = h;
      this._bgFloor = this.floor;
      this._bgLift = lift;
      this._drawBackground();
    }
  }

  // fixed pseudo random numbers: the landscape looks the same on every load
  _rand(seed) {
    let v = seed;
    return () => {
      v = (v * 16807) % 2147483647;
      return (v - 1) / 2147483646;
    };
  }

  _drawBackground() {
    const g = this.bg.getContext("2d");
    const k = this.k;
    g.setTransform(k, 0, 0, k, 0, 0);
    g.clearRect(0, 0, this.width, this.height);
    const base = this.floor - 18; // horizon a little above the floor line
    const rnd = this._rand(7);
    // stars in the upper sky
    this.stars = [];
    for (let i = 0; i < 60; i++) {
      this.stars.push({ x: rnd() * this.width, y: 70 - this.lift + rnd() * (base - 260 + this.lift), r: 0.4 + rnd() * 0.9, p: rnd() * 6.28, s: 0.5 + rnd() * 1.5 });
    }
    // two soft hill chains, the far one lighter
    const hills = (h, amp, color, seed) => {
      const r = this._rand(seed);
      const a = [r() * 6, r() * 6, r() * 6];
      g.fillStyle = color;
      g.beginPath();
      g.moveTo(0, base);
      for (let x = 0; x <= this.width; x += 8) {
        const y = base - h - amp * (0.5 * Math.sin(x * 0.0021 + a[0]) + 0.3 * Math.sin(x * 0.0057 + a[1]) + 0.2 * Math.sin(x * 0.013 + a[2]));
        g.lineTo(x, y);
      }
      g.lineTo(this.width, base);
      g.closePath();
      g.fill();
    };
    hills(70, 40, "rgba(48,66,94,0.35)", 3);
    hills(34, 22, "rgba(34,48,70,0.55)", 11);
    // fir trees along the near hills, with snow on their branches
    for (let i = 0; i < 34; i++) {
      const x = rnd() * this.width;
      const h = 34 + rnd() * 52;
      const w = h * (0.42 + rnd() * 0.12);
      const y = base - 6 - rnd() * 22;
      const tiers = 4;
      for (let t = 0; t < tiers; t++) {
        const ty = y - h + (h * t) / tiers;
        const tw = (w * (t + 1.6)) / (tiers + 0.6);
        g.fillStyle = "rgba(24,36,54,0.85)";
        g.beginPath();
        g.moveTo(x, ty - 2);
        g.lineTo(x - tw / 2, ty + h / tiers + 4);
        g.lineTo(x + tw / 2, ty + h / tiers + 4);
        g.closePath();
        g.fill();
        // snow on the tier
        g.fillStyle = "rgba(220,232,248,0.32)";
        g.beginPath();
        g.moveTo(x, ty - 2);
        g.lineTo(x - tw * 0.34, ty + h / tiers * 0.55);
        g.quadraticCurveTo(x, ty + h / tiers * 0.35, x + tw * 0.34, ty + h / tiers * 0.55);
        g.closePath();
        g.fill();
      }
    }
  }

  // the card opens on a snowy plant: a few minutes of snowfall computed at once
  _warmStart() {
    if (this._warm || !this.width || !this.parts.length || this.intensity <= 0) return;
    this._warm = true;
    const dt = 1 / 20;
    for (let i = 0; i < 300 * 20; i++) {
      this.time += dt;
      this._spawn(dt);
      this._fall(dt);
      if (i % 2 === 0) this._settle();
    }
  }

  start() {
    this._warmStart();
    if (this.running || this.reduced) return;
    this.canvas.style.display = "";
    this.running = true;
    this._last = null;
    requestAnimationFrame(this._frame);
  }

  stop() {
    this.running = false;
    this.canvas.style.display = "none";
  }

  destroy() {
    this.stop();
    this.canvas.remove();
    this.bg.remove();
  }

  _step(now) {
    if (!this.running) return;
    const dt = this._last ? clamp((now - this._last) / 1000, 0, 0.05) : 0.016;
    this._last = now;
    this.time += dt;
    if (this.width && !document.hidden && this.host.offsetParent !== null) {
      this._spawn(dt);
      this._fall(dt);
      this._settle();
      this._draw();
    }
    requestAnimationFrame(this._frame);
  }

  _spawn(dt) {
    // as dense in the room above the page as on it
    const want = Math.round(MAX_FLAKES * this.intensity * (this.height + this.lift) / this.height);
    let n = Math.min(want - this.flakes.length, Math.ceil(want * dt * 0.7) + 1);
    while (n-- > 0) {
      const z = Math.random() ** 0.7; // more small, far flakes
      // a strong wind blows flakes in from the side, not only from the top
      const side = Math.abs(this._wind || 0) > 60 && Math.random() < 0.4;
      this.flakes.push({
        x: side ? (this._wind > 0 ? -20 : this.width + 20) : Math.random() * (this.width + 200) - 100,
        y: side ? Math.random() * this.floor : -this.lift - 10 - Math.random() * 60,
        z,
        r: 0.7 + z * 2.3,
        fall: 16 + z * 38 + Math.random() * 8,
        vx: this._wind || 0,
        vy: 20,
        ph: Math.random() * Math.PI * 2,
        f: 0.6 + Math.random() * 1.2,
      });
    }
  }

  // wind of a storm: a slowly drifting base, gusts that come at random with their own
  // strength, length and direction (they may overlap), and eddies that change with
  // place and time
  _gusts(dt) {
    const t = this.time;
    this.gustList = (this.gustList || []).filter((g) => t < g.t0 + g.dur);
    if (this.gustList.length < 3 && Math.random() < dt / 3.5) {
      const dir = Math.random() < 0.82 ? 1 : -1;
      this.gustList.push({ t0: t, dur: 2 + Math.random() * 5, peak: dir * (60 + Math.random() * 170), lift: Math.random() });
    }
    let g = 0;
    let lift = 0;
    for (const e of this.gustList) {
      const env = Math.sin((Math.PI * (t - e.t0)) / e.dur) ** 2;
      g += e.peak * env;
      lift = Math.max(lift, e.lift * env);
    }
    this._wind = this.wind + Math.sin(t * 0.05) * 18 + Math.sin(t * 0.17 + 2) * 10 + g;
    this._lift = lift;
    if (!this.eddy) this.eddy = [Math.random() * 6, Math.random() * 6, Math.random() * 6];
  }

  // wind at a place, into this._wx / this._wy (no array per flake and frame)
  _windAt(x, y) {
    const t = this.time;
    const [a, b, c] = this.eddy;
    const strength = 14 + Math.abs(this._wind) * 0.35;
    const ex = Math.sin(x * 0.009 + t * 0.8 + a) * Math.cos(y * 0.011 - t * 0.6 + b);
    const ey = Math.sin(x * 0.014 - y * 0.008 + t * 1.3 + c);
    // gusts vary across the picture, so the snow does not move as one block
    const local = 0.65 + 0.35 * Math.sin(x * 0.0035 + y * 0.002 - t * 0.9 + c);
    this._wx = this._wind * local + ex * strength;
    this._wy = ey * strength * (0.3 + this._lift);
  }

  _fall(dt) {
    this._gusts(dt);
    const keep = [];
    for (const f of this.flakes) {
      this._windAt(f.x, f.y);
      const wx = this._wx;
      const wy = this._wy;
      // flakes follow the wind with some delay: small ones quickly, big ones slowly
      const k = Math.min(1, dt * (3.2 - f.z * 1.6));
      f.vx += (wx * (0.45 + f.z * 0.55) + Math.sin(this.time * f.f + f.ph) * 10 * f.z - f.vx) * k;
      f.vy += (f.fall + wy - f.vy) * k;
      f.y += f.vy * dt;
      f.x += f.vx * dt;
      const x = Math.round(f.x);
      if (x >= 0 && x < this.width && f.y >= this.ground[x] - this.snow[x]) {
        // near flakes land, far ones are behind the plant and vanish
        // a flake adds more than its own size: snow grows visibly within minutes
        if (f.z > 0.35) this._deposit(x, 3.2 + f.r * 3.2);
        continue;
      }
      if (f.y > this.height + 10 || f.y < -120 - this.lift || f.x < -160 || f.x > this.width + 160) continue;
      keep.push(f);
    }
    this.flakes = keep;
    // crumbs: snow sliding off an edge
    this.crumbs = this.crumbs.filter((c) => {
      c.vy += 420 * dt;
      c.y += c.vy * dt;
      c.x += c.vx * dt;
      const x = Math.round(c.x);
      if (x < 0 || x >= this.width) return false;
      if (c.y >= this.ground[x] - this.snow[x]) {
        this._deposit(x, c.m);
        return false;
      }
      return true;
    });
  }

  // most snow that can lie on a column
  _max(x) {
    return this.owner[x] >= 0 ? SNOW_MAX_PART : this.floorMax[x];
  }

  // floor snow at column x, null where a part stands on the floor
  _floorAt(x) {
    if (this.owner[x] < 0) return this.snow[x];
    return this.gap[x] >= 4 ? this.under[x] : null;
  }

  _deposit(x, amount) {
    const p = this.owner[x] >= 0 ? this.parts[this.owner[x]] : null;
    if (p && p.bare) return; // parts that keep no snow (the store)
    for (let d = -3; d <= 3; d++) {
      const i = x + d;
      if (i < 0 || i >= this.width) continue;
      const share = amount * KERNEL[d + 3];
      this.snow[i] = Math.min(this._max(i), this.snow[i] + share);
    }
  }

  // snow slides where it is steeper than its angle of repose; over an edge it falls off
  _settle() {
    const s = this.snow;
    const g = this.ground;
    // under a part that stands above the floor, the floor snow evens out with the
    // floor snow next to it (as if blown in), never higher than the free space
    const u = this.under;
    for (let pass = 0; pass < 3; pass++) {
      for (let x = 0; x < this.width; x++) {
        if (this.owner[x] < 0 || this.gap[x] < 4) continue;
        let sum = 0;
        let n = 0;
        for (let k = x - 1; k <= x + 1; k += 2) {
          if (k < 0 || k >= this.width) continue;
          const h = this._floorAt(k);
          if (h === null) continue;
          sum += h;
          n++;
        }
        if (!n) continue;
        u[x] += (sum / n - u[x]) * 0.5;
        u[x] = Math.min(u[x], this.floorMax[x], this.gap[x]);
      }
    }
    for (let pass = 0; pass < 2; pass++) {
      for (let x = 1; x < this.width - 1; x++) {
        if (s[x] < 0.2) continue;
        const top = g[x] - s[x];
        for (let n = x - 1; n <= x + 1; n += 2) {
          const step = g[n] - g[x];
          if (step > 5 && step < 30) {
            // small step (lid on a rim): snow slides down into the corner and drifts there
            const over = (g[n] - s[n]) - top - REPOSE * 4;
            if (over > 0 && s[x] > 2) {
              const m = Math.min(over / 4, s[x] - 2, 0.3);
              s[x] -= m;
              s[n] = Math.min(this._max(n) + 6, s[n] + m * 1.5);
            }
            continue;
          }
          if (step > 5) {
            // outer edge of a part: the outer column loses snow to the drop
            if (s[x] > 1.5 && Math.random() < 0.02) {
              const m = Math.min(s[x] - 1, 0.8);
              s[x] -= m;
              this.crumbs.push({ x: n + (n > x ? 1 : -1), y: top + 1, vx: (n > x ? 1 : -1) * (8 + Math.random() * 10), vy: 0, m });
            }
            continue;
          }
          const diff = (g[n] - s[n]) - top - REPOSE;
          if (diff > 0) {
            const m = Math.min(diff / 2, s[x]);
            s[x] -= m;
            s[n] = Math.min(this._max(n), s[n] + m);
          }
        }
      }
    }
  }

  // soft round flake: drawn once, then scaled (no hard pixel edges)
  _sprite() {
    if (this.flakeImg) return this.flakeImg;
    const c = document.createElement("canvas");
    c.width = c.height = 32;
    const g = c.getContext("2d");
    const r = g.createRadialGradient(16, 16, 0, 16, 16, 16);
    r.addColorStop(0, "rgba(255,255,255,1)");
    r.addColorStop(0.45, "rgba(255,255,255,0.85)");
    r.addColorStop(1, "rgba(255,255,255,0)");
    g.fillStyle = r;
    g.fillRect(0, 0, 32, 32);
    this.flakeImg = c;
    return c;
  }

  // one cover: top line from left to right in soft curves, then back along the bottom
  _cover(g, grad, start, end, top, bottom) {
    const n = end - start;
    grad.addColorStop(0, SNOW_TOP);
    grad.addColorStop(1, SNOW_LOW);
    g.fillStyle = grad;
    g.beginPath();
    g.moveTo(start, bottom(0));
    g.lineTo(start, top[0]);
    for (let i = 1; i < n - 1; i++) g.quadraticCurveTo(start + i, top[i], start + i + 0.5, (top[i] + top[i + 1]) / 2);
    g.lineTo(end, top[n - 1]);
    bottom(-1);
    g.closePath();
    g.fill();
  }

  // the floor cover: one piece from part to part, running on under parts that stand
  // above the floor (there only up to their underside); cut off at the picture border
  _drawFloor(g) {
    const fl = this.floor;
    let x = 0;
    while (x < this.width) {
      const h0 = this._floorAt(x);
      if (h0 === null || h0 < 0.3) {
        x++;
        continue;
      }
      const start = x;
      const hs = [];
      while (x < this.width) {
        const h = this._floorAt(x);
        if (h === null || h < 0.3) break;
        hs.push(h);
        x++;
      }
      const end = x;
      const n = end - start;
      if (n < 2) continue;
      const top = new Float32Array(n);
      for (let i = 0; i < n; i++) {
        let sum = 0;
        let w = 0;
        for (let d = -6; d <= 6; d++) {
          const k = i + d;
          if (k < 0 || k >= n) continue;
          const wt = 1 - Math.abs(d) / 7;
          sum += hs[k] * wt;
          w += wt;
        }
        let h = sum / w;
        // under a part: never above its underside
        if (this.owner[start + i] >= 0) h = Math.min(h, this.gap[start + i]);
        const edge = Math.min(start > 0 ? i + 0.5 : Infinity, end < this.width ? n - i - 0.5 : Infinity);
        top[i] = fl - h * Math.min(1, Math.sqrt(edge / 12));
      }
      this._cover(g, g.createLinearGradient(0, fl - SNOW_MAX_FLOOR, 0, fl), start, end, top, (i) => {
        if (i === 0) return fl + 0.5;
        g.lineTo(end, fl + 0.5);
      });
    }
  }

  // the snow on the parts: one continuous cover per surface; over small steps (lid on a
  // rim) the top line runs smoothly from the higher level down to the lower one, like
  // snow draped over the edge; the outer ends are rounded off
  _drawLying(g) {
    const STEP = 30; // steps up to this height are covered in one piece
    const gr = this.ground;
    let x = 0;
    while (x < this.width) {
      if (this.snow[x] < 0.3 || this.owner[x] < 0) {
        x++;
        continue;
      }
      const start = x;
      x++;
      while (x < this.width && this.snow[x] >= 0.3 && this.owner[x] >= 0 && Math.abs(gr[x] - gr[x - 1]) < STEP) x++;
      const end = x; // exclusive
      const n = end - start;
      if (n < 2) continue;
      const raw = new Float32Array(n);
      for (let i = 0; i < n; i++) raw[i] = gr[start + i] - this.snow[start + i];
      const top = new Float32Array(n);
      let hi = Infinity;
      for (let i = 0; i < n; i++) {
        // smooth the top line; higher points weigh more, so a drift builds up at a wall
        let sum = 0;
        let w = 0;
        for (let d = -6; d <= 6; d++) {
          const k = i + d;
          if (k < 0 || k >= n) continue;
          const wt = (1 - Math.abs(d) / 7) * (raw[k] < raw[i] ? 1.6 : 1);
          sum += raw[k] * wt;
          w += wt;
        }
        // never below the surface itself
        const t = Math.min(sum / w, gr[start + i] - 0.4);
        // rounded outer ends; at the border of the picture the snow just goes on
        const edge = Math.min(start > 0 ? i + 0.5 : Infinity, end < this.width ? n - i - 0.5 : Infinity);
        const f = Math.min(1, Math.sqrt(edge / 3));
        top[i] = gr[start + i] - (gr[start + i] - t) * f;
        hi = Math.min(hi, top[i]);
      }
      this._cover(g, g.createLinearGradient(0, hi, 0, hi + SNOW_MAX_PART + STEP), start, end, top, (i) => {
        if (i === 0) return gr[start] + 0.5;
        for (let k = n - 1; k >= 0; k--) g.lineTo(start + k + 0.5, gr[start + k] + 0.5);
      });
    }
  }

  _draw() {
    const g = this.ctx;
    const k = this.k;
    g.setTransform(k, 0, 0, k, 0, this.lift * k);
    g.clearRect(0, -this.lift, this.width, this.height + this.lift);
    g.imageSmoothingEnabled = true;
    g.shadowColor = "rgba(0,0,0,0.35)";
    g.shadowBlur = 4;
    g.shadowOffsetY = 1;
    this._drawFloor(g);
    this._drawLying(g);
    g.shadowBlur = 0;
    g.shadowOffsetY = 0;
    // stars twinkle slowly
    for (const st of this.stars || []) {
      g.globalAlpha = 0.25 + 0.35 * (0.5 + 0.5 * Math.sin(this.time * st.s + st.p));
      g.fillStyle = "#e8f0ff";
      g.beginPath();
      g.arc(st.x, st.y, st.r, 0, Math.PI * 2);
      g.fill();
    }
    g.globalAlpha = 1;
    // falling flakes: soft sprites, far ones smaller and fainter
    const img = this._sprite();
    for (const f of this.flakes) {
      const d = f.r * 2.6;
      g.globalAlpha = 0.35 + f.z * 0.6;
      const speed = Math.hypot(f.vx, f.vy);
      if (speed > 90) {
        // in a strong gust the flake is drawn stretched along its path
        g.save();
        g.translate(f.x, f.y);
        g.rotate(Math.atan2(f.vy, f.vx));
        const len = d * Math.min(3, speed / 90);
        g.drawImage(img, -len / 2, -d / 2, len, d);
        g.restore();
      } else g.drawImage(img, f.x - d / 2, f.y - d / 2, d, d);
    }
    g.globalAlpha = 0.95;
    for (const c of this.crumbs) g.drawImage(img, c.x - 2, c.y - 2, 4, 4);
    g.globalAlpha = 1;
  }
}
