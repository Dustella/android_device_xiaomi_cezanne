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
- Bluetooth: users report instability, with no reproduction yet. Capture
  `adb logcat -b all` and `adb shell dumpsys bluetooth_manager` right after a
  drop, and say which device and profile (A2DP, HFP, LE) was in use.
- `mfp-daemon` (stock `init.mfp-daemon.rc`) has no SELinux domain, so init
  fails to start it every few seconds. What it does on MIUI is not known yet.
- The pop-up camera lights use a fixed color; MIUI lets the user pick it.
- APatch cannot patch the standard `boot.img`: KernelPatch 0.13.9 stops with
  `analyze_kallsym_info error` (it patches the stock MIUI kernel fine). The
  BPF backport adds a 128 MiB BPF JIT region below the modules area, which
  moves the kernel image to `0xffffff8010080000` instead of the usual
  `0xffffff8008080000`, and KernelPatch's `kallsyms_addresses` scan does not
  find the table there. Use the SukiSU build for root.
- Payment fingerprint enrollment (SOTER/IFAA) is untested.
- Builds use the AOSP test keys. Sign releases with your own keys
  (https://wiki.lineageos.org/signing_builds) before distributing them widely.
