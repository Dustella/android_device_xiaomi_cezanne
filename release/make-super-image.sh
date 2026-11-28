#!/usr/bin/env bash
# Build out/target/product/cezanne/super.img from the system, product and vendor
# images of a finished build, using the super partition layout of BoardConfig.mk.
# Run in a shell where build/envsetup.sh was sourced and lunch was run.
set -euo pipefail

top=${ANDROID_BUILD_TOP:?run build/envsetup.sh and lunch first}
out=${ANDROID_PRODUCT_OUT:?run lunch first}
var() { (cd "$top" && build/soong/soong_ui.bash --dumpvar-mode "$1"); }

partitions=$(var BOARD_MAIN_PARTITION_LIST)
dict=$(mktemp)
trap 'rm -f "$dict"' EXIT
{
    echo "lpmake=$top/out/host/linux-x86/bin/lpmake"
    echo "use_dynamic_partitions=true"
    echo "super_metadata_device=super"
    echo "super_block_devices=super"
    echo "super_super_device_size=$(var BOARD_SUPER_PARTITION_SIZE)"
    echo "super_partition_size=$(var BOARD_SUPER_PARTITION_SIZE)"
    echo "super_partition_groups=$(var BOARD_SUPER_PARTITION_GROUPS)"
    echo "super_main_group_size=$(var BOARD_MAIN_SIZE)"
    echo "super_main_partition_list=$partitions"
    echo "dynamic_partition_list=$partitions"
    for p in $partitions; do echo "${p}_image=$out/$p.img"; done
} > "$dict"
cat "$dict"
PATH="$top/out/host/linux-x86/bin:$PATH" build_super_image -v "$dict" "$out/super.img"
ls -l "$out/super.img"
