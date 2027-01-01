from collections import OrderedDict
import os, sqlite3, sys, tempfile, time, traceback, tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import colorchooser, filedialog, font as tkfont, messagebox, simpledialog, ttk
from PIL import Image, ImageDraw, ImageTk
import core, recap, winapi

SHOW = {"total": "Total time", "counts": "Game & session counts", "longest": "Longest session",
        "games": "Time per game", "chart": "Playtime chart", "sessions": "Session list"}
PERIOD_SHORT = {"Today": "Today", "Past 6 hours": "6h", "Past 24 hours": "24h",
                "This week": "Week", "This month": "Month", "Custom": "Custom"}
DEFAULT_COLORS = {"background": "#101326", "text": "#f4f6ff", "accent": "#56d7eb"}
FONT_CHOICES = ("Segoe UI", "Arial", "Calibri", "Consolas", "Tahoma")
UI_THEMES = {
    "Glass / Aurora": {
        "bg": "#0f1224", "bg2": "#171436", "panel": "#1a1e38", "panel_hi": "#23284a",
        "surface": "#252b4f", "surface_hi": "#303866", "fg": "#f4f5ff", "muted": "#9aa3c7",
        "accent": "#66d9f0", "accent2": "#ff5ea8", "accent3": "#9f84ff", "ok": "#4cdba8",
        "danger": "#ff6b8a", "line": "#2f3660", "line_hi": "#4b5591", "radius": 16,
        "btn_radius": 10, "border_w": 1, "dark": True, "shape": "glass",
    },
    "Neumorphism": {
        "bg": "#e0e6f0", "bg2": "#d6dfec", "panel": "#e7ecf4", "panel_hi": "#eff3fa",
        "surface": "#d8e0ec", "surface_hi": "#cdd7e7", "fg": "#283246", "muted": "#64748c",
        "accent": "#6266f1", "accent2": "#8b5cf6", "accent3": "#4f46e5", "ok": "#10b981",
        "danger": "#e11d48", "line": "#c5cfe0", "line_hi": "#ffffff", "radius": 18,
        "btn_radius": 12, "border_w": 1, "dark": False, "shape": "soft",
    },
    "Swiss / Editorial": {
        "bg": "#f5f3ee", "bg2": "#edeae2", "panel": "#fffefa", "panel_hi": "#f8f6f0",
        "surface": "#e8e4da", "surface_hi": "#dbd6ca", "fg": "#16181c", "muted": "#5d636e",
        "accent": "#d83a35", "accent2": "#16181c", "accent3": "#b8302c", "ok": "#2f7a59",
        "danger": "#c82d28", "line": "#ccc7bc", "line_hi": "#16181c", "radius": 4,
        "btn_radius": 3, "border_w": 1, "dark": False, "shape": "flat",
    },
    "Clay": {
        "bg": "#f4eefb", "bg2": "#ede2f9", "panel": "#fffbff", "panel_hi": "#f8f2ff",
        "surface": "#ede2f9", "surface_hi": "#e2d1f5", "fg": "#312047", "muted": "#72618c",
        "accent": "#ec5b9c", "accent2": "#8b5cf6", "accent3": "#5bb5f0", "ok": "#34c28f",
        "danger": "#e64974", "line": "#dac8ef", "line_hi": "#ffffff", "radius": 20,
        "btn_radius": 14, "border_w": 1, "dark": False, "shape": "soft",
    },
    "OLED / Gold": {
        "bg": "#060708", "bg2": "#0d0f12", "panel": "#111317", "panel_hi": "#191c22",
        "surface": "#1c1f26", "surface_hi": "#262a33", "fg": "#f6f2e9", "muted": "#9c968a",
        "accent": "#dfc068", "accent2": "#f2dc96", "accent3": "#b8953d", "ok": "#5ec492",
        "danger": "#e06c75", "line": "#2d2a22", "line_hi": "#574c31", "radius": 12,
        "btn_radius": 9, "border_w": 1, "dark": True, "shape": "flat",
    },
    "Cyberpunk": {
        "bg": "#080a12", "bg2": "#120c20", "panel": "#101423", "panel_hi": "#191f36",
        "surface": "#1c2138", "surface_hi": "#282e4d", "fg": "#f2f4ff", "muted": "#9ea4c4",
        "accent": "#26e8ec", "accent2": "#f02ee4", "accent3": "#f5ee00", "ok": "#3ef5a8",
        "danger": "#ff3c78", "line": "#4c266b", "line_hi": "#26e8ec", "radius": 4,
        "btn_radius": 3, "border_w": 2, "dark": True, "shape": "hard",
    },
    "Brutalist": {
        "bg": "#0a0a0a", "bg2": "#121212", "panel": "#141414", "panel_hi": "#1c1c1c",
        "surface": "#1f1f1f", "surface_hi": "#2b2b2b", "fg": "#ffffff", "muted": "#c6c6c6",
        "accent": "#f5ee00", "accent2": "#ff4081", "accent3": "#00e5ff", "ok": "#00e676",
        "danger": "#ff3d5a", "line": "#f5ee00", "line_hi": "#ffffff", "radius": 0,
        "btn_radius": 0, "border_w": 2, "dark": True, "shape": "hard",
    },
}

# ---- Anti-aliased Pillow UI drawing cache ----
_IMG_CACHE = OrderedDict()
_FONT_CACHE = {}
_MAX_CACHE_ENTRIES = 96

def _get_font(font_spec):
    f = _FONT_CACHE.get(font_spec)
    if f is None:
        f = tkfont.Font(font=font_spec)
        if len(_FONT_CACHE) > 48:
            _FONT_CACHE.clear()
        _FONT_CACHE[font_spec] = f
    return f

def _hex_rgb(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))

def _mix(c1, c2, amount):
    a, b = _hex_rgb(c1), _hex_rgb(c2)
    return "#" + "".join(f"{max(0, min(255, round(x * (1 - amount) + y * amount))):02x}" for x, y in zip(a, b))

def _contrast_fg(bg_hex):
    r, g, b = _hex_rgb(bg_hex)
    return "#101324" if (0.299 * r + 0.587 * g + 0.114 * b) > 150 else "#f8f9ff"

