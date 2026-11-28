# Building

The port builds from the LineageOS 24.0 sources, two repositories of this
port (device tree and kernel), and proprietary files that you extract from
the stock MIUI fastboot ROM. Nothing proprietary is downloaded from this
project.

## Requirements

- Linux x86-64 host (tested: Ubuntu 22.04 under WSL 2), about 500 GB free disk.
- 32 GB RAM or more. With less, pass `GOMEMLIMIT`, `GOGC` and `GOMAXPROCS`
  to the build (see the `build/soong` and `build/blueprint` patches) and add
  swap.
- The usual LineageOS build dependencies, plus `git-lfs`, `python3`, `zip`.
- The stock MIUI fastboot ROM for this exact firmware:
  `cezanne_images_V12.5.11.0.RJNCNXM_20220301.0000.00_11.0_cn_7336febc6d.tgz`.
  `proprietary-files.txt` and `proprietary-firmware.txt` pin SHA-1 hashes
  for files whose exact content matters; the extractor checks them.

## 1. Sources

```sh
mkdir lineage && cd lineage
repo init -u https://github.com/LineageOS/android.git -b lineage-24.0 --git-lfs --no-clone-bundle
mkdir -p .repo/local_manifests
curl -o .repo/local_manifests/cezanne.xml \
    https://raw.githubusercontent.com/Dustella/android_device_xiaomi_cezanne/lineage-24.0/manifests/cezanne.xml
repo sync -c -j8
```

The local manifest adds the device tree, the kernel, the MediaTek hardware and
SELinux projects and AOSP's `prebuilts/vndk/v30`, which the Android 11 vendor
blobs need. There is no vendor repository; step 4 generates
`vendor/xiaomi/cezanne`.

If the Chromium WebView APKs are LFS pointer files after the sync, fetch them:

```sh
for p in external/chromium-webview/prebuilt/*; do git -C "$p" lfs pull; done
```

## 2. Platform patches

```sh
device/xiaomi/cezanne/patches/apply-patches.sh
```

The script applies `device/xiaomi/cezanne/patches/<project>/*.patch` with
`git am` and skips patches that are already applied. `--check` only reports
their state. Re-run it after every `repo sync`; a sync resets projects that
have no local branch.

## 3. VNDK 30 compatibility libraries

```sh
hardware/lineage/compat/vndk/copy_libs.py
```

This generates `libmedia_helper-v30`, `libunwindstack-v30` and `libutils-v30`
from `prebuilts/vndk/v30` (added by the `hardware/lineage/compat` patch).

## 4. Proprietary files

```sh
cd device/xiaomi/cezanne
./extract-files.py /path/to/cezanne_images_V12.5.11.0.RJNCNXM_20220301.0000.00_11.0_cn_7336febc6d.tgz
cd ../../..
```

`extract-files.py` unpacks `super.img` from the archive, copies the files in
`proprietary-files.txt` and `proprietary-firmware.txt`, applies the binary
fixups in `extract-files.py` and the smali patches in `blob-patches/`, and
generates `vendor/xiaomi/cezanne`. The warnings about missing `system_ext`,
`system_root` and `odm` partitions are expected; those paths are found inside
the system image. Pass `--keep-dump` to keep the unpacked firmware for later
runs, then extract from the dump directory instead of the archive.

## 5. Build

```sh
source build/envsetup.sh
lunch lineage_cezanne-cp2a-userdebug
m
```

The kernel (`kernel/xiaomi/mt6885`) is built as part of the platform with the
pinned Clang r416183b. If you set `OUT_DIR`, make it an absolute path: with a
relative custom `OUT_DIR`, Lineage passes the kernel an output path relative to
the kernel source directory and the kernel config step fails.

## 6. Fastboot package

```sh
device/xiaomi/cezanne/release/make-fastboot-package.sh
```

This builds `super.img` from the system, product and vendor images
(`release/make-super-image.sh`) and writes
`out/target/product/cezanne/lineage-<version>-fastboot.zip` with the images,
`flash.sh`, `flash.bat`, a README and SHA-256 sums.

### Optional: SukiSU kernel

```sh
device/xiaomi/cezanne/sukisu/build-kernel.sh
device/xiaomi/cezanne/release/make-fastboot-package.sh out/sukisu-kernel/obj/arch/arm64/boot/Image.gz
```

`build-kernel.sh` copies the kernel source to `out/sukisu-kernel`, applies
`sukisu/0001-cezanne-optional-SukiSU-integration.patch`, fetches SukiSU commit
`adf6e86d55229ad78a5f7758bdc43d92fd1c3729` (branch `builtin`) from
`https://git.zako.shirkneko.top:20004/shirkneko/SukiSU`, applies
`sukisu/sukisu-driver-local.patch` and builds `Image.gz`. The package script
then puts that kernel into `boot-sukisu.img`, keeping the ramdisk, DTB and
command line of the standard `boot.img`, and re-signs `vbmeta-sukisu.img`
with the same key. `flash.sh` offers the choice when `boot-sukisu.img` is in
the package.

## Install

See `release/PACKAGE-README.md` (copied into the package as `README.md`).
The phone must run MIUI V12.5.11.0.RJNCNXM firmware on its low-level
partitions; the package does not flash them.

## Updating the blob list

- Add or remove files in `proprietary-files.txt`, then re-run
  `extract-files.py`. Pin a file with `|sha1` when a fixup or patch depends on
  its exact content.
- Changes to the smali of `ImsService.apk` or `mediatek-telephony-base.jar`
  go into `blob-patches/<name>/` as `git diff` style patches against
  `apktool d -r` output of the stock file. Keep one topic per patch.
