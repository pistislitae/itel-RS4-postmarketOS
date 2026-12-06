#!/usr/bin/env bash
# flash-itel-s666ln.sh - install postmarketOS on a real itel RS4 (S666LN).
#
# *** READ THIS FIRST ***
#  * Unlocking the bootloader of the RS4 (fastboot flashing unlock) wipes the
#    device. Back up everything before you start.
#  * When you unlock, the vendor's `fastboot reboot fastboot` may or may not be
#    available; this script only needs `fastboot` in the regular bootloader.
#  * Keep a stock boot.img + vbmeta.img dump from this phone at hand, so you can
#    always `fastboot flash boot stock-boot.img` again.
#  * --disable-verification is mandatory: the vendor boot partition is AVB
#    signed and postmarketOS is not signed with the vendor key.
#
# What it flashes:
#   1. vbmeta (verification disabled -> lets an unsigned boot.img boot)
#   2. boot  <- boot-itel-s666ln-v4.img   (header v4, kernel + initramfs)
#   3. userdata <- the postmarketOS rootfs image (ext4, split image mode)
#   It does NOT touch dtbo/bootloader/vendor partitions: the vendor device tree
#   stays untouched so the stock OS still works after a reflash.
#
# Usage:
#   ./scripts/flash-itel-s666ln.sh out/
set -euo pipefail

OUT_DIR="${1:-out}"
BOOT_IMG="$OUT_DIR/boot-itel-s666ln-v4.img"
ROOT_IMG="${ROOT_IMG:-}"
DEVICE="itel-s666ln"

log() { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
die() { printf '\033[1;31mERROR: %s\033[0m\n' "$*" >&2; exit 1; }

command -v fastboot >/dev/null || die "install android-tools (fastboot) first"
[ -e "$BOOT_IMG" ] || die "missing $BOOT_IMG - run scripts/build-image.sh first"

log "checking device"
fastboot getvar product 2>&1 | grep -qi "s666ln\|mt6789\|rs4" \
	|| echo "WARNING: device product string does not look like an S666LN, continuing anyway"
fastboot getvar unlocked 2>&1 | grep -q "yes" \
	|| die "bootloader is not unlocked (fastboot flashing unlock)"

log "disabling Android verified boot (vbmeta)"
# an empty vbmeta image with verification flags cleared
dd if=/dev/zero of=/tmp/vbmeta-empty.img bs=1 count=0 2>/dev/null || true
fastboot --disable-verity --disable-verification flash vbmeta /tmp/vbmeta-empty.img || \
	echo "WARNING: vbmeta partition not flashed (some MTK units ignore this)"

log "flashing boot image (Android header v4)"
fastboot flash boot "$BOOT_IMG"

if [ -z "$ROOT_IMG" ]; then
	ROOT_IMG=$(ls -1 "$OUT_DIR"/*root.img "$OUT_DIR"/${DEVICE}-*.img 2>/dev/null | head -1 || true)
fi
if [ -n "$ROOT_IMG" ] && [ -e "$ROOT_IMG" ]; then
	log "flashing rootfs ($ROOT_IMG) to userdata"
	fastboot flash userdata "$ROOT_IMG" || die "rootfs flash failed (image larger than userdata?)"
else
	log "no rootfs image given - generate one with:"
	echo "  pmbootstrap install --split --filesystem ext4"
	echo "  then pass it: ROOT_IMG=/path/to/itel-s666ln-root.img $0 $OUT_DIR"
fi

log "rebooting"
fastboot reboot
cat <<'EOT'

If the device stays on the bootloader/logo:
  * boot to recovery and grab /proc/last_kmsg or `fastboot oem p2u on` logs
  * or connect UART/use mtk_uart to see the LK log
Restore stock Android:
  fastboot flash boot stock-boot.img && fastboot flash userdata stock-userdata.img
EOT
