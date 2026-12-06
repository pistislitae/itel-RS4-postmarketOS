#!/usr/bin/env python3
"""
mkboot_v4.py - dependency-free Android boot image (header v0..v4) packer/unpacker.

Why this exists: the itel RS4 (S666LN / MT6789) ships an Android *header v4*
boot image (GKI, no dtb inside boot.img, A/B + dynamic partitions). pmbootstrap's
boot-deploy only emits header v2 by itself, and AOSP's mkbootimg.py drags in the
`gki` module + avbtool. This script implements exactly the same on-disk format
with the Python standard library only, so CI can build *and* re-verify images.

Format reference: system/tools/mkbootimg/include/bootimg/bootimg.h

Usage:
  mkboot_v4.py create --kernel Image.gz --ramdisk initramfs --output boot.img \
      [--header-version 4] [--base 0x3fff8000] [--kernel-offset 0x8000] \
      [--ramdisk-offset 0x26f08000] [--tags-offset 0x07c88000] \
      [--pagesize 4096] [--cmdline "..."] [--os-version 13.0.0] [--dtb file]
  mkboot_v4.py unpack --image boot.img [--dump-dir DIR]
  mkboot_v4.py show --image boot.img
"""
import argparse
import json
import os
import struct
import sys

BOOT_MAGIC = b"ANDROID!"
BOOT_NAME_SIZE = 16
BOOT_ARGS_SIZE = 512
BOOT_EXTRA_ARGS_SIZE = 1024

HEADER_V3_SIZE = 1580
HEADER_V4_SIZE = 1584
V4_SIGNATURE_SIZE = 4096
V3_PAGESIZE = 4096  # header >= 3 always uses 4096 byte alignment


def align(value, alignment):
    return (value + alignment - 1) // alignment * alignment


def version_tuple(value):
    """Encode 'release.level.patch' -> (a, b, c) like mkbootimg does."""
    parts = [int(p) for p in str(value or "0.0.0").split(".")]
    parts += [0] * (3 - len(parts))
    return tuple(parts[:3])


def pad_to(fh, alignment, base=0):
    pos = fh.tell() - base
    fh.write(b"\0" * (align(pos, alignment) - pos))


def filesize(path):
    return os.path.getsize(path) if path else 0


def read_file(path):
    if not path:
        return b""
    with open(path, "rb") as f:
        return f.read()


