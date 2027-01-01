"""Render shareable session summaries and compact playtime charts."""
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont
from core import duration

THEMES = {
    "Midnight": ("#101326", "#1d2240", "#f4f6ff", "#a4add1", "#56d7eb"),
    "Paper": ("#f6f4ee", "#e9e4d8", "#1c202a", "#5f6778", "#2d6e62"),
    "Plum": ("#241634", "#38234f", "#fff2ea", "#cfb4d9", "#ff84b2"),
    "Custom": ("#101326", "#1d2240", "#f4f6ff", "#a4add1", "#56d7eb"),
}
SERIES = ("#56d7eb", "#9f84ff", "#ff68a8", "#4cdba8", "#ffb86c", "#9aa6c8")
FONT_FILES = {
    "Segoe UI": ("segoeui.ttf", "segoeuib.ttf"),
    "Arial": ("arial.ttf", "arialbd.ttf"),
    "Calibri": ("calibri.ttf", "calibrib.ttf"),
    "Consolas": ("consola.ttf", "consolab.ttf"),
    "Tahoma": ("tahoma.ttf", "tahomabd.ttf"),
}

def _hex_rgb(color):
    c = color.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))

def _mix(c1, c2, amount):
    a, b = _hex_rgb(c1), _hex_rgb(c2)
    return tuple(round(x * (1 - amount) + y * amount) for x, y in zip(a, b))

def _mix_hex(c1, c2, amount):
    r, g, b = _mix(c1, c2, amount)
    return f"#{r:02x}{g:02x}{b:02x}"

def _is_light(color):
    r, g, b = _hex_rgb(color)
    return (0.299 * r + 0.587 * g + 0.114 * b) > 155

