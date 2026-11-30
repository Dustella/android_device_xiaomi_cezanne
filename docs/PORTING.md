# Porting notes

What it takes to run Android 17 on the cezanne MIUI 12.5 (Android 11) vendor,
by subsystem. File names are relative to this repository unless noted.

## Baseline

- Vendor: stock MIUI V12.5.11.0.RJNCNXM, extracted unmodified except for the
  fixups in `extract-files.py`. The vendor security patch stays at its real
  value, `2020-01-05`.
- Framework compatibility matrix level 5, based on the stock one
  (`configs/vintf/compatibility_matrix.5.xml`).
- Android 11 vendor blobs link against VNDK 30. `prebuilts/vndk/v30` comes
  from AOSP (local manifest); `hardware/lineage/compat` generates the
  `-v30` copies of libmedia_helper, libunwindstack and libutils.
- Where a stock library has the same name as a newer platform library, the
  blob consumers are pointed at a renamed stock copy (`use_stock_lib()` in
  `extract-files.py`, `.cezanne` suffix) instead of replacing the platform one.
- Missing or changed symbols are covered by small shims in `libshims/`, wired
  in with `add_needed`. `redirect_imports()` renames imports in place where
  patchelf would break MIUI's packed relocations.

## Kernel

`kernel/xiaomi/mt6885` is Linux 4.14.336. Android 17's BPF loader and network
stack need BPF features from 5.4/5.10 (BTF, ring buffers, socket storage,
cgroup hooks, JMP32, BPF-to-BPF calls with ARM64 JIT, RCU tasks trace); the
`lineage-24.0` kernel branch backports them. The kernel still reports 4.14;
`system.prop` sets `ro.bpf.kver_override=5.10.0` for the loader.

The compat vDSO builds with LLVM's integrated assembler and LLD. The DTBO is
the stock image (`proprietary-firmware.txt`), not built from source.

`system/zygote` needs a patch because `PR_CAPBSET_READ` returns `EINVAL` for
capabilities newer than 4.14.

## CPU frequency boosts (power HAL)

The power HAL is Lineage's libperfmgr (`configs/powerhint.json`). On this
kernel `scaling_min_freq` and `scaling_max_freq` accept writes and silently
keep their values; MediaTek's PPM owns the cluster limits. Frequency boosts
therefore go through `/proc/perfmgr/boost_ctrl/cpu_ctrl/perfserv_freq`, which
takes `<little min> <little max> <big min> <big max>` in kHz (`-1` = no limit),
as the stock MediaTek power HAL does. Check that a hint lands with
`cat /proc/perfmgr/boost_ctrl/cpu_ctrl/perfserv_freq` while scrolling.

## Render thread placement (FPSGO)

MediaTek's kernel keeps render threads on the big cores through FPSGO, but only
for producers it knows about: MediaTek's libgui reports connect, buffer queue,
dequeue and queue events on `/proc/perfmgr/perf_ioctl`. AOSP's libgui does not,
so on the first builds RenderThreads ran on the little cores (capacity 284 of
1024) about 70% of the time while scrolling. `patches/frameworks_native/0001`
sends the same notifications. The BQID event has to precede the connect event,
because FPSGO resolves the connected API through the buffer queue pair.
Check with root: `cat /sys/kernel/fpsgo/fstb/fpsgo_status` lists the app's
render thread with its current and target fps while it draws.

## Graphics

The GPU driver is the stock Mali r26 (`libGLES_mali.so`) behind MediaTek's
`libGLES_meow` EGL layer (`ro.hardware.egl=meow`, as on stock). The same
library is the Vulkan driver; `proprietary-files.txt` installs the stock
`vendor/lib*/hw/vulkan.mt6885.so` symlinks to it. Without them the Vulkan
loader finds no driver while the device still declares Vulkan 1.1, and Unity
games fail with "Unable to initialize the Unity Engine Gfx API".

## LEDs

Two AW2015 RGB controllers drive the notification LED (`red`, `green`,
`blue`, i2c9) and the second pop-up camera light (`*-right`, i2c7). Breathing
uses the driver's `led_time`, `currents` and `breath` nodes; there is no
`blink` node. `sepolicy/vendor/genfs_contexts` labels all of them
`sysfs_leds` for the lights HAL and XiaomiParts.

## DC dimming

The stock displayfeature HAL implements it: `setFeature(0, 20, on, 255)` sets
`persist.vendor.dc_backlight.enable`, flags the panel through `disp_param` and,
for brightness levels up to the panel's `DCBLThreshold`, keeps the DCS
brightness high and dims the image through panel commands on `mipi_reg`.
XiaomiParts provides the switch and a Quick Settings tile and does not change
the refresh rate (stock MIUI forces 60 Hz in its Settings app only). What the
HAL needs:

- `interfaces/.../IDisplayFeature.hal` must list the methods in the stock
  order; HIDL numbers transactions by declaration order.
- `ro.vendor.xiaomi.bl.poll=true`, and the lights HAL writes each backlight
  level to `brightness_clone`, which the HAL polls.
- Display state reports (`sendMessage(13, state)`, sent by MIUI's
  SurfaceFlinger) come from XiaomiParts' `DisplayStateService`.
- Access to the framework `ISensorManager`; the HAL crashes on display on
  without it.

## Telephony and IMS

The radio stack is MediaTek's (`mtkfusionrild`, `IRadio` 1.5, `IMtkRadioEx`).
The stock Java side is reused:

- The MediaTek framework jars and `ImsService.apk` are extracted
  (`IMS-Framework` section of `proprietary-files.txt`) and packaged by
  `prebuilts/Android.bp`.
