from __future__ import annotations

import math
import os
import subprocess
import sys
import time


PARTICLE_TEXT = "I Love You"
PARTICLE_ALT_TEXT = "♥"
PARTICLE_ALT_SHARE = 0.10
TITLE_TEXT = "I love you"
TITLE_WIDTH = 0.56

PARTICLE_FONTS = "consolas,cascadiamono,lucidaconsole,dejavusansmono,liberationmono,couriernew"
TITLE_FONTS = "georgia,cambria,constantia,palatinolinotype,bookantiqua,liberationserif,timesnewroman,dejavuserif"
SYMBOL_FONTS = "segoeuisymbol,seguisym,dejavusans,symbola,arialunicodems,arial"

BG_COLOR = "#07000f"
C_INDIGO = "#2e1065"
C_VIOLET = "#7c3aed"
C_BRIGHT = "#a855f7"
C_LIGHT = "#d8b4fe"
C_CORE = "#faf5ff"
C_ACCENT = "#e879f9"

T_TOTAL = 16.0
T_COMET_IN = (0.15, 1.5)
T_DRAW = (1.5, 6.0)
T_MEET_WAVE = 0.75
T_FILL = (6.0, 9.6)
DRAW_END_SPEED = 0.4
T_PULSE_IN = (6.8, 8.6)
T_TITLE_IN = (10.0, 11.5)
T_SHINE = (11.1, 12.4)
T_SPARKS = (10.0, 13.2)
T_TITLE_OUT = (12.85, 13.5)
T_DISSOLVE = (13.0, 14.9)
T_FADE_OUT = (14.4, 16.0)
LOOP = True
LOOP_PAUSE = 0.8

HEART_HEIGHT = 0.60
HEART_MAX_WIDTH = 0.90
HEART_Y_SHIFT = 0.0
N_OUTLINE = 1000
N_FILL = 2300
N_DUST = 240
FILL_LAYERS = 6

PARTICLE_FONT_PX = (6.0, 7.5, 9.0, 11.5, 15.0)
PARTICLE_SIZE_WEIGHTS = (0.34, 0.28, 0.19, 0.12, 0.07)

BREATH_SCALE = 0.010
BREATH_PERIOD = 4.2
BPM = 68
BEAT_ATTACK = 0.10
BEAT_SECOND_DELAY = 0.24
BEAT_SECOND_AMP = 0.55
PULSE_SCALE = 0.032
PULSE_RIPPLE = 0.07
SWAY_ANGLE = 0.20
SWAY_PERIOD = 9.0
DEPTH = 0.32
DRIFT_PX = 2.4
TWINKLE = 0.22
GLINT_SHARE = 0.06

FPS = 60
BLOOM_GAIN = 1.3
BLOOM_THRESHOLD = 22
BLOOM_WEIGHTS = (0.30, 0.55, 0.80)
GLOW_SPOT = 0.42
TRAIL_FADE = 0.88
CA_PX = 5.0
GRAIN = 3.0
VIGNETTE = 0.62
RENDER_SIZES = ((1080, 1920), (1920, 1080))
RENDER_CRF = 16
SEED = 7

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")


def _pip(*pkgs):
    print("Устанавливаю:", " ".join(pkgs))
    subprocess.check_call([sys.executable, "-m", "pip", "install", "--upgrade", *pkgs])


def _bootstrap():
    need = []
    try:
        import numpy
    except ImportError:
        need.append("numpy")
    try:
        import pygame
        if not getattr(pygame, "IS_CE", False):
            print("Найден обычный pygame, а нужен pygame-ce. Выполни:\n"
                  "    pip uninstall -y pygame\n    pip install pygame-ce")
            sys.exit(1)
        if not hasattr(pygame.transform, "box_blur"):
            need.append("pygame-ce")
    except ImportError:
        need.append("pygame-ce")
    if need:
        _pip(*need)


_bootstrap()
import numpy as np
import pygame

ADD = pygame.BLEND_RGB_ADD
SUB = pygame.BLEND_RGB_SUB
MULT = pygame.BLEND_RGB_MULT
TAU = math.tau


def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def make_ramp(stops, n):
    """Градиент из n цветов по опорным точкам [(pos, '#hex'), ...]."""
    xs = [p for p, _ in stops]
    cols = np.array([hex2rgb(c) for _, c in stops], float)
    t = np.linspace(0, 1, n)
    return [tuple(float(np.interp(v, xs, cols[:, k])) for k in range(3)) for v in t]


def _c(x):
    return np.clip(x, 0.0, 1.0)


def ease_in_out_cubic(x):
    x = _c(x)
    return np.where(x < 0.5, 4 * x ** 3, 1 - (-2 * x + 2) ** 3 / 2)


def ease_out_expo(x):
    x = _c(x)
    return (1 - np.power(2.0, -10 * x)) / (1 - 2.0 ** -10)


def ease_out_cubic(x):
    return 1 - (1 - _c(x)) ** 3


def ease_in_cubic(x):
    return _c(x) ** 3


def ease_in_out_sine(x):
    return 0.5 - 0.5 * np.cos(np.pi * _c(x))


def ease_brush(x):
    """Разгон с нуля и лёгкое замедление к встрече (скорость в конце = DRAW_END_SPEED).
    Кубика e = a·x² + b·x³ с e(1)=1, e'(0)=0, e'(1)=DRAW_END_SPEED."""
    x = _c(x)
    a = 3 - DRAW_END_SPEED
    return a * x * x + (1 - a) * x ** 3


def smootherstep(x):
    x = _c(x)
    return x * x * x * (x * (6 * x - 15) + 10)


def f(v):
    """numpy 0-d → float."""
    return float(v)


def window(T, a, b, fade_in, fade_out):
    """Огибающая: плавно 0→1 за fade_in после a, 1→0 за fade_out до b."""
    return f(ease_in_out_sine((T - a) / fade_in)) * (1 - f(ease_in_out_sine((T - (b - fade_out)) / fade_out)))


class Curl:
    """Псевдо curl-noise: поле скоростей без дивергенции из суммы волн.
    v = (∂ψ/∂y, −∂ψ/∂x), ψ = Σ a·sin(k·p + ωt + φ). Быстро и векторизуемо."""

    def __init__(self, scale_px, rng, n=4):
        self.w = []
        for i in range(n):
            ang = rng.uniform(0, TAU)
            k = TAU / (scale_px * rng.uniform(0.7, 1.5))
            self.w.append((k * math.cos(ang), k * math.sin(ang),
                           rng.uniform(0.25, 0.6) * (1 if i % 2 else -1),
                           rng.uniform(0, TAU), 1.0 / n))

    def __call__(self, x, y, t):
        vx = np.zeros_like(x)
        vy = np.zeros_like(y)
        for kx, ky, om, ph, a in self.w:
            c = np.cos(kx * x + ky * y + om * t + ph) * a
            kk = math.hypot(kx, ky)
            vx += c * ky / kk
            vy -= c * kx / kk
        return vx, vy


