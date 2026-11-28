#!/usr/bin/env -S PYTHONPATH=../../../tools/extract-utils python3
#
# SPDX-FileCopyrightText: 2026 The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#

from pathlib import Path
from struct import pack, unpack_from

from extract_utils.elf_parser import DT, ELFFile, EM, SHT
from extract_utils.fixups_blob import blob_fixup
from extract_utils.fixups_lib import lib_fixups as lib_fixups_default
from extract_utils.main import ExtractUtils, ExtractUtilsModule


def lib_fixup_vendor_suffix(lib: str, partition: str) -> str:
    return f'{lib}_vendor' if partition == 'vendor' else lib


lib_fixups = {
    **lib_fixups_default,
    (
        'libarmnn',
        'vendor.mediatek.hardware.apuware.apusys@1.0',
        'vendor.mediatek.hardware.apuware.utils@1.0',
        'vendor.mediatek.hardware.apuware.xrp@1.0',
        'vendor.mediatek.hardware.audio@6.1',
        'vendor.mediatek.hardware.camera.atms@1.0',
        'vendor.mediatek.hardware.videotelephony@1.0',
        'vendor.mediatek.hardware.vpu@1.0',
        'vendor.nxp.hardware.nfc@1.0',
        'vendor.nxp.hardware.nfc@1.1',
    ): lib_fixup_vendor_suffix,
    'libsink': lambda lib, partition: f'{lib}_cezanne',
}


# Keep these consumers on their stock ABI when a platform library has the same name.
def use_stock_lib(name: str) -> blob_fixup:
    return blob_fixup().replace_needed(f'{name}.so', f'{name}.cezanne.so')


def redirect_imports(ctx, _file, file_path, symbol_map, **_kwargs):
    # patchelf --rename-dynamic-symbols reorders .dynsym without updating
    # MIUI's packed R_ARM_ABS32 relocations. These undefined names all fit
    # in their original .dynstr slots in the pinned ELF.
    path = Path(file_path)
    data = path.read_bytes()
    symbols = Path(ctx.module_dir, 'libshims', symbol_map)
    for line in symbols.read_bytes().splitlines():
        old, new = line.split()
        slot = old + b'\x00'
        if len(new) > len(old) or data.count(slot) != 1:
            raise ValueError(f'Unexpected import slot for {old!r}')
        data = data.replace(slot, new.ljust(len(slot), b'\x00'))
    path.write_bytes(data)


