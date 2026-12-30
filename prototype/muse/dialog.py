"""Text resources, display layout and four-choice reply validation."""
import json
import re
import unicodedata
from pathlib import Path

LANG = Path(__file__).resolve().parent / 'lang'


LANGUAGES = ('ja', 'en', 'ch', 'de', 'fr', 'pt')


def locale(settings):
    try:
        name = json.loads(settings.read_bytes()).get('language', '')
    except (ValueError, OSError, AttributeError):
        name = ''
    return next((key for key in LANGUAGES if name == key+'.lang'), 'ja')


def language(settings):
    return json.loads((LANG/(locale(settings)+'.json')).read_text())


def clean(text):
    return ' '.join(''.join(c for c in unicodedata.normalize('NFC', text)
                            if c.isspace() or unicodedata.category(c)[0] != 'C').split())


# European menus use compact glyphs. Fall back to wide cells for mixed CJK text.
# Keep a word with its contractions and punctuation, but allow CJK line breaks.
WORD = re.compile(r"[A-Za-z0-9Ａ-Ｚａ-ｚ０-９À-ÖØ-öø-ÿ]+(?:['’\-][A-Za-z0-9À-ÖØ-öø-ÿ]+)*|.")
CLOSING = frozenset("、。，．！？：；）】」』〉》….,!?:;)]”")
OPENING = frozenset("（【「『〈《([“")
WIDTH = 27


def compact(c):
    return ord(c)<0x250 or c in '…“”‘’–—↑↓←→'


def width(text, latin):
    return 40 if latin and all(map(compact,text)) else WIDTH


def pages(text, latin=False):
    limit = width(text, latin)
    """Return two-line pages with explicit, word-aware line breaks."""
    chunks = []
    for match in WORD.finditer(clean(text)):
        token = match.group()
        if chunks and (token in CLOSING or chunks[-1][-1] in OPENING):
            chunks[-1] += token
        else:
            chunks.append(token)
    rows, row = [], ''
    for token in chunks:
        if len(row) + len(token) > limit:
            if row:
                rows.append(row.rstrip())
            row = ''
        if token == ' ' and not row:
            continue
        # A single identifier longer than the screen must still be readable.
        for offset in range(0, len(token), limit):
            if offset:
                rows.append(row)
                row = ''
            row += token[offset:offset+limit]
    if row:
        rows.append(row)
    return ['\n'.join(rows[i:i+2]) for i in range(0, len(rows), 2)] or ['']


def suggestions(text, avoid=()):
    text = text.strip()
    start, end = text.find('['), text.rfind(']')
    if 0 <= start < end:
        items = json.loads(text[start:end+1])
    else:
        items = [re.sub(r'^\s*(?:[-*・]|[1-4１-４][.．、)）:：])\s*', '', line)
                 for line in text.splitlines() if line.strip() and not line.startswith('~~~')]
    if not isinstance(items, list) or len(items) != 4 or not all(isinstance(x, str) for x in items):
        raise ValueError
    items = [clean(item).strip('「」"') for item in items]
    if len(set(items)) != 4 or any(not 1 <= len(x) <= 25 for x in items):
        raise ValueError
    if set(items) == set(avoid):
        raise ValueError
    return items
