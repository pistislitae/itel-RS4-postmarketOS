#!/usr/bin/env python3
"""
fdtimg.py - dependency-free Android FDT/DTBO image tool (mkdtboimg.py compatible).

Creates and inspects:
  * dtbo.img / dtb.img (0xd7b7ab1e container with an FDT table)
  * plain overlays (single .dtb)

The itel RS4 (S666LN) ships its vendor device tree the same way:
  dtb/mt6789.dtb  -> 0xd7b7ab1e container, 1 entry (id 0)
  dtbo.img        -> 0xd7b7ab1e container, 1 entry (id 0) = S666LN overlay

Format reference: system/libufdt/utils/src/mkdtboimg.py

Usage:
  fdtimg.py create --output dtb.img overlay.dtb
  fdtimg.py create --output dtbo.img --page-size 2048 a.dtb b.dtb
  fdtimg.py dump --image dtbo.img --out-dir out/
  fdtimg.py info --image dtbo.img
"""
import argparse
import json
import os
import struct
import sys

FDT_MAGIC = 0xD00DFEED
DT_TABLE_MAGIC = 0xD7B7AB1E
DT_TABLE_HEADER_SIZE = 32
DT_TABLE_ENTRY_SIZE = 32
DT_TABLE_VERSION = 0


def align(n, a):
    return (n + a - 1) // a * a


def fdt_size(path):
    """Return FDT total-size field (bytes 4..8, big endian) or raw length."""
    data = open(path, "rb").read()
    if len(data) >= 40 and struct.unpack(">I", data[:4])[0] == FDT_MAGIC:
        return struct.unpack(">I", data[4:8])[0], data
    # tolerate a vendor dtb that has a MTK header prefix (magic at 64)
    idx = data.find(struct.pack(">I", FDT_MAGIC))
    if idx > 0:
        return struct.unpack(">I", data[idx + 4:idx + 8])[0], data[idx:]
    raise SystemExit(f"{path}: not a flattened device tree (no FDT magic)")


def create(args):
    blobs, ids = [], []
    for i, path in enumerate(args.dtbs):
        size, data = fdt_size(path)
        blobs.append(data[:size])
        ids.append(args.id_start + i if args.id_start is not None else i)

    ps = args.page_size
    off = DT_TABLE_HEADER_SIZE
    entries = []
    for blob, bid in zip(blobs, ids):
        off = align(off, ps)
        entries.append((len(blob), off, bid))
        off += align(len(blob), ps)
    total = off
    if total > ps * 1024 * 1024:
        raise SystemExit("image would exceed 1 GiB")

    with open(args.output, "wb") as f:
        f.write(struct.pack(">8I", DT_TABLE_MAGIC, total, DT_TABLE_HEADER_SIZE,
                            DT_TABLE_ENTRY_SIZE, len(blobs), DT_TABLE_HEADER_SIZE,
                            ps, DT_TABLE_VERSION))
        # entry table
        for (sz, eoff, bid) in entries:
            f.write(struct.pack(">6I", sz, eoff, 0, 0, bid, 0))
        # dtb payloads
        for (sz, eoff, bid), blob in zip(entries, blobs):
            f.seek(eoff)
            f.write(blob)
        f.truncate(total)
    print(f"created {args.output}: {len(blobs)} entr{'y' if len(blobs)==1 else 'ies'}, "
          f"{total} bytes, page_size {ps}")


def parse(path):
    d = open(path, "rb").read()
    if len(d) < DT_TABLE_HEADER_SIZE:
        raise SystemExit(f"{path}: too small")
    magic, total, hdr, esz, cnt, eoff, ps, ver = struct.unpack(">8I", d[:32])
    if magic != DT_TABLE_MAGIC:
        raise SystemExit(f"{path}: bad dt-table magic 0x{magic:08x}")
    out = []
    for i in range(cnt):
        p = eoff + i * esz
        sz, off, _, _, bid, _ = struct.unpack(">6I", d[p:p + 24])
        ok = d[off:off + 4] == struct.pack(">I", FDT_MAGIC)
        out.append({"index": i, "size": sz, "offset": off, "id": bid, "fdt_magic_ok": ok})
    return {"file": path, "total_size": total, "header_size": hdr,
            "entry_size": esz, "page_size": ps, "version": ver,
            "entries": out, "raw": d}


def info(args):
    meta = parse(args.image)
    meta.pop("raw")
    print(json.dumps(meta, indent=2))
    for e in meta["entries"]:
        if not e["fdt_magic_ok"]:
            raise SystemExit("corrupt entry: FDT magic mismatch")


def dump(args):
    meta = parse(args.image)
    d = meta.pop("raw")
    os.makedirs(args.out_dir, exist_ok=True)
    for e in meta["entries"]:
        path = os.path.join(args.out_dir, f"dtbo-{e['index']}-id{e['id']}.dtb")
        open(path, "wb").write(d[e["offset"]:e["offset"] + e["size"]])
        print(f"dumped {path} ({e['size']} bytes)")


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create")
    c.add_argument("--output", required=True)
    c.add_argument("--page-size", type=int, default=2048)
    c.add_argument("--id-start", type=int, default=None)
    c.add_argument("dtbs", nargs="+")
    c.set_defaults(func=create)
    i = sub.add_parser("info")
    i.add_argument("--image", required=True)
    i.set_defaults(func=info)
    d = sub.add_parser("dump")
    d.add_argument("--image", required=True)
    d.add_argument("--out-dir", required=True)
    d.set_defaults(func=dump)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