def use_public_arm_libc(_ctx, _file, file_path, **_kwargs):
    # These stock ELFs have one libc.so LIBC_PRIVATE Vernaux. Its consumers
    # all have ABI-equivalent LIBC_N exports. Keep the explicit libc binding:
    # libvcodec_utility also exports some of these names without a version.
    allowed = {
        b'__aeabi_memclr', b'__aeabi_memclr4', b'__aeabi_memcpy',
        b'__aeabi_memcpy4', b'__aeabi_memmove', b'__aeabi_memset',
        b'__gnu_Unwind_Find_exidx',
    }
    with open(file_path, 'r+b') as f:
        elf = ELFFile(f)
        if elf.bits != 32 or elf.machine != EM.ARM:
            raise ValueError('Expected an ARM32 codec')
        sections = list(elf.iter_sections())
        need = next(s for s in sections if s.sh_type == 0x6ffffffe)  # SHT_GNU_verneed
        versions = next(s for s in sections if s.sh_type == 0x6fffffff)  # SHT_GNU_versym
        symbols = sections[versions.sh_link]
        strings = sections[need.sh_link].sh_offset
        data = elf.mm

        def string(offset):
            start = strings + offset
            return data[start:data.find(b'\0', start)]

        matches = []
        offset = need.sh_offset
        for _ in range(need.sh_info):
            _, count, provider, first_aux, next_need = unpack_from('<HHIII', data, offset)
            aux = offset + first_aux
            for _ in range(count):
                old_hash, _, index, name, next_aux = unpack_from('<IHHII', data, aux)
                if string(name) == b'LIBC_PRIVATE':
                    matches.append((string(provider), aux, old_hash, index, name))
                aux += next_aux
            offset += next_need
        if len(matches) != 1 or matches[0][0] != b'libc.so':
            raise ValueError('Expected one private version requirement from libc.so')
        _, aux, old_hash, index, name = matches[0]
        bound = set()
        for i in range(versions.sh_size // 2):
            version, = unpack_from('<H', data, versions.sh_offset + i * 2)
            if version & 0x7fff == index:
                sym = symbols.sh_offset + i * symbols.sh_entsize
                if unpack_from('<H', data, sym + 14)[0] != 0:  # st_shndx != SHN_UNDEF
                    raise ValueError('Unexpected locally defined private symbol')
                bound.add(string(unpack_from('<I', data, sym)[0]))
        if not bound or bound - allowed or old_hash != 0x63cfc5:
            raise ValueError(f'Unexpected private libc version or imports: {bound!r}')
        f.seek(strings + name)
        f.write(b'LIBC_N\0')
        f.seek(aux)
        f.write(pack('<I', 0x50d693e))


def move_needed_last(_ctx, _file, file_path, lib, **_kwargs):
    # patchelf prepends DT_NEEDED. Keep stock providers first for overlapping exports.
    with open(file_path, 'r+b') as f:
        elf = ELFFile(f)
        section = next(elf.iter_sections(SHT.DYNAMIC))
        slots = [
            (section.sh_offset + i * section.sh_entsize, bytes(entry))
            for i, entry in enumerate(elf.iter_section_dyn(section))
            if entry.d_tag == DT.NEEDED
        ]
        libs = list(elf.get_libs())
        entries = [data for _, data in slots]
        entries.append(entries.pop(libs.index(lib)))
        for (offset, original), entry in zip(slots, entries):
            if original != entry:
                f.seek(offset)
                f.write(entry)


def append_needed(lib: str) -> blob_fixup:
    return blob_fixup().add_needed(lib).call(move_needed_last, lib, need_tmp_dir=False)


# Preserve the Android 14 baseline's binary ABI fixups when re-extracting
# the original MIUI 12.5.11 Android 11 blobs. No prepatched vendor is required.
blob_fixups = {
    # Binder copies StaticString16 descriptors during linker initialization. Put
    # its matching libutils ahead of the transitive legacy libmtkutils exports.
    'vendor/bin/hw/mtkfusionrild':
        blob_fixup().add_needed('libutils.so'),
    # Android 17 telephony API and metrics ABI changes; see blob-patches/.
    'system/priv-app/ImsService/ImsService.apk':
        blob_fixup().apktool_patch('blob-patches/ImsService'),
    'system/framework/mediatek-telephony-base.jar':
        blob_fixup().apktool_patch('blob-patches/mediatek-telephony-base'),
    # The decoder calls the pre-Android 12 GraphicBufferMapper lock/unlock overloads.
    'vendor/lib/libMtkOmxVdecEx.so':
        blob_fixup().add_needed('libui_shim.so'),
    # mnld exports the callback from its main executable. Keep that reverse
    # binding and resolve the property API directly from the ARM vendor libcutils.
    'vendor/lib/libmnl-gnss.so':
        blob_fixup()
        .call(redirect_imports, 'gnss-host-symbols.map', need_tmp_dir=False)
        .add_needed('libcutils.so')
        .call(move_needed_last, 'libcutils.so', need_tmp_dir=False)
        .add_needed('libshim_cezanne_mnl_host.so')
        .call(move_needed_last, 'libshim_cezanne_mnl_host.so', need_tmp_dir=False),
    'vendor/lib64/libmibokeh_mt6873.so':
        append_needed('libc++_shared.so'),
    (
        'vendor/lib64/lib3a.ae.so',
        'vendor/lib64/lib3a.alsflicker.so',
        'vendor/lib64/lib3a.flash.so',
        'vendor/lib64/libaaa_ltm.so',
    ): append_needed('liblog.so'),
    # Legacy android::base WriteStringToFd, Trim and Basename take const std::string&.
    (
        'vendor/bin/hw/android.hardware.neuralnetworks@1.3-service-mtk-neuron',
        'vendor/lib/libavservices_minijail.cezanne.so',
        'vendor/lib/libnvram.so',
        'vendor/lib/libsysenv.so',
        'vendor/lib64/libnvram.so',
        'vendor/lib64/libsysenv.so',
        'vendor/lib/nfc_nci.nqx.default.hw.so',
        'vendor/lib64/nfc_nci.nqx.default.hw.so',
    ): append_needed('libbase_shim.so'),
    'system/lib/libsysenv_system.so':
        append_needed('libshim_cezanne_system_basename.so'),
    # The stock arm64 C++ runtime exports __cxa_demangle and __lttf2.
    'vendor/lib64/libvidhance.so':
        append_needed('libc++_shared.so'),
    # On ARM, bionic exposes these same implementations to vendor at LIBC_N.
    (
        'vendor/lib/libh264enc_sa.ca7.so',
        'vendor/lib/libmp4enc_sa.ca7.so',
        'vendor/lib/libmp4enc_xa.ca7.so',
        'vendor/lib/libthha.so',
        'vendor/lib/libvc1dec_sa.ca7.so',
        'vendor/lib/libvcodec_oal.so',
        'vendor/lib/libvp8dec_sa.ca7.so',
        'vendor/lib/libvp9dec_sa.ca7.so',
    ):
        blob_fixup().call(use_public_arm_libc, need_tmp_dir=False),
    # ARM codecs with compiler builtins missing from their direct providers.
    (
        'vendor/lib/libHEVCdec_sa.ca7.android.so',
        'vendor/lib/libh264dec_sa.ca7.so',
        'vendor/lib/libh264dec_sd.ca7.so',
        'vendor/lib/libh264dec_se.ca7.so',
        'vendor/lib/libvp8enc_sa.ca7.so',
    ): append_needed('libcompiler_rt.so'),
    # Legacy libcompiler_rt omits the flag-setting double comparisons and drsub.
    'vendor/lib/libhevce_sb.ca7.android.so':
        append_needed('libcompiler_rt.so')
        .add_needed('libshim_hevce_builtins.so')
        .call(move_needed_last, 'libshim_hevce_builtins.so', need_tmp_dir=False),
    # Vendor libnativewindow's LLNDK stub exposes these default exports
    # without the LIBNATIVEWINDOW version used by the stock camera blobs.
    ('vendor/lib64/libalLDC.so', 'vendor/lib64/libalhLDC.so'):
        blob_fixup()
        .clear_symbol_version('AHardwareBuffer_allocate')
        .clear_symbol_version('AHardwareBuffer_describe')
        .clear_symbol_version('AHardwareBuffer_lock')
        .clear_symbol_version('AHardwareBuffer_release')
        .clear_symbol_version('AHardwareBuffer_unlock'),
    'system/lib/libsink.so':
        blob_fixup().call(redirect_imports, 'vt-sink-symbols.map', need_tmp_dir=False)
        .add_needed('libshim_vtservice.so'),
    'system/lib/libmtk_vt_service.so':
        blob_fixup().add_needed('libshim_vtservice.so'),
    ('vendor/lib64/libcam.halsensor.so',
     'vendor/lib/libmtkcam_stdutils.so', 'vendor/lib64/libmtkcam_stdutils.so'):
        blob_fixup().replace_needed('libutils.so', 'libutils-v30.so'),
    ('vendor/lib/hw/audio.primary.mt6885.so',
     'vendor/lib64/hw/audio.primary.mt6885.so'):
        blob_fixup()
        .replace_needed('libmedia_helper.so', 'libmedia_helper-v30.so')
        .replace_needed('libalsautils.so', 'libalsautils-v30.so'),
    ('vendor/lib/hw/audio.usb.mt6885.so',
     'vendor/lib64/hw/audio.usb.mt6885.so'):
        blob_fixup().replace_needed('libalsautils.so', 'libalsautils-v30.so'),
    ('vendor/lib/libudf.so', 'vendor/lib64/libudf.so'):
        blob_fixup().replace_needed('libunwindstack.so', 'libunwindstack-v30.so'),
    ('vendor/lib/hw/vendor.mediatek.hardware.pq@2.6-impl.so',
     'vendor/lib64/hw/vendor.mediatek.hardware.pq@2.6-impl.so',
     'vendor/lib64/hw/android.hardware.thermal@2.0-impl.so'):
        blob_fixup().replace_needed('libutils.so', 'libutils-v32.so'),
    'vendor/lib64/libmtkcam_featurepolicy.so':
        blob_fixup().binary_regex_replace(b'\xe8\x87\x40\xb9', b'\x28\x02\x80\x52'),
    ('vendor/lib/libwvhidl.so', 'vendor/lib64/libwvhidl.so',
     'vendor/lib/mediadrm/libwvdrmengine.so',
     'vendor/lib64/mediadrm/libwvdrmengine.so'):
        blob_fixup().replace_needed('libprotobuf-cpp-lite-3.9.1.so',
                                   'libprotobuf-cpp-full-3.9.1.so')
        .add_needed('libshim_cezanne_cbs.so'),
    'vendor/bin/mnld':
        blob_fixup()
        .replace_needed('libmnl.so', 'libmnl-gnss.so')
        .add_needed('libshim_sensors.so'),
    ('vendor/lib/libaalservice.so',
     'vendor/lib64/libaalservice.so',
     'vendor/lib/libcam.utils.sensorprovider.so',
     'vendor/lib64/libcam.utils.sensorprovider.so'):
        blob_fixup().add_needed('libshim_sensors.so'),
    # These extractors import no symbols from the stock Stagefright plugin.
    ('system/lib64/extractors/libmtkadpcmextractor.so',
     'system/lib64/extractors/libmtkapeextractor.so'):
        blob_fixup().remove_needed('libmtkavenhancements.so'),
    # AudioSystem's handle-based String8 overloads moved to libaudiobase.
    ('system/lib/libem_audio_jni.so', 'system/lib64/libem_audio_jni.so',
     'system/lib/libaudiotoolkit.so', 'system/lib64/libaudiotoolkit.so'):
        append_needed('libaudiobase.so'),
    ('system/lib/libem_support_jni.so', 'system/lib64/libem_support_jni.so'):
        blob_fixup().add_needed('libjni_shim.so'),
    ('vendor/lib/libalsautils-v30.so', 'vendor/lib64/libalsautils-v30.so',
     'vendor/lib64/hw/fingerprint.goodix_fod.default.so',
     'vendor/lib64/libwifi-hal-mtk.so'):
        blob_fixup().fix_soname(),
    ('system/lib/libsource.so', 'system/bin/vtservice'):
        blob_fixup().add_needed('libui_shim.so'),
    'vendor/bin/hw/android.hardware.media.omx@1.0-service':
        use_stock_lib('libavservices_minijail'),
    'vendor/lib/libstagefright_softomx.cezanne.so':
        blob_fixup().call(redirect_imports, 'softomx-mapper-symbols.map', need_tmp_dir=False)
        .add_needed('libshim_cezanne_softomx_mapper.so'),
    'vendor/lib/libstagefright_soft_opusdec.so':
        use_stock_lib('libopus'),
    (
        'vendor/lib/libstagefright_soft_amrdec.so',
        'vendor/lib/libstagefright_soft_amrnbenc.so',
    ):
        use_stock_lib('libstagefright_amrnb_common'),
    'vendor/lib/libstagefright_soft_amrwbenc.so':
        use_stock_lib('libstagefright_enc_common'),
    'vendor/lib/libstagefright_soft_flacdec.so':
        use_stock_lib('libstagefright_flacdec'),
    (
        'vendor/lib/libstagefright_soft_aacdec.so',
        'vendor/lib/libstagefright_soft_aacenc.so',
        'vendor/lib/libstagefright_soft_amrdec.so',
        'vendor/lib/libstagefright_soft_amrnbenc.so',
        'vendor/lib/libstagefright_soft_amrwbenc.so',
        'vendor/lib/libstagefright_soft_avcdec.so',
        'vendor/lib/libstagefright_soft_avcenc.so',
        'vendor/lib/libstagefright_soft_flacdec.so',
        'vendor/lib/libstagefright_soft_flacenc.so',
        'vendor/lib/libstagefright_soft_g711dec.so',
        'vendor/lib/libstagefright_soft_gsmdec.so',
        'vendor/lib/libstagefright_soft_hevcdec.so',
        'vendor/lib/libstagefright_soft_mp3dec.so',
        'vendor/lib/libstagefright_soft_mpeg2dec.so',
        'vendor/lib/libstagefright_soft_mpeg4dec.so',
        'vendor/lib/libstagefright_soft_mpeg4enc.so',
        'vendor/lib/libstagefright_soft_opusdec.so',
        'vendor/lib/libstagefright_soft_rawdec.so',
        'vendor/lib/libstagefright_soft_vorbisdec.so',
        'vendor/lib/libstagefright_soft_vpxdec.so',
        'vendor/lib/libstagefright_soft_vpxenc.so',
        'odm/lib/libstagefright_softomx_plugin.so',
    ):
        use_stock_lib('libstagefright_softomx'),
    'vendor/lib/libstagefright_soft_vorbisdec.so':
        use_stock_lib('libvorbisidec'),
    (
        'vendor/lib/libstagefright_soft_vpxdec.so',
        'vendor/lib/libstagefright_soft_vpxenc.so',
    ):
        use_stock_lib('libvpx'),
    (
        'vendor/bin/hw/vendor.xiaomi.hardware.displayfeature@1.0-service',
        'vendor/lib/hw/vendor.xiaomi.hardware.displayfeature@1.0-impl.so',
        'vendor/lib64/hw/vendor.xiaomi.hardware.displayfeature@1.0-impl.so',
    ):
        use_stock_lib('vendor.xiaomi.hardware.displayfeature@1.0'),
    (
        'vendor/lib/hw/sound_trigger.primary.mt6885.so',
        'vendor/lib/hw/vendor.mediatek.hardware.bluetooth.audio@2.1-impl.so',
        'vendor/lib/libbluetooth_audio_session_mediatek.so',
        'vendor/lib64/hw/sound_trigger.primary.mt6885.so',
        'vendor/lib64/hw/vendor.mediatek.hardware.bluetooth.audio@2.1-impl.so',
        'vendor/lib64/libbluetooth_audio_session_mediatek.so',
    ):
        use_stock_lib('vendor.mediatek.hardware.bluetooth.audio@2.1'),
    (
        'vendor/bin/lbs_hidl_service',
        'vendor/bin/meta_tst',
        'vendor/lib64/lbs_hidl_service-impl.so',
    ):
        use_stock_lib('vendor.mediatek.hardware.lbs@1.0'),
    'vendor/bin/loghidlvendorservice':
        use_stock_lib('vendor.mediatek.hardware.log@1.0'),
    (
        'vendor/bin/hw/android.hardware.secure_element@1.0-service-mediatek',
        'vendor/lib64/librilfusion.so',
    ):
        use_stock_lib('vendor.mediatek.hardware.mtkradioex@2.0'),
    (
        'vendor/bin/netdagent',
        'vendor/bin/netdc',
    ):
        use_stock_lib('vendor.mediatek.hardware.netdagent@1.0'),
}

module = ExtractUtilsModule(
    'cezanne',
    'xiaomi',
    blob_fixups=blob_fixups,
    lib_fixups=lib_fixups,
    add_firmware_proprietary_file=True,
    namespace_imports=[
        'device/xiaomi/cezanne',
        'hardware/mediatek',
        'hardware/mediatek/libmtkperf_client',
    ],
)

if __name__ == '__main__':
    ExtractUtils.device(module).run()
