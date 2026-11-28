#!/usr/bin/env python3
"""Build boot-sukisu.img from the release boot.img by replacing only its kernel.

Run from a built source tree:
    make-sukisu-boot.py RELEASE_BOOT SUKISU_IMAGE_GZ OUTPUT

The release boot.img supplies the header, ramdisk, DTB, command line and AVB
hash-footer parameters. SUKISU_IMAGE_GZ is the kernel built from the same
kernel/xiaomi/mt6885 source and defconfig plus SukiSU (sukisu/build-kernel.sh).
The output keeps the partition size and footer salt so vbmeta can chain it the
same way, and is unsigned-equivalent to the release boot except for the kernel.
"""
import hashlib
import struct
import subprocess
import sys
from pathlib import Path

# This script lives in device/xiaomi/cezanne/release.
TOP = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(TOP / 'external/avb'))
import avbtool  # noqa: E402


def parse(path):
    return avbtool.Avb()._parse_image(avbtool.ImageHandler(str(path), read_only=True))


def main(release, kernel, output):
    data = release.read_bytes()
    footer, _, descriptors, _ = parse(release)
    hash_desc, = (d for d in descriptors if isinstance(d, avbtool.AvbHashDescriptor))
    image = data[:footer.original_image_size]

    u32 = lambda off: struct.unpack_from('<I', image, off)[0]
    assert image[:8] == b'ANDROID!' and u32(40) == 2, 'expected boot image header v2'
    page = u32(36)
    align = lambda n: (n + page - 1) // page * page
    kernel_size, ramdisk_size, second_size = u32(8), u32(16), u32(24)
    recovery_dtbo_size, dtb_size = u32(1632), u32(1648)
    assert second_size == 0 and recovery_dtbo_size == 0, 'unexpected second/recovery dtbo'

    off = page
    old_kernel = image[off:off + kernel_size]; off += align(kernel_size)
    ramdisk = image[off:off + ramdisk_size]; off += align(ramdisk_size)
    dtb = image[off:off + dtb_size]

    def ident(parts):
        # Boot image v2 id: SHA-1 over each section followed by its size.
        h = hashlib.sha1()
        for p in parts:
            h.update(p)
            h.update(struct.pack('<I', len(p)))
        return h.digest() + bytes(12)

    sections = [old_kernel, ramdisk, b'', b'', dtb]
    assert ident(sections) == image[576:608], 'release boot id does not match its sections'

    new_kernel = kernel.read_bytes()
    header = bytearray(image[:page])
    struct.pack_into('<I', header, 8, len(new_kernel))
    header[576:608] = ident([new_kernel, ramdisk, b'', b'', dtb])
    blob = (bytes(header) + new_kernel + bytes(align(len(new_kernel)) - len(new_kernel))
            + ramdisk + bytes(align(ramdisk_size) - ramdisk_size)
            + dtb + bytes(align(dtb_size) - dtb_size))
    output.write_bytes(blob)
    props = []
    for d in descriptors:
        if isinstance(d, avbtool.AvbPropertyDescriptor):
            props += ['--prop', d.key + ':' + d.value.decode()]
    subprocess.run([str(TOP / 'out/host/linux-x86/bin/avbtool'), 'add_hash_footer',
                    '--image', str(output), '--partition_size', str(len(data)),
                    '--partition_name', 'boot', '--hash_algorithm', hash_desc.hash_algorithm,
                    '--salt', hash_desc.salt.hex(), *props], check=True)

    _, _, new_desc, _ = parse(output)
    assert [d.encode() for d in new_desc[1:]] == [d.encode() for d in descriptors[1:]], \
        'boot footer properties changed'
    print('kernel', hashlib.sha256(new_kernel).hexdigest())
    print('ramdisk', hashlib.sha256(ramdisk).hexdigest())
    print('dtb', hashlib.sha256(dtb).hexdigest())


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
