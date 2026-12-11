# Style-sheet for the Markdown preview, colors follow the active editor theme
from __future__ import annotations

import json
import re


# Used until a theme has been read, and whenever a theme value is missing.
DEFAULT_PALETTE = {
    "bg": "#1e1f22",
    "fg": "#d5d8de",
    "muted": "#8c9099",
    "heading": "#eef0f3",
    "accent": "#5aa9f0",
    "link": "#6cb6ff",
    "code-bg": "#2a2c30",
    "border": "#3d4046",
    "code-font": '"JetBrains Mono"',
}


# Every color is written through var(--name), so a theme only replaces :root.
PREVIEW_CSS = """
html { background: var(--bg); }
body {
    margin: 0;
    max-width: min(100%, 140ch);
    padding: 1.5em clamp(1em, 4vw, 4em) 4em;
    background: var(--bg);
    color: var(--fg);
    font-family: "Segoe UI", system-ui, --apple-system, "Helvetica Neue", Arial, sans-serif;
    font-size: 15px;
    line-height: 1.65;
}
#content > :first-child { margin-top: 0; }
p, ul, ol, dl, pre, table, blockquote, .admonition { margin: 0 0 1em; }

h1, h2, h3, h4, h5, h6 {
    color: var(--heading);
    font-weight: 600;
    line-height: 1.3;
    margin: 1.6em 0 0 0.6em;
}
h1 { font-size: 1.9em; }
h2 { font-size: 1.45em; }
h3 { font-size: 1.2em; }
h4, h5, h6 { font-size: 1em; }
h1, h2 { border-bottom: 1px solid var(--border); padding-bottom: 0.3em; }

strong { color: var(--heading); font-weight: 600; }
a { color: var(--link); text-decoration: none; }
a:hover { text-decoration: underline; }
li { margin: 0.25em 0; }
li > p { margin: 0 0 0.4em; }
hr { border: 0; border-top: 1px solid var(--border); margin: 2em 0; }
img { max-width: 100%; }
blockquote {
    margin-left: 0;
    padding: 0.2em 1em;
    border-left: 4px solid var(--border);
    color: var(--muted);
}

table { border-collapse: collapse; display: block; overflow-x: auto; }
th, td { border: 1px solid var(--border); padding: 0.4em 0.8em; }
th { background: var(--code-bg); font-weight: 600; text-align: left; }
tr:nth-child(even) td { background: rgba(127, 127, 127, 0.06); }

code, kbd, pre {
    font-family: var(--code-font), "Cascadia Code", Consolas, "DejaVu Sans Mono", monospace;
}
/* Inline code only: a <code> that is NOT directly inside a <pre>. */
:not(pre) > code {
    font-size: 0.88em;
    padding: 0.12em 0.4em;
    border-radius: 4px;
    background: var(--code-bg);
    border: 1px solid var(--border);
}
pre {
    background: var(--code-bg);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 0.9em 1.1em;
    overflow-x: auto;
    font-size: 0.88em;
    line-height: 1.5;
    tab-size: 4;
}
pre code { color: var(--fg); }

.admonition {
    background: var(--code-bg);
    border-left: 4px solid var(--accent);
    border-radius: 0 6px 6px 0;
    padding: 0.7em 1em;
}
.admonition > :last-child { margin-bottom: 0; }
.admonition-title { color: var(--heading); font-weight: 600; margin: 0 0 0.3em; }
.admonition.tip, .admonition.hint, .admonition.important { border-left-color: #57ab5a; }
.admonition.warning, .admonition.caution, .admonition.attention { border-left-color: #d4a72c; }
.admonition.danger, .admonition.error { border-left-color: #e5534b; }

::selection { background: var(--accent); color: var(--bg); }
::-webkit-scrollbar { width: 10px; height: 10px; }
::-webkit-scrollbar-thumb { background: var(--border); border-radius: 5px; }
::-webkit-scrollbar-track { background: transparent; }
"""

def build_preview_css(palette: dict | None = None) -> str:
    """Return the full preview style-sheet: a :root variable block plus the rules.
    
    Missing palette keys fall back to DEFAULT_PALETTE, so callers may pass a 
    partial dictionary.
    """
    values = {**DEFAULT_PALETTE, **(palette or {})}
    variables = "\n".join(f"    --{name}: {value};" for name, value in values.items())
    return f":root {{\n{variables}\n}}\n{PREVIEW_CSS}"


_HEX = re.compile(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{8})")
_FONT_NAME = re.compile(r"[A-Za-z0-9 ._-]{1-64}")


def css_colors(value, fallback: str) -> str:
    """Return a CSS #rrggbb color, or fallback for anything else.
    
    Qt writes 8-digit colors as #AARRGGBB, CSS reads them as #RRGGBBAA, so the
    alpha byte is dropped instead of being passed on the wrong position.
    Only validated hex text can reach the style-sheet.
    """
    if not isinstance(value, str) or not _HEX.fullmatch(value):
        return fallback
    return "#" + value[-6:].lower()

def _mix(first: str, second: str, amount: float) -> str:
    """Blend two #rrggbb colors; amount 0.0 returns first, 1.0 returns second."""
    a = [int(first[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(second[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * amount):02x}" for x, y in zip(a, b, strict=True))


def theme_styles(theme_path) -> dict[str, dict]:
    """Read a theme file and return {style name: stule body}.
    
    The theme stores syntax as a list of one-key dictionaries; flattening it
    makes lookups such as styles["keyword"]["color"] possible. An unreadable
    theme returns an empty dictionary s the preview keeps its defaults.
    """
    if not theme_path:
        return {}
    try:
        with open(theme_path, encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, json.JSONDecodeError):
        return {}
    theme = data.get("theme", {})
    styles = {name: body for entry in theme.get("syntax", []) for name, body in entry.items()}
    styles["__editor__"] = theme.get("editor", [])
    return styles


def palette_from_theme(theme_path, paper: str | None = None) -> dict:
    """Derive the preview palette from the editor theme.
    
    paper is the optional Settings override, which wins over the theme just 
    like it does for the editors. Surfaces and borders are blends of the
    background and text colors, so every theme gets matching contrast steps.
    """
    styles = theme_styles(theme_path)
    if not styles:
        return dict(DEFAULT_PALETTE)
    editor = styles.get("__editor__", {})
    
    def color(name: str, fallback: str) -> str:
        return css_colors(styles.get(name, {}).get("color"), fallback)
    
    bg = css_colors(paper, css_colors(editor.get("paper-color"), DEFAULT_PALETTE["bg"]))
    fg = color("default", DEFAULT_PALETTE["fg"])
    family = editor.get("font", {}).get("family", "JetBrains Mono")
    if not isinstance(family, str) or not _FONT_NAME.fullmatch(family):
        family = "JetBrains Mono"
        
    return {
        "bg": bg,
        "fg": fg,
        "muted": _mix(color("comments", DEFAULT_PALETTE["muted"]), fg, 0.25),
        "heading": _mix(fg, "#ffffff", 0.45),
        "accent": color("keyword", DEFAULT_PALETTE["accent"]),
        "link": _mix(color("link_text", DEFAULT_PALETTE["link"]), "#ffffff", 0.3),
        "code-bg": _mix(bg, fg, 0.06),
        "border": _mix(bg, fg, 0.18),
        "code-font": f"{family}",
    }
        
        
    







