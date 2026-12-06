# Peta Jalan Porting postmarketOS — itel RS4 (MT6789)

Dokumen ini menjelaskan **apa yang realistis sekarang**, apa yang sudah
dikerjakan di repo ini, dan langkah konkret berikutnya.

## 0. Fakta yang menentukan strategi

1. **Upstream Linux belum mendukung MT6789.** Di `arch/arm64/boot/dts/mediatek/`
   (linux master) tidak ada `mt6789*.dtsi`; yang ada hanya MT6795, MT6779,
   MT8183/8186/8188/8192/8195, MT8365, MT8516, dsb. Artinya: **tidak ada device
   tree mainline**, tanpa itu tidak ada clock/pinctrl/regulator/GPU/DSI yang
   bisa di-probe.
2. Kernel vendor (5.10.237 GKI android12) **sudah** mendukung semua hardware ini
   (lihat `docs/HARDWARE.md`), tetapi hanya bisa dipakai lewat jalur
   *downstream/GKI* — bukan style postmarketOS mainline.
3. Bootloader S666LN mengharapkan **Android boot header v4** dan boot.img
   **tanpa dtb** (dtb/dtbo terpisah). pmbootstrap secara default hanya bisa
   header v2 → karena itu repo ini punya `scripts/mkboot_v4.py`.

## 1. Sudah selesai di repo ini

* [x] Device package pmOS (`device-itel-s666ln`) dengan deviceinfo akurat
      (offset, pagesize, header v4, cmdline vendor).
* [x] Kernel package downstream **prebuilt** dari artifact vendor GKI 5.10.237
      (`linux-itel-s666ln-downstream`) — kernel yang benar-benar bisa boot.
* [x] Kernel package mainline 6.12 (`linux-itel-s666ln`) + config virtio untuk
      membuktikan boot di QEMU (pipeline CI).
* [x] Tooling bebas dependensi: `mkboot_v4.py` (boot header v4) dan
      `fdtimg.py` (dt/dtbo table), sudah diuji round-trip.
* [x] `scripts/pack-bootimg.sh` → `boot-itel-s666ln-v4.img` dari kernel vendor asli.
* [x] `scripts/flash-itel-s666ln.sh` → flashing fastboot (vbmeta + boot + userdata).
* [x] Workflow CI: unit test tooling + build image + **boot test di QEMU** + artifact.

## 2. Langkah berikutnya (berurutan, realistis)

### Tahap A — pmOS userspace di atas kernel vendor (target terdekat)

1. Build `linux-itel-s666ln-downstream` (prebuilt) + rootfs pmOS, lalu pack
   `boot-itel-s666ln-v4.img` dengan initramfs pmOS.
2. Flash dan uji boot. Yang biasanya berhasil lebih dulu di device GKI:
   * framebuffer/console lewat `simplefb`/`msm-fb-refresher`-style (di MTK:
     `mediatek-drm` vendor butuh service Android → kemungkinan layar mati;
     alternatif: `mkp.ko`/`mtkfb` mode atau `simplefb`).
   * USB networking (RNDIS) → SSH ke `172.16.42.1`.
3. Buat paket `postmarketos-base-downstream` + *initramfs hook* untuk mount
   `/dev/block/by-name/userdata` (f2fs/ext4) karena skema partisi A/B MTK.

### Tahap B — panaskan jalur mainline (yang bikin port ini “selesai”)

Semua driver di bawah adalah pekerjaan **upstream Linux**, bukan sekadar
packaging. Urutan yang biasa dipakai port MTK lain:

| # | Blok | Driver upstream | Kesulitan |
|---|---|---|---|
| 1 | UART + timer + GIC | `8250_mtk`, `arm,armv8-timer` | rendah (bisa jalan hari ini via DT) |
| 2 | Pinctrl | `pinctrl-mt6789.c` (belum ada) → tiru `pinctrl-mt6779.c` | sedang |
| 3 | Clock | `clk-mt6789-*` (belum ada) → tiru `clk-mt8186`/`mt8195` | **tinggi** |
| 4 | PMIC | MT6358/MT6366 sudah ada; tambah node S666LN | sedang |
| 5 | Regulator/SCPSYS | `mtk-pm-domains` | sedang |
| 6 | Storage | `mmc-mtk` (MSDC) + UFS (`ufs-mediatek`) | sedang |
| 7 | USB | `mtu3`, `xchi-mtk`, `tphy` | sedang |
| 8 | Layar | DSI + panel `ft8057s`/`td4160` → `drivers/gpu/drm/panel/panel-*.c` | **tinggi** |
| 9 | Touch | `focaltech_ft8057s` (driver pribadi → upstream-in) | sedang |
| 10 | Charger/fuel gauge | `sgm41516d`, `sc8548` (extcon/power-supply) | sedang |
| 11 | Wi-Fi/BT | `mt6789-consys` + `mt7921`-style | **tinggi** |
| 12 | Modem/teleponi | butuh `mcf`/`ccci` mainline (belum ada) | **sangat tinggi** |

Praktiknya, port MT6789 mainline yang paling maju saat ini adalah
[`iasnezhkov/android_kernel_ikko_mindone`](https://github.com/iasnezhkov/android_kernel_ikko_mindone)
(Linux 6.18 di iKKO MindOne, MT6789) — repo itu bisa dipakai sebagai referensi
DT/driver, walau target-nya Android + Kleaf, bukan pmOS.

### Tahap C — kalau targetnya “pmOS penuh”

Butuh (a) device tree mainline `mt6789-itel-s666ln`, (b) minimal blok 1–9 di
atas, (c) maintainer yang mau kirim patch ke LKML. Ini pekerjaan berbulan-bulan
dan tidak bisa dijanjikan oleh CI.

## 3. Alternatif yang sering dipakai untuk device MTK

* **Kernel vendor + pmOS “downstream”** (Tahap A): paling cepat, tapi rapuh.
* **Halium / Ubuntu Touch**: pakai `libhybris` di atas Android HAL vendor —
  jauh lebih mungkin berhasil di MTK daripada mainline penuh.
* **Droidian/other hybris distro**: sama, jalur libhybris.

## 4. Referensi teknis yang dipakai

* pmaports MT6768 (Volla Phone 22, MT6768) — contoh device MTK mainline:
  `device/testing/device-volla-mimameid` + `linux-postmarketos-mediatek-mt6768`.
* mtk-mainline: <https://gitlab.com/mtk-mainline>
* Skema boot v4: `system/tools/mkbootimg/include/bootimg/bootimg.h`
* dtbo image: `system/libufdt/utils/src/mkdtboimg.py`
