#!/usr/bin/env python3
"""Re-sign vbmeta.img with the boot hash descriptor of boot-sukisu.img.

Run from a built source tree:
    make-sukisu-vbmeta.py RELEASE_VBMETA SUKISU_BOOT OUTPUT

Every other descriptor, the header flags, rollback index and padding are kept.
The signing key must be the key that signed RELEASE_VBMETA.
"""
import sys
from pathlib import Path

# This script lives in device/xiaomi/cezanne/release.
TOP = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(TOP / 'external/avb'))
import avbtool  # noqa: E402

KEY = TOP / 'external/avb/test/data/testkey_rsa4096.pem'


def parse(path):
    return avbtool.Avb()._parse_image(avbtool.ImageHandler(str(path), read_only=True))


def main(vbmeta, boot, output):
    avb = avbtool.Avb()
    _, header, descriptors, _ = parse(vbmeta)
    _, _, boot_desc, _ = parse(boot)
    new_boot, = (d for d in boot_desc
                 if isinstance(d, avbtool.AvbHashDescriptor) and d.partition_name == 'boot')
    index, = (i for i, d in enumerate(descriptors)
              if isinstance(d, avbtool.AvbHashDescriptor) and d.partition_name == 'boot')
    descriptors[index] = new_boot

    blob = avb._generate_vbmeta_blob(
        'SHA256_RSA4096', str(KEY), None, descriptors, [], [], header.rollback_index,
        header.flags, header.rollback_index_location, [], [], [], None, None, [], None, None,
        None, None, header.required_libavb_version_minor)
    size = vbmeta.stat().st_size
    assert len(blob) <= size
    output.write_bytes(blob + bytes(size - len(blob)))

    _, new_header, new_descriptors, _ = parse(output)
    assert new_header.flags == header.flags
    assert [d.encode() for d in new_descriptors] == [d.encode() for d in descriptors]
    # Same signing key as the release vbmeta: the embedded public keys must match.
    original = vbmeta.read_bytes()
    resigned = output.read_bytes()
    pub = lambda data, h: data[avbtool.AvbVBMetaHeader.SIZE + h.authentication_data_block_size
                               + h.public_key_offset:][:h.public_key_size]
    assert pub(resigned, new_header) == pub(original, header), 'signing key differs'


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
