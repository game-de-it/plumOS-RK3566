"""Muse panel palettes. Stable keys are saved across language and order changes."""
# Panel, heading, second line, row, row text, selection, selection text, hints.
PALETTES = {
    'standard': '101928 f2f5ff bad7ee 203250 f5f8ff 72ebd5 0b2532 a8d8ec',
    'ink':      '060708 ffffff d8dade 232528 f7f8fa f5f5f5 101114 c2c6ce',
    'sapphire': '091337 e2ecff b8d3ff 1b3065 f0f5ff 75bbff 061634 98ccff',
    'lagoon':   '03232c e2fcff 99e8ed 0c404c e5fcff 66edff 052f3c 8cdce7',
    'bamboo':   '0e251e f0ffe7 b0dfbc 1e4032 edfff1 a4e279 112c1a b8e5a3',
    'firefly':  '131e0f f7ffe2 cbe4a9 293a20 f6ffdf e5fb62 222c08 d7e7a2',
    'amber':    '271a10 fff1d5 f9d6a6 49321b fff4df ffbd4f 321b06 f2c58b',
    'vermilion':'2a1016 fff1e6 ffccbb 53232a fff1e8 ff8665 31100d ffbaa5',
    'peony':    '300e27 ffeaf3 fcbddd 552340 fff2fa ff8fc5 370823 f5b3db',
    'violet':   '211435 f9edff d6bbff 3c2a58 f7f0ff c8a1ff 210e38 ddbbff',
    'snow':     'f2f6fc 152037 304664 dce6f3 14213a 204e91 ffffff 364f71',
    'paper':    'f6ecd7 342311 66472c e7d8b9 3a2816 884019 fff8eb 624526',
    'sakura':   'fff0f2 47192e 753d56 f8d5df 4a192e a12354 ffffff 803356',
    'matcha':   'eef2d9 20351a 435c30 d9e5b9 223918 365c25 fffff1 425d2e',
    'mint':     'e1f7f2 133932 235d55 bfe9df 133931 006358 f4fffb 216058',
    'lilac':    'f3edff 30204a 554279 e2d6f5 2f1c49 624097 ffffff 594979',
}
KEYS = tuple(PALETTES)
DEFAULT = 'standard'


def colors(key, visible=()):
    tokens = [PALETTES[key]]
    for item in visible:
        palette = PALETTES[item].split()
        tokens.extend(palette[i] for i in (0, 3, 5, 1))
    return ' '.join(tokens)
