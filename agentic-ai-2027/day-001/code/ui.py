"""Terminal colours for the test kit, using ANSI escape codes.

Colours switch off automatically when output is piped to a file.
Set NO_COLOR=1 to switch them off yourself, FORCE_COLOR=1 to force them on.
"""
import os
import re
import shutil
import sys
import textwrap

CODES = {"bold": 1, "dim": 2, "red": 31, "green": 32, "yellow": 33,
         "blue": 34, "magenta": 35, "cyan": 36, "gray": 90}


def _enabled():
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    return sys.stdout.isatty()


ON = _enabled()
try:  # never crash on a character the console cannot show
    sys.stdout.reconfigure(errors="replace")
except Exception:
    pass
if ON and os.name == "nt":
    os.system("")  # switches on ANSI escape codes in older Windows consoles


def paint(text, *styles):
    """Wrap text in the given styles, e.g. paint("ok", "green", "bold")."""
    if not ON or not styles:
        return str(text)
    start = "".join(f"\033[{CODES[s]}m" for s in styles)
    return f"{start}{text}\033[0m"


def rule(title="", style="gray", width=64):
    """A horizontal line with an optional title."""
    if not title:
        return paint("-" * width, style)
    return paint(f"--- {title} " + "-" * max(3, width - len(title) - 5), style, "bold")


def yes_no(value):
    return paint("yes", "green") if value else paint("no ", "red")


def width(limit=100):
    """Usable text width: the terminal's, capped so long lines stay readable."""
    return max(40, min(shutil.get_terminal_size((80, 24)).columns, limit))


def _pieces(text, styles=()):
    """Split a line into (text, styles) pieces, turning **bold** and `code` into colour."""
    out = []
    for part in re.split(r"(\*\*.+?\*\*|`[^`]+`)", text):
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            out += _pieces(part[2:-2], styles + ("bold",))
        elif part.startswith("`") and part.endswith("`") and len(part) > 2:
            out.append((part[1:-1], styles + ("cyan",)))
        elif part:
            out.append((part, styles))
    return out


def _chunks(text, styles=()):
    """Words to wrap. A chunk is a list of (word, styles) with no space inside it,
    so punctuation stays attached to the coloured word before it."""
    if not ON:
        return [[(word, ())] for word in text.split()]
    chunks, glue = [], False
    for piece, piece_styles in _pieces(text, styles):
        words = piece.split()
        if not words:
            glue = False
            continue
        for i, word in enumerate(words):
            attach = glue and i == 0 and not piece[0].isspace()
            if attach and chunks:
                chunks[-1].append((word, piece_styles))
            else:
                chunks.append([(word, piece_styles)])
        glue = not piece[-1].isspace()
    return chunks


def _wrap(chunks, room, hang=0):
    """Greedy word wrap that measures visible characters, not colour codes."""
    lines, current, used = [], [], 0
    for chunk in chunks:
        size = sum(len(word) for word, _ in chunk)
        shown = "".join(paint(word, *styles) for word, styles in chunk)
        if current and used + 1 + size > room:
            lines.append(" ".join(current))
            current, used = [" " * hang + shown], hang + size
        else:
            used += size + (1 if current else 0)
            current.append(shown)
    if current:
        lines.append(" ".join(current))
    return lines or [""]


def block(text, style="gray"):
    """Show a Markdown-ish answer behind a coloured gutter, wrapped to the terminal."""
    gutter = paint("  | ", style)
    room = width() - 4
    out, in_code = [], False
    for line in str(text).splitlines():
        if line.strip().startswith("```"):
            in_code = not in_code
            if not ON:
                out.append(line)  # without colour, keep the fence so code is still marked
            continue
        if in_code:
            out.append("    " + paint(line, "yellow") if ON else line)  # code is never wrapped
            continue
        if not line.strip():
            out.append("")
            continue
        marker = re.match(r"\s*(?:[-*]|\d+\.)\s+", line)
        hang = len(marker.group(0)) if marker else 0
        heading = re.match(r"#+\s+", line)
        if marker:
            chunks = [[(marker.group(0).rstrip(), ())]] + _chunks(line[marker.end():])
        elif heading and ON:
            chunks = _chunks(line[heading.end():], ("bold",))
        else:
            chunks = _chunks(line)
        out += _wrap(chunks, room, hang)
    return "\n".join(gutter + line for line in out)


def wrap_plain(text, indent):
    """Wrap plain text, indenting every line after the first."""
    return textwrap.fill(text, width=width(), subsequent_indent=" " * indent,
                         break_long_words=False, break_on_hyphens=False)
