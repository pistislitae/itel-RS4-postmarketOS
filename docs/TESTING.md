# Menjalankan & Membaca Hasil CI

## Workflow `tools-test` (2–3 menit)

Dijalankan setiap push/PR. Isinya:

1. round-trip `mkboot_v4.py` (`create` → `show` → `unpack` → `cmp`)
2. round-trip `fdtimg.py` (`create` → `info` → `dump` → `cmp`)
3. `bash -n` semua APKBUILD + validasi semua variabel `deviceinfo_*`
4. **regression check** unduh `dtb/mt6789.dtb` + `dtbo.img` vendor, pastikan
   overlay masih memuat panel `ft8057s`/`td4160`, touch `focaltech,fts`, NFC `pn544`

## Workflow `build-qemu-boot-test` (30–90 menit di runner gratis)

1. install pmbootstrap + pmaports (channel `master`) + tautkan paket repo ini
2. `pmbootstrap install --split --filesystem ext4` → image rootfs pmOS
3. `pmbootstrap qemu --no-kvm --display none` → boot aarch64 di QEMU (TCG).
   Kriteria lulus: log serial memuat banner postmarketOS/OpenRC.
   (Tanpa KVM, boot aarch64 emulasi bisa 5–15 menit — karena itu timeout 15 menit.)
4. `scripts/pack-bootimg.sh` → `boot-itel-s666ln-v4.img` + verifikasi header.
5. Upload artifact `out/**` (30 hari).

### Artifact yang harus kamu lihat setelah run sukses

| File | Isi |
|---|---|
| `out/boot-itel-s666ln-v4.img` | boot image header v4 (kernel+initramfs) siap flash |
| `out/boot-verify.json` | hasil verifikasi header (magic, versi, ukuran) |
| `out/dtb-itel-s666ln.img` | dtb table image |
| `out/qemu/serial.log` | log boot QEMU |
| `out.install.log` | log pemasangan pmOS |

## Mengapa QEMU, bukan HP?

CI tidak punya akses ke HP-mu, dan kernel vendor 5.10 GKI **tidak bisa** jalan di
QEMU (tidak ada driver virtio, clock MTK menunggu hardware asli). Karena itu
pipeline memisahkan dua hal:

* **validasi rootfs/userspace** → kernel mainline + QEMU (bisa 100% otomatis)
* **validasi artifact untuk HP** → packing `boot.img` header v4 dari kernel
  vendor + verifikasi struktur (bisa 100% otomatis)

Boot di hardware asli hanya bisa diuji olehmu (atau dengan device farm), karena
butuh bootloader unlocked + kabel USB.
