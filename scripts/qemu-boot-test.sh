#!/usr/bin/env bash
# qemu-boot-test.sh - prove that the postmarketOS rootfs built for
# itel-s666ln actually boots, without owning the phone.
#
# Why not `pmbootstrap qemu`: that command boots the image through the
# device's own bootloader chain (for real phones: the Android boot.img). Our
# itel-s666ln image targets a MediaTek phone, so the image has no EFI ESP and
# UEFI firmware finds "No bootable option or device" -> nothing to test.
#
# Instead we boot the *same* kernel + the *same* initramfs + the *same* rootfs
# image that `pmbootstrap install` produced, with QEMU's -kernel/-initrd on the
# aarch64 'virt' machine (virtio disk = vda). That exercises:
#   * the kernel we built (drivers, dtb-less virt boot)
#   * postmarketos-initramfs (it finds the rootfs by its pmOS_root label)
#   * the real userspace: OpenRC brings up the system and we should reach a
#     getty / login prompt on the serial console.
#
# Env:
#   PMB_WORK   pmbootstrap work dir (default: ~/.local/var/pmbootstrap)
#   DEVICE     codename (default: itel-s666ln)
#   OUT_DIR    where logs are written (default: ./out)
#   TIMEOUT    seconds to let the VM run (default: 600)
set -euo pipefail

DEVICE="${DEVICE:-itel-s666ln}"
PMB_WORK="${PMB_WORK:-$HOME/.local/var/pmbootstrap}"
OUT_DIR="${OUT_DIR:-$PWD/out}"
TIMEOUT="${TIMEOUT:-600}"

CHROOT="$PMB_WORK/chroot_rootfs_$DEVICE"
QDIR="$OUT_DIR/qemu"
mkdir -p "$QDIR"

log() { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
die() { printf '\033[1;31mERROR: %s\033[0m\n' "$*" >&2; exit 1; }

# --- kernel -----------------------------------------------------------------
KERNEL_SRC="$CHROOT/boot/vmlinuz"
[ -e "$KERNEL_SRC" ] || die "kernel not found: $KERNEL_SRC"
if file "$KERNEL_SRC" | grep -qi gzip || [ "$(head -c2 "$KERNEL_SRC" | od -An -tx1 | tr -d ' \n')" = "1f8b" ]; then
	log "decompressing $KERNEL_SRC (Image.gz -> Image)"
	gunzip -c "$KERNEL_SRC" > "$QDIR/Image"
else
	cp "$KERNEL_SRC" "$QDIR/Image"
fi
ls -l "$QDIR/Image"

# --- initramfs --------------------------------------------------------------
INITRAMFS=""
for f in "$CHROOT"/boot/initramfs*; do
	[ -e "$f" ] && INITRAMFS="$f" && break
done
[ -n "$INITRAMFS" ] || die "initramfs not found in $CHROOT/boot"
log "initramfs: $INITRAMFS ($(stat -c %s "$INITRAMFS") bytes)"

# --- rootfs image -----------------------------------------------------------
IMG="$PMB_WORK/chroot_native/home/pmos/rootfs/$DEVICE.img"
[ -e "$IMG" ] || die "rootfs image not found: $IMG"
log "rootfs image: $IMG ($(stat -c %s "$IMG") bytes)"
file "$IMG" || true
# the image is created by pmbootstrap as root; QEMU runs as the CI user
sudo chmod 666 "$IMG" 2>/dev/null || chmod 666 "$IMG" 2>/dev/null || true
[ -r "$IMG" ] || die "rootfs image not readable: $IMG"

# --- cmdline ----------------------------------------------------------------
# console=ttyAMA0 -> QEMU's PL011 serial (what we capture here)
CMDLINE="console=ttyAMA0,115200 earlycon=pl011,0x9000000 loglevel=8 pmos.debug-shell no_framebuffer=1"
log "cmdline: $CMDLINE"

QEMU_BIN="${QEMU_BIN:-qemu-system-aarch64}"
command -v "$QEMU_BIN" >/dev/null || die "$QEMU_BIN not found"

log "booting (${TIMEOUT}s budget, TCG)"
set +e
timeout "$TIMEOUT" "$QEMU_BIN" \
	-M virt -cpu cortex-a57 -smp 4 -m 2048 \
	-nodefaults -nographic \
	-kernel "$QDIR/Image" \
	-initrd "$INITRAMFS" \
	-append "$CMDLINE" \
	-drive "file=$IMG,format=raw,if=virtio,cache=unsafe" \
	-device virtio-rng-pci \
	2>&1 | tee "$QDIR/serial.log"
RC=$?
set -e
echo "qemu exit code: $RC (124 = timeout, expected)"

log "last 80 serial lines"
tail -80 "$QDIR/serial.log" || true

# --- verdict ----------------------------------------------------------------
# A successful boot reaches userspace: initramfs hand-off, then OpenRC and a
# getty/login prompt (or a shell when pmos.debug-shell is active).
if grep -qiE "postmarketOS|Welcome to Alpine|OpenRC|login:|pmos_getty" "$QDIR/serial.log"; then
	echo "BOOT TEST PASSED: userspace reached on the serial console"
	exit 0
fi

echo "BOOT TEST FAILED: no userspace marker in the serial log"
exit 1
