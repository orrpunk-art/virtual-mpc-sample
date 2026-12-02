#!/usr/bin/env python3
"""Extract part1/part2/parr from an inMusic AZ0x update image (MPC Sample).

Usage: python3 tools/extract_update.py Update.img [out_dir]

AZ0x header: section entries of 0x40 bytes starting at 0x90:
  tag[4] flags[4] offset[8] size[8] name_off[8] sha256[32]
Each payload is xz; its sha256 covers the compressed bytes.
"""
import hashlib, lzma, os, struct, sys

# ponytail: entry offsets fixed for the 1.3.0.12 layout (BOOT, PARR, PART boot, PART rootfs);
# walk the count at 0x24 if another version moves them.
SECTIONS = [(0xd0, 'parr'), (0x110, 'part1'), (0x150, 'part2')]

img = open(sys.argv[1], 'rb').read()
out = sys.argv[2] if len(sys.argv) > 2 else 'firmware/extracted'
if img[:4] != b'AZ0x':
    sys.exit('not an AZ0x image')
os.makedirs(out, exist_ok=True)
for hdr, name in SECTIONS:
    tag, _, off, size, _ = struct.unpack_from('<4sIQQQ', img, hdr)
    blob = img[off:off + size]
    if hashlib.sha256(blob).digest() != img[hdr + 0x20:hdr + 0x40]:
        sys.exit(f'{name}: section hash mismatch')
    with open(os.path.join(out, name), 'wb') as f:
        f.write(lzma.decompress(blob))
    print(f'{name}: {tag.decode()} ok')