def _make_rounded_rgba(w, h, r, fill, border=None, bw=1, highlight=None, gradient_to=None):
    """Create a crisp rounded RGBA PIL image.
    Uses 2x supersampling for compact controls and 9-slice corner supersampling
    for large cards to avoid multi-megabyte temporary allocations during resize."""
    s = 2
    if not gradient_to and w >= 140 and h >= 90 and r > 0:
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        inset = bw // 2 if (border and bw > 0) else 0
        draw.rounded_rectangle((inset, inset, w - 1 - inset, h - 1 - inset),
                               max(0, r - inset), fill=fill,
                               outline=border if (border and bw > 0) else None,
                               width=bw if (border and bw > 0) else 0)
        cs = min(r + bw + 4, w // 2, h // 2)
        if cs >= 4:
            tile = cs * 2
            patch = Image.new("RGBA", (tile * s, tile * s), (0, 0, 0, 0))
            pd = ImageDraw.Draw(patch)
            sbw = max(1, bw * s) if (border and bw > 0) else 0
            sin = sbw // 2 if sbw else 0
            pd.rounded_rectangle((sin, sin, tile * s - 1 - sin, tile * s - 1 - sin),
                                 max(0, r * s - sin), fill=fill,
                                 outline=border if sbw else None, width=sbw)
            patch = patch.resize((tile, tile), Image.LANCZOS)
            img.paste(patch.crop((0, 0, cs, cs)), (0, 0))
            img.paste(patch.crop((cs, 0, tile, cs)), (w - cs, 0))
            img.paste(patch.crop((0, cs, cs, tile)), (0, h - cs))
            img.paste(patch.crop((cs, cs, tile, tile)), (w - cs, h - cs))
            patch.close()
        if highlight and w > r * 2 + 10:
            draw.line((r + 2, max(1, bw), w - r - 2, max(1, bw)), fill=highlight, width=1)
        return img

    sw, sh, sr, sbw = w * s, h * s, r * s, max(1, bw * s)
    img = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    if gradient_to:
        grad = Image.new("RGBA", (16, 2))
        c1, c2 = _hex_rgb(fill), _hex_rgb(gradient_to)
        px = grad.load()
        for gx in range(16):
            t = gx / 15.0
            px[gx, 0] = px[gx, 1] = (
                round(c1[0] * (1 - t) + c2[0] * t),
                round(c1[1] * (1 - t) + c2[1] * t),
                round(c1[2] * (1 - t) + c2[2] * t),
                255,
            )
        grad = grad.resize((sw, sh), Image.BILINEAR)
        mask = Image.new("L", (sw, sh), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, sw - 1, sh - 1), sr, fill=255)
        img.paste(grad, (0, 0), mask)
        grad.close()
        mask.close()
        draw = ImageDraw.Draw(img)
        if border and bw > 0:
            draw.rounded_rectangle((sbw // 2, sbw // 2, sw - 1 - sbw // 2, sh - 1 - sbw // 2),
                                   max(0, sr - sbw // 2), outline=border, width=sbw)
    else:
        draw = ImageDraw.Draw(img)
        inset = sbw // 2 if (border and bw > 0) else 0
        draw.rounded_rectangle((inset, inset, sw - 1 - inset, sh - 1 - inset),
                               max(0, sr - inset), fill=fill,
                               outline=border if (border and bw > 0) else None,
                               width=sbw if (border and bw > 0) else 0)
    if highlight and sw > sr * 2 + 12:
        draw.line((sr + 4, sbw + 1, sw - sr - 4, sbw + 1), fill=highlight, width=2)
    out = img.resize((w, h), Image.LANCZOS)
    img.close()
    return out

def _rounded_img(w, h, r, fill, border=None, bw=1, highlight=None, gradient_to=None, cache=True):
    """Anti-aliased rounded rect PhotoImage with bounded LRU cache for small controls."""
    w, h = max(4, int(w)), max(4, int(h))
    r = max(0, min(int(r), min(w, h) // 2))
    use_cache = cache and (w * h <= 260 * 100)
    if use_cache:
        key = (w, h, r, fill, border, bw, highlight, gradient_to)
        cached = _IMG_CACHE.get(key)
        if cached is not None:
            _IMG_CACHE.move_to_end(key)
            return cached
    rgba = _make_rounded_rgba(w, h, r, fill, border, bw, highlight, gradient_to)
    out = ImageTk.PhotoImage(rgba)
    rgba.close()
    if use_cache:
        _IMG_CACHE[key] = out
        while len(_IMG_CACHE) > _MAX_CACHE_ENTRIES:
            _IMG_CACHE.popitem(last=False)
    return out

def _brand_icon_img(size, c1, c2):
    key = ("brand", size, c1, c2)
    if key in _IMG_CACHE:
        return _IMG_CACHE[key]
    s = 2
    sz = size * s
    grad = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
    px = grad.load()
    a, b = _hex_rgb(c1), _hex_rgb(c2)
    for y in range(sz):
        for x in range(sz):
            t = (x + y) / (2 * sz - 2)
            px[x, y] = (round(a[0] * (1 - t) + b[0] * t),
                        round(a[1] * (1 - t) + b[1] * t),
                        round(a[2] * (1 - t) + b[2] * t), 255)
    mask = Image.new("L", (sz, sz), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, sz - 1, sz - 1), int(sz * 0.28), fill=255)
    img = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
    img.paste(grad, (0, 0), mask)
    draw = ImageDraw.Draw(img)
    cx, cy = sz * 0.52, sz * 0.5
    off = sz * 0.19
    draw.polygon([(cx - off * 0.72, cy - off), (cx - off * 0.72, cy + off), (cx + off * 0.95, cy)],
                 fill="#ffffff")
    out = ImageTk.PhotoImage(img.resize((size, size), Image.LANCZOS))
    _IMG_CACHE[key] = out
    return out


class PillButton(tk.Canvas):
    """Anti-aliased rounded pill button with hover/press/primary gradient states."""
    def __init__(self, parent, text, command=None, variant="surface", pad_x=14, pad_y=7,
                 font_spec=None, parent_bg=None, theme=None, height=None, width=None, radius=None):
        self._text = text
        self._command = command
        self._variant = variant
        self._pad_x, self._pad_y = pad_x, pad_y
        self._font_spec = font_spec or ("Segoe UI", 9, "bold")
        self._theme = theme or UI_THEMES["Glass / Aurora"]
        self._parent_bg = parent_bg or self._theme["panel"]
        self._radius = radius
        self._hover = False
        self._pressed = False
        self._active = False
        self._enabled = True
        self._focused = False
        self._fixed_h = height
        self._fixed_w = width
        super().__init__(parent, bg=self._parent_bg, highlightthickness=0, bd=0,
                         cursor="hand2", takefocus=1)
        self._photo = None
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<FocusIn>", lambda _e: self._set_focus(True))
        self.bind("<FocusOut>", lambda _e: self._set_focus(False))
        self.bind("<Return>", lambda _e: self._activate())
        self.bind("<space>", lambda _e: self._activate())
        self.bind("<Configure>", lambda _e: self._draw())
        self._measure()

    def _set_focus(self, val):
        self._focused = val
        self._draw()

    def _activate(self):
        if self._enabled and self._command:
            self._command()

    def _measure(self):
        f = _get_font(self._font_spec)
        tw = f.measure(self._text)
        th = f.metrics("linespace")
        w = self._fixed_w or (tw + self._pad_x * 2)
        h = self._fixed_h or (th + self._pad_y * 2)
        self.configure(width=max(24, w), height=max(22, h))

    def configure_style(self, theme, parent_bg=None, font_spec=None, text=None,
                        variant=None, active=None, pad_x=None, pad_y=None):
        self._theme = theme
        if parent_bg is not None:
            self._parent_bg = parent_bg
        if font_spec is not None:
            self._font_spec = font_spec
        if text is not None:
            self._text = text
        if variant is not None:
            self._variant = variant
        if active is not None:
            self._active = active
        if pad_x is not None:
            self._pad_x = pad_x
        if pad_y is not None:
            self._pad_y = pad_y
        self.configure(bg=self._parent_bg)
        self._measure()
        self._draw()

    def _colors(self):
        t = self._theme
        grad = None
        highlight = None
        bw = t["border_w"]
        if self._variant == "primary":
            fill = t["accent2"]
            grad = t["accent3"] if t["dark"] else t["accent"]
            if self._hover or self._pressed:
                fill = _mix(fill, "#ffffff", 0.14 if not self._pressed else 0.04)
                grad = _mix(grad, "#ffffff", 0.14 if not self._pressed else 0.04)
            border = _mix(t["accent2"], "#ffffff", 0.25) if t["shape"] == "glass" else t["line"]
            fg = "#ffffff" if t["shape"] != "hard" or t["accent2"] != "#f5ee00" else _contrast_fg(fill)
            highlight = _mix(fill, "#ffffff", 0.35) if t["shape"] == "glass" else None
        elif self._variant == "accent":
            fill = t["accent"]
            if self._hover:
                fill = _mix(fill, "#ffffff", 0.14)
            border = fill
            fg = _contrast_fg(fill)
        elif self._variant == "danger":
            fill = _mix(t["panel"], t["danger"], 0.26 if self._hover else 0.14)
            border = _mix(t["line"], t["danger"], 0.65 if self._hover else 0.40)
            fg = t["danger"]
        elif self._variant == "nav":
            if self._active:
                fill = t["surface_hi"]
                border = t["line_hi"]
                fg = t["fg"]
                highlight = _mix(fill, "#ffffff", 0.18) if t["shape"] == "glass" else None
            else:
                fill = t["surface"] if self._hover else t["panel"]
                border = None
                bw = 0
                fg = t["fg"] if self._hover else t["muted"]
        elif self._variant == "chip":
            if self._active:
                fill = _mix(t["panel"], t["accent"], 0.22)
                border = _mix(t["line"], t["accent"], 0.72)
                fg = t["accent"] if t["dark"] else _mix(t["accent"], t["fg"], 0.25)
            else:
                fill = t["surface_hi"] if self._hover else t["surface"]
                border = t["line_hi"] if self._hover else t["line"]
                fg = t["fg"] if self._hover else t["muted"]
        elif self._variant == "ghost":
            fill = t["surface"] if self._hover else self._parent_bg
            border = t["line"] if self._hover else None
            bw = t["border_w"] if self._hover else 0
            fg = t["fg"] if self._hover else t["muted"]
        else:  # "surface"
            fill = t["surface_hi"] if self._hover else t["surface"]
            border = t["line_hi"] if self._hover else t["line"]
            fg = t["fg"]
            highlight = _mix(fill, "#ffffff", 0.14) if t["shape"] == "glass" else None
        if self._pressed and self._variant not in ("primary",):
            fill = _mix(fill, "#000000", 0.12)
        return fill, border, bw, fg, highlight, grad

    def _draw(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 10:
            w = int(float(self.cget("width")))
        if h < 10:
            h = int(float(self.cget("height")))
        if w < 6 or h < 6:
            return
        fill, border, bw, fg, highlight, grad = self._colors()
        if self._focused:
            border = self._theme["accent"]
            bw = max(1, bw)
        rad = self._radius if self._radius is not None else self._theme["btn_radius"]
        if self._variant in ("chip", "nav", "primary") and self._theme["shape"] != "hard":
            rad = min(h // 2, max(rad, h // 2 - 2)) if self._variant != "primary" else min(h // 2, rad + 4)
        self.delete("all")
        self._photo = _rounded_img(w, h, rad, fill, border, bw, highlight, grad)
        self.create_image(0, 0, anchor="nw", image=self._photo)
        self.create_text(w // 2, h // 2, text=self._text, fill=fg, font=self._font_spec)

    def _on_enter(self, _e):
        self._hover = True
        self._draw()

    def _on_leave(self, _e):
        self._hover = False
        self._pressed = False
        self._draw()

    def _on_press(self, _e):
        self._pressed = True
        self._draw()

    def _on_release(self, e):
        was_pressed = self._pressed
        self._pressed = False
        self._draw()
        if was_pressed and self._enabled and self._command:
            if 0 <= e.x <= self.winfo_width() and 0 <= e.y <= self.winfo_height():
                self._command()


class ToggleRow(tk.Canvas):
    """Custom rounded toggle switch paired with a crisp clickable label."""
    def __init__(self, parent, text, variable, command, theme, parent_bg, font_spec, scale=1.0):
        self._text = text
        self._var = variable
        self._command = command
        self._theme = theme
        self._parent_bg = parent_bg
        self._font_spec = font_spec
        self._scale = scale
        self._hover = False
        self._focused = False
        super().__init__(parent, bg=parent_bg, highlightthickness=0, bd=0,
                         cursor="hand2", takefocus=1)
        self.bind("<Enter>", lambda _e: self._set_hover(True))
        self.bind("<Leave>", lambda _e: self._set_hover(False))
        self.bind("<ButtonRelease-1>", self._toggle)
        self.bind("<FocusIn>", lambda _e: self._set_focus(True))
        self.bind("<FocusOut>", lambda _e: self._set_focus(False))
        self.bind("<Return>", self._toggle)
        self.bind("<space>", self._toggle)
        self.bind("<Configure>", lambda _e: self._draw())
        self._update_size()

    def _set_focus(self, val):
        self._focused = val
        self._draw()

    def _update_size(self):
        f = _get_font(self._font_spec)
        h = max(int(26 * self._scale), f.metrics("linespace") + int(10 * self._scale))
        sw = int(34 * self._scale)
        w = sw + int(10 * self._scale) + f.measure(self._text) + int(6 * self._scale)
        self.configure(width=w, height=h)

    def configure_style(self, theme, parent_bg, font_spec, scale):
        self._theme, self._parent_bg, self._font_spec, self._scale = theme, parent_bg, font_spec, scale
        self.configure(bg=parent_bg)
        self._update_size()
        self._draw()

    def _set_hover(self, val):
        self._hover = val
        self._draw()

    def _toggle(self, _e):
        self._var.set(not self._var.get())
        self._draw()
        if self._command:
            self._command()

    def _draw(self):
        w = max(int(float(self.cget("width"))), self.winfo_width())
        h = max(int(float(self.cget("height"))), self.winfo_height())
        t = self._theme
        on = bool(self._var.get())
        tw = int(32 * self._scale)
        th = int(18 * self._scale)
        y0 = (h - th) // 2
        self.delete("all")
        if self._hover or self._focused:
            self._hbg = _rounded_img(w, h, int(7 * self._scale),
                                     _mix(self._parent_bg, t["surface_hi"], 0.55),
                                     t["accent"] if self._focused else None, 1 if self._focused else 0)
            self.create_image(0, 0, anchor="nw", image=self._hbg)
        track_col = t["accent"] if on else t["surface_hi"]
        track_border = _mix(t["accent"], "#ffffff", 0.25) if on else t["line"]
        self._track = _rounded_img(tw, th, th // 2 if t["shape"] != "hard" else 2,
                                   track_col, track_border, 1)
        self.create_image(int(2 * self._scale), y0, anchor="nw", image=self._track)
        knob_d = th - int(6 * self._scale)
        kx = int(2 * self._scale) + (tw - knob_d - int(3 * self._scale) if on else int(3 * self._scale))
        ky = y0 + int(3 * self._scale)
        knob_col = _contrast_fg(t["accent"]) if on else t["muted"]
        self._knob = _rounded_img(knob_d, knob_d, knob_d // 2 if t["shape"] != "hard" else 1, knob_col, None, 0)
        self.create_image(kx, ky, anchor="nw", image=self._knob)
        self.create_text(tw + int(10 * self._scale), h // 2, anchor="w", text=self._text,
                         fill=t["fg"] if on or self._hover else t["muted"], font=self._font_spec)


class GlassCard(tk.Frame):
    """Container with crisp anti-aliased rounded background card rendered on an inner Canvas."""
    def __init__(self, parent, parent_bg, theme, pad_x=14, pad_y=12, radius=None,
                 fill_key="panel", border_key="line", accent_bar=False):
        super().__init__(parent, bg=parent_bg, highlightthickness=0, bd=0)
        self._parent_bg = parent_bg
        self._theme = theme
        self._pad_x, self._pad_y = pad_x, pad_y
        self._radius = radius
        self._fill_key = fill_key
        self._border_key = border_key
        self._accent_bar = accent_bar
        self._bg_canvas = tk.Canvas(self, bg=parent_bg, highlightthickness=0, bd=0)
        self._bg_canvas.place(x=0, y=0, relwidth=1, relheight=1)
        self.body = tk.Frame(self, bg=theme[fill_key], highlightthickness=0, bd=0)
        self.body.pack(fill="both", expand=True, padx=pad_x, pady=pad_y)
        self._photo = None
        self._bar_photo = None
        self._last_size = (0, 0)
        self._pending_size = None
        self.bind("<Configure>", self._on_resize)
        self.bind("<Map>", self._on_map)

    def configure_style(self, theme, parent_bg):
        self._theme, self._parent_bg = theme, parent_bg
        self.configure(bg=parent_bg)
        self._bg_canvas.configure(bg=parent_bg)
        self.body.configure(bg=theme[self._fill_key])
        self._last_size = (0, 0)
        self._draw(self.winfo_width(), self.winfo_height())

    def _on_map(self, _e):
        if self._pending_size:
            w, h = self._pending_size
            self._pending_size = None
            self._draw(w, h)

    def _on_resize(self, e):
        if (e.width, e.height) != self._last_size:
            if not self.winfo_ismapped():
                self._pending_size = (e.width, e.height)
                return
            self._draw(e.width, e.height)

    def _draw(self, w, h):
        if w < 12 or h < 12:
            return
        self._last_size = (w, h)
        t = self._theme
        rad = self._radius if self._radius is not None else t["radius"]
        fill = t[self._fill_key]
        border = t[self._border_key]
        hl = _mix(fill, "#ffffff", 0.14) if t["shape"] == "glass" else (
            "#ffffff" if t["shape"] == "soft" and not t["dark"] else None)
        self._bg_canvas.delete("all")
        self._photo = _rounded_img(w, h, rad, fill, border, t["border_w"], hl, cache=False)
        self._bg_canvas.create_image(0, 0, anchor="nw", image=self._photo)
        if self._accent_bar:
            bw = max(24, w - max(32, rad * 3))
            self._bar_photo = _rounded_img(bw, 3, 2, t["accent"], None, 0,
                                           gradient_to=t["accent2"], cache=False)
            self._bg_canvas.create_image(w // 2, 4, anchor="n", image=self._bar_photo)


class App:
    def __init__(self, root, folder):
        self.root, self.folder = root, folder
        self.db = core.DB(folder / "playcard.db")
        self.tracker, self.seen = core.Tracker(self.db), None
        self.font_family = self.db.setting("font_family", "Segoe UI")
        if self.font_family not in FONT_CHOICES:
            self.font_family = "Segoe UI"
        try:
            self.font_size = max(8, min(18, int(self.db.setting("font_size", "10"))))
        except (TypeError, ValueError):
            self.font_size = 10
        saved_theme = self.db.setting("theme", "Midnight")
        self.theme = tk.StringVar(value=saved_theme if saved_theme in recap.THEMES else "Midnight")
        saved_ui = self.db.setting("ui_theme", "Glass / Aurora")
        # Map older saved names cleanly; keep valid choices intact.
        legacy_map = {"Midnight": "Glass / Aurora", "Midnight / Swiss": "Swiss / Editorial",
                      "Neon": "Cyberpunk", "Light": "Swiss / Editorial", "Paper / Swiss": "Swiss / Editorial"}
        saved_ui = legacy_map.get(saved_ui, saved_ui)
        if saved_ui not in UI_THEMES:
            saved_ui = "Glass / Aurora"
        self.ui_theme = tk.StringVar(value=saved_ui)
        saved_chart = self.db.setting("chart_mode", "Stacked")
        self.chart_mode = tk.StringVar(value=saved_chart if saved_chart in ("Stacked", "Lines") else "Stacked")
        self.colors = {}
        for k, v in DEFAULT_COLORS.items():
            raw = self.db.setting("color_" + k, v)
            self.colors[k] = raw if (isinstance(raw, str) and len(raw) == 7 and raw.startswith("#")) else v
        self.scale = max(1.0, root.winfo_fpixels("1i") / 96.0)
        self.active_page = "recap"
        self.paused = False
        self._tick_job = None
        self._status_state = None
        self._all_sessions = []
        self._sort_col = "Started"
        self._sort_desc = True
        self._preview_sig = None
        self._trend_sig = None
        self._top_games_sig = None
        self._recap_games_sig = None
        self._appearance_win = None
        self.search_var = tk.StringVar(value="")
        self.only = tk.BooleanVar(value=False)
        self.pending, self.preview_data, self.preview_label = None, None, ""
        self.last_refresh = 0
        self._cards = []
        self._buttons = []
        self._toggles = []
        self._period_chips = {}
        self._theme_chips = {}
        self._chart_chips = {}
        self._nav_buttons = {}
        self.shown = {}
        self.photo = None
        self._trend_photo = None
        self._top_games_photo = None
        self._recap_games_photo = None
        self._brand_photo = None
        self._dot_photo = None

        root.title(f"PlayCard {core.APP_VERSION}")
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        width = min(self.px(1160), sw - 40)
        height = min(self.px(770), sh - 70)
        root.geometry(f"{width}x{height}")
        root.minsize(min(self.px(740), width), min(self.px(490), height))
        root.protocol("WM_DELETE_WINDOW", self.quit)
        root.report_callback_exception = lambda _k, error, _t: messagebox.showerror("PlayCard", str(error))

        # Main outer container
        self.shell = tk.Frame(root, bd=0, highlightthickness=0)
        self.shell.pack(fill="both", expand=True)

        self._build_topbar()
        self._build_statusbar()

        # Stacked page container
        self.page_host = tk.Frame(self.shell, bd=0, highlightthickness=0)
        self.page_host.pack(fill="both", expand=True, padx=self.px(18), pady=(self.px(4), self.px(6)))
        self.page_host.rowconfigure(0, weight=1)
        self.page_host.columnconfigure(0, weight=1)

        self.recap_page = tk.Frame(self.page_host, bd=0, highlightthickness=0)
        self.history_page = tk.Frame(self.page_host, bd=0, highlightthickness=0)
        self.recap_page.grid(row=0, column=0, sticky="nsew")
        self.history_page.grid(row=0, column=0, sticky="nsew")

        self.build_recap(self.recap_page)
        self.build_history(self.history_page)
        self.switch_page("recap")

        self.apply_appearance(save=False)
        root.bind_all("<Control-plus>", lambda _e: self.change_font(1))
        root.bind_all("<Control-equal>", lambda _e: self.change_font(1))
        root.bind_all("<Control-minus>", lambda _e: self.change_font(-1))
        root.bind_all("<Control-Key-1>", lambda _e: self.switch_page("recap"))
        root.bind_all("<Control-Key-2>", lambda _e: self.switch_page("history"))
        root.bind_all("<Control-s>", lambda _e: self.save_png())
        root.bind_all("<Control-r>", lambda _e: self.refresh())
        root.bind_all("<F5>", lambda _e: self.refresh())
        root.bind_all("<Control-f>", self._focus_search)
        self.refresh()
        self.tick()

    def px(self, value):
        return max(1, round(value * self.scale))

    def fnt(self, delta=0, weight="normal"):
        return (self.font_family, max(8, self.font_size + delta), weight)

    def ui(self):
        return UI_THEMES.get(self.ui_theme.get(), UI_THEMES["Glass / Aurora"])

    def _register_btn(self, btn, variant="surface", delta=0, weight="bold", owner_bg_fn=None):
        self._buttons.append((btn, variant, delta, weight, owner_bg_fn))
        return btn

    def _register_card(self, card):
        self._cards.append(card)
        return card

    def _build_topbar(self):
        t = self.ui()
        outer = tk.Frame(self.shell, bg=t["bg"], bd=0, highlightthickness=0)
        outer.pack(side="top", fill="x", padx=self.px(18), pady=(self.px(14), self.px(8)))
        self.nav_outer = outer
        nav = self._register_card(GlassCard(outer, t["bg"], t, pad_x=self.px(14), pad_y=self.px(7),
                                            radius=self.px(24), border_key="line"))
        nav.pack(fill="x")
        bar = nav.body
        bar.columnconfigure(1, weight=1)

        # Left: Brand mark + PlayCard
        brand = tk.Frame(bar, bg=t["panel"], bd=0)
        brand.grid(row=0, column=0, sticky="w")
        self.brand_frame = brand
        self.brand_icon = tk.Label(brand, bg=t["panel"], bd=0)
        self.brand_icon.pack(side="left", padx=(0, self.px(9)))
        self.brand_lbl = tk.Label(brand, text="PlayCard", bg=t["panel"], fg=t["fg"],
                                  font=self.fnt(3, "bold"))
        self.brand_lbl.pack(side="left")
        self.version_lbl = tk.Label(brand, text=f"v{core.APP_VERSION}", bg=t["surface"],
                                    fg=t["accent"], font=self.fnt(-2, "bold"),
                                    padx=self.px(7), pady=self.px(2))
        self.version_lbl.pack(side="left", padx=(self.px(8), 0))

        # Center: Segmented pill switcher
        seg_wrap = tk.Frame(bar, bg=t["panel"], bd=0)
        seg_wrap.grid(row=0, column=1)
        self.seg_wrap = seg_wrap
        seg_card = self._register_card(GlassCard(seg_wrap, t["panel"], t, pad_x=self.px(4), pad_y=self.px(4),
                                                 radius=self.px(18), fill_key="bg2", border_key="line"))
        seg_card.pack()
        for key, label in (("recap", "  Recap  "), ("history", "  History  ")):
            btn = PillButton(seg_card.body, label, command=lambda k=key: self.switch_page(k),
                             variant="nav", pad_x=self.px(14), pad_y=self.px(5),
                             font_spec=self.fnt(0, "bold"), parent_bg=t["bg2"], theme=t)
            btn.pack(side="left", padx=self.px(2))
            self._nav_buttons[key] = btn
            self._register_btn(btn, "nav", 0, "bold", lambda: self.ui()["bg2"])

        # Right: A- / A+ + Appearance
        right = tk.Frame(bar, bg=t["panel"], bd=0)
        right.grid(row=0, column=2, sticky="e")
        self.topbar_right = right
        btn_minus = PillButton(right, "A-", command=lambda: self.change_font(-1), variant="ghost",
                               pad_x=self.px(8), pad_y=self.px(5), font_spec=self.fnt(-1, "bold"),
                               parent_bg=t["panel"], theme=t)
        btn_minus.pack(side="left", padx=(0, self.px(3)))
        self._register_btn(btn_minus, "ghost", -1, "bold", lambda: self.ui()["panel"])
        btn_plus = PillButton(right, "A+", command=lambda: self.change_font(1), variant="ghost",
                              pad_x=self.px(8), pad_y=self.px(5), font_spec=self.fnt(-1, "bold"),
                              parent_bg=t["panel"], theme=t)
        btn_plus.pack(side="left", padx=(0, self.px(8)))
        self._register_btn(btn_plus, "ghost", -1, "bold", lambda: self.ui()["panel"])
        btn_app = PillButton(right, "Appearance", command=self.appearance, variant="surface",
                             pad_x=self.px(13), pad_y=self.px(6), font_spec=self.fnt(-1, "bold"),
                             parent_bg=t["panel"], theme=t)
        btn_app.pack(side="left")
        self._register_btn(btn_app, "surface", -1, "bold", lambda: self.ui()["panel"])

    def _build_statusbar(self):
        t = self.ui()
        outer = tk.Frame(self.shell, bg=t["bg"], bd=0, highlightthickness=0)
        outer.pack(side="bottom", fill="x", padx=self.px(18), pady=(self.px(4), self.px(12)))
        self.status_outer = outer
        sc = self._register_card(GlassCard(outer, t["bg"], t, pad_x=self.px(14), pad_y=self.px(6),
                                           radius=self.px(14), fill_key="panel", border_key="line"))
        sc.pack(fill="x")
        self.status_dot = tk.Label(sc.body, bg=t["panel"], bd=0)
        self.status_dot.pack(side="left", padx=(0, self.px(8)))
        self.status = tk.Label(sc.body, text="Watching for games. Keep PlayCard open (minimized is fine).",
                               bg=t["panel"], fg=t["muted"], font=self.fnt(-1), anchor="w")
        self.status.pack(side="left", fill="x", expand=True)
        self.status.bind("<Configure>", lambda e: self.status.config(wraplength=max(200, e.width - 12)))
        self.status_hint = tk.Label(sc.body, text="Ctrl+1/2 tabs · Ctrl+S PNG · Ctrl+F search",
                                    bg=t["panel"], fg=t["muted"], font=self.fnt(-2))
        self.status_hint.pack(side="right", padx=(self.px(10), 0))
        self.pause_btn = PillButton(sc.body, "Pause", command=self.toggle_pause, variant="surface",
                                    pad_x=self.px(10), pad_y=self.px(3), font_spec=self.fnt(-2, "bold"),
                                    parent_bg=t["panel"], theme=t)
        self.pause_btn.pack(side="right", padx=(self.px(8), 0))
        self._register_btn(self.pause_btn, "surface", -2, "bold", lambda: self.ui()["panel"])

    def _focus_search(self, _e=None):
        self.switch_page("history")
        self.search_entry.focus_set()
        self.search_entry.select_range(0, "end")
        return "break"

    def toggle_pause(self):
        self.paused = not self.paused
        if self.paused:
            self.tracker.close()
            self.seen = set()
            self.pause_btn.configure_style(self.ui(), self.ui()["panel"], self.fnt(-2, "bold"),
                                           text="Resume", variant="accent")
            self._update_status_dot("paused")
            self.status.config(text="Tracking paused. Click Resume to keep recording games.")
            self.refresh()
        else:
            self.pause_btn.configure_style(self.ui(), self.ui()["panel"], self.fnt(-2, "bold"),
                                           text="Pause", variant="surface")
            self._update_status_dot("idle")
            self.status.config(text="Watching for games. Keep PlayCard open (minimized is fine).")

    def switch_page(self, name):
        self.active_page = name
        if name == "recap":
            self.recap_page.tkraise()
        else:
            self.history_page.tkraise()
        for key, btn in self._nav_buttons.items():
            btn.configure_style(self.ui(), self.ui()["bg2"], self.fnt(0, "bold"), active=(key == name))

    def _hero_row(self, parent, eyebrow, title_a, title_b):
        t = self.ui()
        row = tk.Frame(parent, bg=t["bg"], bd=0)
        row.pack(fill="x", pady=(self.px(2), self.px(10)))
        left = tk.Frame(row, bg=t["bg"], bd=0)
        left.pack(side="left", fill="x", expand=True)
        ey = tk.Label(left, text=eyebrow, bg=t["bg"], fg=t["accent"], font=self.fnt(-2, "bold"))
        ey.pack(anchor="w")
        tw = tk.Frame(left, bg=t["bg"], bd=0)
        tw.pack(anchor="w")
        la = tk.Label(tw, text=title_a + " ", bg=t["bg"], fg=t["fg"], font=self.fnt(11, "bold"))
        la.pack(side="left")
        lb = tk.Label(tw, text=title_b, bg=t["bg"], fg=t["accent2"], font=self.fnt(11, "bold"))
        lb.pack(side="left")
        right = tk.Frame(row, bg=t["bg"], bd=0)
        right.pack(side="right", anchor="s")
        return row, (row, left, tw), (ey,), (la,), (lb,), right

    def _make_kpi(self, parent, caption, color_key="accent"):
        t = self.ui()
        card = self._register_card(GlassCard(parent, t["bg"], t, pad_x=self.px(11), pad_y=self.px(7),
                                             radius=self.px(13), fill_key="panel", border_key="line"))
        cap = tk.Label(card.body, text=caption, bg=t["panel"], fg=t["muted"], font=self.fnt(-2, "bold"))
        cap.pack(anchor="w")
        val = tk.Label(card.body, text="—", bg=t["panel"], fg=t[color_key], font=self.fnt(5, "bold"))
        val.pack(anchor="w")
        sub = tk.Label(card.body, text="", bg=t["panel"], fg=t["muted"], font=self.fnt(-2))
        sub.pack(anchor="w")
        return card, cap, val, sub, color_key

    def build_recap(self, tab):
        t = self.ui()
        row, frames, eys, las, lbs, actions = self._hero_row(tab, "PLAY RECAP", "Your time,", "at a glance")
        self._recap_bg_frames = list(frames) + [actions]
        self._recap_eyebrows = list(eys)
        self._recap_titles_a = list(las)
        self._recap_titles_b = list(lbs)

        btn_ref = PillButton(actions, "Refresh", command=self.refresh, variant="surface",
                             pad_x=self.px(14), pad_y=self.px(8), font_spec=self.fnt(-1, "bold"),
                             parent_bg=t["bg"], theme=t)
        btn_ref.pack(side="left", padx=(0, self.px(8)))
        self._register_btn(btn_ref, "surface", -1, "bold", lambda: self.ui()["bg"])

        btn_save = PillButton(actions, "Save recap image", command=self.save_png, variant="primary",
                              pad_x=self.px(18), pad_y=self.px(8), font_spec=self.fnt(-1, "bold"),
                              parent_bg=t["bg"], theme=t)
        btn_save.pack(side="left")
        self._register_btn(btn_save, "primary", -1, "bold", lambda: self.ui()["bg"])

        # Main 2-column grid
        content = tk.Frame(tab, bg=t["bg"], bd=0)
        content.pack(fill="both", expand=True)
        self._recap_bg_frames.append(content)
        content.rowconfigure(0, weight=1)
        content.columnconfigure(0, weight=42, minsize=self.px(320))
        content.columnconfigure(1, weight=58, minsize=self.px(300))

        # Left column with auto-hiding scrollbar for smaller screens
        left_wrap = tk.Frame(content, bg=t["bg"], bd=0)
        left_wrap.grid(row=0, column=0, sticky="nsew", padx=(0, self.px(14)))
        self._recap_bg_frames.append(left_wrap)
        self.control_canvas = tk.Canvas(left_wrap, bg=t["bg"], highlightthickness=0, bd=0, width=1)
        self.control_scroll = ttk.Scrollbar(left_wrap, command=self.control_canvas.yview)
        self.control_canvas.configure(yscrollcommand=self._auto_scrollbar)
        self.control_canvas.pack(side="left", fill="both", expand=True)
        side = tk.Frame(self.control_canvas, bg=t["bg"], bd=0)
        self.side_panel = side
        self._recap_bg_frames.append(side)
        self._side_win = self.control_canvas.create_window(0, 0, window=side, anchor="nw")

        def _sync_side(_e=None):
            cw = max(1, self.control_canvas.winfo_width())
            ch = max(1, self.control_canvas.winfo_height())
            req_h = side.winfo_reqheight()
            self.control_canvas.itemconfigure(self._side_win, width=cw)
            self.control_canvas.configure(scrollregion=(0, 0, cw, max(req_h, ch)))
            self._auto_scrollbar(*self.control_canvas.yview())
        self.control_canvas.bind("<Configure>", _sync_side)
        side.bind("<Configure>", _sync_side)

        def wheel(event):
            if self.active_page == "recap" and str(event.widget).startswith(str(left_wrap)):
                if self.control_canvas.yview() != (0.0, 1.0):
                    self.control_canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")
        self.root.bind_all("<MouseWheel>", wheel, add="+")

        # 1. KPI strip (3-up inspired by Aura)
        kpi_row = tk.Frame(side, bg=t["bg"], bd=0)
        kpi_row.pack(fill="x", pady=(0, self.px(8)))
        self._recap_bg_frames.append(kpi_row)
        for col in range(3):
            kpi_row.columnconfigure(col, weight=1, uniform="rkpi")
        self._recap_kpis = [
            self._make_kpi(kpi_row, "TOTAL TIME", "accent"),
            self._make_kpi(kpi_row, "SESSIONS", "accent2"),
            self._make_kpi(kpi_row, "LONGEST", "ok"),
        ]
        for i, (card, *_rest) in enumerate(self._recap_kpis):
            card.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else self.px(4), 0 if i == 2 else self.px(4)))

        # 2. Controls Glass Card
        ctrl_card = self._register_card(GlassCard(side, t["bg"], t, pad_x=self.px(13), pad_y=self.px(9),
                                                  radius=self.px(15), fill_key="panel", border_key="line"))
        ctrl_card.pack(fill="x", pady=(0, self.px(8)))
        cb = ctrl_card.body
        self._ctrl_labels = []

        def sec_label(parent, text, pady=(0, 3)):
            lbl = tk.Label(parent, text=text, bg=t["panel"], fg=t["muted"], font=self.fnt(-2, "bold"))
            lbl.pack(anchor="w", pady=pady)
            self._ctrl_labels.append(lbl)
            return lbl

        today = datetime.now().strftime("%Y-%m-%d")
        self.period = tk.StringVar(value="Today")
        self.first, self.last = tk.StringVar(value=today), tk.StringVar(value=today)

        sec_label(cb, "PERIOD")
        pgrid = tk.Frame(cb, bg=t["panel"], bd=0)
        pgrid.pack(fill="x")
        self._ctrl_frames = [pgrid]
        for idx, pname in enumerate(core.PERIODS):
            r, c = divmod(idx, 3)
            pgrid.columnconfigure(c, weight=1, uniform="pchip")
            chip = PillButton(pgrid, PERIOD_SHORT[pname], command=lambda p=pname: self._set_period(p),
                              variant="chip", pad_x=self.px(8), pad_y=self.px(4),
                              font_spec=self.fnt(-1, "bold"), parent_bg=t["panel"], theme=t)
            chip.grid(row=r, column=c, sticky="ew", padx=(0 if c == 0 else self.px(3), 0 if c == 2 else self.px(3)),
                      pady=(0, self.px(4)))
            self._period_chips[pname] = chip
            self._register_btn(chip, "chip", -1, "bold", lambda: self.ui()["panel"])

        # Custom date row (shown only when period == Custom)
        self.custom_dates = tk.Frame(cb, bg=t["panel"], bd=0)
        self._ctrl_frames.append(self.custom_dates)
        self.custom_dates.columnconfigure(0, weight=1)
        self.custom_dates.columnconfigure(1, weight=1)
        for ci, (lbl_txt, var) in enumerate((("From", self.first), ("To", self.last))):
            l = tk.Label(self.custom_dates, text=lbl_txt, bg=t["panel"], fg=t["muted"], font=self.fnt(-2))
            l.grid(row=0, column=ci, sticky="w", padx=(0 if ci == 0 else self.px(6), 0))
            self._ctrl_labels.append(l)
            ent = ttk.Entry(self.custom_dates, textvariable=var)
            ent.grid(row=1, column=ci, sticky="ew", padx=(0 if ci == 0 else self.px(6), 0), pady=(2, 4))
            ent.bind("<Return>", lambda _e: self.refresh())
        self.custom_dates.columnconfigure(2, weight=0)
        apply_dates = PillButton(self.custom_dates, "Apply", command=self.refresh, variant="surface",
                                 pad_x=self.px(9), pad_y=self.px(4), font_spec=self.fnt(-2, "bold"),
                                 parent_bg=t["panel"], theme=t)
        apply_dates.grid(row=1, column=2, sticky="e", padx=(self.px(6), 0), pady=(2, 4))
        self._register_btn(apply_dates, "surface", -2, "bold", lambda: self.ui()["panel"])

        # Card theme & Chart mode row
        sec_label(cb, "CARD THEME", pady=(self.px(5), self.px(3)))
        trow = tk.Frame(cb, bg=t["panel"], bd=0)
        trow.pack(fill="x")
        self._ctrl_frames.append(trow)
        for idx, tname in enumerate(recap.THEMES):
            trow.columnconfigure(idx, weight=1, uniform="tchip")
            chip = PillButton(trow, tname, command=lambda tn=tname: self._set_theme(tn),
                              variant="chip", pad_x=self.px(6), pad_y=self.px(4),
                              font_spec=self.fnt(-2, "bold"), parent_bg=t["panel"], theme=t)
            chip.grid(row=0, column=idx, sticky="ew", padx=(0 if idx == 0 else self.px(2), 0 if idx == 3 else self.px(2)))
            self._theme_chips[tname] = chip
            self._register_btn(chip, "chip", -2, "bold", lambda: self.ui()["panel"])

        sec_label(cb, "CHART STYLE", pady=(self.px(6), self.px(3)))
        crow = tk.Frame(cb, bg=t["panel"], bd=0)
        crow.pack(fill="x")
        self._ctrl_frames.append(crow)
        for idx, mname in enumerate(("Stacked", "Lines")):
            crow.columnconfigure(idx, weight=1, uniform="cchip")
            chip = PillButton(crow, mname, command=lambda mn=mname: self._set_chart_mode(mn),
                              variant="chip", pad_x=self.px(8), pad_y=self.px(4),
                              font_spec=self.fnt(-2, "bold"), parent_bg=t["panel"], theme=t)
            chip.grid(row=0, column=idx, sticky="ew", padx=(0 if idx == 0 else self.px(3), 0 if idx == 1 else self.px(3)))
            self._chart_chips[mname] = chip
            self._register_btn(chip, "chip", -2, "bold", lambda: self.ui()["panel"])

        # 2-col grid of toggle switches
        sec_label(cb, "INCLUDE ON CARD", pady=(self.px(7), self.px(2)))
        tog_grid = tk.Frame(cb, bg=t["panel"], bd=0)
        tog_grid.pack(fill="x")
        self._ctrl_frames.append(tog_grid)
        tog_grid.columnconfigure(0, weight=1)
        tog_grid.columnconfigure(1, weight=1)
        self.show = {k: tk.BooleanVar(value=True) for k in SHOW}
        short_show = {"total": "Total time", "counts": "Counts", "longest": "Longest run",
                      "games": "Per game", "chart": "Chart", "sessions": "Session list"}
        for idx, key in enumerate(SHOW):
            r, c = divmod(idx, 2)
            tr = ToggleRow(tog_grid, short_show[key], self.show[key], self.refresh,
                           t, t["panel"], self.fnt(-1), self.scale)
            tr.grid(row=r, column=c, sticky="w", pady=0, padx=(0, self.px(6)))
            self._toggles.append(tr)

        self.summary = tk.Label(cb, text="", bg=t["panel"], fg=t["muted"], font=self.fnt(-2),
                                justify="left", anchor="w")
        self.summary.bind("<Configure>", lambda e: self.summary.config(wraplength=max(180, e.width - 4)))

        # 3. Inline Mini Trend Chart Card
        chart_card = self._register_card(GlassCard(side, t["bg"], t, pad_x=self.px(13), pad_y=self.px(8),
                                                   radius=self.px(15), fill_key="panel", border_key="line"))
        chart_card.pack(fill="x", pady=(0, 0))
        ch_hdr = tk.Frame(chart_card.body, bg=t["panel"], bd=0)
        ch_hdr.pack(fill="x", pady=(0, self.px(3)))
        self._ctrl_frames.append(ch_hdr)
        ch_lbl = tk.Label(ch_hdr, text="ACTIVITY TREND", bg=t["panel"], fg=t["muted"], font=self.fnt(-2, "bold"))
        ch_lbl.pack(side="left")
        self._ctrl_labels.append(ch_lbl)
        self.trend_meta = tk.Label(ch_hdr, text="Stacked", bg=t["panel"], fg=t["accent"], font=self.fnt(-2, "bold"))
        self.trend_meta.pack(side="right")
        self.trend_canvas = tk.Canvas(chart_card.body, bg=t["panel"], highlightthickness=0, bd=0,
                                      height=self.px(96))
        self.trend_canvas.pack(fill="both", expand=True)
        self.trend_canvas.bind("<Configure>", lambda _e: self._draw_trend_chart())

        # Quick breakdown card below chart (shows cleanly at taller / maximized sizes)
        self.recap_games_card = self._register_card(GlassCard(side, t["bg"], t, pad_x=self.px(13), pad_y=self.px(9),
                                                              radius=self.px(15), fill_key="panel", border_key="line"))
        self.recap_games_lbl = tk.Label(self.recap_games_card.body, text="TOP GAMES THIS PERIOD",
                                        bg=t["panel"], fg=t["muted"], font=self.fnt(-2, "bold"))
        self.recap_games_lbl.pack(anchor="w", pady=(0, self.px(4)))
        self._ctrl_labels.append(self.recap_games_lbl)
        self.recap_games_canvas = tk.Canvas(self.recap_games_card.body, bg=t["panel"], highlightthickness=0, bd=0,
                                            height=self.px(110))
        self.recap_games_canvas.pack(fill="both", expand=True)
        self.recap_games_canvas.bind("<Configure>", lambda _e: self._draw_recap_games())
        self.recap_games_card.pack(fill="x", pady=(self.px(8), 0))
        self._recap_games_visible = True

        def _toggle_tall_widgets(_e=None):
            h = self.control_canvas.winfo_height()
            want = h >= self.px(650)
            if want and not self._recap_games_visible:
                self.recap_games_card.pack(fill="x", pady=(self.px(8), 0))
                self._recap_games_visible = True
            elif not want and self._recap_games_visible:
                self.recap_games_card.pack_forget()
                self._recap_games_visible = False
        self.control_canvas.bind("<Configure>", _toggle_tall_widgets, add="+")

        # Right column: Hero Preview Stage Card
        stage_card = self._register_card(GlassCard(content, t["bg"], t, pad_x=self.px(16), pad_y=self.px(12),
                                                   radius=self.px(18), fill_key="panel", border_key="line",
                                                   accent_bar=True))
        stage_card.grid(row=0, column=1, sticky="nsew")
        st_hdr = tk.Frame(stage_card.body, bg=t["panel"], bd=0)
        st_hdr.pack(fill="x", pady=(0, self.px(8)))
        self._stage_hdr = st_hdr
        self.stage_title = tk.Label(st_hdr, text="LIVE PREVIEW", bg=t["panel"], fg=t["accent"],
                                    font=self.fnt(-2, "bold"))
        self.stage_title.pack(side="left")
        self.stage_badge = tk.Label(st_hdr, text="Midnight · 1080px PNG", bg=t["surface"], fg=t["muted"],
                                    font=self.fnt(-2), padx=self.px(8), pady=self.px(2))
        self.stage_badge.pack(side="right")
        self.preview = tk.Canvas(stage_card.body, width=1, height=1, highlightthickness=0, bd=0,
                                 bg=t["bg2"])
        self.preview.pack(fill="both", expand=True)
        self.preview.bind("<Configure>", lambda _e: self.schedule_preview())

    def _auto_scrollbar(self, first, last):
        self.control_scroll.set(first, last)
        need = float(first) > 0.001 or float(last) < 0.999
        mapped = self.control_scroll.winfo_ismapped()
        if need and not mapped:
            self.control_scroll.pack(side="right", fill="y", padx=(self.px(4), 0))
        elif not need and mapped:
            self.control_scroll.pack_forget()

    def _set_period(self, name):
        self.period.set(name)
        if name == "Custom":
            self.custom_dates.pack(fill="x", pady=(self.px(2), self.px(2)), after=self._ctrl_frames[0])
        else:
            self.custom_dates.pack_forget()
        self._sync_chip_states()
        self.refresh()

    def _set_theme(self, name):
        self.theme.set(name)
        self._sync_chip_states()
        self.theme_changed()

    def _set_chart_mode(self, mode):
        self.chart_mode.set(mode)
        self._sync_chip_states()
        self.preference_changed()

    def _sync_chip_states(self):
        t = self.ui()
        for k, b in self._period_chips.items():
            b.configure_style(t, t["panel"], self.fnt(-1, "bold"), active=(self.period.get() == k))
        for k, b in self._theme_chips.items():
            b.configure_style(t, t["panel"], self.fnt(-2, "bold"), active=(self.theme.get() == k))
        for k, b in self._chart_chips.items():
            b.configure_style(t, t["panel"], self.fnt(-2, "bold"), active=(self.chart_mode.get() == k))
        if hasattr(self, "trend_meta"):
            self.trend_meta.config(text=self.chart_mode.get())
        if hasattr(self, "stage_badge"):
            self.stage_badge.config(text=f"{self.theme.get()}  ·  1080px PNG")

    def build_history(self, tab):
        t = self.ui()
        row, frames, eys, las, lbs, actions = self._hero_row(tab, "LIBRARY / HISTORY", "Your", "sessions")
        self._hist_bg_frames = list(frames) + [actions]
        self._hist_eyebrows = list(eys)
        self._hist_titles_a = list(las)
        self._hist_titles_b = list(lbs)

        for label, cmd, variant in (
            ("+ Add session", self.add, "primary"),
            ("Add running", self.add_running, "surface"),
            ("Import JSON", self.import_backup, "surface"),
            ("Export CSV", lambda: self.export(".csv"), "surface"),
            ("Backup JSON", lambda: self.export(".json"), "surface"),
        ):
            b = PillButton(actions, label, command=cmd, variant=variant,
                           pad_x=self.px(11), pad_y=self.px(7), font_spec=self.fnt(-1, "bold"),
                           parent_bg=t["bg"], theme=t)
            b.pack(side="left", padx=(self.px(5), 0))
            self._register_btn(b, variant, -1, "bold", lambda: self.ui()["bg"])

        # Top insight strip: 3 KPIs + Top games horizontal bar card
        top = tk.Frame(tab, bg=t["bg"], bd=0)
        top.pack(fill="x", pady=(0, self.px(12)))
        self._hist_bg_frames.append(top)
        top.columnconfigure(0, weight=5)
        top.columnconfigure(1, weight=5)

        hk_frame = tk.Frame(top, bg=t["bg"], bd=0)
        hk_frame.grid(row=0, column=0, sticky="nsew", padx=(0, self.px(10)))
        self._hist_bg_frames.append(hk_frame)
        for c in range(3):
            hk_frame.columnconfigure(c, weight=1, uniform="hkpi")
        self._hist_kpis = [
            self._make_kpi(hk_frame, "SHOWN", "accent"),
            self._make_kpi(hk_frame, "TOTAL TIME", "accent2"),
            self._make_kpi(hk_frame, "TOP GAME", "ok"),
        ]
        for i, (card, *_rest) in enumerate(self._hist_kpis):
            card.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else self.px(4), 0 if i == 2 else self.px(4)))

        tg_card = self._register_card(GlassCard(top, t["bg"], t, pad_x=self.px(14), pad_y=self.px(9),
                                                radius=self.px(14), fill_key="panel", border_key="line"))
        tg_card.grid(row=0, column=1, sticky="nsew")
        self._tg_label = tk.Label(tg_card.body, text="TOP GAMES", bg=t["panel"], fg=t["muted"],
                                  font=self.fnt(-2, "bold"))
        self._tg_label.pack(anchor="w", pady=(0, self.px(3)))
        self.top_games_canvas = tk.Canvas(tg_card.body, bg=t["panel"], highlightthickness=0, bd=0,
                                          height=self.px(56))
        self.top_games_canvas.pack(fill="both", expand=True)
        self.top_games_canvas.bind("<Configure>", lambda _e: self._draw_top_games())

        # Table Glass Card
        table_card = self._register_card(GlassCard(tab, t["bg"], t, pad_x=self.px(14), pad_y=self.px(12),
                                                   radius=self.px(16), fill_key="panel", border_key="line"))
        table_card.pack(fill="both", expand=True)
        self._table_card = table_card

        # Toolbar inside table card
        tb = tk.Frame(table_card.body, bg=t["panel"], bd=0)
        tb.pack(fill="x", pady=(0, self.px(10)))
        self._hist_tb = tb

        # Search box wrapper with crisp subtle border + clear button
        sw = tk.Frame(tb, bg=t["surface"], bd=0, padx=self.px(8), pady=self.px(4),
                      highlightthickness=1, highlightbackground=t["line"], highlightcolor=t["accent"])
        sw.pack(side="left", padx=(0, self.px(12)))
        self._search_wrap = sw
        self._search_icon = tk.Label(sw, text="Search:", bg=t["surface"], fg=t["muted"], font=self.fnt(-2, "bold"))
        self._search_icon.pack(side="left", padx=(0, self.px(5)))
        self.search_entry = tk.Entry(sw, textvariable=self.search_var, bg=t["surface"], fg=t["fg"],
                                     insertbackground=t["accent"], relief="flat", bd=0,
                                     font=self.fnt(-1), width=18)
        self.search_entry.pack(side="left")
        self._search_clear = tk.Label(sw, text="×", bg=t["surface"], fg=t["muted"],
                                      font=self.fnt(0, "bold"), cursor="hand2", padx=self.px(3))
        self._search_clear.bind("<Button-1>", lambda _e: self.search_var.set(""))
        self.search_var.trace_add("write", lambda *_a: self._on_search_change())

        self.only_toggle = ToggleRow(tb, "Recap period only", self.only, self.refresh,
                                     t, t["panel"], self.fnt(-1), self.scale)
        self.only_toggle.pack(side="left")
        self._toggles.append(self.only_toggle)

        r_acts = tk.Frame(tb, bg=t["panel"], bd=0)
        r_acts.pack(side="right")
        self._hist_row_acts = r_acts
        for label, cmd, variant in (
            ("Edit", self.edit, "surface"),
            ("Rename", self.rename, "surface"),
            ("Stop tracking", self.ignore, "surface"),
            ("Delete", self.delete, "danger"),
        ):
            b = PillButton(r_acts, label, command=cmd, variant=variant,
                           pad_x=self.px(10), pad_y=self.px(5), font_spec=self.fnt(-2, "bold"),
                           parent_bg=t["panel"], theme=t)
            b.pack(side="left", padx=(self.px(4), 0))
            self._register_btn(b, variant, -2, "bold", lambda: self.ui()["panel"])

        # Treeview area
        tv_wrap = tk.Frame(table_card.body, bg=t["panel"], bd=0)
        tv_wrap.pack(fill="both", expand=True)
        self._tv_wrap = tv_wrap
        columns = ("Game", "Started", "Duration", "Source")
        self.tree = ttk.Treeview(tv_wrap, columns=columns, show="headings", height=6, selectmode="browse")
        for name, w, anchor in (("Game", 340, "w"), ("Started", 170, "w"), ("Duration", 110, "e"), ("Source", 100, "center")):
            self.tree.heading(name, text=name.upper(), anchor=anchor,
                              command=lambda col=name: self._sort_history(col))
            self.tree.column(name, width=self.px(w), minwidth=self.px(70),
                             stretch=(name == "Game"), anchor=anchor)
        self.tree.bind("<Double-1>", lambda _e: self.edit())
        self.tree.bind("<Return>", lambda _e: self.edit())
        self.tree.bind("<Delete>", lambda _e: self.delete())
        scroll = ttk.Scrollbar(tv_wrap, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y", padx=(self.px(4), 0))
        self.tree.pack(side="left", fill="both", expand=True)

        self.empty_history = tk.Label(tv_wrap, text="No sessions match this filter yet.\nClick '+ Add session' or launch a game to begin tracking.",
                                      bg=t["panel"], fg=t["muted"], font=self.fnt(0), justify="center")

    def _on_search_change(self):
        if self.search_var.get():
            self._search_clear.pack(side="left", padx=(self.px(3), 0))
        else:
            self._search_clear.pack_forget()
        self._populate_tree()

    def _sort_history(self, col):
        if self._sort_col == col:
            self._sort_desc = not self._sort_desc
        else:
            self._sort_col = col
            self._sort_desc = col in ("Started", "Duration")
        self._populate_tree()

    def schedule_preview(self):
        if self.pending:
            self.root.after_cancel(self.pending)
        self.pending = self.root.after(70, self.draw_preview)

    def draw_preview(self):
        self.pending = None
        width, height = self.preview.winfo_width(), self.preview.winfo_height()
        if not self.preview_data or width < 30 or height < 30:
            return
        t = self.ui()
        pad = self.px(18)
        avail_w = max(40, width - pad * 2)
        avail_h = max(40, height - pad * 2)
        show_key = tuple(sorted(k for k, v in self.show.items() if v.get()))
        sig = (self.preview_data["total"], len(self.preview_data["sessions"]),
               tuple(self.preview_data["games"][:6]), self.preview_label, self.theme.get(),
               show_key, self.chart_mode.get(), self.font_family, self.font_size,
               self.ui_theme.get(), tuple(sorted(self.colors.items())), avail_w, avail_h)
        if sig == self._preview_sig and self.photo is not None:
            return
        self._preview_sig = sig
        palette = self.palette()
        render_scale = min(0.88, max(0.42, (avail_w * 1.15) / 1080.0))
        img = recap.render(self.preview_data, self.preview_label, self.theme.get(),
                           set(show_key), palette,
                           self.chart_mode.get(), self.font_family, self.font_size / 10,
                           scale=render_scale)
        img.thumbnail((avail_w, avail_h), Image.LANCZOS)
        pw, ph = img.size
        shadow_pad = self.px(14)
        comp = Image.new("RGBA", (pw + shadow_pad * 2, ph + shadow_pad * 2), (0, 0, 0, 0))
        sh_draw = ImageDraw.Draw(comp)
        rad = self.px(12)
        for step, alpha in ((10, 26), (6, 36), (2, 46)):
            sp = max(1, int(step * self.scale))
            sh_draw.rounded_rectangle(
                (shadow_pad - sp // 2, shadow_pad - sp // 4 + sp // 2,
                 shadow_pad + pw + sp // 2, shadow_pad + ph + sp),
                rad + sp // 2, fill=(0, 0, 0, alpha))
        mask = Image.new("L", (pw, ph), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, pw - 1, ph - 1), rad, fill=255)
        rgba_img = img.convert("RGBA")
        comp.paste(rgba_img, (shadow_pad, shadow_pad), mask)
        rgba_img.close()
        mask.close()
        img.close()
        ImageDraw.Draw(comp).rounded_rectangle(
            (shadow_pad, shadow_pad, shadow_pad + pw - 1, shadow_pad + ph - 1),
            rad, outline=_mix(t["line"], "#ffffff", 0.16) if t["dark"] else t["line"], width=1)
        self.photo = ImageTk.PhotoImage(comp)
        comp.close()
        self.preview.delete("all")
        self.preview.configure(bg=t["bg2"])
        self.preview.create_image(width // 2, height // 2, image=self.photo)

    def _draw_trend_chart(self):
        if not hasattr(self, "trend_canvas") or not self.preview_data:
            return
        w = max(80, self.trend_canvas.winfo_width())
        h = max(60, self.trend_canvas.winfo_height())
        sig = (self.preview_data["total"], len(self.preview_data["sessions"]),
               self.preview_label, self.chart_mode.get(), self.ui_theme.get(),
               self.font_family, w, h)
        if sig == self._trend_sig and self._trend_photo is not None:
            return
        self._trend_sig = sig
        t = self.ui()
        names, values, colors, labels = recap.buckets(self.preview_data)
        s = 2
        img = Image.new("RGBA", (w * s, h * s), _hex_rgb(t["panel"]) + (255,))
        draw = ImageDraw.Draw(img)
        left, right, top, bottom = 10 * s, (w - 10) * s, 12 * s, (h - 22) * s
        maximum = max((sum(values[n][i] for n in names) for i in range(len(labels))), default=0) or 1
        grid_col = _mix(t["panel"], t["fg"], 0.10)
        for frac in (0.0, 0.5, 1.0):
            gy = bottom - frac * (bottom - top)
            draw.line((left, gy, right, gy), fill=grid_col, width=s)
        n_b = max(1, len(labels))
        bw = (right - left) / n_b
        totals = [sum(values[n][i] for n in names) for i in range(len(labels))]
        if any(totals):
            if self.chart_mode.get() == "Lines":
                pts = [(left + (i + 0.5) * bw, bottom - tot / maximum * (bottom - top))
                       for i, tot in enumerate(totals)]
                ac = _hex_rgb(t["accent"])
                if len(pts) > 1:
                    draw.polygon(pts + [(pts[-1][0], bottom), (pts[0][0], bottom)],
                                 fill=(ac[0], ac[1], ac[2], 52))
                    draw.line(pts, fill=t["accent"], width=int(2.5 * s), joint="curve")
                for px, py in pts:
                    rad = int(3 * s)
                    draw.ellipse((px - rad, py - rad, px + rad, py + rad), fill=t["accent2"])
            else:
                for i in range(len(labels)):
                    x0 = left + i * bw + bw * 0.22
                    x1 = left + (i + 1) * bw - bw * 0.22
                    acc = 0.0
                    for nm in names:
                        v = values[nm][i]
                        if v <= 0:
                            continue
                        y1 = bottom - (acc + v) / maximum * (bottom - top)
                        y0 = bottom - acc / maximum * (bottom - top)
                        if y0 - y1 > s:
                            draw.rounded_rectangle((x0, y1, x1, y0), 3 * s, fill=colors[nm])
                        acc += v
        else:
            f = recap.font(10 * s, False, self.font_family)
            draw.text((w * s // 2, (top + bottom) // 2), "No activity in period yet",
                      fill=t["muted"], font=f, anchor="mm")
        f_lbl = recap.font(9 * s, False, self.font_family)
        stride = max(1, len(labels) // 4)
        for i in range(0, len(labels), stride):
            draw.text((left + (i + 0.5) * bw, bottom + 5 * s), labels[i],
                      fill=t["muted"], font=f_lbl, anchor="ma")
        small = img.resize((w, h), Image.LANCZOS)
        img.close()
        self._trend_photo = ImageTk.PhotoImage(small)
        small.close()
        self.trend_canvas.delete("all")
        self.trend_canvas.configure(bg=t["panel"])
        self.trend_canvas.create_image(0, 0, anchor="nw", image=self._trend_photo)

    def _draw_recap_games(self):
        if not hasattr(self, "recap_games_canvas") or not self.preview_data:
            return
        w = max(80, self.recap_games_canvas.winfo_width())
        h = max(60, self.recap_games_canvas.winfo_height())
        ranked = self.preview_data["games"][:5]
        sig = (tuple(ranked), self.preview_data["total"], self.ui_theme.get(), self.font_family, w, h)
        if sig == self._recap_games_sig and self._recap_games_photo is not None:
            return
        self._recap_games_sig = sig
        t = self.ui()
        sc = 2
        img = Image.new("RGBA", (w * sc, h * sc), _hex_rgb(t["panel"]) + (255,))
        draw = ImageDraw.Draw(img)
        f = recap.font(10 * sc, False, self.font_family)
        fb = recap.font(10 * sc, True, self.font_family)
        if not ranked:
            draw.text((w * sc // 2, h * sc // 2), "Games played in this period appear here",
                      fill=t["muted"], font=f, anchor="mm")
        else:
            max_sec = ranked[0][1] or 1
            total = max(1, self.preview_data["total"])
            cols = (t["accent"], t["accent3"], t["accent2"], t["ok"], "#ffb86c")
            row_h = (h * sc) // max(1, len(ranked))
            for i, (name, sec) in enumerate(ranked):
                yc = i * row_h + row_h // 2
                label = name if len(name) <= 22 else name[:21] + "…"
                draw.text((2 * sc, yc - 5 * sc), label, fill=t["fg"], font=fb, anchor="lm")
                pct = f"{core.duration(sec)} · {round(sec / total * 100)}%"
                draw.text((w * sc - 2 * sc, yc - 5 * sc), pct, fill=t["muted"], font=f, anchor="rm")
                bx0, bx1 = 2 * sc, w * sc - 2 * sc
                by = yc + 6 * sc
                bh = max(4 * sc, int(5 * sc))
                draw.rounded_rectangle((bx0, by - bh // 2, bx1, by + bh // 2), bh // 2, fill=t["surface"])
                fw = max(bh, int((bx1 - bx0) * sec / max_sec))
                draw.rounded_rectangle((bx0, by - bh // 2, bx0 + fw, by + bh // 2), bh // 2,
                                       fill=cols[i % len(cols)])
        small = img.resize((w, h), Image.LANCZOS)
        img.close()
        self._recap_games_photo = ImageTk.PhotoImage(small)
        small.close()
        self.recap_games_canvas.delete("all")
        self.recap_games_canvas.configure(bg=t["panel"])
        self.recap_games_canvas.create_image(0, 0, anchor="nw", image=self._recap_games_photo)

    def _draw_top_games(self):
        if not hasattr(self, "top_games_canvas"):
            return
        w = max(80, self.top_games_canvas.winfo_width())
        h = max(40, self.top_games_canvas.winfo_height())
        t = self.ui()
        totals = {}
        for s in getattr(self, "_filtered_sessions", []):
            totals[s["name"]] = totals.get(s["name"], 0) + max(0, s["end"] - s["start"])
        ranked = sorted(totals.items(), key=lambda x: -x[1])[:3]
        sig = (tuple(ranked), self.ui_theme.get(), self.font_family, w, h)
        if sig == self._top_games_sig and self._top_games_photo is not None:
            return
        self._top_games_sig = sig
        sc = 2
        img = Image.new("RGBA", (w * sc, h * sc), _hex_rgb(t["panel"]) + (255,))
        draw = ImageDraw.Draw(img)
        f = recap.font(10 * sc, False, self.font_family)
        fb = recap.font(10 * sc, True, self.font_family)
        if not ranked:
            draw.text((w * sc // 2, h * sc // 2), "Playtime breakdown appears here",
                      fill=t["muted"], font=f, anchor="mm")
        else:
            max_sec = ranked[0][1] or 1
            cols = (t["accent"], t["accent2"], t["ok"])
            row_h = (h * sc) // max(1, len(ranked))
            for i, (name, sec) in enumerate(ranked):
                yc = i * row_h + row_h // 2
                label = name if len(name) <= 18 else name[:17] + "…"
                draw.text((2 * sc, yc), label, fill=t["fg"], font=fb, anchor="lm")
                dur_txt = core.duration(sec)
                draw.text((w * sc - 2 * sc, yc), dur_txt, fill=t["muted"], font=f, anchor="rm")
                bx0, bx1 = int(w * 0.40 * sc), int(w * 0.80 * sc)
                if bx1 > bx0 + 10:
                    bh = max(4 * sc, int(5 * sc))
                    draw.rounded_rectangle((bx0, yc - bh // 2, bx1, yc + bh // 2), bh // 2, fill=t["surface"])
                    fw = max(bh, int((bx1 - bx0) * sec / max_sec))
                    draw.rounded_rectangle((bx0, yc - bh // 2, bx0 + fw, yc + bh // 2), bh // 2, fill=cols[i])
        small = img.resize((w, h), Image.LANCZOS)
        img.close()
        self._top_games_photo = ImageTk.PhotoImage(small)
        small.close()
        self.top_games_canvas.delete("all")
        self.top_games_canvas.configure(bg=t["panel"])
        self.top_games_canvas.create_image(0, 0, anchor="nw", image=self._top_games_photo)

    def current(self):
        a, b = core.period(self.period.get(), first=self.first.get(), last=self.last.get())
        data = core.stats(self.db.sessions(a, b), a, b)
        end = min(b - 1, time.time())
        first, last = (datetime.fromtimestamp(t).strftime("%d %b %Y") for t in (a, end))
        label = f"{self.period.get()}: {first}" + (f" to {last}" if last != first else "")
        if self.period.get().startswith("Past"):
            label = f"{self.period.get()}, up to {core.stamp(end)}"
        return a, b, data, label

    def image(self, data, label):
        return recap.render(data, label, self.theme.get(),
                            {k for k, v in self.show.items() if v.get()}, self.palette(),
                            self.chart_mode.get(), self.font_family, self.font_size / 10)

    def refresh(self):
        try:
            a, b, data, label = self.current()
        except ValueError as error:
            self.summary.config(text=f"Use dates like 2026-12-31. {error}")
            self.summary.pack(fill="x", pady=(self.px(6), 0))
            return
        self.summary.pack_forget()
        self.preview_data, self.preview_label = data, label
        self.schedule_preview()
        self._draw_trend_chart()
        self._draw_recap_games()
        self.last_refresh = time.monotonic()

        # Update Recap KPIs
        (_c0, _cap0, v0, s0, _) = self._recap_kpis[0]
        (_c1, _cap1, v1, s1, _) = self._recap_kpis[1]
        (_c2, _cap2, v2, s2, _) = self._recap_kpis[2]
        v0.config(text=core.duration(data["total"]))
        s0.config(text=f"{len(data['games'])} game{'s' * (len(data['games']) != 1)}")
        v1.config(text=str(len(data["sessions"])))
        s1.config(text="this period")
        if data["longest"]:
            v2.config(text=core.duration(data["longest"]["seconds"]))
            lname = data["longest"]["name"]
            s2.config(text=lname if len(lname) <= 15 else lname[:14] + "…")
        else:
            v2.config(text="—")
            s2.config(text="no sessions")

        if data["games"]:
            top_line = "  ·  ".join(f"{n} ({core.duration(sec)})" for n, sec in data["games"][:3])
            self.summary.config(text="Top: " + top_line)
        else:
            self.summary.config(text="No play recorded for this period yet.")

        self._period_bounds = (a, b)
        self._all_sessions = self.db.sessions(*((a, b) if self.only.get() else ()))
        self._populate_tree()

    def _populate_tree(self):
        raw = self._all_sessions
        query = self.search_var.get().strip().lower()
        filtered = [s for s in raw if not query or query in s["name"].lower()]
        key_fn = {
            "Game": lambda s: s["name"].lower(),
            "Started": lambda s: s["start"],
            "Duration": lambda s: s["end"] - s["start"],
            "Source": lambda s: s["source"].lower(),
        }.get(self._sort_col, lambda s: s["start"])
        filtered.sort(key=key_fn, reverse=self._sort_desc)
        self._filtered_sessions = filtered

        for name in ("Game", "Started", "Duration", "Source"):
            arrow = (" ▼" if self._sort_desc else " ▲") if self._sort_col == name else ""
            self.tree.heading(name, text=name.upper() + arrow)

        selected = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        self.shown = {str(s["id"]): s for s in filtered}
        for idx, (sid, s) in enumerate(self.shown.items()):
            tag = "even" if idx % 2 == 0 else "odd"
            self.tree.insert("", "end", iid=sid, tags=(tag,), values=(
                s["name"], core.stamp(s["start"]), core.duration(s["end"] - s["start"]), s["source"]))
        if selected and selected[0] in self.shown:
            self.tree.selection_set(selected[0])

        if filtered:
            self.empty_history.place_forget()
        else:
            self.empty_history.place(relx=0.5, rely=0.55, anchor="center")

        # Update History KPIs + Top games chart
        total_sec = sum(max(0, s["end"] - s["start"]) for s in filtered)
        games = {}
        for s in filtered:
            games[s["name"]] = games.get(s["name"], 0) + max(0, s["end"] - s["start"])
        top_game = max(games.items(), key=lambda x: x[1]) if games else None
        self._hist_kpis[0][2].config(text=str(len(filtered)))
        self._hist_kpis[0][3].config(text=f"{len(games)} game{'s' * (len(games) != 1)}")
        self._hist_kpis[1][2].config(text=core.duration(total_sec) if total_sec else "0m")
        self._hist_kpis[1][3].config(text="filtered total")
        if top_game:
            tname = top_game[0]
            self._hist_kpis[2][2].config(text=tname if len(tname) <= 11 else tname[:10] + "…")
            self._hist_kpis[2][3].config(text=core.duration(top_game[1]))
        else:
            self._hist_kpis[2][2].config(text="—")
            self._hist_kpis[2][3].config(text="none yet")
        self._draw_top_games()

    def _update_status_dot(self, state="idle"):
        t = self.ui()
        if state is True:
            state = "recording"
        elif state is False:
            state = "idle"
        if state == self._status_state and self._dot_photo is not None:
            return
        self._status_state = state
        col = t["accent2"] if state == "recording" else ("#ffb86c" if state == "paused" else t["ok"])
        sz = self.px(10)
        self._dot_photo = _rounded_img(sz, sz, sz // 2, col, _mix(col, "#ffffff", 0.35), 1)
        self.status_dot.configure(image=self._dot_photo, bg=t["panel"])

    def tick(self):
        try:
            if not self.paused:
                custom, found = self.db.custom(), {}
                for exe, path in winapi.windowed():
                    game = core.identify(exe, path, custom)
                    if game:
                        found[game[0]] = game[1]
                now = time.monotonic()
                self.tracker.tick(found, time.time(), now)
                active = set(self.tracker.active.values())
                if active:
                    marks = ",".join("?" for _ in active)
                    rows = self.db.rows(f"SELECT DISTINCT g.name FROM sessions s JOIN games g ON g.id=s.game WHERE s.id IN ({marks})", *active)
                    playing = sorted(r[0] for r in rows)
                    self._update_status_dot("recording")
                    self.status.config(text="Recording: " + ", ".join(playing))
                else:
                    self._update_status_dot("idle")
                    self.status.config(text="Watching for games. Keep PlayCard open (minimized is fine).")
                if active != self.seen or (active and now - self.last_refresh >= 60):
                    self.seen = active
                    self.refresh()
        except (OSError, sqlite3.Error) as error:
            self.status.config(text=f"Tracking problem, retrying: {error}")
        finally:
            self._tick_job = self.root.after(3000, self.tick)

    def selected(self, editing=True):
        picked = self.tree.selection()
        if not picked:
            messagebox.showinfo("PlayCard", "Select a session first.")
        elif editing and int(picked[0]) in self.tracker.active.values():
            messagebox.showinfo("PlayCard", "That session is still recording. Close the game first.")
        else:
            return self.shown[picked[0]]

    def _style_dialog(self, win, title):
        t = self.ui()
        win.title(title)
        win.configure(bg=t["bg"], padx=self.px(18), pady=self.px(16))
        win.transient(self.root)
        def _center():
            win.update_idletasks()
            rw, rh = self.root.winfo_width(), self.root.winfo_height()
            rx, ry = self.root.winfo_rootx(), self.root.winfo_rooty()
            ww, wh = win.winfo_reqwidth(), win.winfo_reqheight()
            x = max(20, rx + (rw - ww) // 2)
            y = max(20, ry + (rh - wh) // 2)
            win.geometry(f"+{x}+{y}")
        win.after(10, _center)
        return t

    def session_form(self, old=None):
        win = tk.Toplevel(self.root)
        t = self._style_dialog(win, "Edit session" if old else "Add session")
        win.grab_set()
        minutes = f"{(old['end'] - old['start']) / 60:.0f}" if old else "60"
        start = core.stamp(old["start"] if old else time.time() - 3600)
        initial = (old["name"] if old else "", start, minutes)
        tk.Label(win, text="Edit session" if old else "Add a session", bg=t["bg"], fg=t["fg"],
                 font=self.fnt(3, "bold")).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, self.px(10)))
        fields = []
        win.columnconfigure(1, weight=1)
        for row, (label, value) in enumerate(zip(("Game", "Started (YYYY-MM-DD HH:MM)", "Minutes"), initial), start=1):
            tk.Label(win, text=label, bg=t["bg"], fg=t["muted"], font=self.fnt(-1)).grid(
                row=row, column=0, sticky="w", padx=(0, self.px(12)), pady=self.px(4))
            box = ttk.Combobox(win, values=self.db.names(), width=28) if row == 1 else ttk.Entry(win, width=31)
            box.insert(0, value)
            box.grid(row=row, column=1, sticky="ew", pady=self.px(4))
            fields.append(box)

        def save():
            name, when, length = (f.get().strip() for f in fields)
            try:
                begin = old["start"] if old and when == start else datetime.strptime(when, "%Y-%m-%d %H:%M").timestamp()
                seconds = old["end"] - old["start"] if old and length == minutes else float(length) * 60
                if not name or not 0 < seconds <= 7 * 86400 or begin + seconds > time.time() + 60:
                    raise ValueError
            except ValueError:
                return messagebox.showerror("PlayCard", "Enter a game, a past start time and minutes "
                                            "(up to 7 days).", parent=win)
            if old:
                self.db.edit(old["id"], name, begin, begin + seconds)
            else:
                self.db.add_session(name, begin, begin + seconds)
            win.destroy()
            self.refresh()

        btns = tk.Frame(win, bg=t["bg"])
        btns.grid(row=4, column=0, columnspan=2, sticky="e", pady=(self.px(14), 0))
        PillButton(btns, "Cancel", command=win.destroy, variant="surface",
                   pad_x=self.px(14), pad_y=self.px(7), font_spec=self.fnt(-1, "bold"),
                   parent_bg=t["bg"], theme=t).pack(side="left", padx=(0, self.px(6)))
        PillButton(btns, "Save session", command=save, variant="primary",
                   pad_x=self.px(16), pad_y=self.px(7), font_spec=self.fnt(-1, "bold"),
                   parent_bg=t["bg"], theme=t).pack(side="left")
        win.bind("<Return>", lambda _e: save())
        win.bind("<Escape>", lambda _e: win.destroy())
        fields[0].focus_set()

    def add(self):
        self.session_form()

    def edit(self):
        old = self.selected()
        if old:
            self.session_form(old)

    def delete(self):
        s = self.selected()
        if s and messagebox.askyesno("Delete session", f"Delete this {s['name']} session? This can't be undone."):
            self.db.delete(s["id"])
            self.refresh()

    def rename(self):
        s = self.selected(editing=False)
        new = s and simpledialog.askstring("Rename game", "New name:", initialvalue=s["name"])
        if new and new.strip():
            self.db.rename(s["name"], new.strip())
            self.refresh()

    def ignore(self):
        s = self.selected(editing=False)
        if s and messagebox.askyesno("Stop tracking", f"Stop recording {s['name']}? Its history stays. "
                                     "Use 'Add running' to track it again."):
            self.db.ignore(s["name"])
            self.status.config(text=f"Stopped tracking {s['name']}. Existing history was kept.")

    def add_running(self):
        programs = sorted({exe for exe, _path in winapi.windowed() if exe.lower() != "playcard.exe"})
        win = tk.Toplevel(self.root)
        t = self._style_dialog(win, "Add running game")
        win.grab_set()
        tk.Label(win, text="Start the game first, then pick its program.",
                 bg=t["bg"], fg=t["muted"], font=self.fnt(-1)).pack(anchor="w", pady=(0, self.px(8)))
        box = tk.Listbox(win, width=44, height=14, bg=t["panel"], fg=t["fg"],
                         selectbackground=t["accent"], selectforeground=_contrast_fg(t["accent"]),
                         highlightthickness=1, highlightbackground=t["line"], relief="flat",
                         font=self.fnt(-1))
        box.insert("end", *programs)
        box.pack(fill="both", expand=True)

        def add():
            if box.curselection():
                exe = box.get(box.curselection()[0])
                default_name = Path(exe).stem
                name = simpledialog.askstring("Name", "Game name:", initialvalue=default_name, parent=win)
                if name and name.strip():
                    self.db.add_program(exe, name.strip())
                    self.status.config(text=f"Now tracking {name.strip()} ({exe}).")
                    win.destroy()

        box.bind("<Double-1>", lambda _e: add())
        win.bind("<Escape>", lambda _e: win.destroy())
        PillButton(win, "Track this program", command=add, variant="primary",
                   pad_x=self.px(16), pad_y=self.px(7), font_spec=self.fnt(-1, "bold"),
                   parent_bg=t["bg"], theme=t).pack(anchor="e", pady=(self.px(10), 0))

    def save_png(self):
        try:
            data, label = self.current()[2:]
        except ValueError as error:
            return messagebox.showerror("PlayCard", str(error))
        path = filedialog.asksaveasfilename(defaultextension=".png", initialfile="playcard-recap.png",
                                            filetypes=[("PNG image", "*.png")])
        if path:
            image = self.image(data, label)
            try:
                image.save(path, "PNG")
            except OSError as error:
                return messagebox.showerror("PlayCard", f"Could not save image:\n{error}")
            finally:
                image.close()
            self.status.config(text=f"Saved {path}")

    def palette(self):
        if self.theme.get() != "Custom":
            return recap.THEMES.get(self.theme.get(), recap.THEMES["Midnight"])
        bg, fg, accent = (self.colors[k] for k in ("background", "text", "accent"))
        return bg, _mix(bg, fg, 0.12), fg, _mix(fg, bg, 0.28), accent

    def theme_changed(self):
        if self.theme.get() != "Custom":
            bg, _panel, fg, _dim, accent = recap.THEMES[self.theme.get()]
            self.colors.update(background=bg, text=fg, accent=accent)
        self.preference_changed()

    def preference_changed(self):
        self.db.set_setting("theme", self.theme.get())
        self.db.set_setting("chart_mode", self.chart_mode.get())
        for key, value in self.colors.items():
            self.db.set_setting("color_" + key, value)
        self.apply_appearance(save=False)
        self.refresh()

    def apply_appearance(self, save=True):
        self._preview_sig = None
        self._trend_sig = None
        self._top_games_sig = None
        self._recap_games_sig = None
        self._status_state = None
        _IMG_CACHE.clear()
        _FONT_CACHE.clear()
        t = self.ui()
        bg, panel, fg, dim, accent = t["bg"], t["panel"], t["fg"], t["muted"], t["accent"]
        surface, line = t["surface"], t["line"]
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont", "TkCaptionFont",
                     "TkSmallCaptionFont", "TkIconFont", "TkTooltipFont", "TkFixedFont"):
            try:
                tkfont.nametofont(name).configure(family=self.font_family, size=self.font_size)
            except tk.TclError:
                pass

        style.configure("TEntry", fieldbackground=surface, foreground=fg, insertcolor=accent,
                        bordercolor=line, lightcolor=line, darkcolor=line, padding=(6, 5), borderwidth=1)
        style.configure("TCombobox", fieldbackground=surface, foreground=fg, background=surface,
                        arrowcolor=fg, bordercolor=line, lightcolor=line, darkcolor=line,
                        padding=(6, 5), borderwidth=1, selectbackground=panel, selectforeground=fg)
        style.map("TCombobox", fieldbackground=[("readonly", surface), ("!disabled", surface)],
                  foreground=[("readonly", fg), ("!disabled", fg)])
        style.configure("TSpinbox", fieldbackground=surface, foreground=fg, background=surface,
                        arrowcolor=fg, bordercolor=line, padding=(5, 4), borderwidth=1)
        row_h = max(self.px(32), tkfont.nametofont("TkDefaultFont").metrics("linespace") + self.px(14))
        style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        style.configure("Treeview", background=panel, fieldbackground=panel, foreground=fg,
                        rowheight=row_h, borderwidth=0, relief="flat", font=self.fnt(-1))
        style.configure("Treeview.Heading", background=t["bg2"], foreground=dim,
                        padding=(self.px(10), self.px(9)), relief="flat", borderwidth=0,
                        bordercolor=t["bg2"], lightcolor=t["bg2"], darkcolor=t["bg2"],
                        font=self.fnt(-2, "bold"))
        style.map("Treeview.Heading", background=[("active", surface)], foreground=[("active", fg)])
        style.map("Treeview", background=[("selected", _mix(panel, accent, 0.25))],
                  foreground=[("selected", fg)])
        style.configure("Vertical.TScrollbar", background=surface, troughcolor=panel,
                        bordercolor=panel, lightcolor=surface, darkcolor=surface,
                        arrowcolor=dim, borderwidth=0, relief="flat", gripcount=0, width=self.px(9))
        style.map("Vertical.TScrollbar", background=[("active", t["surface_hi"])])

        self.root.configure(background=bg)
        self.shell.configure(bg=bg)
        self.page_host.configure(bg=bg)
        self.recap_page.configure(bg=bg)
        self.history_page.configure(bg=bg)
        self.nav_outer.configure(bg=bg)
        self.status_outer.configure(bg=bg)
        self.control_canvas.configure(bg=bg)

        # Update cards
        for card in self._cards:
            parent_bg = card.master.cget("bg") if hasattr(card.master, "cget") else bg
            card.configure_style(t, parent_bg)

        # Update header widgets
        self._brand_photo = _brand_icon_img(self.px(28), accent, t["accent2"])
        self.brand_frame.configure(bg=panel)
        self.brand_icon.configure(image=self._brand_photo, bg=panel)
        self.brand_lbl.configure(bg=panel, fg=fg, font=self.fnt(3, "bold"))
        self.version_lbl.configure(bg=surface, fg=accent, font=self.fnt(-2, "bold"))
        self.seg_wrap.configure(bg=panel)
        self.topbar_right.configure(bg=panel)

        # Update statusbar
        self._update_status_dot("paused" if self.paused else ("recording" if self.tracker.active else "idle"))
        self.status.configure(bg=panel, fg=dim, font=self.fnt(-1))
        self.status_hint.configure(bg=panel, fg=dim, font=self.fnt(-2))

        # Update hero & frames
        for f in self._recap_bg_frames + self._hist_bg_frames:
            f.configure(bg=bg)
        for lbl in self._recap_eyebrows + self._hist_eyebrows:
            lbl.configure(bg=bg, fg=accent, font=self.fnt(-2, "bold"))
        for lbl in self._recap_titles_a + self._hist_titles_a:
            lbl.configure(bg=bg, fg=fg, font=self.fnt(11, "bold"))
        for lbl in self._recap_titles_b + self._hist_titles_b:
            lbl.configure(bg=bg, fg=t["accent2"], font=self.fnt(11, "bold"))

        # KPI cards
        for card, cap, val, sub, ckey in self._recap_kpis + self._hist_kpis:
            card.configure_style(t, bg)
            cap.configure(bg=panel, fg=dim, font=self.fnt(-2, "bold"))
            val.configure(bg=panel, fg=t[ckey], font=self.fnt(6, "bold"))
            sub.configure(bg=panel, fg=dim, font=self.fnt(-2))

        # Controls card internals
        for f in self._ctrl_frames:
            f.configure(bg=panel)
        for l in self._ctrl_labels:
            l.configure(bg=panel, fg=dim, font=self.fnt(-2, "bold"))
        self.summary.configure(bg=panel, fg=dim, font=self.fnt(-2))
        self.trend_meta.configure(bg=panel, fg=accent, font=self.fnt(-2, "bold"))
        self.trend_canvas.configure(bg=panel)
        if hasattr(self, "recap_games_canvas"):
            self.recap_games_canvas.configure(bg=panel)
        self._stage_hdr.configure(bg=panel)
        self.stage_title.configure(bg=panel, fg=accent, font=self.fnt(-2, "bold"))
        self.stage_badge.configure(bg=surface, fg=dim, font=self.fnt(-2))
        self.preview.configure(bg=t["bg2"])

        # History internals
        self._tg_label.configure(bg=panel, fg=dim, font=self.fnt(-2, "bold"))
        self.top_games_canvas.configure(bg=panel)
        self._hist_tb.configure(bg=panel)
        self._search_wrap.configure(bg=surface, highlightbackground=line, highlightcolor=accent)
        self._search_icon.configure(bg=surface, fg=dim, font=self.fnt(-2, "bold"))
        self._search_clear.configure(bg=surface, fg=dim, font=self.fnt(0, "bold"))
        self.search_entry.configure(bg=surface, fg=fg, insertbackground=accent, font=self.fnt(-1))
        self._hist_row_acts.configure(bg=panel)
        self._tv_wrap.configure(bg=panel)
        self.empty_history.configure(bg=panel, fg=dim, font=self.fnt(0))
        self.tree.tag_configure("even", background=panel, foreground=fg)
        self.tree.tag_configure("odd", background=_mix(panel, surface, 0.42), foreground=fg)

        # Buttons & toggles
        for btn, variant, delta, weight, pbg_fn in self._buttons:
            pbg = pbg_fn() if pbg_fn else bg
            btn.configure_style(t, pbg, self.fnt(delta, weight), variant=variant)
        for tr in self._toggles:
            tr.configure_style(t, panel, self.fnt(-1), self.scale)
        self._sync_chip_states()
        self.switch_page(self.active_page)

        if save:
            self.db.set_setting("font_family", self.font_family)
            self.db.set_setting("font_size", self.font_size)
            self.db.set_setting("theme", self.theme.get())
            self.db.set_setting("ui_theme", self.ui_theme.get())
            self.db.set_setting("chart_mode", self.chart_mode.get())
            for key, value in self.colors.items():
                self.db.set_setting("color_" + key, value)
        if getattr(self, "preview_data", None):
            self.schedule_preview()
            self._draw_trend_chart()
            self._draw_recap_games()
            self._draw_top_games()

    def change_font(self, delta):
        self.font_size = max(8, min(18, self.font_size + delta))
        self.apply_appearance()
        return "break"

    def appearance(self):
        if self._appearance_win and self._appearance_win.winfo_exists():
            self._appearance_win.lift()
            self._appearance_win.focus_force()
            return
        win = tk.Toplevel(self.root)
        self._appearance_win = win
        t = self._style_dialog(win, "Appearance")
        win.grab_set()
        win.columnconfigure(1, weight=1)
        win.resizable(False, False)
        win.bind("<Escape>", lambda _e: win.destroy())

        tk.Label(win, text="Appearance", bg=t["bg"], fg=t["fg"], font=self.fnt(4, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, self.px(10)))

        family = tk.StringVar(value=self.font_family)
        size = tk.IntVar(value=self.font_size)
        card = GlassCard(win, t["bg"], t, pad_x=self.px(14), pad_y=self.px(12),
                         radius=self.px(14), fill_key="panel", border_key="line")
        card.grid(row=1, column=0, columnspan=2, sticky="ew")
        cb = card.body
        cb.columnconfigure(1, weight=1)

        labels = []
        for r, txt in enumerate(("Font family", "Text size (Ctrl − / +)", "App style")):
            l = tk.Label(cb, text=txt, bg=t["panel"], fg=t["muted"], font=self.fnt(-1))
            l.grid(row=r, column=0, sticky="w", padx=(0, self.px(14)), pady=self.px(5))
            labels.append(l)

        ttk.Combobox(cb, textvariable=family, values=FONT_CHOICES, state="readonly", width=20).grid(
            row=0, column=1, sticky="ew", pady=self.px(5))
        ttk.Spinbox(cb, from_=8, to=18, textvariable=size, width=7).grid(
            row=1, column=1, sticky="w", pady=self.px(5))
        style_box = ttk.Combobox(cb, textvariable=self.ui_theme, values=tuple(UI_THEMES),
                                 state="readonly", width=20)
        style_box.grid(row=2, column=1, sticky="ew", pady=self.px(5))

        def on_style(_e=None):
            self.preference_changed()
            nt = self.ui()
            win.configure(bg=nt["bg"])
            card.configure_style(nt, nt["bg"])
            for l in labels:
                l.configure(bg=nt["panel"], fg=nt["muted"])
        style_box.bind("<<ComboboxSelected>>", on_style)

        tk.Label(win, text="CUSTOM RECAP CARD COLORS", bg=t["bg"], fg=t["muted"],
                 font=self.fnt(-2, "bold")).grid(row=2, column=0, columnspan=2, sticky="w",
                                                 pady=(self.px(12), self.px(5)))
        c_row = tk.Frame(win, bg=t["bg"])
        c_row.grid(row=3, column=0, columnspan=2, sticky="ew")
        swatches = {}
        for key, title in (("background", "Background"), ("text", "Text"), ("accent", "Accent")):
            def pick(color_key=key):
                chosen = colorchooser.askcolor(self.colors[color_key], parent=win)[1]
                if chosen:
                    if self.theme.get() != "Custom":
                        old = self.palette()
                        self.colors.update(background=old[0], text=old[2], accent=old[4])
                    self.colors[color_key] = chosen
                    self.theme.set("Custom")
                    swatches[color_key].configure(bg=chosen)
                    self.apply_appearance()
            wrap = tk.Frame(c_row, bg=t["bg"])
            wrap.pack(side="left", padx=(0, self.px(8)))
            sw = tk.Label(wrap, bg=self.colors[key], width=2, height=1, relief="solid", bd=1)
            sw.pack(side="left", padx=(0, self.px(4)))
            swatches[key] = sw
            PillButton(wrap, title, command=pick, variant="surface", pad_x=self.px(10), pad_y=self.px(5),
                       font_spec=self.fnt(-2, "bold"), parent_bg=t["bg"], theme=t).pack(side="left")

        def apply():
            self.font_family = family.get()
            try:
                self.font_size = max(8, min(18, int(size.get())))
            except (ValueError, tk.TclError):
                self.font_size = 10
            self.apply_appearance()
            self.refresh()
            win.destroy()

        PillButton(win, "Apply changes", command=apply, variant="primary",
                   pad_x=self.px(18), pad_y=self.px(8), font_spec=self.fnt(-1, "bold"),
                   parent_bg=t["bg"], theme=t).grid(row=4, column=1, sticky="e", pady=(self.px(14), 0))

    def import_backup(self):
        path = filedialog.askopenfilename(title="Import PlayCard JSON backup",
                                          filetypes=[("JSON backup", "*.json")])
        if not path:
            return
        try:
            imported, skipped = core.import_json(self.db, path)
        except (OSError, ValueError) as error:
            return messagebox.showerror("PlayCard", f"Could not import backup:\n{error}")
        self.refresh()
        msg = f"Imported {imported} session{'s' * (imported != 1)}"
        if skipped:
            msg += f" ({skipped} skipped as duplicate or invalid)"
        self.status.config(text=msg + ".")
        messagebox.showinfo("Import complete", msg + ".")

    def export(self, kind):
        path = filedialog.asksaveasfilename(defaultextension=kind, initialfile="playcard-history" + kind,
                                            filetypes=[(kind[1:].upper(), "*" + kind)])
        if path:
            try:
                core.export(self.db, path)
            except OSError as error:
                return messagebox.showerror("PlayCard", f"Could not save export:\n{error}")
            self.status.config(text=f"Saved {path}")

    def quit(self):
        for job in (self.pending, self._tick_job):
            if job:
                try:
                    self.root.after_cancel(job)
                except tk.TclError:
                    pass
        self.pending = self._tick_job = None
        try:
            self.tracker.close()
        finally:
            self.db.close()
            self.root.destroy()


def selftest():
    """Used by the build: open the real window in a temporary folder, resize it, then exit."""
    try:
        root = tk.Tk()
        app = App(root, Path(tempfile.mkdtemp()))
        errors = []
        root.report_callback_exception = lambda *error: errors.append(error)
        for size in ("800x500", "1400x900"):
            root.geometry(size)
            root.update()
            app.draw_preview()
            app._draw_trend_chart()
        app.switch_page("history")
        root.update()
        app._draw_top_games()
        app.toggle_pause()
        assert app.paused
        app.toggle_pause()
        assert not app.paused
        assert app.photo and not errors, errors
        app.quit()
        return 0
    except Exception:
        Path("selftest-error.txt").write_text(traceback.format_exc(), "utf-8")
        return 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        winapi.dpi_aware()
        sys.exit(selftest())
    winapi.dpi_aware()
    root = tk.Tk()
    if not winapi.single_instance():
        root.withdraw()
        messagebox.showinfo("PlayCard", "PlayCard is already running.")
    else:
        App(root, Path(os.environ["APPDATA"]) / "PlayCard")
        root.mainloop()
