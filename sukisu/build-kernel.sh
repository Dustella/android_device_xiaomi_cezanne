#!/usr/bin/env bash
# Build the optional SukiSU (KernelSU) variant of the cezanne kernel.
#
#   device/xiaomi/cezanne/sukisu/build-kernel.sh [WORK_DIR]
#
# Copies kernel/xiaomi/mt6885 to WORK_DIR/src (default: out/sukisu-kernel),
# applies the hook patch, fetches the pinned SukiSU driver and builds Image.gz
# with the toolchain and flags of BoardConfig.mk. The source tree itself is not
# modified. Output: WORK_DIR/obj/arch/arm64/boot/Image.gz
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
top=$(cd "$here/../../../.." && pwd)
work=$(realpath -m "${1:-$top/out/sukisu-kernel}")
src=$work/src
obj=$work/obj
clang=$top/prebuilts/clang/kernel/linux-x86/clang-r416183b

rm -rf "$src"
mkdir -p "$src" "$obj"
git -C "$top/kernel/xiaomi/mt6885" archive HEAD | tar -x -C "$src"
# Carry uncommitted kernel changes too, so the variant matches the plain build.
git -C "$top/kernel/xiaomi/mt6885" diff HEAD --binary > "$work/uncommitted.diff"
[[ -s $work/uncommitted.diff ]] && git -C "$src" apply "$work/uncommitted.diff"
git -C "$src" apply "$here/0001-cezanne-optional-SukiSU-integration.patch"
"$here/fetch-sukisu.sh" "$src"

export PATH="$clang/bin:$PATH"
args=(
    -C "$src" O="$obj" ARCH=arm64 LLVM=1 LLVM_IAS=1
    CROSS_COMPILE=aarch64-linux-gnu- CROSS_COMPILE_ARM32=arm-linux-gnueabi-
    CLANG_TRIPLE_ARM32=arm-linux-gnueabi-
    # Keep the driver from querying its git server for a version at build time.
    CURL_BIN=false KSU_VERSION_FULL=adf6e86d@builtin
)
make "${args[@]}" vendor/cezanne_user_defconfig
make "${args[@]}" -j"${JOBS:-$(nproc)}" Image.gz
sha256sum "$obj/arch/arm64/boot/Image.gz"
