"""Draws the shareable recap image."""
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont
from core import duration

# background, panel, text, muted, accent
THEMES = {"Midnight": ("#141a2e", "#222c4d", "#f4f6ff", "#a3aed0", "#7cc4ff"),
          "Paper": ("#f7f5ef", "#e8e4d8", "#1f2430", "#5d6678", "#2f6f62"),
          "Plum": ("#2b1b3d", "#432c5e", "#fff3ea", "#cfb4d6", "#ffb454")}

def font(size, bold=False):
    for name in ("segoeuib.ttf", "DejaVuSans-Bold.ttf") if bold else ("segoeui.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size)

def render(data, label, theme, show):
    bg, panel, fg, dim, accent = THEMES[theme]
    img = Image.new("RGB", (1080, 1800), bg)
    d = ImageDraw.Draw(img)

    def text(x, y, value, size, color=fg, bold=False, right=False, width=940):
        f = font(size, bold)
        while d.textlength(value, font=f) > width and len(value) > 1:
            value = value[:-2] + "…"
        d.text((x, y), value, font=f, fill=color, anchor="ra" if right else "la")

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
            g, s = len(data["games"]), len(data["sessions"])
            text(70, y, f"{g} game{'s' * (g != 1)}, {s} session{'s' * (s != 1)}", 42, bold=True)
            y += 90
        if "longest" in show:
            top = data["longest"]
            d.rounded_rectangle((60, y, 1020, y + 140), 18, fill=panel)
            text(90, y + 20, "Longest session", 26, dim)
            text(90, y + 65, top["name"], 40, bold=True, width=650)
            text(990, y + 65, duration(top["seconds"]), 40, accent, True, True)
            y += 180
        if "games" in show:
            text(70, y, "Time per game", 34, dim)
            y += 65
            for name, seconds in data["games"][:5]:
                text(70, y, name, 36, width=700)
                text(1010, y, duration(seconds), 36, right=True)
                d.rectangle((70, y + 54, 70 + max(6, 940 * seconds / data["games"][0][1]), y + 62), fill=accent)
                y += 92
            if len(data["games"]) > 5:
                text(70, y, f"and {len(data['games']) - 5} more", 28, dim)
                y += 50
            y += 30
        if "sessions" in show:
            text(70, y, "Latest sessions", 34, dim)
            y += 65
            for s in data["sessions"][-5:]:
                text(70, y, datetime.fromtimestamp(s["start"]).strftime("%a %d %b, %H:%M"), 30, dim)
                text(420, y, s["name"], 30, width=420)
                text(1010, y, duration(s["seconds"]), 30, right=True)
                y += 52
    height = max(1080, y + 110)
    text(1010, height - 65, "PlayCard", 26, dim, right=True)
    return img.crop((0, 0, 1080, height))
