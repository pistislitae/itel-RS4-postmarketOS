# itel RS4 (S666LN) — Data Perangkat Keras & Kernel

Semua nilai di bawah **diverifikasi dari sumber nyata**, bukan asumsi:

1. Dump perangkat pengguna (`Itel RS4.txt`, 39 KB) — diambil langsung dari HP.
2. `BoardConfig.mk` dari device tree Evolution-X (`branch: bka`) — sumber offset & header boot.
3. `dtb/mt6789.dtb` + `dtbo.img` dari `Evolution-X-Devices/kernel_itel_S666LN`
   (`commit fa7dc68`, 9 Feb 2026) — di-decompile dengan `dtc`, di-parse dengan `scripts/fdtimg.py`.
4. README device tree `lifeats666ln/device_itel_S666LN`.

## 1. Identitas

| Item | Nilai |
|---|---|
| Model / nama pemasaran | itel S666LN = **itel RS4** |
| Board / device | `itel-S666LN` (papan `itel-S666LN`) |
| Nama produk | `S666LN-OP` |
| Fingerprint | `Itel/S666LN-OP/itel-S666LN:13/TP1A.220624.014/251212V1661:user/release-keys` |
| Build ID | `S666LN-MA66BABCDEFLMNQ-T-OP-251212V1661` |
| Android bawaan | 13 (Tiramisu), API 33, patch keamanan 2026-01-01 |
| Baseband | `MOLY.LR13.R2.MP.V128.3.P15` (MTK MOLY) |

## 2. SoC / CPU / GPU

| Item | Nilai |
|---|---|
| SoC | MediaTek **MT6789** (Helio G99 / G99 Ultimate); DTB vendor: `model = "MT6789"`, `compatible = "mediatek,MT6789"` |
| Alias keluarga | MT8781 (varian tablet), MT6789V/CD, MT6789G — **semua kompatibel secara DTB** |
| CPU | 2× Cortex-A76 @2.2 GHz + 6× Cortex-A55 @2.0 GHz (terlihat di DTB: `cpu@100/101` = A76, `cpu@000..005` = A55) |
| GPU | ARM Mali-G57 MC2 (Valhall), driver vendor `mali_kbase_mt6789.ko` |
| RAM | 12 GB LPDDR4X @2133 MHz (11,42 GB terlihat oleh OS) |
| Storage | 256 GB UFS 2.2 (227,83 GB tersedia untuk userdata) |
| Proses | 6 nm |

## 3. Layar & sentuh (hasil parsing dtbo vendor)

| Item | Nilai |
|---|---|
| Resolusi | **720 × 1612**, rasio 20:9 |
| Driver panel #1 | `ft8057s,hdp,dsi,vdo,dpt,ctc,120hz,s666ln` → modul `ft8057s_hdp_dsi_vdo_dpt_ctc_120hz_s666ln.ko` |
| Driver panel #2 (varian) | `td4160,hdp,dsi,vdo,lce,hkc,120hz,s666ln` → modul `omnivision_td4160.ko` |
| Panel | HDP (Hole-Display-Panel / notch), DSI **video mode** (bukan command mode), 120 Hz |
| Touch | **FocalTech FT8057S** SPI (`focaltech_ft8057s_spi.ko`), jalur alternatif `omnivision,tcm-spi`; IRQ GPIO 9, reset GPIO 0x98 |

> Catatan porting: karena panel-nya DSI **video mode** + 120 Hz, driver
> mainline `panel-simple`/`panel-mipi-dsi` belum tentu cocok; kemungkinan perlu
> driver panel custom di `drivers/gpu/drm/panel/`.

## 4. Kamera (dari dtbo)

| Node | Compatible | Keterangan |
|---|---|---|
| `camera_main` | `mediatek,camera_main` | kamera belakang, ada `main2af`, `main3af`, `subaf` (multi-AF) |
| `camera_sub` | `mediatek,camera_sub` | kamera depan |
| `camera_main_two` | `mediatek,camera_main_two` | lensa tambahan |
| EEPROM | `mediatek,camera_eeprom` ×3 | kalibrasi per-modul |
| Strobe | `flashlights_ocp81375`, `flashlights_aw36515` | dua varian flash |

Dump Android melaporkan kamera belakang **13 MP (4096×3072)** dan depan **8 MP
(3264×2448)**. (GSMArena/README device tree menyebut 50 MP untuk unit lain —
berarti ada beberapa SKU kamera; cek `camera_eeprom` di unitmu.)

## 5. Daya / charging (dari dtbo)

