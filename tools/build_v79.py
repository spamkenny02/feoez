"""Build the cumulative Japanese-to-French IPS with full battle plaques."""
import argparse
import json
from pathlib import Path

from build_v69 import render, sprite_data
from build_v76 import JP_SHA256, sha
from make_ips_from_jp import apply_ips_any, build_ips
from spc7110 import decode_mode2, encode_mode2

ROOT = Path(__file__).resolve().parents[1]
# Companion glyphs for letters absent from the V69 Arts alphabet.
EXTRA = {
    'u': ('101','101','101','101','101','111','011'),
    'm': ('11011','11111','10101','10101','10101','10101','10101'),
    'i': ('1','0','1','1','1','1','1'),
    'n': ('110','111','101','101','101','101','101'),
}
REPLACEMENTS = {'Attack': 'Attaque', 'Items': 'Objets', 'Scrolls': 'Parchemins'}


def draw_body(word, arts_font):
    glyphs = []
    for ch in word:
        if ch in arts_font:
            glyph = {int(y): row for y, row in arts_font[ch].items()}
        else:
            glyph = {y: row.replace('0', '.').replace('1', '#')
                     for y, row in enumerate(EXTRA[ch], 4)}
        glyphs.append(glyph)

    widths = [max(map(len, glyph.values())) for glyph in glyphs]
    # Fit the 32-pixel plaque. Trim columns only on words wider than the
    # plaque, keeping the original glyph pixels whenever they fit.
    while sum(widths) + len(widths) - 1 > 30:
        i = max(range(len(widths)), key=widths.__getitem__)
        widths[i] -= 1
        assert widths[i] >= 2
    body = [[0] * 32 for _ in range(16)]
    x = (31 - sum(widths) - len(widths) + 1) // 2
    for glyph, width in zip(glyphs, widths):
        native_width = max(map(len, glyph.values()))
        for y, row in glyph.items():
            row = row.ljust(native_width, '.')
            for col in range(width):
                left = col * native_width // width
                right = (col + 1) * native_width // width
                body[y][x + col] = int('#' in row[left:right])
        x += width + 1
    return body


def build(source):
    if sha(source) != JP_SHA256:
        raise ValueError('Expected the original Japanese ROM')
    base = (ROOT / 'Tengai_Makyou_Zero_JP_vers_FR_V78.ips').read_bytes()
    if sha(base) != 'd1d6e59e250498491437848d4656fc51163e59b8c8e657ec582758c9e976f605':
        raise ValueError('Unexpected V78 baseline')
    rom = apply_ips_any(source, base)
    target = bytearray(rom)
    table = json.loads((ROOT / 'traduction/etiquettes_combat_lot63_fr.json').read_text(encoding='utf-8'))
    background = [int(c,16) for c in table['background']]
    for tag in table['tags']:
        word = REPLACEMENTS.get(tag['english'])
        if word is None:
            continue
        art = render(draw_body(word, table['glyphs']), background)
        for side, x in [('left',0),('right',16)]:
            offset = int(tag[side + '_stream'],16)
            raw = sprite_data(art,x)
            encoded = encode_mode2(raw)
            assert len(encoded) <= table['slot_bytes']
            target[offset:offset+len(encoded)] = encoded
            assert decode_mode2(target,offset,len(raw)) == raw
    checksum = sum(target) & 0xffff
    target[0xffdc:0xffe0] = (checksum ^ 0xffff).to_bytes(2,'little') + checksum.to_bytes(2,'little')
    ips = build_ips(source,target)
    assert apply_ips_any(source,ips) == target
    return ips, target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('japanese_rom',type=Path)
    parser.add_argument('--ips-out',type=Path,required=True)
    parser.add_argument('--rom-out',type=Path)
    args = parser.parse_args()
    if args.japanese_rom.resolve() in {p.resolve() for p in (args.ips_out,args.rom_out) if p}:
        parser.error('Output must differ from the source ROM')
    ips, target = build(args.japanese_rom.read_bytes())
    args.ips_out.write_bytes(ips)
    if args.rom_out:
        args.rom_out.write_bytes(target)
    print(sha(ips))


if __name__ == '__main__':
    main()
