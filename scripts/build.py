#!/usr/bin/env python3
"""Draws the pictures of the profile page: assets/*-light.svg and assets/*-dark.svg.

Run:  uv run --with fonttools --with brotli --with uharfbuzz scripts/build.py
Text becomes outlines, because an SVG shown as an image cannot load a font file.
Every picture needs its words again in README.md, as alt text.
"""
import io
import math
import re
from html import escape
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

ASSETS = Path(__file__).resolve().parent.parent / "assets"

# The palette of avtak.dev (its DESIGN.md): espresso or oat milk, and one accent, crema.
THEMES = {
    "dark": dict(bg="#15100c", bg2="#1c1611", surface="#201913", ink="#f4ece1", muted="#b3a595",
                 line="#3a2e23", accent="#e07a3f", soft="#3a2417", live="#22c55e", cup="#f4ece1", cup2="#d9cbb8"),
    "light": dict(bg="#f6efe4", bg2="#efe4d4", surface="#fffaf2", ink="#2a1d14", muted="#6e5a47",
                  line="#dccbb3", accent="#a84a17", soft="#f3dcc9", live="#15803d", cup="#fffaf2", cup2="#e4d3bc"),
}


class Face:
    def __init__(self, file, **axes):
        tt = TTFont(ASSETS / "fonts" / file)
        tt.flavor = None
        raw = io.BytesIO()
        tt.save(raw)
        self.font = hb.Font(hb.Face(raw.getvalue()))
        self.font.set_variations(axes)
        self.upem = self.font.face.upem
        self.key = re.sub(r"\W", "", file[:2] + "".join(f"{v:g}" for v in axes.values()))

    def shape(self, text):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.font, buf)
        return list(zip(buf.glyph_infos, buf.glyph_positions))

    def width(self, text, size):
        return sum(p.x_advance for _, p in self.shape(text)) * size / self.upem


SANS = Face("google-sans-flex.woff2", wght=450)
SEMI = Face("google-sans-flex.woff2", wght=600)
BOLD = Face("google-sans-flex.woff2", wght=750)
SERIF = Face("literata-italic.woff2", opsz=24)


class Picture:
    def __init__(self, w, h, theme, title):
        self.w, self.h, self.c, self.title = w, h, THEMES[theme], title
        self.glyphs, self.body, self.style = {}, [], ""

    def add(self, markup):
        self.body.append(markup)

    def text(self, x, y, words, size, face=SANS, fill="ink", anchor="start"):
        if anchor != "start":
            x -= face.width(words, size) / (2 if anchor == "middle" else 1)
        scale, pen_x, uses = size / face.upem, 0, []
        for info, pos in face.shape(words):
            name = f"{face.key}-{info.codepoint}"
            if name not in self.glyphs:
                pen = SVGPathPen(None, ntos=lambda v: f"{v:.0f}")
                face.font.draw_glyph_with_pen(info.codepoint, pen)
                self.glyphs[name] = pen.getCommands()
            if self.glyphs[name]:
                uses.append(f'<use href="#{name}" x="{pen_x + pos.x_offset:.0f}"/>')
            pen_x += pos.x_advance
        self.add(f'<g fill="{self.c.get(fill, fill)}" transform="translate({x:.1f} {y:.1f}) '
                 f'scale({scale:.5f} {-scale:.5f})">{"".join(uses)}</g>')
        return pen_x * scale

    def wrap(self, x, y, words, size, width, leading, face=SANS, fill="ink"):
        line = ""
        for word in words.split():
            longer = f"{line} {word}".strip()
            if face.width(longer, size) > width:
                self.text(x, y, line, size, face, fill)
                y, line = y + leading, word
            else:
                line = longer
        self.text(x, y, line, size, face, fill)
        return y

    def icon(self, name, x, y, size, rounded=True):
        src = (ASSETS / f"icon-{name}.svg").read_text()
        box = float(re.search(r'viewBox="0 0 (\S+)', src)[1])
        inner = re.sub(r"<!--.*?-->", "", re.search(r"<svg[^>]*>(.*)</svg>", src, re.S)[1], flags=re.S)
        inner = re.sub(r"\s+", " ", inner)
        for i in set(re.findall(r'id="([^"]+)"', inner)):
            inner = inner.replace(f'id="{i}"', f'id="{name}-{i}"').replace(f"url(#{i})", f"url(#{name}-{i})")
        clip = ""
        if rounded:
            self.add(f'<clipPath id="{name}-clip"><rect width="{box}" height="{box}" rx="{box * .22}"/></clipPath>')
            clip = f' clip-path="url(#{name}-clip)"'
        self.add(f'<g transform="translate({x} {y}) scale({size / box:.4f})"><g{clip}>{inner}</g></g>')

    def rect(self, x, y, w, h, r=0, fill="surface", stroke=None, extra=""):
        line = f' stroke="{self.c.get(stroke, stroke)}"' if stroke else ""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" '
                 f'fill="{self.c.get(fill, fill)}"{line} {extra}/>')

    def bean(self, x, y, s, angle, fill, opacity, cut="bg"):
        self.add(f'<g transform="translate({x:.0f} {y:.0f}) rotate({math.degrees(angle):.0f}) scale({s:.2f})" '
                 f'opacity="{opacity:.2f}"><ellipse rx="1" ry=".68" fill="{self.c[fill]}"/>'
                 f'<path d="M-.82 0C-.3-.34 .3 .34 .82 0" fill="none" stroke="{self.c[cut]}" '
                 f'stroke-width=".18" stroke-linecap="round"/></g>')

    def save(self, name, theme):
        defs = "".join(f'<path id="{k}" d="{d}"/>' for k, d in self.glyphs.items() if d)
        style = f"<style>{self.style}</style>" if self.style else ""
        (ASSETS / f"{name}-{theme}.svg").write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" '
            f'height="{self.h}" role="img"><title>{escape(self.title)}</title>{style}<defs>{defs}</defs>'
            f'{"".join(self.body)}</svg>\n')