class GlyphFont:
    def __init__(self, names, size):
        size = max(4, int(size))
        self.main = pygame.font.Font(pygame.font.match_font(names), size)
        sym = pygame.font.match_font(SYMBOL_FONTS)
        self.fb = pygame.font.Font(sym, size) if sym else self.main

    @staticmethod
    def _has(font, ch):
        m = font.metrics(ch)
        return bool(m) and m[0] is not None

    def render(self, text):
        """Белый сглаженный текст на чёрном (RGB, для аддитивного смешивания)."""
        runs = []
        for ch in text:
            font = self.main if (ch == " " or self._has(self.main, ch)) else self.fb
            if runs and runs[-1][0] is font:
                runs[-1][1] += ch
            else:
                runs.append([font, ch])
        surfs = [(fn, fn.render(s, True, (255, 255, 255))) for fn, s in runs]
        asc = max(fn.get_ascent() for fn, _ in surfs)
        h = max(asc - fn.get_ascent() + s.get_height() for fn, s in surfs)
        w = sum(s.get_width() for _, s in surfs)
        out = pygame.Surface((max(1, w), max(1, h)))
        x = 0
        for fn, s in surfs:
            out.blit(s, (x, asc - fn.get_ascent()))
            x += s.get_width()
        return out


NC = 10
NB = 16
NP = 4


