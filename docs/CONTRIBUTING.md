# Contributing

## Ground rules

- Do not commit proprietary files. Anything from the stock firmware goes
  into `proprietary-files.txt` (or `proprietary-firmware.txt`) and is
  extracted by the user. Binary fixups belong in `extract-files.py`; smali
  changes to stock jars/APKs belong in `blob-patches/`.
- Do not commit device-specific data: serial numbers, IMEI/ICCID, logs from
  your phone, NV dumps, keys.
- Platform changes go into `patches/<project>/` as `git format-patch` output,
  one topic per patch, with a commit message that says what breaks without it.
  Map a new project in `patches/apply-patches.sh`.
- Kernel changes go to the kernel repository's `lineage-24.0` branch. The
  optional SukiSU hooks stay in `sukisu/`, so the standard kernel does not
  depend on an out-of-tree driver.

## Before sending a change

1. `patches/apply-patches.sh --check` reports every patch as `applied`.
2. A clean extraction from the stock ROM archive succeeds
   (`./extract-files.py <archive>`), and `vendor/xiaomi/cezanne` contains no
   unexpected changes.
3. `m` succeeds for `lineage_cezanne-cp2a-userdebug`.
4. Test on the phone what you changed. Say in the commit message what you
   tested and how; say so when something is only build-tested.

## Open problems

- Ultra-wide and macro cameras: no high speed video; the vendor HAL rejects
  the configurations. 4K is limited to 30 fps.
- MIUI Camera: not included. Packaging the MIUI 12.5 camera with its own JNI
  libraries through `extract-files.py` has not been tried.
- ftrace: opening tracefs can hang in `tracing_open_generic_tr` /
  `ring_buffer_reset_cpu`, which breaks `atrace` and Perfetto ftrace capture.
- `/data/vendor_de/md`: the stock `init.cccifsd.rc` creates it at
  `post-fs-data`, but it is missing on the running system. The modem works
  without it; when it exists, vendor services create `cacerts/` in it.
- `ro.adb.usb_only` never activates because the bootloader reports a
  `green` verified boot state even when unlocked.
- Payment fingerprint enrollment (SOTER/IFAA) is untested.
- Builds use the AOSP test keys. Sign releases with your own keys
  (https://wiki.lineageos.org/signing_builds) before distributing them widely.