- `mediatek-telephony-common.jar` is rebuilt at build time by
  `prebuilts/tools/TelephonyCompatDex.java`, which adds the Android 11
  telephony API the MediaTek plugins and EngineerMode call.
- `ImsService.apk` gets the `telephony-common-stub` DEX as `classes2.dex` for
  the current TelephonyMetrics ABI, and the smali patches in
  `blob-patches/ImsService/`: relocated `getSimStateForSlotIndex()` and
  `RILUtils`, per-instance `updateImsServiceConfig()`, the
  `writeRilSendSms()` signature, removed `inCryptKeeperBounce()`, and a fix
  for the `WfcHandler.onWfcPdnError()` cast to `MtkImsManager` that crashed
  IMS on every Wi-Fi calling PDN error.
- `mediatek-telephony-base.jar` gets the same `getSimStateForSlotIndex()` fix.
- `mtkfusionrild` needs `libutils.so` ahead of the legacy `libmtkutils`
  exports (`extract-files.py`).

Modem firmware (`md1img`) and NV data are not part of the build; they stay
on the phone from its MIUI V12.5.11.0.RJNCNXM firmware.

## Camera

The vendor camera HAL is stock. `patches/frameworks_av/0001` maps
MediaTek's vendor high frame rate controls to standard Camera2 APIs:

- HFPS (`com.mediatek.streamingfeature.hfpsMode`): advertises the HFPS rate
  as an AE target FPS range and sets `hfpsMode` when a session asks for it
  (1080p 60 fps on the main camera).
- SMVR (`com.mediatek.smvrfeature.smvrMode`): publishes the vendor slow
  motion modes as constrained high speed configurations and sets `smvrMode`
  for high speed sessions (120/240 fps).

The HAL rejects high speed rates on the auxiliary cameras. MIUI Camera is not
part of the port: the tested setup used camera JNI libraries from a newer
MIUI release, which this project cannot redistribute.

## Media codecs

The MediaTek OMX codecs are the stock 32-bit libraries.
`libMtkOmxVdecEx.so` calls the pre-Android 12 `GraphicBufferMapper::lock`
overloads, which `libui_shim` provides.

The AVC decoder lists 17 Baseline and 16 Main levels before its High profile.
`ACodec` enumerated only 33 entries, so MediaCodecList showed the hardware
decoder without High profile and players such as ExoPlayer used the software
decoder for most streaming video. `patches/frameworks_av/0002` raises the
limit to 128.

Video in a `TextureView` goes through MediaTek's MDP color conversion
(`mAlwaysColorConvertWithNW` in the decoder log).

## Fingerprint

Goodix under-display sensor with the device's HIDL fingerprint HAL
(`fingerprint/`). The touchfeature HIDL interface in `interfaces/` matches
the stock transaction order and method names. The Goodix HAL reports vendor
acquired codes 20-22 (HBM status, enrollment start, finger down) before the
capture; `patches/frameworks_base/0001` plus
`config_udfps_enroll_pre_capture_vendor_codes` in the framework overlay keep
those from advancing the enrollment animation.

SOTER and IFAA (WeChat/Alipay fingerprint payment) use the stock services;
IFAA reads the FOD geometry from a vendor property.

## Boot rescue

`patches/system_core/0001` adds optional hooks to init, and
`libinit/boot_rescue.cpp` implements them. When a `reboot_on_failure`
service (apexd, vold, netbpfload, netd) fails before boot completes, the
first failure reboots normally and records it in
`/metadata/cezanne-boot-failures`; a second consecutive failure reboots to
recovery instead of looping, unless the bootloader message already holds a
command. A completed boot clears the record.

## ADB

`patches/packages_modules_adb/0001` and `patches/frameworks_base/0002` add
`ro.adb.usb_only`: on an unlocked (`orange`) boot outside trade-in mode, adbd
serves USB without authorization and opens no network transport. Both read
`androidboot.verifiedbootstate` from `/proc/bootconfig` or `/proc/cmdline`:
Play Integrity root modules rewrite `ro.boot.verifiedbootstate` to `green`.

## Other platform patches

- `frameworks_base/0003`: ActivityManager no longer tears down a newer
  process start when a stale start of the same record turns out invalid.
- `hardware_interfaces/0001`: the default consumer IR AIDL service fails at
  startup instead of crashing on first use, and returns HAL errors.
- `hardware_mediatek/0001`: PowerOffAlarm no longer depends on
  `generated_kernel_headers`.
- `tools_extract-utils/0001`: extracted framework jars keep their stem.
- `prebuilts_clang_host_linux-x86/0001`: lets `libshims` link the exported
  compiler-rt builtins (`libshim_hevce_builtins`).
- `build_soong/0001`, `build_blueprint/0001`: optional, pass Go runtime
  limits through for memory-limited build hosts.

## Debugging tips

- Apps installed without a cloud profile start at `verify` and run JIT-only
  until background dexopt compiles them (idle and charging). Heavy apps can
  stutter badly meanwhile. Check with `adb shell pm art dump <package>` and
  compile with `adb shell pm compile -m speed-profile -f <package>`.
- Media3/ExoPlayer apps log every decoder capability check; the main log
  buffer can cover only a few minutes. Use `logcat -G 16M` or filter by tag.
- Avoid `atrace` and Perfetto ftrace data sources: opening tracefs can hang
  (see the README).
- `dumpsys android.hardware.power.IPower/default` (root) shows each power
  node's current value and the hint counts.
