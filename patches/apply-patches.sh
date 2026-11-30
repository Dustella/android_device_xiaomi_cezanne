#!/usr/bin/env bash
# Apply the cezanne platform patches to a LineageOS 24.0 source tree.
#
#   device/xiaomi/cezanne/patches/apply-patches.sh [--check]
#
# Run from anywhere inside the source tree. Patches that are already applied
# are skipped. --check only reports the state of each patch.
set -euo pipefail

patches_dir=$(cd "$(dirname "$0")" && pwd)
top=$(cd "$patches_dir/../../../.." && pwd)
check=false
[[ ${1:-} == --check ]] && check=true

declare -A projects=(
    [build_blueprint]=build/blueprint
    [build_soong]=build/soong
    [frameworks_av]=frameworks/av
    [frameworks_base]=frameworks/base
    [frameworks_native]=frameworks/native
    [hardware_interfaces]=hardware/interfaces
    [hardware_lineage_compat]=hardware/lineage/compat
    [hardware_mediatek]=hardware/mediatek
    [packages_modules_adb]=packages/modules/adb
    [prebuilts_clang_host_linux-x86]=prebuilts/clang/host/linux-x86
    [system_core]=system/core
    [system_zygote]=system/zygote
    [tools_extract-utils]=tools/extract-utils
)

status=0
for dir in "$patches_dir"/*/; do
    name=$(basename "$dir")
    project=${projects[$name]:-}
    if [[ -z $project ]]; then
        echo "error: no project mapping for patches/$name" >&2
        exit 1
    fi
    for patch in "$dir"*.patch; do
        label="$project: $(basename "$patch")"
        if git -C "$top/$project" apply --check --reverse "$patch" 2>/dev/null; then
            echo "applied   $label"
        elif ! git -C "$top/$project" apply --check "$patch" 2>/dev/null; then
            echo "CONFLICT  $label"
            status=1
        elif $check; then
            echo "pending   $label"
        else
            git -C "$top/$project" am --3way --keep-cr "$patch"
            echo "applying  $label"
        fi
    done
done
exit $status
