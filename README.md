# LineageOS 24.0 device tree for Redmi K30 Ultra (cezanne)

Unofficial LineageOS 24.0 (Android 17) port for the Redmi K30 Ultra
(MediaTek MT6889Z / Dimensity 1000+). The vendor side is the stock MIUI
V12.5.11.0.RJNCNXM (Android 11) firmware; Android 17 runs on top of it with
the compatibility work described in [docs/PORTING.md](docs/PORTING.md).

This repository carries no proprietary files. You extract them from your own
copy of the stock MIUI fastboot ROM, see [docs/BUILDING.md](docs/BUILDING.md).

## Status

Working:

- Calls, SMS, mobile data on 5G SA/NSA and 4G, VoLTE, Wi-Fi calling.
- Wi-Fi, Bluetooth, GPS, NFC.
- Under-display fingerprint.
- Camera through Lineage Camera (Aperture) and other Camera2 apps:
  1080p 60 fps video on the main camera, slow motion through the standard
  high speed API at 120 and 240 fps (720p/1080p) on the main camera.
- Hardware video decoding and encoding (MediaTek OMX codecs), including H.264
  High profile.
- OpenGL ES 3.2 and Vulkan 1.1 (Unity games such as Arknights: Endfield run).
- Notification LED (breathing) and the pop-up camera lights.
- DC dimming (Settings > Display > Custom Display Settings, or the Quick
  Settings tile), also at 120 Hz.
- SOTER and IFAA services for WeChat/Alipay fingerprint payment are installed
  and the TEE reports ready. Enrolling a payment fingerprint is untested.

Known issues:

- The ultra-wide and macro cameras cannot record high speed video; the vendor
  HAL rejects every high speed rate on them. 480 fps is listed but does not work.
- 4K video is limited to 30 fps.
- MIUI Camera is not included.
- Opening ftrace (`atrace`, Perfetto ftrace data sources) can leave the caller
  stuck in uninterruptible sleep in `tracing_open_generic_tr` /
  `ring_buffer_reset_cpu`. Avoid kernel tracing until this is fixed.
- Builds are userdebug and signed with the AOSP test keys.
- After flashing an update, apps run without their ahead-of-time compiled code
  until background dexopt catches up (screen off and charging), and heavy apps
  stutter meanwhile. To compile from the existing profiles right away:
  `adb shell pm compile -m speed-profile -a`.

## ADB

USB debugging is on by default in userdebug builds
(`persist.sys.usb.config=adb` in `lineage_cezanne.mk`), and on an unlocked
bootloader it needs no authorization: `ro.adb.usb_only=1` makes adbd serve USB
without authorization and open no TCP, Wi-Fi or mDNS transport, and the
framework hides wireless debugging. adbd takes the unlocked state from
`androidboot.verifiedbootstate=orange` on the kernel command line, so root
modules that rewrite `ro.boot.verifiedbootstate` do not turn it off. Remove
both properties from `lineage_cezanne.mk` if you do not want this.

## Repository layout

| Path | Contents |
| --- | --- |
| `extract-files.py`, `proprietary-*.txt` | Blob list and fixups for extracting the stock firmware |
| `blob-patches/` | smali patches that extract-files.py applies to stock IMS/telephony jars |
| `patches/` | Patches for LineageOS platform projects, applied with `patches/apply-patches.sh` |
| `sukisu/` | Optional SukiSU (KernelSU) kernel variant |
| `release/` | Fastboot package scripts and installers |
| `docs/` | Build guide, porting notes, contribution notes |

The kernel is [android_kernel_xiaomi_mt6885](https://github.com/Dustella/android_kernel_xiaomi_mt6885)
(branch `lineage-24.0`). It is built with the platform.

## Device specifications

Basic   | Spec Sheet
-------:|:-------------------------
SoC     | MediaTek MT6889Z Dimensity 1000+ (7 nm)
CPU     | Octa-core (4x2.6 GHz Cortex-A77 & 4x2.0 GHz Cortex-A55)
GPU     | Mali-G77 MC9
Memory  | 6/8 GB RAM
Shipped Android Version | 10.0 with MIUI 12
Storage | 128/256/512 GB
Battery | Li-Po 4500 mAh, non-removable
Display | 1080 x 2400 pixels, 20:9 ratio, 6.67 inches, AMOLED, 120Hz, HDR10+
Camera  | 64MP(wide) 13MP(ultrawide) 5MP(telephoto macro) 2MP(depth)

## Credits

Based on the cezanne device tree, kernel and vendor work by
[NCJFCQJ](https://github.com/NCJFCQJ) and the LineageOS and MediaTek
community trees it builds on.
