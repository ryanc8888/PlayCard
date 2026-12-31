"""Render shareable session summaries and compact playtime charts."""
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont
from core import duration

THEMES = {
    "Midnight": ("#141a2e", "#222c4d", "#f4f6ff", "#a3aed0", "#7cc4ff"),
    "Paper": ("#f7f5ef", "#e8e4d8", "#1f2430", "#5d6678", "#2f6f62"),
    "Plum": ("#2b1b3d", "#432c5e", "#fff3ea", "#cfb4d6", "#ffb454"),
    "Custom": ("#141a2e", "#222c4d", "#f4f6ff", "#a3aed0", "#7cc4ff"),
}
SERIES = ("#7cc4ff", "#a98bff", "#ffb36b", "#54d6b0", "#ff7894", "#c2cee8")
FONT_FILES = {
    "Segoe UI": ("segoeui.ttf", "segoeuib.ttf"),
    "Arial": ("arial.ttf", "arialbd.ttf"),
    "Calibri": ("calibri.ttf", "calibrib.ttf"),
    "Consolas": ("consola.ttf", "consolab.ttf"),
    "Tahoma": ("tahoma.ttf", "tahomabd.ttf"),
}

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

def render(data, label, theme, show, palette=None, chart_mode="Stacked",
           font_family="Segoe UI", font_scale=1.0, scale=1.0):
    """Create a recap image. `scale` makes a small preview without a full-size copy."""
    bg, panel, fg, dim, accent = palette or THEMES[theme]
    sc = max(0.25, min(1.5, float(scale)))
    fs = max(0.65, min(1.6, float(font_scale)))
    width = round(1080 * sc)
    image = Image.new("RGB", (width, round(1800 * sc)), bg)
    draw = ImageDraw.Draw(image)
    p = lambda value: round(value * sc)

    def text(x, y, value, size, color=fg, bold=False, right=False, max_width=940):
        value = str(value)
        limit = p(max_width)
        f = font(p(size * fs), bold, font_family)
        while draw.textlength(value, font=f) > limit and len(value) > 2:
            value = value[:-2] + "…"
        draw.text((p(x), p(y)), value, font=f, fill=color,
                  anchor="ra" if right else "la")

    text(70, 70, "My play recap", 60, bold=True)
    text(70, 152, label, 30, dim)
    y = 235
    if not data["sessions"]:
        text(70, y, "No play recorded in this period", 40, dim)
        y += 90
    else:
        if "total" in show:
            text(70, y, duration(data["total"]), 130, accent, True)
            text(70, y + 160, "total game time", 30, dim)
            y += 235
        if "counts" in show:
            game_count, session_count = len(data["games"]), len(data["sessions"])
            text(70, y, f"{game_count} game{'s' * (game_count != 1)}, "
                         f"{session_count} session{'s' * (session_count != 1)}", 42, bold=True)
            y += 90
        if "longest" in show and data["longest"]:
            top = data["longest"]
            draw.rounded_rectangle((p(60), p(y), p(1020), p(y + 140)), p(18), fill=panel)
            text(90, y + 20, "Longest session", 26, dim)
            text(90, y + 65, top["name"], 40, bold=True, max_width=650)
            text(990, y + 65, duration(top["seconds"]), 40, accent, True, True)
            y += 180
        if "games" in show:
            text(70, y, "Time per game", 34, dim)
            y += 65
            for name, seconds in data["games"][:5]:
                text(70, y, name, 36, max_width=700)
                text(1010, y, duration(seconds), 36, right=True)
                if data["games"] and data["games"][0][1] > 0:
                    bar_width = max(6, 940 * seconds / data["games"][0][1])
                    draw.rounded_rectangle((p(70), p(y + 54), p(70 + bar_width), p(y + 62)),
                                           p(4), fill=accent)
                y += 92
            if len(data["games"]) > 5:
                text(70, y, f"and {len(data['games']) - 5} more", 28, dim)
                y += 50
            y += 30
        if "chart" in show:
            text(70, y, "Playtime over this period", 34, dim)
            y += 55
            names, values, colors, labels = buckets(data)
            left, right, top, bottom = 80, 1000, y, y + 190
            draw.line((p(left), p(bottom), p(right), p(bottom)), fill=dim, width=max(1, p(2)))
            maximum = max((sum(values[name][i] for name in names)
                           for i in range(len(labels))), default=0) or 1
            chart_mode = "Lines" if chart_mode == "Lines" else "Stacked"
            text(80, top - 28, duration(maximum), 18, dim, right=True, max_width=100)
            text(80, bottom - 8, "0m", 18, dim, right=True, max_width=100)
            points_by_name = {name: [] for name in names}
            bar_width = (right - left) / max(1, len(labels))
            for i, tick in enumerate(labels):
                x0 = left + i * bar_width + bar_width * 0.18
                x1 = left + (i + 1) * bar_width - bar_width * 0.18
                accumulated = 0
                for name in names:
                    value = values[name][i]
                    points_by_name[name].append((left + (i + 0.5) * bar_width,
                                                 bottom - value / maximum * (bottom - top)))
                    if chart_mode == "Stacked" and value:
                        y1 = bottom - (accumulated + value) / maximum * (bottom - top)
                        y0 = bottom - accumulated / maximum * (bottom - top)
                        draw.rectangle((p(x0), p(y1), p(x1), p(y0)), fill=colors[name])
                        accumulated += value
            if chart_mode == "Lines":
                for name, points in points_by_name.items():
                    scaled = [(p(x), p(y)) for x, y in points]
                    if len(scaled) > 1:
                        draw.line(scaled, fill=colors[name], width=max(2, p(4)), joint="curve")
                    for x, y_point in scaled:
                        radius = max(2, p(3))
                        draw.ellipse((x - radius, y_point - radius, x + radius, y_point + radius),
                                     fill=colors[name])
            label_stride = max(1, len(labels) // 6)
            for i in range(0, len(labels), label_stride):
                x = left + (i + 0.5) * bar_width
                text(x, bottom + 10, labels[i], 18, dim, max_width=bar_width + 8)
            legend_y = bottom + 42
            legend_x = left
            for name in names:
                draw.rounded_rectangle((p(legend_x), p(legend_y + 4), p(legend_x + 12),
                                        p(legend_y + 16)), p(3), fill=colors[name])
                text(legend_x + 18, legend_y, name, 18, dim, max_width=210)
                legend_x += min(260, max(120, len(name) * 10 + 45))
                if legend_x > 820:
                    legend_y += 28
                    legend_x = left
            y = legend_y + 48
        if "sessions" in show:
            text(70, y, "Latest sessions", 34, dim)
            y += 65
            for session in data["sessions"][-5:]:
                text(70, y, datetime.fromtimestamp(session["start"]).strftime("%a %d %b, %H:%M"),
                     30, dim, max_width=330)
                text(420, y, session["name"], 30, max_width=420)
                text(1010, y, duration(session["seconds"]), 30, right=True)
                y += 52
    height = max(1080, y + 110)
    text(1010, height - 65, "PlayCard", 26, dim, right=True)
    return image.crop((0, 0, width, p(height)))
