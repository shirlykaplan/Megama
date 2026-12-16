"""
ערכת עיצוב משותפת ל-StudyFlow: צבעים, גרדיאנטים וכרטיסים מעוגלים עם צל.
"""

import tkinter as tk

BG_TOP = "#1b1033"
BG_BOTTOM = "#0b0616"
CARD_BG = "#1c1630"
SHADOW = "#05030a"
ACCENT = "#8b5cf6"
ACCENT_HOVER = "#a378ff"
ACCENT_DARK = "#6d3ff0"
TEXT_LIGHT = "#f5f3ff"
TEXT_MUTED = "#9d93c2"
INPUT_BG = "#2a2248"
ERROR = "#ff6b81"
SUCCESS = "#4ade80"

FONT_TITLE = ("Segoe UI", 34, "bold")
FONT_SUBTITLE = ("Segoe UI", 11)
FONT_LABEL = ("Segoe UI", 10)
FONT_INPUT = ("Segoe UI", 12)
FONT_BUTTON = ("Segoe UI", 12, "bold")
FONT_SECTION = ("Segoe UI", 14, "bold")


def _hex_to_rgb(hex_color: str):
    hex_color = hex_color.lstrip("#")
    return tuple(int(hex_color[i:i + 2], 16) for i in (0, 2, 4))


def _rgb_to_hex(rgb):
    return "#%02x%02x%02x" % rgb


def draw_vertical_gradient(canvas: tk.Canvas, width: int, height: int, top: str, bottom: str):
    top_rgb = _hex_to_rgb(top)
    bottom_rgb = _hex_to_rgb(bottom)
    for y in range(height):
        t = y / max(height - 1, 1)
        rgb = tuple(int(top_rgb[i] + (bottom_rgb[i] - top_rgb[i]) * t) for i in range(3))
        canvas.create_line(0, y, width, y, fill=_rgb_to_hex(rgb))


def rounded_rect(canvas: tk.Canvas, x1, y1, x2, y2, radius=24, **kwargs):
    points = [
        x1 + radius, y1,
        x2 - radius, y1,
        x2, y1,
        x2, y1 + radius,
        x2, y2 - radius,
        x2, y2,
        x2 - radius, y2,
        x1 + radius, y2,
        x1, y2,
        x1, y2 - radius,
        x1, y1 + radius,
        x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, **kwargs)


def draw_card_with_shadow(canvas: tk.Canvas, x1, y1, x2, y2, radius=28, shadow_offset=10):
    rounded_rect(
        canvas, x1 + shadow_offset, y1 + shadow_offset, x2 + shadow_offset, y2 + shadow_offset,
        radius=radius, fill=SHADOW, outline="",
    )
    rounded_rect(canvas, x1, y1, x2, y2, radius=radius, fill=CARD_BG, outline="")


def style_entry(entry: tk.Entry):
    entry.configure(
        bg=INPUT_BG,
        fg=TEXT_LIGHT,
        insertbackground=TEXT_LIGHT,
        relief="flat",
        font=FONT_INPUT,
        highlightthickness=1,
        highlightbackground=INPUT_BG,
        highlightcolor=ACCENT,
    )


def make_hover_button(parent, text, command, bg=ACCENT, hover=ACCENT_HOVER, fg=TEXT_LIGHT, **kwargs):
    btn = tk.Button(
        parent,
        text=text,
        command=command,
        bg=bg,
        fg=fg,
        activebackground=hover,
        activeforeground=fg,
        relief="flat",
        font=FONT_BUTTON,
        cursor="hand2",
        bd=0,
        padx=18,
        pady=10,
        **kwargs,
    )
    btn.bind("<Enter>", lambda e: btn.config(bg=hover))
    btn.bind("<Leave>", lambda e: btn.config(bg=bg))
    return btn