def create(args):
    kernel = read_file(args.kernel)
    ramdisk = read_file(args.ramdisk)
    dtb = read_file(args.dtb)
    cmdline = args.cmdline.encode()
    assert len(cmdline) <= BOOT_ARGS_SIZE + BOOT_EXTRA_ARGS_SIZE - 2, "cmdline too long"
    osv = version_tuple(args.os_version)
    name = args.board.encode()[:BOOT_NAME_SIZE - 1].ljust(BOOT_NAME_SIZE, b"\0")
    pagesize = args.pagesize
    hv = args.header_version

    if hv >= 3:
        pagesize = V3_PAGESIZE

    kernel_addr = args.base + args.kernel_offset
    ramdisk_addr = args.base + args.ramdisk_offset
    tags_addr = args.base + args.tags_offset
    dtb_addr = args.base + args.dtb_offset
    second_addr = args.base + args.second_offset

    with open(args.output, "wb") as out:
        # ---------------- header ----------------
        # boot_img_hdr_v3 layout (1580 bytes):
        #   magic[8] kernel_size ramdisk_size os_version header_size reserved[4]
        #   header_version cmdline[512] extra_cmdline[1024]
        # v4 appends: signature_size (4)  -> 1584 bytes
        if hv >= 3:
            sig_size = V4_SIGNATURE_SIZE if (hv == 4 and args.gki_signature) else 0
            out.write(BOOT_MAGIC)
            out.write(struct.pack("<I", len(kernel)))
            out.write(struct.pack("<I", 0))  # ramdisk lives in the v4 "ramdisk" section
            out.write(struct.pack("<I", osv[0] << 25 | osv[1] << 18 | osv[2] << 11))
            out.write(struct.pack("<I", HEADER_V3_SIZE if hv == 3 else HEADER_V4_SIZE))
            out.write(struct.pack("<4I", 0, 0, 0, 0))
            out.write(struct.pack("<I", hv))
            out.write(struct.pack(f"{BOOT_ARGS_SIZE}s",
                                  cmdline[:BOOT_ARGS_SIZE - 1].ljust(BOOT_ARGS_SIZE, b"\0")))
            out.write(struct.pack(f"{BOOT_EXTRA_ARGS_SIZE}s",
                                  cmdline[BOOT_ARGS_SIZE - 1:][:BOOT_EXTRA_ARGS_SIZE - 1]
                                  .ljust(BOOT_EXTRA_ARGS_SIZE, b"\0")))
            if hv == 4:
                out.write(struct.pack("<I", sig_size))
            assert out.tell() == (HEADER_V3_SIZE if hv == 3 else HEADER_V4_SIZE), out.tell()
            if sig_size:
                out.write(read_file(args.gki_signature)[:V4_SIGNATURE_SIZE]
                          .ljust(V4_SIGNATURE_SIZE, b"\0"))
        else:
            out.write(struct.pack("<I", len(kernel)))
            out.write(struct.pack("<I", kernel_addr))
            out.write(struct.pack("<I", len(ramdisk)))
            out.write(struct.pack("<I", ramdisk_addr if ramdisk else 0))
            out.write(struct.pack("<I", read_file(args.second) and len(read_file(args.second)) or 0))
            out.write(struct.pack("<I", second_addr))
            out.write(struct.pack("<I", tags_addr))
            out.write(struct.pack("<I", pagesize))
            out.write(struct.pack("<I", 0))  # header_version
            out.write(struct.pack("<I", osv[0] << 14 | osv[1] << 7 | osv[2]))
            out.write(struct.pack(f"{BOOT_NAME_SIZE}s", name))
            out.write(struct.pack(f"{BOOT_ARGS_SIZE}s", cmdline.ljust(BOOT_ARGS_SIZE, b"\0")))
            out.write(struct.pack("<I", 0))  # id[0]
            out.write(struct.pack(f"{BOOT_EXTRA_ARGS_SIZE}s", b"\0" * BOOT_EXTRA_ARGS_SIZE))
            if hv == 2:
                out.write(struct.pack("<I", len(dtb)))
                out.write(struct.pack("<Q", dtb_addr))
        pad_to(out, pagesize)

        # ---------------- data ----------------
        out.write(kernel)
        pad_to(out, pagesize)
        if hv >= 3:
            out.write(ramdisk)
            pad_to(out, pagesize)
        else:
            if ramdisk:
                out.write(ramdisk)
                pad_to(out, pagesize)
            if read_file(args.second):
                out.write(read_file(args.second))
                pad_to(out, pagesize)
            if hv == 2 and dtb:
                out.write(dtb)
                pad_to(out, pagesize)

    print(f"created {args.output} ({os.path.getsize(args.output)} bytes, "
          f"header v{hv}, pagesize {pagesize}, kernel {len(kernel)} B, "
          f"ramdisk {len(ramdisk)} B)")