def banner(theme):
    p = Picture(1200, 360, theme, "Hassan Hassanzadeh Aliabadi, data scientist and ML engineer in Leipzig")
    c = p.c
    p.add(f'<clipPath id="frame"><rect width="1200" height="360" rx="20"/></clipPath><g clip-path="url(#frame)">')
    p.rect(0, 0, 1200, 360, fill="bg")
    # Every bean turns toward the cup, and swells near it.
    cup_x, cup_y = 968, 190
    for row in range(12):
        for col in range(40):
            x, y = 15 + col * 30, 15 + row * 30
            if x < 730 and 70 < y < 290:
                continue                      # the words
            near = max(0, 1 - math.hypot(x - cup_x, y - cup_y) / 300)
            if abs(x - cup_x - 14) < 138 and 108 < y < 305 or abs(x - cup_x) < 60 and 20 < y < 110:
                continue                      # the cup and its steam
            p.bean(x, y, 4 + near * 6, math.atan2(cup_y - y, cup_x - x),
                   "accent" if near > .3 else "ink", .16 + near * .75)
    # The cup
    p.add(f'<ellipse cx="{cup_x}" cy="286" rx="138" ry="15" fill="{c["cup2"]}"/>'
          f'<ellipse cx="{cup_x}" cy="281" rx="138" ry="14" fill="{c["cup"]}" stroke="{c["line"]}"/>'
          f'<path d="M1048 158C1106 146 1116 222 1032 226" fill="none" stroke="{c["cup2"]}" stroke-width="15" stroke-linecap="round"/>'
          f'<path d="M880 140H1056C1056 220 1030 276 968 276S880 220 880 140Z" fill="{c["cup"]}" stroke="{c["line"]}"/>'
          f'<path d="M1000 140H1056C1056 220 1030 276 968 276C1004 262 1012 200 1000 140Z" fill="{c["cup2"]}" opacity=".55"/>'
          f'<ellipse cx="{cup_x}" cy="140" rx="88" ry="17" fill="{c["cup2"]}"/>'
          f'<ellipse cx="{cup_x}" cy="142" rx="78" ry="12.500" fill="#5b3420"/>'
          f'<ellipse cx="{cup_x - 8}" cy="142" rx="46" ry="6" fill="#e07a3f" opacity=".75"/>')
    for i, x in enumerate((940, 968, 996)):
        p.add(f'<path class="s s{i}" d="M{x} 118C{x - 16} 98 {x + 16} 82 {x} 62S{x - 10} 40 {x} 26" fill="none" '
              f'stroke="{c["muted"]}" stroke-width="4" stroke-linecap="round" opacity=".5"/>')
    p.style = ("@keyframes rise{0%,100%{opacity:.15;transform:translateY(5px)}50%{opacity:.6;transform:translateY(-5px)}}"
               ".s{animation:rise 5s ease-in-out infinite}.s1{animation-delay:-1.700s}.s2{animation-delay:-3.300s}"
               "@media(prefers-reduced-motion:reduce){.s{animation:none}}")
    p.text(64, 138, "Hassan", 76, BOLD)
    p.text(64, 204, "Hassanzadeh Aliabadi", 50, BOLD)
    p.text(66, 258, "Data scientist and ML engineer in Leipzig", 29, SANS, "muted")
    p.add("</g>")
    p.rect(.5, .5, 1199, 359, 20, "none", "line")
    p.save("banner", theme)


