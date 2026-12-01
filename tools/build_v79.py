"""Build the cumulative Japanese-to-French IPS with full battle plaques."""
import argparse
import json
from pathlib import Path

from build_v69 import sprite_data
from build_v76 import JP_SHA256, sha
from make_ips_from_jp import apply_ips_any, build_ips
from spc7110 import decode_mode2, encode_mode2

ROOT = Path(__file__).resolve().parents[1]
PLAQUES = {
    'ATTAQUE': 0x505D00, 'GARDE': 0x505E00,
    'ARTS': 0x506000, 'OBJETS': 0x506100,
    'PARCHEMINS': 0x505F00, 'FUITE': 0x506200,
    'PLAN A': 0x506300, 'PLAN B': 0x506400,
    'PLAN C': 0x506500, 'PLAN D': 0x506600,
}


def draw_plaque(rows, background):
    width = len(rows[0])
    assert len(rows) == 9 and 0 < width <= 28
    assert all(len(row) == width and set(row) <= {'.', '#'} for row in rows)
    image = [[background[x % 16] for x in range(32)] for _ in range(16)]
    left = (32 - width) // 2
    for y, row in enumerate(rows, 4):
        for x, pixel in enumerate(row, left):
            if pixel == '#':
                image[y][x] = 2
    return image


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
    masks = json.loads((ROOT / 'traduction/plaques_combat_italiques.json').read_text(encoding='utf-8'))
    assert masks.keys() == PLAQUES.keys()
    for word, start in PLAQUES.items():
        art = draw_plaque(masks[word], background)
        for offset, x in ((start, 0), (start + 0x80, 16)):
            raw = sprite_data(art, x)
            encoded = encode_mode2(raw)
            assert len(encoded) <= 0x80, (word, hex(offset), len(encoded))
            target[offset:offset+len(encoded)] = encoded
            assert decode_mode2(target, offset, len(raw)) == raw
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
