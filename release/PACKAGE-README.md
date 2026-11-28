# LineageOS 24.0 (Android 17) for Redmi K30 Ultra (cezanne)

Unofficial build `@VERSION@`, userdebug, test-keys. Fastboot package only;
there is no recovery-flashable zip.

## Requirements

- Unlocked bootloader.
- MIUI firmware V12.5.11.0.RJNCNXM (Android 11) on the low-level partitions:
  modem (`md1img`), `lk`, `tee`, `preloader` and the rest. This package does not
  flash firmware. Flash the full MIUI fastboot ROM first if you are on other
  firmware.
- Android platform-tools (`fastboot`) on the computer.

## Install

1. Boot the phone to fastboot: power off, then hold Volume Down + Power.
2. Connect USB and run `flash.bat` on Windows or `./flash.sh` on Linux/macOS.
3. The script checks the SHA-256 of every image, that the phone is cezanne
   and that the bootloader is unlocked. It then asks:
   - **Boot image**, only if the package contains `boot-sukisu.img`. `1` is the
     standard kernel. `2` is the same kernel with SukiSU (KernelSU) built in and
     also flashes the matching `vbmeta-sukisu.img`.
   - **Wipe.** Type `WIPE` to erase userdata and metadata. This is required
     when coming from MIUI or another ROM. Press Enter to keep data when
     updating this same build.
   - A final confirmation.
4. The first boot takes a few minutes.

Flashed partitions: `dtbo`, `vbmeta`, `vbmeta_system`, `vbmeta_vendor`,
`recovery`, `boot`, `super` (system, vendor, product).

USB debugging is enabled by default in this userdebug build. The phone still
asks you to authorize each computer.

## Checksums

See `SHA256SUMS`.