W, H = 406, 296


def card(theme, name, eyebrow, title, words, chips, art, live=False):
    p = Picture(W, H, theme, title)
    p.add(f'<clipPath id="frame"><rect width="{W}" height="{H}" rx="16"/></clipPath><g clip-path="url(#frame)">')
    p.rect(0, 0, W, H, fill="surface")
    p.rect(0, 0, W, 112, fill="bg2")
    art(p)
    p.add("</g>")
    x = 22
    if live:
        p.add(f'<circle cx="27" cy="135" r="4.500" fill="{p.c["live"]}"/>')
        x = 38
    p.text(x, 139.5, eyebrow, 13, SEMI, "accent")
    p.text(22, 170, title, 25, BOLD)
    p.wrap(22, 197, words, 15.5, W - 42, 21.5)
    p.text(22, H - 18, chips, 13, SANS, "muted")
    p.rect(.5, .5, W - 1, H - 1, 16, "none", "line")
    p.save(name, theme)


def art_penjing(p):
    # Where the updates come from, as labels on the way to one pot.
    p.icon("penjing", 300, 10, 92, rounded=False)
    x = y = 0
    for i, word in enumerate(("dnf", "apt", "zypper", "pacman", "Flatpak", "Snap", "uv", "npm",
                              "cargo", "GitHub", "firmware")):
        wide = SEMI.width(word, 13) + 18
        if x + wide > 268:
            x, y = 0, y + 30
        p.rect(round(22 + x, 1), 14 + y, round(wide, 1), 24, 12, "surface", "line")
        p.text(31 + x, 30.5 + y, word, 13, SEMI, "ink")
        x += wide + 6


def art_sprachvogel(p):
    p.icon("sprachvogel", 22, 22, 68)
    # The three genders, in the colours learners know
    for x, y, turn, art, noun, col in ((112, 30, -5, "der", "Kaffee", "#3b82f6"), (206, 24, 3, "die", "Bohne", "#e0455e"),
                                       (300, 32, -2, "das", "Glas", "#22a35a")):
        p.add(f'<g transform="rotate({turn} {x + 42} {y + 26})">')
        p.rect(x, y, 86, 54, 10, "surface", "line")
        p.rect(x + 10, y + 11, 4, 32, 2, col)
        p.text(x + 22, y + 23, art, 13, SERIF, "muted")
        p.text(x + 22, y + 41, noun, 16, SEMI)
        p.add("</g>")


def art_divan(p):
    p.icon("divan", 22, 22, 68)
    p.rect(108, 22, 276, 68, 10, "bg", "line")
    p.text(122, 49, "$", 15, SEMI, "muted")
    p.text(137, 49, "rm -rf diary/", 15, SEMI)
    p.add(f'<g fill="none" stroke="{p.c["accent"]}" stroke-width="2"><circle cx="128" cy="70" r="6"/>'
          '<path d="M124 74L132 66"/></g>')
    p.text(141, 75, "Refused by a hook, not by a prompt", 13.5, SANS, "accent")


def art_uniagent(p):
    for i, ok in enumerate((True, False, True)):
        x = 40 + i * 132
        p.rect(x, 18, 62, 80, 6, "surface", "line")
        for n, wide in enumerate((36, 42, 28, 40, 22)):
            p.rect(x + 10, 30 + n * 12, wide, 4, 2, "line")
        mark = p.c["live"] if ok else p.c["accent"]
        p.add(f'<circle cx="{x + 64}" cy="84" r="16" fill="{mark}"/>')
        path = f"M{x + 57} 84l5 6l10-11" if ok else f"M{x + 71} 89v-5a4 4 0 0 0-4-4h-10m5-5l-5 5l5 5"
        p.add(f'<path d="{path}" fill="none" stroke="{p.c["surface"]}" stroke-width="3" '
              'stroke-linecap="round" stroke-linejoin="round"/>')


