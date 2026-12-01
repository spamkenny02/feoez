"""Build the cumulative Japanese-to-French IPS with full battle plaques."""
import argparse
import json
from pathlib import Path

from build_v69 import render, sprite_data
from build_v76 import JP_SHA256, sha
from make_ips_from_jp import apply_ips_any, build_ips
from spc7110 import decode_mode2, encode_mode2

ROOT = Path(__file__).resolve().parents[1]
FONT = {
    'A':'010 101 101 111 101 101 101', 'T':'111 010 010 010 010 010 010',
    'Q':'010 101 101 101 101 011 001', 'U':'101 101 101 101 101 101 111',
    'E':'111 100 100 110 100 100 111', 'O':'010 101 101 101 101 101 010',
    'B':'110 101 101 110 101 101 110', 'J':'011 001 001 001 001 101 111',
    'S':'011 100 100 010 001 001 110', 'P':'110 101 101 110 100 100 100',
    'R':'110 101 101 110 110 101 101', 'C':'011 100 100 100 100 100 011',
    'H':'101 101 101 111 101 101 101', 'M':'101 111 111 101 101 101 101',
    'I':'1 1 1 1 1 1 1', 'N':'101 111 111 111 101 101 101',
}
SCROLL_FONT = {
    't':'10 10 11 10 10 10 01', 'q':'00 01 10 10 11 01 01',
    'u':'00 00 10 10 10 11 01', 'b':'100 100 110 101 101 101 110',
    'j':'01 00 01 01 01 01 10', 'a':'00 00 01 10 11 11 01', 'r':'00 00 11 10 10 10 10',
    'c':'00 00 01 10 10 10 01', 'h':'10 10 10 11 11 11 11',
    'e':'00 00 01 11 10 10 01', 'm':'000 000 110 111 111 101 101',
    'i':'1 0 1 1 1 1 1', 'n':'00 00 10 11 11 11 11',
    's':'00 00 01 10 01 01 10',
}
REPLACEMENTS = {'Attack':'Attaque', 'Items':'Objets', 'Scrolls':'Parchemins'}


def draw_body(word):
    font = FONT | SCROLL_FONT
    glyphs = [font[ch].split() for ch in word]
    width = sum(len(g[0]) for g in glyphs) + len(glyphs) - 1
    assert width <= 30, (word, width)
    body = [[0] * 32 for _ in range(16)]
    x = (31 - width) // 2
    for glyph in glyphs:
        for y, row in enumerate(glyph, 4):
            body[y][x:x + len(row)] = list(map(int,row))
        x += len(glyph[0]) + 1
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
        art = render(draw_body(word), background)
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