def text_masks(text, px):
    """Маски текста для 4 субпиксельных фаз: рисуем в 4× и уменьшаем (суперсэмплинг)."""
    ss = 4
    img = GlyphFont(PARTICLE_FONTS, round(px * ss)).render(text)
    w, h = img.get_size()
    pad = ss * 2
    cw = -(-(w + 2 * pad) // ss) * ss
    ch = -(-(h + 2 * pad) // ss) * ss
    out = []
    for py in range(2):
        for pxp in range(2):
            cv = pygame.Surface((cw, ch))
            cv.blit(img, (pad + pxp * ss // 2, pad + py * ss // 2))
            out.append(pygame.transform.smoothscale(cv, (cw // ss, ch // ss)))
    return out


def dot_masks(sigma):
    """Мягкая светящаяся точка (гаусс + яркое ядро) для 4 субпиксельных фаз."""
    r = int(math.ceil(sigma * 3.2)) + 2
    n = 2 * r + 2
    ys, xs = np.mgrid[0:n, 0:n].astype(float)
    out = []
    for py in range(2):
        for pxp in range(2):
            d2 = (xs - r - pxp * 0.5) ** 2 + (ys - r - py * 0.5) ** 2
            v = 0.7 * np.exp(-d2 / (2 * sigma ** 2)) + 0.45 * np.exp(-d2 / (2 * (sigma * 0.42) ** 2))
            a = (np.clip(v, 0, 1) * 255).astype(np.uint8).T
            out.append(pygame.surfarray.make_surface(np.repeat(a[:, :, None], 3, axis=2)))
    return out


def colorize_table(variants, ramps, conv):
    """variants: [variant][size][phase] → плоский список раскрашенных спрайтов."""
    table = []
    for sizes in variants:
        for ramp in ramps:
            for masks in sizes:
                for col in ramp:
                    for b in range(1, NB + 1):
                        k = (b / NB) ** 1.15
                        rgb = tuple(min(255, int(c * k + 0.5)) for c in col)
                        for m in masks:
                            s = m.copy()
                            s.fill(rgb, special_flags=MULT)
                            table.append(conv(s))
    return table


class Sparks:
    FIELDS = ("x", "y", "vx", "vy", "age", "life", "alpha", "heat", "ph", "buoy")

    def __init__(self, cap):
        self.cap = cap
        for name in self.FIELDS:
            setattr(self, name, np.zeros(cap))
        self.size = np.zeros(cap, int)
        self.ramp = np.zeros(cap, int)
        self.alive = np.zeros(cap, bool)

    def clear(self):
        self.alive[:] = False

    def spawn(self, x, y, vx, vy, life, alpha, size, ramp, heat=1.0, buoy=40.0, rng=None):
        x = np.atleast_1d(x)
        free = np.flatnonzero(~self.alive)[: len(x)]
        n = len(free)
        if n == 0:
            return

        def sl(v):
            v = np.asarray(v)
            return v[:n] if v.ndim else np.full(n, v)
        self.x[free], self.y[free] = sl(x), sl(y)
        self.vx[free], self.vy[free] = sl(vx), sl(vy)
        self.life[free], self.alpha[free] = sl(life), sl(alpha)
        self.size[free], self.ramp[free] = sl(size), sl(ramp)
        self.heat[free], self.buoy[free] = sl(heat), sl(buoy)
        self.ph[free] = rng.uniform(0, TAU, n)
        self.age[free] = 0
        self.alive[free] = True

    def update(self, dt, t, curl, curl_amp, drag=0.55):
        a = self.alive
        if not a.any():
            return
        cx, cy = curl(self.x[a], self.y[a], t)
        self.vx[a] += cx * curl_amp * dt
        self.vy[a] += (cy * curl_amp - self.buoy[a]) * dt
        k = drag ** dt
        self.vx[a] *= k
        self.vy[a] *= k
        self.x[a] += self.vx[a] * dt
        self.y[a] += self.vy[a] * dt
        self.age[a] += dt
        self.alive &= self.age < self.life


class Love:
    def __init__(self, W, H, live=True):
        self.W, self.H = W, H
        self.conv = (lambda s: s.convert()) if live else (lambda s: s)
        self.rng = np.random.default_rng(SEED)
        self._build_heart()
        self._build_sprites()
        self._build_particles()
        self._build_title()
        self._build_post()
        self.reset()

    def _build_heart(self):
        W, H = self.W, self.H
        t = np.linspace(0, TAU, 2400, endpoint=False)
        x = 16 * np.sin(t) ** 3
        y = -(13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t))
        bw, bh = x.max() - x.min(), y.max() - y.min()
        S = min(HEART_HEIGHT * H / bh, HEART_MAX_WIDTH * W / bw)
        self.S = S
        self.u = (S * bh) / 650.0
        xs, ys = x * S, y * S
        cross = xs * np.roll(ys, -1) - np.roll(xs, -1) * ys
        A = cross.sum() / 2
        gx = ((xs + np.roll(xs, -1)) * cross).sum() / (6 * A)
        gy = ((ys + np.roll(ys, -1)) * cross).sum() / (6 * A)
        bx = xs - gx
        by = ys - gy
        self.cx = W / 2 - ((xs.min() + xs.max()) / 2 - gx)
        self.cy = H / 2 - ((ys.min() + ys.max()) / 2 - gy) + HEART_Y_SHIFT * H
        self.bx, self.by = bx, by
        seg = np.hypot(np.diff(bx, append=bx[0]), np.diff(by, append=by[0]))
        self.bs = np.concatenate([[0], np.cumsum(seg)[:-1]]) / seg.sum()
        self.half_w = (xs.max() - xs.min()) / 2
        self.half_h = (ys.max() - ys.min()) / 2
        self.top_y = by.min()
        self.bot_y = by.max()
        ang = np.arctan2(by, bx)
        rad = np.hypot(bx, by)
        o = np.argsort(ang)
        self.r_ang, self.r_val = ang[o], rad[o]

    def boundary_at(self, s):
        s = np.mod(s, 1.0)
        return (np.interp(s, self.bs, self.bx, period=1.0),
                np.interp(s, self.bs, self.by, period=1.0))

    def radius_at(self, ang):
        return np.interp(ang, self.r_ang, self.r_val, period=TAU)

    def _build_sprites(self):
        u = self.u
        violet = make_ramp([(0, C_INDIGO), (0.38, C_VIOLET), (0.62, C_BRIGHT), (0.84, C_LIGHT), (1, C_CORE)], NC)
        accent = make_ramp([(0, C_INDIGO), (0.38, C_VIOLET), (0.68, C_ACCENT), (1, C_CORE)], NC)
        self.ramps = [violet, accent]
        NR = len(self.ramps)

        sizes = [px * u for px in PARTICLE_FONT_PX]
        variants = [[text_masks(PARTICLE_TEXT, p) for p in sizes],
                    [text_masks(PARTICLE_ALT_TEXT, p * 1.05) for p in sizes]]
        self.txt_table = colorize_table(variants, self.ramps, self.conv)
        self.txt_half = np.array([[(m[0].get_width() / 2, m[0].get_height() / 2) for m in v] for v in variants])
        self.NS_T = len(sizes)
        self.NR = NR

        dsig = [0.75 * u, 1.15 * u, 1.7 * u, 2.6 * u]
        dvariants = [[dot_masks(s) for s in dsig]]
        self.dot_table = colorize_table(dvariants, self.ramps, self.conv)
        self.dot_half = np.array([m[0].get_width() / 2 for m in dvariants[0]])
        self.NS_D = len(dsig)

        r = int(70 * u)
        n = 2 * r + 1
        ys, xs = np.mgrid[0:n, 0:n].astype(float)
        d2 = (xs - r) ** 2 + (ys - r) ** 2
        core = np.exp(-d2 / (2 * (2.4 * u) ** 2))
        halo = np.exp(-d2 / (2 * (11 * u) ** 2))
        wide = np.exp(-d2 / (2 * (30 * u) ** 2))
        cc, cb, cv = (np.array(hex2rgb(c), float) for c in (C_CORE, C_BRIGHT, C_VIOLET))
        img = core[..., None] * cc + halo[..., None] * cb * 0.55 + wide[..., None] * cv * 0.16
        base = pygame.surfarray.make_surface(np.clip(img, 0, 255).astype(np.uint8).transpose(1, 0, 2))
        self.head = []
        for b in range(1, NB + 1):
            s = base.copy()
            k = int(255 * b / NB)
            s.fill((k, k, k), special_flags=MULT)
            self.head.append(self.conv(s))
        self.head_r = r
        r = int(170 * u)
        n = 2 * r + 1
        ys, xs = np.mgrid[0:n, 0:n].astype(float)
        d2 = (xs - r) ** 2 + (ys - r) ** 2
        img = (np.exp(-d2 / (2 * (5 * u) ** 2))[..., None] * cc
               + np.exp(-d2 / (2 * (22 * u) ** 2))[..., None] * cb * 0.7
               + np.exp(-d2 / (2 * (70 * u) ** 2))[..., None] * cv * 0.28)
        base = pygame.surfarray.make_surface(np.clip(img, 0, 255).astype(np.uint8).transpose(1, 0, 2))
        self.flash = []
        for b in range(1, NB + 1):
            s = base.copy()
            k = int(255 * b / NB)
            s.fill((k, k, k), special_flags=MULT)
            self.flash.append(self.conv(s))
        self.flash_r = r

    def _build_particles(self):
        rng, u = self.rng, self.u
        n_o, n_f = N_OUTLINE, N_FILL
        N = n_o + n_f
        P = {}
        s_o = np.sort(rng.uniform(0, 1, n_o))
        ox, oy = self.boundary_at(s_o)
        inset = rng.choice([1.0, 0.975, 0.95, 0.925], n_o, p=[0.42, 0.28, 0.18, 0.12])
        ox = ox * inset + rng.normal(0, 1.3 * u, n_o)
        oy = oy * inset + rng.normal(0, 1.3 * u, n_o)
        fx, fy = [], []
        while sum(len(a) for a in fx) < n_f:
            cx = rng.uniform(-self.half_w, self.half_w, n_f)
            cy = rng.uniform(self.top_y, self.bot_y, n_f)
            ok = np.hypot(cx, cy) < self.radius_at(np.arctan2(cy, cx)) * 0.93
            fx.append(cx[ok])
            fy.append(cy[ok])
        fx = np.concatenate(fx)[:n_f]
        fy = np.concatenate(fy)[:n_f]

        hx = np.concatenate([ox, fx])
        hy = np.concatenate([oy, fy])
        r = np.clip(np.hypot(hx, hy) / self.radius_at(np.arctan2(hy, hx)), 0, 1)
        kind = np.concatenate([np.zeros(n_o, int), np.ones(n_f, int)])

        size = rng.choice(len(PARTICLE_FONT_PX), N, p=PARTICLE_SIZE_WEIGHTS)
        size[:n_o] = rng.choice(3, n_o, p=[0.45, 0.35, 0.20])
        dpt = size / (len(PARTICLE_FONT_PX) - 1)
        zsign = np.where(dpt > 0.45, -1.0, 1.0) * rng.uniform(0.35, 1.0, N)
        hz = zsign * np.sqrt(np.clip(1 - r ** 2, 0, 1)) * DEPTH * self.half_w
        hz[kind == 0] *= 0.25

        xs = np.linspace(0, 1, 2048)
        tb = np.empty(N)
        d_o = np.minimum(s_o, 1 - s_o) * 2
        tb[:n_o] = T_DRAW[0] + (T_DRAW[1] - T_DRAW[0]) * np.interp(d_o, ease_brush(xs), xs)
        layer = np.floor((1 - r[n_o:]) * FILL_LAYERS) / FILL_LAYERS
        fill0 = T_DRAW[1] + T_MEET_WAVE
        span = T_FILL[1] - fill0 - 0.8
        tb[n_o:] = fill0 + span * (layer + rng.uniform(0, 0.55 / FILL_LAYERS, n_f))

        ang = rng.uniform(0, TAU, N)
        burst = rng.uniform(4, 16, N) * u
        b0x = np.cos(ang) * burst
        b0y = np.sin(ang) * burst
        b0x[n_o:] = hx[n_o:] * 0.12
        b0y[n_o:] = hy[n_o:] * 0.12

        alpha = np.where(kind == 0, rng.uniform(0.50, 0.90, N),
                         rng.uniform(0.09, 0.26, N) * (0.85 + 0.45 * (1 - r)))
        hero = (kind == 1) & (rng.uniform(0, 1, N) < 0.07)
        alpha[hero] = rng.uniform(0.55, 0.85, hero.sum())
        alpha *= 0.75 + 0.4 * dpt
        base_c = np.where(kind == 0, rng.uniform(4.6, 6.8, N), 2.6 + 3.6 * dpt + rng.uniform(-0.5, 0.8, N))
        variant = (rng.uniform(0, 1, N) < PARTICLE_ALT_SHARE).astype(int)
        alpha[variant == 1] *= 0.55
        ramp = (rng.uniform(0, 1, N) < 0.07).astype(int)

        yn = (hy - self.top_y) / (self.bot_y - self.top_y)
        edge = 0.5 + 0.25 * np.sin(hx / (60 * u) + 1.3) + 0.25 * np.sin(hx / (23 * u) - hy / (31 * u))
        td = T_DISSOLVE[0] + (T_DISSOLVE[1] - T_DISSOLVE[0] - 0.4) * _c(0.72 * yn + 0.28 * edge)

        P["d"] = np.concatenate([d_o, np.ones(n_f)])
        P.update(hx=hx, hy=hy, hz=hz, r=r, kind=kind, size=size, dpt=dpt, tb=tb, b0x=b0x, b0y=b0y,
                 alpha=alpha, base_c=base_c, variant=variant, ramp=ramp, td=td,
                 tw_w=rng.uniform(1.2, 3.4, N), tw_p=rng.uniform(0, TAU, N),
                 glint=(rng.uniform(0, 1, N) < GLINT_SHARE).astype(float),
                 spark=rng.uniform(0, 1, N) < 0.5,
                 gl_w=rng.uniform(0.35, 0.8, N), gl_p=rng.uniform(0, TAU, N))
        self.P = P
        self.N = N
        self.curl = Curl(260 * u, rng)
        self.key_base = ((variant * self.NR + ramp) * self.NS_T + size) * NC
        self.half_x = self.txt_half[variant, size, 0]
        self.half_y = self.txt_half[variant, size, 1]

        nd = N_DUST
        self.dust = dict(
            x=rng.uniform(-1.25, 1.25, nd) * self.half_w * 1.1,
            y=rng.uniform(-1.3, 1.3, nd) * self.half_h * 1.1,
            v=rng.uniform(5, 16, nd) * u, a=rng.uniform(0.10, 0.34, nd),
            s=rng.choice(2, nd, p=[0.7, 0.3]), p=rng.uniform(0, TAU, nd), w=rng.uniform(0.8, 2.2, nd),
            ramp=(rng.uniform(0, 1, nd) < 0.2).astype(int))
        self.sparks = Sparks(9000)
        self.trail_sparks = Sparks(3000)

    def _build_title(self):
        target_w = self.half_w * 2 * TITLE_WIDTH
        probe = GlyphFont(TITLE_FONTS, 100).main
        fs = int(100 * target_w / max(1, probe.size(TITLE_TEXT)[0]))
        gf = GlyphFont(TITLE_FONTS, fs)
        track = 0.035 * fs
        letters = [gf.render(ch) for ch in TITLE_TEXT]
        w = int(sum(s.get_width() for s in letters) + track * (len(letters) - 1))
        h = max(s.get_height() for s in letters)
        pad = int(0.35 * h)
        W2, H2 = w + 2 * pad, h + 2 * pad
        grad = np.zeros((W2, H2, 3))
        yy = np.linspace(0, 1, H2)
        for k, comp in enumerate(zip(hex2rgb(C_CORE), hex2rgb(C_LIGHT), hex2rgb(C_BRIGHT))):
            grad[:, :, k] = np.interp(yy, [0.32, 0.62, 0.95], comp)[None, :]
        grad_s = pygame.surfarray.make_surface(grad.astype(np.uint8))
        glow_col = hex2rgb(C_VIOLET)
        self.letters = []
        x = pad
        word_mask = pygame.Surface((W2, H2))
        for s in letters:
            m = pygame.Surface((W2, H2))
            m.blit(s, (x, pad))
            word_mask.blit(s, (x, pad), special_flags=ADD)
            col = m.copy()
            col.blit(grad_s, (0, 0), special_flags=MULT)
            g = pygame.transform.box_blur(pygame.transform.box_blur(m, max(2, int(0.06 * fs))), max(2, int(0.06 * fs)))
            g.fill(glow_col, special_flags=MULT)
            r = g.get_bounding_rect().union(m.get_bounding_rect())
            self.letters.append((self.conv(col.subsurface(r).copy()), self.conv(g.subsurface(r).copy()), r.x, r.y))
            x += s.get_width() + track
        full = pygame.Surface((W2, H2))
        for col_c, g_c, ox, oy in self.letters:
            g2 = g_c.copy()
            g2.fill((int(255 * 0.8),) * 3, special_flags=MULT)
            full.blit(g2, (ox, oy), special_flags=ADD)
            c2 = col_c.copy()
            c2.fill((int(255 * 0.82),) * 3, special_flags=MULT)
            full.blit(c2, (ox, oy), special_flags=ADD)
        fr = full.get_bounding_rect()
        self.title_full = (self.conv(full.subsurface(fr).copy()), fr.x, fr.y)
        wr = word_mask.get_bounding_rect()
        self.word_rect = wr
        self.word_mask = self.conv(word_mask.subsurface(wr).copy())
        sh = pygame.transform.box_blur(pygame.transform.box_blur(word_mask, int(0.12 * fs)), int(0.12 * fs))
        sr = sh.get_bounding_rect()
        self.word_shadow = self.conv(sh.subsurface(sr).copy())
        self.shadow_off = (sr.x, sr.y)
        bw = int(0.9 * h)
        xs, ys = np.mgrid[0:bw, 0:H2].astype(float)
        v = np.exp(-((xs - bw / 2 + (ys - H2 / 2) * 0.35) / (0.16 * bw)) ** 2)
        self.band = pygame.surfarray.make_surface(np.repeat((v * 255).astype(np.uint8)[:, :, None], 3, axis=2))
        self.band_w = bw
        self.word_size = (W2, H2)
        self.word_box = (w, h)
        self.title_pos = (self.cx - W2 / 2, self.cy - H2 / 2 - 0.04 * self.half_h)
        arr = pygame.surfarray.pixels_red(word_mask)
        px, py = np.nonzero(arr > 140)
        del arr
        sel = self.rng.choice(len(px), min(700, len(px)), replace=False)
        self.title_pts = (px[sel] + self.title_pos[0], py[sel] + self.title_pos[1])
        self.title_fs = fs

    def _build_post(self):
        W, H = self.W, self.H
        self.bw, self.bh = max(8, W // 4), max(8, H // 4)
        self.us = min(W, H) / 1080.0
        xx = (np.arange(W) - W / 2) / (W / 2)
        yy = (np.arange(H) - H / 2) / (H / 2)
        asp = W / H
        d = np.sqrt((xx[:, None] * (asp if asp > 1 else 1)) ** 2 + (yy[None, :] * (1 / asp if asp < 1 else 1)) ** 2)
        d = d / d.max() * 1.25
        v = 1 - VIGNETTE * smootherstep((d - 0.38) / 0.9)
        e = CA_PX * self.us
        self.ca_ex = max(1, int(round(e * W / max(W, H))))
        self.ca_ey = max(1, int(round(e * H / max(W, H))))
        m = np.clip(d / 1.25, 0, 1) ** 2
        keep = np.stack([1 - m, np.ones_like(m), np.ones_like(m)], axis=2)
        self.ca_keep = self.conv(pygame.surfarray.make_surface((keep * 255 + 0.5).astype(np.uint8)))
        mpad = np.pad(m, ((self.ca_ex, self.ca_ex), (self.ca_ey, self.ca_ey)), mode="edge")
        take = np.zeros(mpad.shape + (3,), np.float32)
        take[:, :, 0] = mpad
        self.ca_take = self.conv(pygame.surfarray.make_surface((take * 255 + 0.5).astype(np.uint8)))
        del keep, take, mpad, m, d
        bg = np.array(hex2rgb(BG_COLOR), np.float32)
        v = v.astype(np.float32)
        self.plates = []
        for _ in range(4):
            n = self.rng.standard_normal((W, H), dtype=np.float32) * GRAIN
            img = np.clip((bg[None, None, :] + n[:, :, None]) * v[:, :, None] + 0.5, 0, 255).astype(np.uint8)
            self.plates.append(self.conv(pygame.surfarray.make_surface(img)))
            del n, img
        u = self.u
        x0 = self.cx - self.half_w * 1.15 - 70 * u
        x1 = self.cx + self.half_w * 1.15 + 70 * u
        y0 = self.cy + self.top_y * 1.15 - 70 * u
        y1 = self.cy + self.bot_y * 1.15 + 70 * u
        self.heart_rect = pygame.Rect(int(x0), int(y0), int(x1 - x0), int(y1 - y0))
        self.bloom_margin = int(0.35 * self.half_w + 30 * u)
        bw, bh = self.bw, self.bh
        sp = pygame.Surface((bw, bh))
        k = bw / W
        pts = [(self.cx * k + x * k * 1.05, self.cy * k + y * k * 1.05) for x, y in zip(self.bx[::8], self.by[::8])]
        pygame.draw.polygon(sp, (255, 255, 255), pts)
        rr = max(2, int(0.16 * self.half_w * k))
        for _ in range(3):
            sp = pygame.transform.box_blur(sp, rr)
        sp.fill(hex2rgb(C_VIOLET), special_flags=MULT)
        self.spot = sp
        self.ca_on = CA_PX > 0
        self.trail = pygame.Surface((W, H))
        self.trail = self.conv(self.trail)

    def reset(self):
        self.T = 0.0
        self.trail_rect = None
        self.sparks.clear()
        self.trail_sparks.clear()
        self.trail.fill((0, 0, 0))
        self.dissolved = np.zeros(self.N, bool)
        self.title_burst = False
        self.spark_acc = 0.0
        self.comet_acc = 0.0
        self.prev_heads = None
        self.met = False

    @staticmethod
    def _thump(x):
        a = BEAT_ATTACK
        x = np.maximum(x, 0)
        return (x / a) * np.exp(1 - x / a)

    def beat(self, t):
        per = 60.0 / BPM
        ph = np.mod(t, per)
        return self._thump(ph) + BEAT_SECOND_AMP * self._thump(ph - BEAT_SECOND_DELAY)

    def pulse_env(self, T):
        return f(ease_in_out_sine((T - T_PULSE_IN[0]) / (T_PULSE_IN[1] - T_PULSE_IN[0]))) * \
            (1 - f(ease_in_out_cubic((T - T_DISSOLVE[0]) / 1.2)))

    def head_pos(self, T):
        """Позиции голов комет относительно центра сердца.
        До T_DRAW[0] — одна точка поднимается снизу во впадину; потом две зеркальные кисти."""
        cusp = self.boundary_at(0.0)
        cusp = (float(cusp[0]), float(cusp[1]))
        if T < T_DRAW[0]:
            p = f(smootherstep((T - T_COMET_IN[0]) / (T_DRAW[0] - T_COMET_IN[0])))
            hh = self.half_h
            y = (1.25 * hh) + (cusp[1] - 1.25 * hh) * p
            x = 0.06 * self.half_w * math.sin(math.pi * p) * (1 - p)
            return [(x, y)]
        e = f(ease_brush((T - T_DRAW[0]) / (T_DRAW[1] - T_DRAW[0]))) * 0.5
        xr, yr = self.boundary_at(e)
        xl, yl = self.boundary_at(1.0 - e)
        return [(float(xr), float(yr)), (float(xl), float(yl))]

    def head_bright(self, T):
        return f(ease_out_expo((T - T_COMET_IN[0]) / 0.9)) * (1 - f(ease_in_out_cubic((T - T_DRAW[1]) / 0.22)))

    def meet_flash(self, T):
        """Вспышка в момент встречи: мгновенная атака, экспоненциальный спад."""
        x = T - T_DRAW[1]
        if x < -0.05:
            return 0.0
        return f(ease_out_cubic((x + 0.05) / 0.07)) * math.exp(-max(0.0, x) / 0.22)

    def meet_wave(self, T):
        """Фронт волны света: путь d от 1 (низ) до 0 (впадина); None — волны нет."""
        x = (T - T_DRAW[1]) / T_MEET_WAVE
        if x < 0 or x > 1.25:
            return None
        return 1.0 - f(ease_in_out_sine(x))

    def render(self, frame, T, dt):
        self.T = T
        u, rng = self.u, self.rng
        cx, cy = self.cx, self.cy
        P = self.P

        fade = int(255 * TRAIL_FADE ** (dt * 60) + 0.5)
        if self.trail_rect is not None:
            self.trail.fill((fade, fade, fade), rect=self.trail_rect, special_flags=MULT)
            self.trail.fill((1, 1, 1), rect=self.trail_rect, special_flags=SUB)

        hb = self.head_bright(T)
        heads = [(cx + x, cy + y) for x, y in self.head_pos(T)]
        if hb > 0.003:
            prev = self.prev_heads
            if prev is not None and len(prev) != len(heads):
                prev = [prev[0]] * len(heads)
            for i, hpos in enumerate(heads):
                if prev is not None:
                    px, py = prev[i]
                    d = math.hypot(hpos[0] - px, hpos[1] - py)
                    n = max(1, int(d / (1.2 * u)))
                    tt = np.linspace(1.0 / n, 1.0, n)
                    self._draw_dots(self.trail, px + (hpos[0] - px) * tt, py + (hpos[1] - py) * tt,
                                    np.full(n, 2), np.zeros(n, int), np.full(n, 7.0), np.full(n, 0.55 * hb))
            if T > T_DRAW[0] - 0.4:
                self.comet_acc += 55 * dt
                k = int(self.comet_acc)
                self.comet_acc -= k
                for hpos in heads:
                    if k:
                        a = rng.uniform(0, TAU, k)
                        sp = rng.uniform(10, 45, k) * u
                        self.trail_sparks.spawn(np.full(k, hpos[0]), np.full(k, hpos[1]), np.cos(a) * sp,
                                                np.sin(a) * sp, rng.uniform(0.5, 1.1, k),
                                                rng.uniform(0.3, 0.7, k) * hb, rng.choice(2, k),
                                                (rng.uniform(0, 1, k) < 0.2).astype(int),
                                                heat=0.8, buoy=8 * u, rng=rng)
        self.prev_heads = heads if hb > 0.003 else None

        bx0, by0 = (float(v) for v in self.boundary_at(0.5))
        bottom = (cx + bx0, cy + by0)
        if T >= T_DRAW[1] and not self.met:
            self.met = True
            k = 160
            a = rng.uniform(0, TAU, k)
            sp = rng.uniform(40, 220, k) * u
            self.sparks.spawn(np.full(k, bottom[0]), np.full(k, bottom[1]), np.cos(a) * sp,
                              np.sin(a) * sp - 40 * u, rng.uniform(0.5, 1.3, k), rng.uniform(0.5, 1.0, k),
                              rng.choice(3, k, p=[0.5, 0.35, 0.15]), (rng.uniform(0, 1, k) < 0.25).astype(int),
                              heat=1.0, buoy=30 * u, rng=rng)
        w = self.meet_wave(T)
        if w is not None:
            fade_w = 1 - f(ease_in_cubic((T - T_DRAW[1]) / (T_MEET_WAVE * 1.25)))
            for s_ in (w * 0.5, 1 - w * 0.5):
                wx, wy = self.boundary_at(s_)
                self._draw_dots(self.trail, np.array([cx + float(wx)]), np.array([cy + float(wy)]),
                                np.array([3]), np.array([0]), np.array([8.0]), np.array([0.6 * fade_w]))

        env_sp = window(T, T_SPARKS[0], T_SPARKS[1], 1.0, 0.8)
        if env_sp > 0:
            self.spark_acc += 120 * env_sp * dt
            k = int(self.spark_acc)
            self.spark_acc -= k
            if k:
                s = rng.uniform(0, 1, k)
                bx, by = self.boundary_at(s)
                nx, ny = bx / np.hypot(bx, by), by / np.hypot(bx, by)
                o = rng.uniform(-4, 10, k) * u
                self.sparks.spawn(cx + bx + nx * o, cy + by + ny * o,
                                  nx * rng.uniform(5, 25, k) * u + rng.normal(0, 8, k) * u,
                                  -rng.uniform(30, 95, k) * u, rng.uniform(1.3, 2.6, k),
                                  rng.uniform(0.35, 0.85, k), rng.choice(3, k, p=[0.5, 0.35, 0.15]),
                                  (rng.uniform(0, 1, k) < 0.25).astype(int), heat=0.7, buoy=22 * u, rng=rng)

        if T >= T_TITLE_OUT[0] + 0.15 and not self.title_burst:
            self.title_burst = True
            tx, ty = self.title_pts
            k = len(tx)
            self.sparks.spawn(tx.astype(float), ty.astype(float), rng.normal(0, 18, k) * u,
                              -rng.uniform(20, 90, k) * u, rng.uniform(1.0, 2.2, k), rng.uniform(0.4, 0.9, k),
                              rng.choice(3, k, p=[0.55, 0.35, 0.1]), (rng.uniform(0, 1, k) < 0.3).astype(int),
                              heat=1.0, buoy=40 * u, rng=rng)

        sx, sy, key, vis = self._heart_particles(T)
        newly = (T >= P["td"]) & ~self.dissolved & (P["tb"] < T)
        if newly.any():
            idx = np.flatnonzero(newly)
            self.dissolved[idx] = True
            idx = idx[P["spark"][idx]]
            k = len(idx)
            px = sx[idx] + self.half_x[idx]
            py = sy[idx] + self.half_y[idx]
            self.sparks.spawn(px, py, rng.normal(0, 10, k) * u + (px - cx) * 0.08,
                              -rng.uniform(15, 60, k) * u, rng.uniform(1.2, 2.4, k), rng.uniform(0.2, 0.5, k),
                              np.minimum(P["size"][idx] // 2, 2), P["ramp"][idx], heat=1.0, buoy=75 * u, rng=rng)

        self.sparks.update(dt, T, self.curl, 60 * u)
        self.trail_sparks.update(dt, T, self.curl, 30 * u, drag=0.2)
        self._draw_sparks(self.trail, self.trail_sparks, 0.8)
        self._draw_sparks(self.trail, self.sparks, 0.85)

        xs_, ys_ = [], []
        for pool in (self.sparks, self.trail_sparks):
            al = pool.alive
            if al.any():
                xs_ += [pool.x[al].min(), pool.x[al].max()]
                ys_ += [pool.y[al].min(), pool.y[al].max()]
        if hb > 0.003:
            for hx_, hy_ in heads:
                xs_.append(hx_)
                ys_.append(hy_)
        if w is not None:
            xs_ += [cx - self.half_w, cx + self.half_w]
            ys_ += [cy + self.top_y, cy + self.bot_y]
        if xs_:
            mg = 30 * u
            r = pygame.Rect(int(min(xs_) - mg), int(min(ys_) - mg),
                            int(max(xs_) - min(xs_) + 2 * mg), int(max(ys_) - min(ys_) + 2 * mg))
            r = r.clip(pygame.Rect(0, 0, self.W, self.H))
            if r.w > 0 and r.h > 0:
                self.trail_rect = r if self.trail_rect is None else self.trail_rect.union(r)

        frame.blit(self.plates[int(rng.integers(0, len(self.plates)))], (0, 0))
        if self.trail_rect is not None:
            frame.blit(self.trail, self.trail_rect.topleft, self.trail_rect, special_flags=ADD)
        tbl = self.txt_table
        seq = [(tbl[k], (x, y)) for k, x, y in zip(key[vis].tolist(), sx[vis].astype(int).tolist(),
                                                   sy[vis].astype(int).tolist())]
        frame.fblits(seq, ADD)
        self._draw_dust(frame, T)
        if hb > 0.003:
            lvl = min(NB - 1, int(hb * NB))
            r = self.head_r
            for hpos in heads:
                frame.blit(self.head[lvl], (int(hpos[0] - r), int(hpos[1] - r)), special_flags=ADD)
        fl = self.meet_flash(T)
        if fl > 0.01:
            lvl = min(NB - 1, int(fl * NB))
            r = self.flash_r
            frame.blit(self.flash[lvl], (int(bottom[0] - r), int(bottom[1] - r)), special_flags=ADD)
        self._carve_title(frame, T)
        self._post(frame, T)

    def _heart_particles(self, T):
        P, u = self.P, self.u
        age = T - P["tb"]
        born = age >= 0
        env_p = self.pulse_env(T)
        beat = self.beat(T - P["r"] * PULSE_RIPPLE)
        breathe = BREATH_SCALE * math.sin(TAU * T / BREATH_PERIOD) * f(ease_in_out_sine((T - T_FILL[0]) / 2))
        scale = 1 + breathe + PULSE_SCALE * env_p * beat
        sway = SWAY_ANGLE * math.sin(TAU * (T - T_FILL[0]) / SWAY_PERIOD) * f(ease_in_out_sine((T - T_FILL[0]) / 3))
        ca, sa = math.cos(sway), math.sin(sway)
        x3 = P["hx"] * ca + P["hz"] * sa
        z3 = -P["hx"] * sa + P["hz"] * ca
        Fp = 3.2 * self.half_w
        persp = Fp / (Fp + z3)
        x = x3 * persp * scale
        y = P["hy"] * persp * scale
        dx, dy = self.curl(P["hx"], P["hy"], T * 0.6)
        x += dx * DRIFT_PX * u
        y += dy * DRIFT_PX * u
        k = 1 - ease_out_expo(np.where(P["kind"] == 0, age / 1.1, age / 1.0))
        x += P["b0x"] * k
        y += P["b0y"] * k
        d = (T - P["td"]) / 0.5
        lift = ease_in_cubic(d) * 28 * u
        y -= lift
        fade = 1 - ease_in_out_cubic(d)

        app = ease_out_expo(np.where(P["kind"] == 0, age / 0.45, age / 0.8))
        heat = np.where(P["kind"] == 0, np.exp(-np.maximum(age, 0) / 0.55), 0.55 * np.exp(-np.maximum(age, 0) / 0.45))
        tw = 1 + TWINKLE * np.sin(P["tw_w"] * T + P["tw_p"])
        gl = P["glint"] * np.maximum(0, np.sin(P["gl_w"] * T + P["gl_p"])) ** 40
        heat = heat + gl * 0.9 + np.where(d > 0, np.exp(-np.maximum(d, 0) * 5) * 0.8, 0)
        w = self.meet_wave(T)
        if w is not None:
            wave = np.exp(-((P["d"] - w) / 0.07) ** 2) * (P["kind"] == 0)
            wave *= 1 - f(ease_in_cubic((T - T_DRAW[1]) / (T_MEET_WAVE * 1.25)))
            heat = heat + wave
            gl = gl + wave * 1.2
        b = P["alpha"] * app * tw * fade * (1 + 0.6 * gl) * (1 + 0.22 * env_p * beat) * persp ** 2
        tr = self.title_reveal(T)
        if tr > 0:
            W2, H2 = self.word_box
            ex = (x / (W2 * 0.62)) ** 2 + ((y + 0.04 * self.half_h) / (H2 * 0.95)) ** 2
            b = b * (1 - 0.6 * tr * np.exp(-ex))

        bi = np.clip(np.rint(b * NB), 0, NB).astype(int)
        ci = np.clip(np.rint(P["base_c"] + (NC - 1 - P["base_c"]) * np.clip(heat, 0, 1)), 0, NC - 1).astype(int)
        sx = self.cx + x - self.half_x
        sy = self.cy + y - self.half_y
        fx, fy = np.floor(sx), np.floor(sy)
        ph = ((sy - fy) >= 0.5).astype(int) * 2 + ((sx - fx) >= 0.5).astype(int)
        key = ((self.key_base + ci) * NB + (bi - 1)) * NP + ph
        vis = born & (bi >= 1) & (fx > -60) & (fx < self.W) & (fy > -30) & (fy < self.H)
        return fx, fy, key, vis

    def _draw_dots(self, surf, x, y, size, ramp, col, bright):
        bi = np.clip(np.rint(bright * NB), 0, NB).astype(int)
        ci = np.clip(np.rint(col), 0, NC - 1).astype(int)
        half = self.dot_half[size]
        sx, sy = x - half, y - half
        fx, fy = np.floor(sx), np.floor(sy)
        ph = ((sy - fy) >= 0.5).astype(int) * 2 + ((sx - fx) >= 0.5).astype(int)
        key = ((((ramp * self.NS_D + size) * NC + ci) * NB + (bi - 1)) * NP) + ph
        vis = (bi >= 1) & (fx > -40) & (fx < self.W) & (fy > -40) & (fy < self.H)
        if vis.any():
            tbl = self.dot_table
            surf.fblits([(tbl[k], (a, c)) for k, a, c in zip(key[vis].tolist(), fx[vis].astype(int).tolist(),
                                                             fy[vis].astype(int).tolist())], ADD)

    def _draw_sparks(self, surf, sp, gain):
        a = sp.alive
        if not a.any():
            return
        age, life = sp.age[a], sp.life[a]
        q = age / life
        b = sp.alpha[a] * (1 - q) ** 1.6 * _c(age / 0.08) * (0.78 + 0.22 * np.sin(31 * age + sp.ph[a])) * gain
        heat = sp.heat[a] * np.exp(-age / 0.35)
        col = 5.5 + 3.5 * heat
        self._draw_dots(surf, sp.x[a], sp.y[a], sp.size[a], sp.ramp[a], col, b)

    def _draw_dust(self, surf, T):
        env = window(T, T_SPARKS[0] - 0.3, T_TOTAL, 1.6, 1.8)
        if env <= 0:
            return
        D, u = self.dust, self.u
        t = T - T_SPARKS[0]
        span = 2.6 * self.half_h * 1.1
        y = np.mod(D["y"] - D["v"] * t + span / 2, span) - span / 2
        x = D["x"] + np.sin(t * 0.7 + D["p"]) * 6 * u
        b = D["a"] * env * (0.6 + 0.4 * np.sin(D["w"] * T + D["p"]))
        b = b * np.clip(1 - (np.abs(y) / (span / 2)) ** 6, 0, 1)
        self._draw_dots(surf, self.cx + x, self.cy + y, D["s"], D["ramp"], np.full(len(x), 6.0), b)

    def title_reveal(self, T):
        return f(ease_in_out_cubic((T - T_TITLE_IN[0]) / 1.2)) * (1 - f(ease_in_out_cubic(
            (T - T_TITLE_OUT[0]) / (T_TITLE_OUT[1] - T_TITLE_OUT[0]))))

    def _carve_title(self, frame, T):
        """Мягко притемняем частицы под буквами (до bloom), чтобы надпись читалась."""
        tr = self.title_reveal(T)
        if tr <= 0.002:
            return
        sh = self.word_shadow.copy()
        k = int(255 * 0.85 * tr)
        sh.fill((k, k, k), special_flags=MULT)
        frame.blit(sh, (int(self.title_pos[0]) + self.shadow_off[0], int(self.title_pos[1]) + self.shadow_off[1]),
                   special_flags=SUB)

    def _draw_title(self, frame, T):
        tr = self.title_reveal(T)
        if tr <= 0.002:
            return
        X, Y = self.title_pos
        W2, H2 = self.word_size
        out = 1 - f(ease_in_out_cubic((T - T_TITLE_OUT[0]) / (T_TITLE_OUT[1] - T_TITLE_OUT[0])))
        n = len(self.letters)
        span = T_TITLE_IN[1] - T_TITLE_IN[0] - 0.75
        p_last = (T - T_TITLE_IN[0] - span) / 0.75
        if out >= 0.999 and p_last >= 1.6:
            img, ox, oy = self.title_full
            frame.blit(img, (int(X) + ox, int(Y) + oy), special_flags=ADD)
        for i, (col, glow, ox, oy) in enumerate(self.letters if not (out >= 0.999 and p_last >= 1.6) else ()):
            p = (T - T_TITLE_IN[0] - span * i / max(1, n - 1)) / 0.75
            a = f(ease_out_cubic(p)) * out
            if a <= 0.003:
                continue
            rise = (1 - f(ease_out_expo(p))) * 0.12 * self.title_fs
            gk = min(1.0, a * (0.8 + 1.2 * (1 - f(ease_out_cubic(p)))))
            g = glow.copy()
            g.fill((int(255 * gk),) * 3, special_flags=MULT)
            frame.blit(g, (int(X) + ox, int(Y + rise) + oy), special_flags=ADD)
            c = col.copy()
            c.fill((int(255 * a * 0.82),) * 3, special_flags=MULT)
            frame.blit(c, (int(X) + ox, int(Y + rise) + oy), special_flags=ADD)
        p = (T - T_SHINE[0]) / (T_SHINE[1] - T_SHINE[0])
        if 0 < p < 1:
            e = f(ease_in_out_cubic(p))
            bx = -self.band_w + e * (W2 + self.band_w)
            wr = self.word_rect
            band = pygame.Surface(wr.size)
            band.blit(self.band, (int(bx) - wr.x, -wr.y))
            band.blit(self.word_mask, (0, 0), special_flags=MULT)
            k = int(255 * out * math.sin(math.pi * p) ** 0.5)
            band.fill((k, k, k), special_flags=MULT)
            frame.blit(band, (int(X) + wr.x, int(Y) + wr.y), special_flags=ADD)

    def _bloom_rect(self):
        r = self.heart_rect
        if self.trail_rect is not None:
            r = r.union(self.trail_rect)
        r = r.inflate(2 * self.bloom_margin, 2 * self.bloom_margin)
        x0, y0 = (r.left // 16) * 16, (r.top // 16) * 16
        x1, y1 = -(-r.right // 16) * 16, -(-r.bottom // 16) * 16
        return pygame.Rect(x0, y0, x1 - x0, y1 - y0).clip(pygame.Rect(0, 0, self.W, self.H))

    def _post(self, frame, T):
        W, H = self.W, self.H
        R = self._bloom_rect()
        rw, rh = R.size
        bw, bh = max(8, rw // 4), max(8, rh // 4)
        sm = pygame.transform.smoothscale(frame.subsurface(R), (bw, bh))
        sm.fill((BLOOM_THRESHOLD,) * 3, special_flags=SUB)
        b1 = sm
        s2 = pygame.transform.smoothscale(sm, (bw // 2, bh // 2))
        r2 = max(1, int(4 * self.us))
        b2 = pygame.transform.box_blur(pygame.transform.box_blur(s2, r2), r2)
        s3 = pygame.transform.smoothscale(b2, (max(2, bw // 4), max(2, bh // 4)))
        r3 = max(1, int(5 * self.us))
        b3 = pygame.transform.box_blur(pygame.transform.box_blur(s3, r3), r3)
        w1, w2, w3 = (int(255 * w) for w in BLOOM_WEIGHTS)
        b3.fill((w3,) * 3, special_flags=MULT)
        b2.fill((w2,) * 3, special_flags=MULT)
        b2.blit(pygame.transform.smoothscale(b3, b2.get_size()), (0, 0), special_flags=ADD)
        b1.fill((w1,) * 3, special_flags=MULT)
        b1.blit(pygame.transform.smoothscale(b2, b1.get_size()), (0, 0), special_flags=ADD)
        env_fill = f(ease_in_out_sine((T - T_FILL[0]) / 3.0)) * (1 - f(ease_in_out_cubic((T - T_DISSOLVE[0]) / 1.6)))
        if env_fill > 0.002:
            pe = self.pulse_env(T)
            beat = float(self.beat(T))
            g = GLOW_SPOT * env_fill * (0.65 + 0.35 * pe * min(1.0, beat))
            k = 1 + 0.03 * pe * beat
            sw, sh = int(self.bw * k), int(self.bh * k)
            spot = pygame.transform.smoothscale(self.spot, (sw, sh)) if k > 1.001 else self.spot.copy()
            spot.fill((int(255 * min(1, g)),) * 3, special_flags=MULT)
            sx = (self.bw - sw) / 2 - R.x / 4
            sy = (self.bh - sh) / 2 - R.y / 4
            b1.blit(spot, (int(round(sx * bw * 4 / rw)), int(round(sy * bh * 4 / rh))), special_flags=ADD)
        gain = BLOOM_GAIN
        if gain > 1:
            b1.blit(b1, (0, 0), special_flags=ADD)
            gain /= 2
        b1.fill((int(255 * min(1, gain)),) * 3, special_flags=MULT)
        half = pygame.transform.smoothscale(b1, (max(1, rw // 2), max(1, rh // 2)))
        frame.blit(pygame.transform.scale(half, (rw, rh)), R.topleft, special_flags=ADD)
        self._draw_title(frame, T)
        if self.ca_on:
            ex, ey = self.ca_ex, self.ca_ey
            red = pygame.transform.scale(frame, (W + 2 * ex, H + 2 * ey))
            red.blit(self.ca_take, (0, 0), special_flags=MULT)
            frame.blit(self.ca_keep, (0, 0), special_flags=MULT)
            frame.blit(red, (-ex, -ey), special_flags=ADD)
        m = 1 - f(ease_in_out_cubic((T - T_FADE_OUT[0]) / (T_FADE_OUT[1] - T_FADE_OUT[0])))
        m *= f(ease_in_out_sine(T / 0.6))
        if m < 0.999:
            frame.fill((int(255 * m),) * 3, special_flags=MULT)


def run_live():
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    pygame.init()
    W, H = pygame.display.get_desktop_sizes()[0]
    try:
        hz = pygame.display.get_desktop_refresh_rates()[0]
    except Exception:
        hz = 0
    use_vsync = 1 if hz and hz % 60 in (0, 59, 1) and hz <= 240 else 0
    try:
        screen = pygame.display.set_mode((W, H), pygame.FULLSCREEN | pygame.SCALED, vsync=use_vsync)
    except pygame.error:
        screen = pygame.display.set_mode((W, H), pygame.FULLSCREEN)
    pygame.display.set_caption("love")
    pygame.mouse.set_visible(False)
    W, H = screen.get_size()
    app = Love(W, H, live=True)
    font = pygame.font.Font(pygame.font.match_font(PARTICLE_FONTS), 16)
    clock = pygame.time.Clock()
    T, show_fps, slow = 0.0, False, 0.0
    running = True
    while running:
        dt = min(clock.tick(FPS) / 1000.0, 1 / 20)
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.KEYDOWN:
                if e.key in (pygame.K_ESCAPE, pygame.K_q):
                    running = False
                elif e.key == pygame.K_SPACE:
                    app.reset()
                    T = 0.0
                elif e.key == pygame.K_f:
                    show_fps = not show_fps
        T += dt
        if T > T_TOTAL + LOOP_PAUSE:
            if not LOOP:
                break
            app.reset()
            T = 0.0
        t_r = time.perf_counter()
        app.render(screen, T, dt)
        ms = (time.perf_counter() - t_r) * 1000
        fps = clock.get_fps()
        if app.ca_on and 0 < fps < 55 and T > 2:
            slow += dt
            if slow > 1.5:
                app.ca_on = False
        else:
            slow = 0.0
        if show_fps:
            info = f"{fps:5.1f} fps  кадр {ms:4.1f} мс  {W}x{H} {hz}Гц  vsync={use_vsync}  ca={int(app.ca_on)}  t={T:5.2f}"
            screen.blit(font.render(info, True, (200, 170, 255)), (16, 12))
        pygame.display.flip()
    pygame.quit()


def _offscreen_init():
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    pygame.init()
    pygame.font.init()


def find_ffmpeg():
    import shutil
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
    except ImportError:
        _pip("imageio-ffmpeg")
        import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def run_render(sizes):
    _offscreen_init()
    ff = find_ffmpeg()
    here = os.path.dirname(os.path.abspath(__file__))
    for W, H in sizes:
        out = os.path.join(here, f"love_{W}x{H}.mp4")
        app = Love(W, H, live=False)
        frame = pygame.Surface((W, H))
        cmd = [ff, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
               "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", str(RENDER_CRF),
               "-pix_fmt", "yuv420p", "-movflags", "+faststart", out]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        n = int(T_TOTAL * FPS)
        t0 = time.time()
        for i in range(n + 1):
            app.render(frame, i / FPS, 1 / FPS)
            proc.stdin.write(pygame.image.tobytes(frame, "RGB"))
            if i % 30 == 0 or i == n:
                pct = i / n
                bar = "█" * int(pct * 30) + "░" * (30 - int(pct * 30))
                print(f"\r{W}x{H}  {bar} {pct * 100:5.1f}%  {time.time() - t0:5.1f}s", end="", flush=True)
        proc.stdin.close()
        proc.wait()
        print(f"\n  → {out}")


def run_snap(times, size, outdir):
    """Сохраняет PNG-кадры в заданные секунды (симуляция идёт по порядку)."""
    _offscreen_init()
    W, H = size
    os.makedirs(outdir, exist_ok=True)
    app = Love(W, H, live=False)
    frame = pygame.Surface((W, H))
    times = sorted(times)
    n = int(max(times) * FPS) + 1
    want = {int(round(t * FPS)): t for t in times}
    for i in range(n + 1):
        app.render(frame, i / FPS, 1 / FPS)
        if i in want:
            path = os.path.join(outdir, f"love_{W}x{H}_{want[i]:05.2f}s.png")
            pygame.image.save(frame, path)
            print(path)


def main(argv):
    def arg(name, default=None):
        return argv[argv.index(name) + 1] if name in argv else default

    size = arg("--size")
    size = tuple(int(v) for v in size.lower().split("x")) if size else None
    if "--render" in argv:
        run_render([size] if size else RENDER_SIZES)
    elif "--snap" in argv:
        run_snap([float(v) for v in arg("--snap").split(",")], size or (1920, 1080), arg("--out", "frames"))
    else:
        run_live()


if __name__ == "__main__":
    main(sys.argv[1:])