def art_depression(p):
    # One user's posts over time: the first window, and the whole history
    for i in range(46):
        tall = 8 + 26 * abs(math.sin(i * 1.7) * math.cos(i * .61))
        p.rect(round(24 + i * 7.9, 1), round(58 - tall / 2, 1), 4, round(tall, 1), 2, "accent" if i < 11 else "muted",
               extra="" if i < 11 else 'opacity=".75"')
    p.add(f'<path d="M24 30v-6h83v6" fill="none" stroke="{p.c["accent"]}" stroke-width="1.500"/>'
          f'<path d="M24 86v6h359.500v-6" fill="none" stroke="{p.c["muted"]}" stroke-width="1.500"/>')
    p.text(116, 29, "first window", 13, SERIF, "accent")
    p.rect(152, 82, 104, 20, 0, "bg2")
    p.text(204, 97, "whole history", 13, SERIF, "muted", "middle")


def window(theme):
    """Penjing's window, drawn: updates from several sources in one list."""
    p = Picture(W, H, theme, "Penjing's window")
    p.add(f'<clipPath id="frame"><rect width="{W}" height="{H}" rx="16"/></clipPath><g clip-path="url(#frame)">')
    p.rect(0, 0, W, H, fill="bg2")
    for row in range(10):
        for col in range(14):
            p.bean(15 + col * 30, 13 + row * 30, 4, .5 + math.sin(col * .5 + row * .3), "ink", .13, "bg2")
    p.rect(26, 24, 354, 290, 14, "surface", "line")
    p.add(f'<path d="M72 24V296" stroke="{p.c["line"]}"/>')
    p.icon("penjing", 35, 34, 28, rounded=False)
    for i in range(5):
        p.rect(41, 80 + i * 34, 16, 16, 5, "accent" if i == 0 else "line")
    p.text(90, 60, "Updates", 21, BOLD)
    p.rect(281, 39, 84, 29, 14.5, "accent")
    p.text(323, 58.5, "Update all", 14, SEMI, "surface", "middle")
    for i, (what, kind) in enumerate((("Firefox", "System package"), ("Calculator", "Flatpak"), ("ruff", "uv"),
                                      ("typescript", "npm"), ("System Firmware", "fwupd"))):
        y = 84 + i * 43
        p.rect(90, y, 275, 36, 9, "bg", "line")
        p.add(f'<circle cx="109" cy="{y + 18}" r="6" fill="{p.c["live" if i < 4 else "muted"]}" opacity=".9"/>')
        p.text(125, y + 23.5, what, 15, SEMI)
        p.text(354, y + 23, kind, 13, SANS, "muted", "end")
    p.add("</g>")
    p.rect(.5, .5, W - 1, H - 1, 16, "none", "line")
    p.save("penjing-window", theme)


for t in THEMES:
    banner(t)
    window(t)
    card(t, "card-penjing", "Open source, GPL-3.0", "Penjing",
         "Updates everything on a Linux laptop, from every source, in one window. Also a command, "
         "and an MCP server with limits for AI agents.", "Rust · Python · Shell", art_penjing)
    card(t, "card-sprachvogel", "Live and free", "Sprachvogel",
         "A German course from A1 to B1 in the browser: 3,213 words, 232 graded stories and 31 grammar lessons.",
         "Flutter · Supabase · TypeScript · Claude API", art_sprachvogel, live=True)
    card(t, "card-divan", "Open source, MIT", "divan",
         "Guardrails for AI coding agents, in code instead of prompts. The case study behind it is a preprint on arXiv.",
         "Python · Git hooks · Lint", art_divan)
    card(t, "card-uniagent", "CIKM 2026, paper accepted for CEUR-WS", "UniAgent 2026",
         "An agent on small open-weight models that decides university cases from their PDFs. Two awards in Task 2.",
         "Python · Open-weight LLMs · Retrieval", art_uniagent)
    card(t, "card-depression", "Journal paper in preparation", "Early depression detection",
         "Reading whole histories cut missed depressed users from 19 to 6. "
         "F1 0.84 on eRisk 2026, level with the best of 17 teams.",
         "PyTorch · Transformers · scikit-learn", art_depression)