| Komponen | Node |
|---|---|
| Charger IC | `mediatek,sgm41516d`, `southchip,sc8950` |
| Fuel gauge | `sc,sc8548-standalone` |
| Charger pump | `richtek,hl7139a` (modul `hl7139a.ko`) |
| PD manager | `mediatek,rt-pd-manager`, `richtek,pca_rfc_ta`, `richtek,rfc_ta` |
| Protokol cepat | PE, PE2, PE45, PE5, PD, TC30, HVDCP20 |
| Baterai | 5000 mAh Li-ion, 4,124 V @39 °C (dump) |

## 6. Konektivitas

| Item | Nilai |
|---|---|
| Wi-Fi | MediaTek Connac (`mediatek,mt6789-consys`, `mediatek,wifi`), driver `wlan_drv_gen4m_6789.ko`, BT 5.2 (`bt_drv_connac1x.ko`) |
| NFC | **NXP PN544** (`nxp,pn544`) — konfigurasi `configs/nfc/libnfc-nxp.conf` di device tree |
| Modem | MTK MOLY, `ccci_md_all.ko` |
| GNSS | `mediatek,gps` (`gps_drv_stp.ko`) |
| USB | `mediatek,mt6789-usb20` (USB 2.0), Type-C `mediatek,usb_type_c`, OTG `tran,otg_fun` |

## 7. Sensor & lain-lain (dari dtbo + dump)

Akelerometer, giroskop, magnetometer/kompas, sensor cahaya, dan proksimiti
semuanya dilaporkan Android (`android.hardware.sensor.*`). Node terkait:
`mediatek,touch`, `goodix,touch`, `sspm`/`scp` (sensorhub: `sensorhub.ko`),
haptic `awinic,haptic_nv` (`aw862xx_haptic.ko`), audio `tran_audio,audio`
(`snd-soc-mt6789-afe.ko`, `snd-soc-fs1599.ko`, `snd-soc-tfa98xx.ko`),
FM radio `mediatek,fmradio`, vibrator `regulator-vibrator`.

## 8. Boot / kernel

| Item | Nilai |
|---|---|
| Kernel bawaan | **5.10.237-android12-9-00013-gd09ef2e980e0-ab13968955** (GKI android12-5.10, aarch64) |
| Jenis image | Android **boot header v4** (GKI): `BOARD_BOOT_HEADER_VERSION := 4`, `BOARD_USES_GENERIC_KERNEL_IMAGE := true` |
| DTB di boot.img? | **Tidak** (`BOARD_KERNEL_SEPARATED_DTBO`, `BOARD_INCLUDE_DTB_IN_BOOTIMG` untuk build AOSP; image yang dikirim ke HP pakai dtbo terpisah) |
| Partisi | A/B + dynamic partitions (`super` 9,1 GB), `BOARD_USES_METADATA_PARTITION := true` |
| Pagesize | 4096 |
| Base / offset | `0x3fff8000` / kernel `0x8000`, ramdisk `0x26f08000`, tags & dtb `0x07c88000` |
| Cmdline vendor | `bootopt=64S3,32N2,64N2 androidboot.init_fatal_reboot_target=recovery androidboot.serialconsole=0` |
| VB | AVB aktif → flashing pmOS wajib `--disable-verification` pada vbmeta |

## 9. Inventaris modul kernel vendor (dipakai untuk rencana mainline)

`ramdisk/` (initramfs, ±70 modul): `mkp.ko`, `bootprof.ko`, `mtk_disp_notify.ko`,
`focaltech_ft8057s_spi.ko`, `ft8057s_hdp_dsi_vdo_dpt_ctc_120hz_s666ln.ko`,
`mediatek-drm.ko`, `mtk-drm-gateic.ko`, `clk-mt6789*.ko`, `cmdq-*.ko`,
`pinctrl`/`i2c-mt65xx.ko`, `charger_class.ko`, `leds-mtk*.ko`, `pmic` dsb.
`vendor_dlkm/` (±200 modul): `mali_kbase_mt6789.ko`, `wlan_drv_gen4m_6789.ko`,
`ccci_md_all.ko`, `snd-soc-mt6789-afe.ko`, `mtk-vcodec-*.ko`, `camera_*.ko`,
`imgsensor_isp6s.ko`, `gt9886.ko`/`gt9896s.ko` (touch alternatif),
`nfc_i2c.ko`, `aw862xx_haptic.ko`, `zram.ko`, dll.

Daftar lengkap bisa dilihat dengan:

```bash
python3 scripts/fdtimg.py info --image dtbo.img
tar tzf <vendor-kernel>.tar.gz | grep '\.ko$'
```