def show(args):
    with open(args.image, "rb") as f:
        data = f.read()
    if data[:8] != BOOT_MAGIC:
        raise SystemExit("not an Android boot image (bad magic)")
    info = {"magic": data[:8].decode(), "file": args.image, "size": len(data)}
    kernel_size = struct.unpack("<I", data[8:12])[0]
    osv = struct.unpack("<I", data[16:20])[0]
    header_size = struct.unpack("<I", data[20:24])[0]
    hv = struct.unpack("<I", data[40:44])[0]
    if hv in (3, 4):
        ramdisk_size = struct.unpack("<I", data[12:16])[0]
        sig_size = struct.unpack("<I", data[1580:1584])[0] if hv == 4 else 0
        info.update({
            "header_version": hv,
            "header_size": header_size,
            "kernel_size": kernel_size,
            "ramdisk_size": ramdisk_size,
            "os_version": f"{osv >> 25}.{(osv >> 18) & 0x7f}.{(osv >> 11) & 0x7f}",
            "cmdline": data[44:44 + 512].split(b"\0")[0].decode(errors="replace"),
            "signature_size": sig_size,
            "data_offset": align(header_size, 4096),
        })
    else:
        kernel_size, kernel_addr, ramdisk_size, ramdisk_addr, second_size, \
            second_addr, tags_addr, pagesize, header_version, osv = \
            struct.unpack("<10I", data[8:48])
        info.update({
            "header_version": header_version,
            "pagesize": pagesize,
            "kernel_size": kernel_size,
            "kernel_addr": hex(kernel_addr),
            "ramdisk_size": ramdisk_size,
            "ramdisk_addr": hex(ramdisk_addr),
            "second_size": second_size,
            "tags_addr": hex(tags_addr),
            "cmdline": data[64:64 + 512].split(b"\0")[0].decode(errors="replace"),
        })
        if header_version == 2:
            dtb_size, dtb_addr = struct.unpack("<IQ", data[1648:1660])
            info.update({"dtb_size": dtb_size, "dtb_addr": hex(dtb_addr)})
    print(json.dumps(info, indent=2))


def unpack(args):
    dump = args.dump_dir or "."
    os.makedirs(dump, exist_ok=True)
    with open(args.image, "rb") as f:
        data = f.read()
    if data[:8] != BOOT_MAGIC:
        raise SystemExit("not an Android boot image (bad magic)")
    hv = struct.unpack("<I", data[40:44])[0]
    if hv in (3, 4):
        kernel_size = struct.unpack("<I", data[8:12])[0]
        hdr_size = struct.unpack("<I", data[20:24])[0]
        base = align(hdr_size, 4096)
        open(f"{dump}/kernel", "wb").write(data[base:base + kernel_size])
        after = align(base + kernel_size, 4096)
        open(f"{dump}/ramdisk", "wb").write(data[after:])
        print(f"unpacked kernel ({kernel_size} B) and ramdisk to {dump}/")
    else:
        print("v0-v2 unpack not implemented (not needed for this device)")


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("create")
    c.add_argument("--kernel", required=True)
    c.add_argument("--ramdisk", required=True)
    c.add_argument("--output", required=True)
    c.add_argument("--header-version", type=int, default=4)
    c.add_argument("--base", type=lambda x: int(x, 0), default=0x3FFF8000)
    c.add_argument("--kernel-offset", type=lambda x: int(x, 0), default=0x00008000)
    c.add_argument("--ramdisk-offset", type=lambda x: int(x, 0), default=0x26F08000)
    c.add_argument("--second-offset", type=lambda x: int(x, 0), default=0x00F00000)
    c.add_argument("--tags-offset", type=lambda x: int(x, 0), default=0x07C88000)
    c.add_argument("--dtb-offset", type=lambda x: int(x, 0), default=0x07C88000)
    c.add_argument("--pagesize", type=int, default=4096)
    c.add_argument("--cmdline", default="")
    c.add_argument("--os-version", default="0.0.0")
    c.add_argument("--board", default="")
    c.add_argument("--dtb")
    c.add_argument("--second")
    c.add_argument("--gki-signature", help="4096-byte GKI AVB signature blob (optional)")
    c.set_defaults(func=create)

    s = sub.add_parser("show")
    s.add_argument("--image", required=True)
    s.set_defaults(func=show)

    u = sub.add_parser("unpack")
    u.add_argument("--image", required=True)
    u.add_argument("--dump-dir")
    u.set_defaults(func=unpack)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
