"""Tiny SVG drawing helpers for the Bonus UML diagrams (use case, class, sequence).

Each diagram script in this folder builds an SVG with these helpers; render.sh turns
the SVGs into PNG with headless Chrome. Edit the scripts to change a diagram.
"""
from html import escape

FONT = "Arial, Helvetica, sans-serif"
COLORS = {
    'view': ('#e6f0fb', '#5b86b0'), 'controller': ('#fdf0dd', '#c9852f'),
    'model': ('#e5f4e6', '#4f9a55'), 'repository': ('#efe6f7', '#7d5aa6'),
    'core': ('#f3f3f3', '#777777'), 'actor': ('#ffffff', '#333333'),
    'new': ('#fff7cc', '#b08900'), 'db': ('#f6f6f6', '#555555'),
}


class Svg:
    def __init__(self, width, height, title=None):
        self.w, self.h, self.items = width, height, []
        self.defs = '''<defs>
<marker id="arrow" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="9" markerHeight="9" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#333"/></marker>
<marker id="open" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="11" markerHeight="11" orient="auto-start-reverse"><path d="M0,0 L11,6 L0,12" fill="none" stroke="#333" stroke-width="1.3"/></marker>
<marker id="hollow" viewBox="0 0 14 14" refX="13" refY="7" markerWidth="13" markerHeight="13" orient="auto-start-reverse"><path d="M0,0 L13,7 L0,14 z" fill="#fff" stroke="#333" stroke-width="1.2"/></marker>
<marker id="diamond" viewBox="0 0 16 10" refX="1" refY="5" markerWidth="15" markerHeight="10" orient="auto"><path d="M1,5 L8,1 L15,5 L8,9 z" fill="#333"/></marker>
</defs>'''
        if title:
            self.text(width / 2, 26, title, size=17, bold=True, anchor='middle')

    # ---------- primitives ----------
    def text(self, x, y, s, size=12, bold=False, italic=False, anchor='start', color='#111'):
        weight = 'bold' if bold else 'normal'
        style = 'italic' if italic else 'normal'
        self.items.append(f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" '
                          f'font-style="{style}" text-anchor="{anchor}" fill="{color}">{escape(s)}</text>')

    def rect(self, x, y, w, h, fill='#fff', stroke='#333', rx=4, dash=None, width=1.2):
        d = f' stroke-dasharray="{dash}"' if dash else ''
        self.items.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{width}"{d}/>')

    def line(self, x1, y1, x2, y2, dash=None, end=None, start=None, color='#333', width=1.2):
        d = f' stroke-dasharray="{dash}"' if dash else ''
        e = f' marker-end="url(#{end})"' if end else ''
        s = f' marker-start="url(#{start})"' if start else ''
        self.items.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{width}"{d}{e}{s}/>')

    def path(self, points, dash=None, end=None, start=None):
        d = f' stroke-dasharray="{dash}"' if dash else ''
        e = f' marker-end="url(#{end})"' if end else ''
        s = f' marker-start="url(#{start})"' if start else ''
        pts = ' '.join(f'{x},{y}' for x, y in points)
        self.items.append(f'<polyline points="{pts}" fill="none" stroke="#333" stroke-width="1.2"{d}{e}{s}/>')

    def ellipse(self, cx, cy, rx, ry, fill='#fff', stroke='#333'):
        self.items.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{fill}" stroke="{stroke}" stroke-width="1.3"/>')

    # ---------- use case diagram ----------
    def actor(self, x, y, name):
        self.items.append(f'<circle cx="{x}" cy="{y}" r="11" fill="#fff" stroke="#333" stroke-width="1.4"/>')
        self.line(x, y + 11, x, y + 42); self.line(x - 18, y + 22, x + 18, y + 22)
        self.line(x, y + 42, x - 15, y + 64); self.line(x, y + 42, x + 15, y + 64)
        self.text(x, y + 82, name, size=13, bold=True, anchor='middle')

    def usecase(self, cx, cy, label, new=False, rx=118, ry=27):
        fill, stroke = COLORS['new'] if new else ('#fff', '#333')
        self.ellipse(cx, cy, rx, ry, fill, stroke)
        lines = label.split('\n')
        for i, part in enumerate(lines):
            self.text(cx, cy + 4 + (i - (len(lines) - 1) / 2) * 14, part, size=12, anchor='middle')

    def boundary(self, x, y, w, h, name):
        self.rect(x, y, w, h, fill='none', stroke='#555', rx=6)
        self.text(x + w / 2, y + 20, name, size=13, bold=True, anchor='middle')

    def stereo_line(self, x1, y1, x2, y2, label):
        """«include» / «extend»: dashed open arrow with a label."""
        self.line(x1, y1, x2, y2, dash='6,4', end='open')
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        if abs(x2 - x1) < 5:      # vertical: label beside the line
            self.text(mx + 8, my + 4, label, size=11, italic=True)
        elif abs(y2 - y1) < 5:    # horizontal: label above the line
            self.text(mx, my - 7, label, size=11, italic=True, anchor='middle')
        else:                     # diagonal: label above and to the left
            self.text(mx - 10, my - 10, label, size=11, italic=True, anchor='end')

    # ---------- class diagram ----------
    def klass(self, x, y, w, name, stereotype, attrs=(), methods=(), kind='model'):
        fill, stroke = COLORS[kind]
        head = 36 if stereotype else 24
        h = head + 6 + 14 * max(len(attrs), 0) + (6 if attrs else 0) + 14 * len(methods) + 8
        self.rect(x, y, w, h, fill=fill, stroke=stroke, rx=3)
        if stereotype:
            self.text(x + w / 2, y + 14, f'«{stereotype}»', size=10, italic=True, anchor='middle', color='#444')
            self.text(x + w / 2, y + 29, name, size=12, bold=True, anchor='middle')
        else:
            self.text(x + w / 2, y + 17, name, size=12, bold=True, anchor='middle')
        cy = y + head
        self.line(x, cy, x + w, cy, color=stroke)
        cy += 4
        for a in attrs:
            cy += 14; self.text(x + 6, cy - 2, a, size=10.5)
        if attrs:
            cy += 6; self.line(x, cy - 3, x + w, cy - 3, color=stroke)
        for m in methods:
            cy += 14; self.text(x + 6, cy - 2, m, size=10.5)
        return (x, y, w, h)

    def package(self, x, y, w, h, name, kind):
        fill, stroke = COLORS[kind]
        self.rect(x, y, w, h, fill='none', stroke=stroke, rx=6, dash='7,4', width=1.5)
        self.rect(x, y - 18, min(260, w), 20, fill=fill, stroke=stroke, rx=3)
        self.text(x + 8, y - 4, name, size=12, bold=True, color='#222')

    # ---------- sequence diagram ----------
    def seq(self, participants, top=60, gap=None, width=None):
        """participants: list of (name, kind). Returns {name: x}."""
        n = len(participants)
        width = width or self.w
        gap = gap or (width - 80) / n
        xs = {}
        for i, (name, kind) in enumerate(participants):
            x = 40 + gap * (i + 0.5); xs[name] = x
            if kind == 'actor':
                self.actor(x, top - 10, name.split('\n')[0])
            else:
                fill, stroke = COLORS[kind]
                bw = max(110, min(gap - 12, 9 * max(len(p) for p in name.split('\n')) + 16))
                lines = name.split('\n')
                bh = 24 + 14 * len(lines)
                self.rect(x - bw / 2, top, bw, bh, fill=fill, stroke=stroke)
                for j, part in enumerate(lines):
                    self.text(x, top + 18 + 14 * j, part, size=11.5 if j else 10, italic=(j == 0 and part.startswith('«')),
                              bold=not part.startswith('«'), anchor='middle')
            self.line(x, top + 80, x, self.h - 20, dash='5,5', color='#999')
        return xs

    def msg(self, xs, a, b, y, label, reply=False):
        x1, x2 = xs[a], xs[b]
        if a == b:
            self.path([(x1, y), (x1 + 40, y), (x1 + 40, y + 16), (x1 + 2, y + 16)], end='arrow')
            self.text(x1 + 46, y + 4, label, size=10.5)
            return
        self.line(x1, y, x2, y, dash='5,4' if reply else None, end='open' if reply else 'arrow')
        self.text((x1 + x2) / 2, y - 5, label, size=10.5, anchor='middle', color='#333' if not reply else '#555')

    def frame(self, x, y, w, h, kind, guard):
        self.rect(x, y, w, h, fill='none', stroke='#333', rx=0)
        self.rect(x, y, 46, 18, fill='#fff', stroke='#333', rx=0)
        self.text(x + 6, y + 13, kind, size=11, bold=True)
        self.text(x + 54, y + 13, guard, size=11, italic=True)

    def note(self, x, y, w, lines):
        h = 12 + 14 * len(lines)
        self.rect(x, y, w, h, fill='#fffbe6', stroke='#b8a24a', rx=2)
        for i, s in enumerate(lines):
            self.text(x + 8, y + 16 + 14 * i, s, size=10.5)

    def save(self, path):
        body = '\n'.join(self.items)
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
               f'viewBox="0 0 {self.w} {self.h}">{self.defs}<rect width="100%" height="100%" fill="#fff"/>{body}</svg>')
        with open(path, 'w', encoding='utf-8') as f:
            f.write(svg)
