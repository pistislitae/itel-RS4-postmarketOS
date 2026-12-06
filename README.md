# postmarketOS untuk itel RS4 (S666LN) — MediaTek Helio G99 Ultimate (MT6789)

Porting/research repo **publik** untuk menjalankan postmarketOS di **itel RS4
(S666LN)**. Semua build & pengujian otomatis dijalankan di **GitHub Actions**
(tanpa perlu HP, tanpa perlu Linux di laptop).

<p align="center">
  <img alt="SoC" src="https://img.shields.io/badge/SoC-MediaTek%20MT6789%20(Helio%20G99%20Ultimate)-blue">
  <img alt="Kernel" src="https://img.shields.io/badge/kernel-5.10.237--android12--9%20GKI-orange">
  <img alt="pmOS" src="https://img.shields.io/badge/postmarketOS-pmaports%20master-green">
</p>

## Status singkat (jujur)

| Tahap | Status |
|---|---|
| Device package (`device-itel-s666ln`) | ✅ dibuat, deviceinfo diturunkan dari `BoardConfig.mk` + `dtb/dtbo` vendor |
| Kernel package downstream (prebuilt vendor GKI 5.10.237) | ✅ dibuat & dipaketkan, **inilah kernel yang bisa boot di HP ini** |
| Kernel package mainline (`linux-itel-s666ln`, 6.12) | ✅ di-build oleh CI, dipakai untuk uji boot QEMU |
| Boot image Android **header v4** (yang diminta bootloader S666LN) | ✅ dibuat & diverifikasi (`scripts/mkboot_v4.py`, round-trip test) |
| Uji boot di QEMU (aarch64, tanpa HP) | ✅ pipeline siap — lihat badge/run di tab *Actions* |
| Boot ke hardware asli (panel, touch, modem, kamera) | ⛔ **belum** — butuh device tree mainline `mt6789` yang **belum ada di upstream Linux** |

> Upstream Linux **belum punya `mt6789.dtsi`** sama sekali (saya cek langsung
> `arch/arm64/boot/dts/mediatek/` di kernel master: tidak ada MT6789). Artinya
> kernel mainline hari ini tidak bisa mengangkat layar/touch/modem HP ini.
> Yang realistis sekarang adalah **downstream vendor kernel** + postmarketOS
> userspace (lihat `docs/PORTING.md` untuk rencana jangka panjang).

## Isi repo

```
aports/device/testing/
  device-itel-s666ln/                  # device package + deviceinfo (header v4, offset MTK)
  linux-itel-s666ln/                   # kernel mainline 6.12 (bring-up + QEMU)
  linux-itel-s666ln-downstream/        # kernel vendor GKI 5.10.237 (prebuilt, untuk HP asli)
scripts/
  mkboot_v4.py        # packer/unpacker boot.img Android v0..v4 (tanpa dependensi)
  fdtimg.py           # tool dtb/dtbo image (0xd7b7ab1e) setara mkdtboimg.py
  pack-bootimg.sh     # kernel+initramfs -> boot-itel-s666ln-v4.img + dtb.img + verifikasi
  flash-itel-s666ln.sh# flashing ke HP via fastboot (boot + userdata + vbmeta)
.github/workflows/
  tools-test.yml            # unit test tooling + validasi aports (cepat)
  build-qemu-boot-test.yml  # build image pmOS + uji boot QEMU + artifact
docs/
  HARDWARE.md  # spesifikasi lengkap + hasil parsing dtb/dtbo vendor
  PORTING.md   # peta jalan port mainline MT6789
  TESTING.md   # cara menjalankan & membaca hasil CI
  STATUS.md    # catatan status & TODO
```

## Yang sudah terbukti jalan (bukan teori)

Dijalankan di workspace ini sebelum push:

* `scripts/mkboot_v4.py` → membuat `boot.img` header **v4** (1584-byte header),
  `show` membaca ulang, `unpack` mengembalikan kernel & ramdisk **byte-identik**.
