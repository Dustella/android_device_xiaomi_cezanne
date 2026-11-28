#!/usr/bin/env bash
# Fetch the SukiSU (KernelSU) driver used by the cezanne boot-sukisu.img kernel.
#
# Usage: fetch-sukisu.sh [KERNEL_ROOT]      (default: current directory)
#
# Places the `kernel/` directory of shirkneko/SukiSU at the pinned commit (branch
# `builtin`) in KERNEL_ROOT/drivers/kernelsu without git metadata, as the original
# build did from a snapshot of that commit, then applies sukisu-driver-local.patch
# (4.14 build fixes and mount_hide removal). Apply 0001-optional-SukiSU.patch to
# the kernel as well; the order does not matter.
#
# Build with the regular cezanne flags plus these make arguments, which the
# original build used. Without them the driver Makefile queries its git server
# with curl at build time and embeds whatever version it gets:
#   CURL_BIN=false KSU_VERSION_FULL=adf6e86d@builtin
set -euo pipefail

repo=https://git.zako.shirkneko.top:20004/shirkneko/SukiSU
commit=adf6e86d55229ad78a5f7758bdc43d92fd1c3729
here=$(dirname "$(realpath "$0")")
kernel=$(realpath "${1:-.}")
dest=$kernel/drivers/kernelsu

[[ -f $kernel/Makefile && -f $kernel/drivers/Kconfig ]] || { echo "Not a kernel tree: $kernel" >&2; exit 1; }
[[ ! -e $dest ]] || { echo "$dest already exists" >&2; exit 1; }

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
git -C "$tmp" init -q
git -C "$tmp" fetch -q --depth=1 "$repo" "$commit"
[[ $(git -C "$tmp" rev-parse FETCH_HEAD) == "$commit" ]] || { echo "Fetched commit mismatch" >&2; exit 1; }

mkdir "$dest"
git -C "$tmp" archive FETCH_HEAD kernel | tar -x --strip-components=1 -C "$dest"
(cd "$kernel" && git apply "$here/sukisu-driver-local.patch")
echo "SukiSU $commit installed in $dest"
