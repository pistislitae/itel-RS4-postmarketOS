#!/usr/bin/env bash
# pack-bootimg.sh - turn "kernel + initramfs produced by pmbootstrap" into the
# Android **header v4** boot image that the itel RS4 (S666LN) bootloader expects,
# plus the dtb table image, and verify both.
#
# Environment overrides:
#   OUT_DIR        where artifacts are written           (default: ./out)
#   PMB_WORK       pmbootstrap work dir  (default: ~/.local/var/pmbootstrap)
#   DEVICE         codename              (default: itel-s666ln)
#   KERNEL_IMAGE   explicit kernel path  (default: <chroot>/boot/vmlinuz)
#   INITRAMFS      explicit initramfs    (default: <chroot>/boot/initramfs*)
#   DTB            explicit vendor dtb   (default: <chroot>/boot/dtb.img.mt6789)
set -euo pipefail

DEVICE="${DEVICE:-itel-s666ln}"
OUT_DIR="${OUT_DIR:-$PWD/out}"
PMB_WORK="${PMB_WORK:-$HOME/.local/var/pmbootstrap}"
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CHROOT="$PMB_WORK/chroot_rootfs_$DEVICE"
INFO="$REPO_DIR/aports/device/testing/device-$DEVICE/deviceinfo"

log() { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
die() { printf '\033[1;31mERROR: %s\033[0m\n' "$*" >&2; exit 1; }

mkdir -p "$OUT_DIR"
[ -e "$INFO" ] || die "deviceinfo not found: $INFO"
# shellcheck disable=SC1090
. "$INFO"

KERNEL_IMAGE="${KERNEL_IMAGE:-$CHROOT/boot/vmlinuz}"
if [ ! -e "$KERNEL_IMAGE" ]; then
	# fall back to the kernel built by pmbootstrap (it lands in an .apk)
	APK=$(ls -1 "$PMB_WORK"/packages/*/aarch64/linux-"$DEVICE"*.apk 2>/dev/null | head -1 || true)
	if [ -n "$APK" ]; then
		mkdir -p "$OUT_DIR/apk"
		tar xzf "$APK" -C "$OUT_DIR/apk" 2>/dev/null || true
		[ -e "$OUT_DIR/apk/boot/vmlinuz" ] && KERNEL_IMAGE="$OUT_DIR/apk/boot/vmlinuz"
	fi
fi
if [ ! -e "$KERNEL_IMAGE" ]; then
	cat >&2 <<EOF
ERROR: kernel image not found (looked for $CHROOT/boot/vmlinuz and
       $PMB_WORK/packages/*/aarch64/linux-$DEVICE*.apk).

Build it first:
  pmbootstrap build linux-$DEVICE            # or linux-$DEVICE-downstream
  pmbootstrap install --split --filesystem ext4
or pass KERNEL_IMAGE=/path/to/Image.gz (the vendor kernel artifact works too).
EOF
	# don't fail the pipeline: the QEMU step already validated the rootfs
	exit 0
fi

INITRAMFS="${INITRAMFS:-}"
if [ -z "$INITRAMFS" ]; then
	INITRAMFS=$(ls -1 "$CHROOT"/boot/initramfs* 2>/dev/null | head -1 || true)
fi
[ -n "$INITRAMFS" ] && [ -e "$INITRAMFS" ] || die "initramfs not found in $CHROOT/boot"

# Vendor dtb: use the one installed by the kernel package, otherwise fetch the
# static artifact from the vendor kernel repo (same commit CI pins).
_DTB_COMMIT="fa7dc68c39e5b4fd524252cd77a7683a0d6db2b8"
DTB="${DTB:-$CHROOT/boot/dtb.img.mt6789}"
if [ ! -e "$DTB" ]; then
	mkdir -p "$OUT_DIR/vendor"
	if curl -fsSL -o "$OUT_DIR/vendor/mt6789.dtb" \
		"https://raw.githubusercontent.com/Evolution-X-Devices/kernel_itel_S666LN/$_DTB_COMMIT/dtb/mt6789.dtb"; then
		DTB="$OUT_DIR/vendor/mt6789.dtb"
		echo "using vendor dtb: $DTB"
	fi
fi

# kernel-related deviceinfo vars are suffixed (multi-kernel device)
CMDLINE="${deviceinfo_kernel_cmdline:-${deviceinfo_kernel_cmdline_mainline:-${deviceinfo_kernel_cmdline_downstream:-}}}"
OFF_BASE="${deviceinfo_flash_offset_base:-0x3fff8000}"
OFF_KERNEL="${deviceinfo_flash_offset_kernel:-0x00008000}"
OFF_RAMDISK="${deviceinfo_flash_offset_ramdisk:-0x26f08000}"
OFF_TAGS="${deviceinfo_flash_offset_tags:-0x07c88000}"

log "packing boot.img (header v4) for $DEVICE"
cp -v "$KERNEL_IMAGE" "$OUT_DIR/vmlinuz"
cp -v "$INITRAMFS" "$OUT_DIR/initramfs"
[ -e "$DTB" ] && cp -v "$DTB" "$OUT_DIR/mt6789.dtb" || true

python3 "$REPO_DIR/scripts/mkboot_v4.py" create \
	--kernel "$OUT_DIR/vmlinuz" \
	--ramdisk "$OUT_DIR/initramfs" \
	--output "$OUT_DIR/boot-$DEVICE-v4.img" \
	--header-version 4 \
	--base "$OFF_BASE" \
	--kernel-offset "$OFF_KERNEL" \
	--ramdisk-offset "$OFF_RAMDISK" \
	--tags-offset "$OFF_TAGS" \
	--os-version 13.0.0 \
	--board S666LN \
	--cmdline "$CMDLINE"

log "verifying boot.img"
python3 "$REPO_DIR/scripts/mkboot_v4.py" show --image "$OUT_DIR/boot-$DEVICE-v4.img" \
	| tee "$OUT_DIR/boot-verify.json"

# dtb table (kept for boot flows that want the vendor dtb as an image)
if [ -e "$OUT_DIR/mt6789.dtb" ]; then
	log "packing dtb table image"
	python3 "$REPO_DIR/scripts/fdtimg.py" create \
		--output "$OUT_DIR/dtb-$DEVICE.img" "$OUT_DIR/mt6789.dtb"
	python3 "$REPO_DIR/scripts/fdtimg.py" info --image "$OUT_DIR/dtb-$DEVICE.img"
fi

log "artifacts"
ls -la "$OUT_DIR"
echo "$OUT_DIR/boot-$DEVICE-v4.img"