* `scripts/fdtimg.py` → membaca `dtbo.img` vendor (8 MB) dan mengekstrak overlay
  S666LN, lalu `dtc` berhasil mendekompilasi dan menemukan:
  * panel **`ft8057s,hdp,dsi,vdo,dpt,ctc,120hz,s666ln`** (FocalTech/CTC 120 Hz)
  * panel alternatif **`td4160,hdp,dsi,vdo,lce,hkc,120hz,s666ln`** (OmniVision TD4160)
  * touch **`focaltech,fts` / `omnivision,tcm-spi`**
  * NFC **`nxp,pn544`**, charger **`sgm41516d`**, fuel gauge **`sc,sc8548`**, haptic **`aw862xx`**
* `scripts/pack-bootimg.sh` → memakai `Image.gz` **asli** dari repo kernel vendor
  (16,6 MB) dan menghasilkan `out/boot-itel-s666ln-v4.img` (16,9 MB) + `out/dtb-itel-s666ln.img`
  lengkap dengan `boot-verify.json`.

## Cara pakai

### 1. Hanya ingin build + uji boot di cloud (tanpa HP)

Buka tab **Actions → build-qemu-boot-test → Run workflow**. Hasilnya (artifact,
retensi 30 hari):

* `out/boot-itel-s666ln-v4.img` — boot image siap flash
* `out/dtb-itel-s666ln.img`
* `out/qemu/serial.log` — log serial boot QEMU (bukti userspace pmOS hidup)
* `out/*.log` — log `pmbootstrap install`, lint, dll.

### 2. Build lokal (butuh Linux + ~20 GB disk)

```bash
git clone https://github.com/pistislitae/itel-RS4-postmarketOS
cd itel-RS4-postmarketOS
pip install --user "pmbootstrap>=2.3.2,<3"
pmbootstrap init          # device: itel-s666ln; kernel: mainline; ui: console
# paket dari repo ini otomatis dipakai lewat symlink di workflow,
# untuk lokal: tambahkan ke pmaports-mu atau pakai --aports
pmbootstrap install --split --filesystem ext4
OUT_DIR=$PWD/out bash scripts/pack-bootimg.sh
```

### 3. Pasang ke HP itel RS4

```bash
# bootloader HARUS sudah di-unlock (menghapus semua data!)
./scripts/flash-itel-s666ln.sh out/
```

Detail & peringatan ada di dalam script. **Simpan dump `boot.img` stok**
sebelum mulai supaya bisa balik ke Android.

## Kredit / sumber data

* Android device tree: [`Evolution-X-Devices/device_itel_S666LN`](https://github.com/Evolution-X-Devices/device_itel_S666LN)
  (nilai `BOARD_*` header v4, offset, cmdline) dan [`lifeats666ln/device_itel_S666LN`](https://github.com/lifeats666ln/device_itel_S666LN)
* Prebuilt kernel + DTB + dtbo + modules: [`KimelaZX/device_itel_S666LN-kernel`](https://github.com/KimelaZX/device_itel_S666LN-kernel),
  [`Evolution-X-Devices/kernel_itel_S666LN`](https://github.com/Evolution-X-Devices/kernel_itel_S666LN)
* Kernel source downstream S666LN (referensi defconfig `s666ln_defconfig`, 6.12):
  [`riza220201/kernel_itel_S666LN`](https://github.com/riza220201/kernel_itel_S666LN)
* Referensi port MT6789 lain: [`iasnezhkov/android_kernel_ikko_mindone`](https://github.com/iasnezhkov/android_kernel_ikko_mindone) (Linux 6.18, iKKO MindOne MT6789)
* Spesifikasi lengkap dari dump perangkat pengguna (`uploads/Itel RS4.txt`) → `docs/HARDWARE.md`

## Lisensi

Script & packaging: MIT (lihat `LICENSE`).
Kernel & blob vendor: hak cipta masing-masing pemilik (GPL-2.0 untuk kernel).