def font(size, bold=False, family="Segoe UI"):
    files = FONT_FILES.get(family, FONT_FILES["Segoe UI"])
    for name in (files[1 if bold else 0], "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, max(9, int(size)))
        except OSError:
            pass
    return ImageFont.load_default()

def buckets(data):
    start, end = data.get("range_start", 0), data.get("range_end", 0)
    span = max(1, end - start)
    count = 12 if span <= 86400 else 7 if span <= 8 * 86400 else 12
    step = span / count
    top_names = [name for name, _ in data["games"][:5]]
    names = top_names + (["Other games"] if len(data["games"]) > 5 else [])
    values = {name: [0.0] * count for name in names}
    colors = {name: SERIES[i % (len(SERIES) - 1)] for i, name in enumerate(top_names)}
    if "Other games" in names:
        colors["Other games"] = SERIES[-1]
    for session in data["sessions"]:
        name = session["name"] if session["name"] in top_names else "Other games"
        if name not in values:
            continue
        first = max(0, min(count - 1, int((session["start"] - start) / step)))
        last = max(0, min(count - 1, int((session["end"] - start - 0.0001) / step)))
        for index in range(first, last + 1):
            left, right = start + index * step, start + (index + 1) * step
            values[name][index] += max(0, min(session["end"], right) - max(session["start"], left))
    labels = []
    for i in range(count):
        t = start + i * step
        labels.append(datetime.fromtimestamp(t).strftime("%H:%M") if span <= 86400
                      else datetime.fromtimestamp(t).strftime("%d %b"))
    return names, values, colors, labels

def _glow_background(width, height, bg, panel, accent):
    """Smooth layered gradient background with a soft corner glow."""
    light = _is_light(bg)
    top_col = _mix(bg, "#ffffff" if light else "#2a205c", 0.04 if light else 0.30)
    bot_col = _mix(bg, panel, 0.45)
    # Build tiny gradient and upscale with bilinear interpolation for speed & smoothness.
    gw, gh = 64, 96
    grad = Image.new("RGB", (gw, gh))
    px = grad.load()
    ac_rgb = _hex_rgb(accent)
    for y in range(gh):
        ty = y / max(1, gh - 1)
        base_r = top_col[0] * (1 - ty) + bot_col[0] * ty
        base_g = top_col[1] * (1 - ty) + bot_col[1] * ty
        base_b = top_col[2] * (1 - ty) + bot_col[2] * ty
        for x in range(gw):
            tx = x / max(1, gw - 1)
            # Subtle radial glow near top-right
            dx, dy = (tx - 0.82) * 1.15, (ty - 0.08) * 1.5
            glow = max(0.0, 1.0 - (dx * dx + dy * dy) * 2.2) ** 2
            strength = glow * (0.09 if light else 0.28)
            r = min(255, max(0, round(base_r * (1 - strength) + ac_rgb[0] * strength)))
            g = min(255, max(0, round(base_g * (1 - strength) + ac_rgb[1] * strength)))
            b = min(255, max(0, round(base_b * (1 - strength) + ac_rgb[2] * strength)))
            px[x, y] = (r, g, b)
    return grad.resize((width, height), Image.BILINEAR)

def render(data, label, theme, show, palette=None, chart_mode="Stacked",
           font_family="Segoe UI", font_scale=1.0, scale=1.0):
    """Create a recap image. `scale` makes a small preview without a full-size copy."""
    bg, panel, fg, dim, accent = palette or THEMES.get(theme, THEMES["Midnight"])
    light = _is_light(bg)
    border = _mix_hex(panel, fg, 0.14 if light else 0.16)
    card_bg = _mix_hex(bg, panel, 0.82)
    accent2 = _mix_hex(accent, "#ff68a8" if not light else "#4c6ef5", 0.50)
    sc = max(0.25, min(1.5, float(scale)))
    fs = max(0.65, min(1.6, float(font_scale)))
    width = round(1080 * sc)
    # Estimate canvas height tightly from enabled sections instead of always allocating 1920px RGBA.
    est_h = 260
    if not data["sessions"]:
        est_h += 540
    else:
        if "total" in show:
            est_h += 250
        if "counts" in show or ("longest" in show and data["longest"]):
            est_h += 160 + (125 if "longest" in show and data["longest"] else 0)
        if "games" in show:
            n_g = min(5, len(data["games"]))
            est_h += 116 + n_g * 82 + (46 if len(data["games"]) > 5 else 0)
        if "chart" in show:
            est_h += 420
        if "sessions" in show:
            est_h += 116 + min(5, len(data["sessions"])) * 58
    canvas_h = round(max(1080, est_h + 120) * sc)
    p = lambda value: round(value * sc)

    # First calculate layout height by drawing onto a RGBA overlay, then composite onto gradient bg.
    overlay = Image.new("RGBA", (width, canvas_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    def text(x, y, value, size, color=fg, bold=False, right=False, center=False, max_width=940):
        value = str(value)
        limit = p(max_width)
        f = font(p(size * fs), bold, font_family)
        while draw.textlength(value, font=f) > limit and len(value) > 2:
            value = value[:-2] + "…"
        anchor = "ma" if center else ("ra" if right else "la")
        draw.text((p(x), p(y)), value, font=f, fill=color, anchor=anchor)

    def card(x0, y0, x1, y1, radius=24, fill=card_bg, outline=border, outline_w=2):
        draw.rounded_rectangle((p(x0), p(y0), p(x1), p(y1)), p(radius),
                               fill=fill, outline=outline, width=max(1, p(outline_w)))

    # Top accent pill bar
    draw.rounded_rectangle((p(64), p(48), p(180), p(56)), p(4), fill=accent)
    draw.rounded_rectangle((p(190), p(48), p(246), p(56)), p(4), fill=accent2)
    text(1016, 38, "PLAYCARD", 22, accent, True, True, max_width=240)

    # Header
    text(64, 80, "My play recap", 64, bold=True, max_width=950)
    text(64, 166, label, 28, dim, max_width=950)

    y = 238
    if not data["sessions"]:
        card(64, y, 1016, y + 480, radius=30)
        cx, cy = 540, y + 150
        draw.ellipse((p(cx - 56), p(cy - 56), p(cx + 56), p(cy + 56)),
                     fill=_mix_hex(panel, accent, 0.20), outline=accent, width=max(1, p(3)))
        draw.polygon([(p(cx - 16), p(cy - 24)), (p(cx - 16), p(cy + 24)), (p(cx + 26), p(cy))],
                     fill=accent)
        text(540, y + 244, "No play recorded in this period", 38, fg, True, center=True, max_width=820)
        text(540, y + 306, "Launch a tracked game or add a session in History", 24, dim, center=True, max_width=820)
        text(540, y + 348, "to generate a shareable recap card.", 24, dim, center=True, max_width=820)
        # subtle decorative mini bars
        bar_heights = (24, 48, 36, 70, 52, 84, 42)
        bx0 = 540 - len(bar_heights) * 26
        for i, bh in enumerate(bar_heights):
            col = _mix_hex(panel, accent, 0.22 + (i % 2) * 0.14)
            draw.rounded_rectangle((p(bx0 + i * 52), p(y + 440 - bh // 2),
                                    p(bx0 + i * 52 + 32), p(y + 440)), p(6), fill=col)
        y += 520
    else:
        # Hero Total + KPI strip
        if "total" in show:
            card(64, y, 1016, y + 220, radius=28)
            draw.rounded_rectangle((p(64), p(y + 28), p(74), p(y + 192)), p(5), fill=accent)
            text(106, y + 28, "TOTAL PLAYTIME", 22, dim, True, max_width=400)
            text(104, y + 62, duration(data["total"]), 118, fg, True, max_width=700)
            avg_per_session = data["total"] / max(1, len(data["sessions"]))
            pill_x0, pill_y0, pill_x1, pill_y1 = 724, y + 72, 980, y + 150
            draw.rounded_rectangle((p(pill_x0), p(pill_y0), p(pill_x1), p(pill_y1)), p(22),
                                   fill=_mix_hex(panel, accent, 0.20), outline=_mix_hex(border, accent, 0.45),
                                   width=max(1, p(2)))
            text(852, pill_y0 + 13, "AVG SESSION", 18, dim, True, center=True, max_width=230)
            text(852, pill_y0 + 38, duration(avg_per_session), 28, accent, True, center=True, max_width=230)
            y += 250

        if "counts" in show or ("longest" in show and data["longest"]):
            tiles = []
            if "counts" in show:
                tiles.append(("GAMES", str(len(data["games"])), accent))
                tiles.append(("SESSIONS", str(len(data["sessions"])), accent2))
            if "longest" in show and data["longest"]:
                tiles.append(("LONGEST", duration(data["longest"]["seconds"]), SERIES[3]))
            gap = 20
            tw = (952 - gap * (len(tiles) - 1)) / len(tiles)
            for i, (cap, val, col) in enumerate(tiles):
                tx0 = 64 + i * (tw + gap)
                card(tx0, y, tx0 + tw, y + 130, radius=22)
                text(tx0 + 28, y + 24, cap, 20, dim, True, max_width=tw - 48)
                text(tx0 + 28, y + 58, val, 48, col, True, max_width=tw - 48)
            y += 156
            if "longest" in show and data["longest"]:
                top = data["longest"]
                card(64, y, 1016, y + 92, radius=20)
                text(94, y + 28, "Longest run:", 24, dim, max_width=220)
                text(255, y + 26, top["name"], 28, fg, True, max_width=540)
                text(986, y + 26, duration(top["seconds"]), 28, accent, True, True, max_width=190)
                y += 120

        if "games" in show:
            top_games = data["games"][:5]
            extra = len(data["games"]) - 5
            block_h = 84 + len(top_games) * 82 + (42 if extra > 0 else 0)
            card(64, y, 1016, y + block_h, radius=26)
            text(96, y + 28, "TIME PER GAME", 22, dim, True, max_width=400)
            gy = y + 76
            max_sec = top_games[0][1] if top_games else 1
            for idx, (name, seconds) in enumerate(top_games):
                col = SERIES[idx % (len(SERIES) - 1)]
                pct = f"{round(seconds / max(1, data['total']) * 100)}%"
                text(96, gy, name, 30, fg, True, max_width=640)
                text(984, gy + 2, f"{duration(seconds)}  ·  {pct}", 26, dim, right=True, max_width=260)
                # track
                draw.rounded_rectangle((p(96), p(gy + 46), p(984), p(gy + 60)), p(7),
                                       fill=_mix_hex(bg, panel, 0.35))
                bw = max(18, round(888 * seconds / max(1, max_sec)))
                draw.rounded_rectangle((p(96), p(gy + 46), p(96 + bw), p(gy + 60)), p(7), fill=col)
                gy += 82
            if extra > 0:
                text(96, gy + 2, f"+ {extra} more game{'s' * (extra != 1)}", 22, dim, max_width=500)
            y += block_h + 26

        if "chart" in show:
            names, values, colors, labels = buckets(data)
            legend_rows = max(1, (len(names) + 2) // 3)
            chart_card_h = 310 + (legend_rows - 1) * 32
            card(64, y, 1016, y + chart_card_h, radius=26)
            text(96, y + 26, "PLAYTIME TREND", 22, dim, True, max_width=400)
            left, right, top, bottom = 148, 980, y + 82, y + 236
            maximum = max((sum(values[name][i] for name in names)
                           for i in range(len(labels))), default=0) or 1
            grid_col = _mix_hex(bg, fg, 0.10)
            for frac in (0.0, 0.5, 1.0):
                gy = bottom - frac * (bottom - top)
                draw.line((p(left), p(gy), p(right), p(gy)), fill=grid_col, width=max(1, p(2)))
            text(left - 14, top - 12, duration(maximum), 18, dim, right=True, max_width=76)
            text(left - 14, bottom - 12, "0m", 18, dim, right=True, max_width=76)
            mode = "Lines" if chart_mode == "Lines" else "Stacked"
            bar_w = (right - left) / max(1, len(labels))
            if mode == "Stacked":
                for i in range(len(labels)):
                    x0 = left + i * bar_w + bar_w * 0.22
                    x1 = left + (i + 1) * bar_w - bar_w * 0.22
                    acc = 0.0
                    for name in names:
                        val = values[name][i]
                        if val <= 0:
                            continue
                        y1 = bottom - (acc + val) / maximum * (bottom - top)
                        y0 = bottom - acc / maximum * (bottom - top)
                        if y0 - y1 >= 2:
                            draw.rounded_rectangle((p(x0), p(y1), p(x1), p(y0)), p(5), fill=colors[name])
                        acc += val
            else:
                # Smooth total area glow underneath lines
                totals = [sum(values[n][i] for n in names) for i in range(len(labels))]
                poly = [(p(left + (i + 0.5) * bar_w), p(bottom - t / maximum * (bottom - top)))
                        for i, t in enumerate(totals)]
                if len(poly) > 1:
                    ac_rgb = _hex_rgb(accent)
                    area = poly + [(poly[-1][0], p(bottom)), (poly[0][0], p(bottom))]
                    draw.polygon(area, fill=(ac_rgb[0], ac_rgb[1], ac_rgb[2], 38))
                for name in names:
                    pts = [(p(left + (i + 0.5) * bar_w), p(bottom - values[name][i] / maximum * (bottom - top)))
                           for i in range(len(labels))]
                    if len(pts) > 1:
                        draw.line(pts, fill=colors[name], width=max(2, p(4)), joint="curve")
                    for px, py in pts:
                        rad = max(2, p(4))
                        draw.ellipse((px - rad, py - rad, px + rad, py + rad), fill=colors[name])
            stride = max(1, len(labels) // 6)
            for i in range(0, len(labels), stride):
                text(left + (i + 0.5) * bar_w, bottom + 10, labels[i], 18, dim, center=True, max_width=bar_w * stride)
            ly = bottom + 44
            for i, name in enumerate(names):
                col_i = i % 3
                if i > 0 and col_i == 0:
                    ly += 30
                lx = 96 + col_i * 295
                draw.rounded_rectangle((p(lx), p(ly + 5), p(lx + 14), p(ly + 19)), p(4), fill=colors[name])
                text(lx + 24, ly, name, 20, dim, max_width=255)
            y += chart_card_h + 26

        if "sessions" in show:
            latest = list(reversed(data["sessions"][-5:]))
            sh = 82 + len(latest) * 58
            card(64, y, 1016, y + sh, radius=26)
            text(96, y + 26, "LATEST SESSIONS", 22, dim, True, max_width=400)
            sy = y + 74
            for i, session in enumerate(latest):
                if i > 0:
                    draw.line((p(96), p(sy - 10), p(984), p(sy - 10)),
                              fill=_mix_hex(bg, fg, 0.08), width=max(1, p(1)))
                text(96, sy, datetime.fromtimestamp(session["start"]).strftime("%a %d %b · %H:%M"),
                     24, dim, max_width=290)
                text(400, sy, session["name"], 26, fg, True, max_width=420)
                text(984, sy, duration(session["seconds"]), 26, accent, True, True, max_width=160)
                sy += 58
            y += sh + 26

    height = max(1080, y + 92)
    draw.line((p(64), p(height - 76), p(1016), p(height - 76)),
              fill=_mix_hex(bg, fg, 0.10), width=max(1, p(1)))
    text(64, height - 56, "Generated locally by PlayCard", 21, dim, max_width=600)
    text(1016, height - 56, "PlayCard", 22, accent, True, True, max_width=200)

    final_h = p(height)
    bg_img = _glow_background(width, final_h, bg, panel, accent).convert("RGBA")
    cropped = overlay.crop((0, 0, width, min(overlay.height, final_h)))
    overlay.close()
    if cropped.height < final_h:
        bg_img.alpha_composite(cropped, (0, 0))
        out = bg_img
    else:
        out = Image.alpha_composite(bg_img, cropped)
        bg_img.close()
    cropped.close()
    rgb = out.convert("RGB")
    out.close()
    return rgb
