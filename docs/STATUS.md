# STATUS

Terakhir diperbarui: 2026-12-06

## Selesai

- [x] Riset sumber: device tree Android (2 repo), kernel prebuilt, defconfig 6.12, DTB & DTBO vendor
- [x] Ekstraksi & verifikasi data hardware dari `dtbo.img` (panel, touch, NFC, charger, kamera)
- [x] Device package pmOS `device-itel-s666ln` + deviceinfo (header v4, offset MTK, cmdline)
- [x] Kernel package `linux-itel-s666ln` (mainline 6.12.60, config virtio+binder+fs)
- [x] Kernel package `linux-itel-s666ln-downstream` (prebuilt GKI 5.10.237, checksum vendor)
- [x] `scripts/mkboot_v4.py` — packer/unpacker boot header v0..v4 (std lib saja) + round-trip test
- [x] `scripts/fdtimg.py` — dt/dtbo table tool + round-trip test
- [x] `scripts/pack-bootimg.sh` — menghasilkan `boot-itel-s666ln-v4.img` dari kernel vendor asli (diuji lokal)
- [x] `scripts/flash-itel-s666ln.sh` — flashing fastboot
- [x] Workflow `tools-test` + `build-qemu-boot-test`

## Terbuka / butuh kamu

- [ ] Jalankan workflow `build-qemu-boot-test` dan cek `out/qemu/serial.log`
      (butuh 1 klik di tab Actions; runner gratis punya kuota 2000 menit/bulan)
- [ ] Uji flash di HP: butuh bootloader unlocked + dump `boot.img` stok
- [ ] Layar: apakah `mkp.ko`/`mtkfb` bisa dipakai tanpa Android surfaceflinger?
- [ ] `postmarketos-base-downstream` + hook initramfs untuk partisi A/B MTK
- [ ] Mainline MT6789: pinctrl → clock → mmsys/DSI → panel (lihat docs/PORTING.md)

## Catatan penting

* Kernel mainline **tidak** bisa boot HP ini sekarang (tidak ada `mt6789.dtsi` upstream).
* Kernel vendor 5.10.237 **tidak** bisa diuji di QEMU CI.
* Karena itu pipeline memisahkan "uji userspace (QEMU)" dan "uji artifact flash (struktur)".
