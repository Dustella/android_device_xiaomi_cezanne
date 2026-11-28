#!/usr/bin/env bash
# LineageOS for Redmi K30 Ultra (cezanne) - fastboot installer.
# Run with the phone in bootloader fastboot mode (Volume Down + Power).
set -euo pipefail
cd "$(dirname "$0")"

FASTBOOT=${FASTBOOT:-fastboot}
command -v "$FASTBOOT" >/dev/null || { echo "fastboot not found. Install Android platform-tools."; exit 1; }

echo "Checking SHA-256 of images..."
if command -v sha256sum >/dev/null; then sha256sum -c --quiet SHA256SUMS
else shasum -a 256 -c --quiet SHA256SUMS; fi

product=$("$FASTBOOT" getvar product 2>&1 | awk -F': ' '/^product:/{print $2}' | tr -d '\r')
if [[ "$product" != "cezanne" ]]; then
    echo "Connected device reports product '${product:-none}', expected 'cezanne'. Aborting."
    exit 1
fi
unlocked=$("$FASTBOOT" getvar unlocked 2>&1 | awk -F': ' '/^unlocked:/{print $2}' | tr -d '\r')
if [[ "$unlocked" != "yes" ]]; then
    echo "Bootloader is not unlocked (unlocked: ${unlocked:-unknown}). Aborting."
    exit 1
fi

boot=images/boot.img; vbmeta=images/vbmeta.img; choice=1
if [[ -f images/boot-sukisu.img ]]; then
    echo
    echo "Choose the boot image:"
    echo "  1) Standard kernel (no root)"
    echo "  2) Kernel with SukiSU (KernelSU) root integrated"
    read -rp "Enter 1 or 2: " choice
    case "$choice" in
        1) ;;
        2) boot=images/boot-sukisu.img; vbmeta=images/vbmeta-sukisu.img ;;
        *) echo "Invalid choice."; exit 1 ;;
    esac
fi

echo
echo "Wipe data? Required when installing for the first time or coming from MIUI or another ROM."
echo "This erases ALL apps, accounts and files on the phone."
read -rp "Type WIPE to erase data, or press Enter to keep data: " wipe

echo
echo "About to flash $boot to cezanne$([[ "$wipe" == WIPE ]] && echo ', then erase userdata and metadata')."
read -rp "Continue? [y/N] " go
[[ "$go" == [yY] ]] || { echo "Cancelled."; exit 1; }

flash() { "$FASTBOOT" flash "$1" "$2"; }
flash dtbo images/dtbo.img
flash vbmeta "$vbmeta"
flash vbmeta_system images/vbmeta_system.img
flash vbmeta_vendor images/vbmeta_vendor.img
flash recovery images/recovery.img
flash boot "$boot"
flash super images/super.img
if [[ "$wipe" == WIPE ]]; then
    "$FASTBOOT" erase metadata
    "$FASTBOOT" erase userdata
fi
"$FASTBOOT" reboot
echo
echo "Done. The first boot takes a few minutes."
[[ "$choice" == 2 ]] && echo "Install the SukiSU manager app after boot to manage root."
exit 0
