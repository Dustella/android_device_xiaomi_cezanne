#!/usr/bin/env bash
# Package a fastboot installer from a finished build.
#
#   device/xiaomi/cezanne/release/make-fastboot-package.sh [SUKISU_IMAGE_GZ]
#
# Run after `m` in a shell where build/envsetup.sh was sourced and lunch was
# run. With SUKISU_IMAGE_GZ (from sukisu/build-kernel.sh) the package also gets
# boot-sukisu.img and the matching vbmeta-sukisu.img.
# Writes $ANDROID_PRODUCT_OUT/<name>.zip.
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
out=${ANDROID_PRODUCT_OUT:?run build/envsetup.sh and lunch first}
sukisu=${1:-}

version=$(sed -n 's/^ro.lineage.version=//p' "$out/product/etc/build.prop")
[[ -n $version ]] || { echo "ro.lineage.version not found; build first" >&2; exit 1; }
name=lineage-$version-fastboot
stage=$out/$name
rm -rf "$stage" "$out/$name.zip"
mkdir -p "$stage/images"
"$here/make-super-image.sh"

for img in boot dtbo recovery super vbmeta vbmeta_system vbmeta_vendor; do
    [[ -f $out/$img.img ]] || { echo "missing $out/$img.img" >&2; exit 1; }
    cp "$out/$img.img" "$stage/images/"
done
if [[ -n $sukisu ]]; then
    "$here/make-sukisu-boot.py" "$out/boot.img" "$sukisu" "$stage/images/boot-sukisu.img"
    "$here/make-sukisu-vbmeta.py" "$out/vbmeta.img" "$stage/images/boot-sukisu.img" \
        "$stage/images/vbmeta-sukisu.img"
fi

cp "$here/flash.sh" "$here/flash.bat" "$stage/"
sed "s/@VERSION@/$version/" "$here/PACKAGE-README.md" > "$stage/README.md"
(cd "$stage" && find images -type f | sort | xargs sha256sum > SHA256SUMS)
(cd "$out" && zip -r -0 "$name.zip" "$name" >/dev/null)
echo "$out/$name.zip"
