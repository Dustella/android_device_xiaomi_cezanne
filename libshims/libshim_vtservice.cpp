#include <binder/Binder.h>
#include <gui/Surface.h>
#include <media/AudioTrack.h>
#include <media/stagefright/MediaMuxer.h>

#include <cstddef>
#include <new>

#include "LegacyCallbackWrapper.h"

using namespace android;

namespace {
// MIUI 12.5.11 libsink passes these objects directly to RefBase::incStrong /
// decStrong. It also reads three fields inline in AudioRenderer. Keep the real
// track separately so the platform owns its layout and runs onFirstRef().
struct VtTrack final : RefBase {
  sp<AudioTrack::IAudioTrackCallback> callback; // Outlives track teardown.
  sp<AudioTrack> track;
  uint8_t reserved1[0x48 - sizeof(RefBase) - sizeof(callback) - sizeof(track)];
  size_t frameCount;
  uint8_t reserved2[0x1cc - 0x48 - sizeof(frameCount)];
  size_t frameSize;
  status_t status;
  uint8_t reserved3[0x378 - 0x1d0 - sizeof(status)];
};

#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Winvalid-offsetof"
static_assert(offsetof(VtTrack, frameCount) == 0x48);
static_assert(offsetof(VtTrack, frameSize) == 0x1cc);
static_assert(offsetof(VtTrack, status) == 0x1d0);
#pragma clang diagnostic pop
static_assert(sizeof(VtTrack) == 0x378);

struct VtMuxer final : RefBase {
  explicit VtMuxer(int fd, MediaMuxer::OutputFormat format)
      : muxer(MediaMuxer::create(fd, format)) {}
  sp<MediaMuxer> muxer;
  uint8_t reserved[0x34 - sizeof(RefBase) - sizeof(muxer)];
};
static_assert(sizeof(VtMuxer) == 0x34);

// Renderer and both VTService::onTransact sites allocate 0x1818 bytes.
static_assert(sizeof(Surface) <= 0x1818);
} // namespace

extern "C" {
VtTrack* cezanne_vt_track_construct(void* storage, audio_stream_type_t streamType,
    uint32_t sampleRate, audio_format_t format, uint32_t channelMask, size_t frameCount,
    audio_output_flags_t flags, LegacyCallback cbf, void* user, int32_t notificationFrames,
    audio_session_t sessionId, AudioTrack::transfer_type transferType,
    const audio_offload_info_t* offloadInfo, uid_t uid, pid_t pid,
    const audio_attributes_t* attributes, bool doNotReconnect, float maxRequiredSpeed,
    audio_port_handle_t selectedDeviceId) {
  auto* vt = new (storage) VtTrack{};
  AttributionSourceState attribution;
  attribution.uid = uid;
  attribution.pid = pid;
  attribution.packageName = "com.mediatek.ims";
  attribution.token = sp<BBinder>::make();
  if (cbf != nullptr) {
    vt->callback = sp<LegacyCallbackWrapper>::make(cbf, user);
  }
  vt->track = sp<AudioTrack>::make(streamType, sampleRate, format,
      static_cast<audio_channel_mask_t>(channelMask), frameCount, flags,
      wp<AudioTrack::IAudioTrackCallback>(vt->callback), notificationFrames, sessionId,
      transferType, offloadInfo, attribution, attributes, doNotReconnect, maxRequiredSpeed,
      selectedDeviceId);
  vt->status = vt->track->initCheck();
  if (vt->status == OK) {
    vt->frameCount = vt->track->frameCount();
    vt->frameSize = vt->track->frameSize();
  }
  return vt;
}

status_t cezanne_vt_track_position(VtTrack* vt, uint32_t* position) {
  status_t status = vt->track->getPosition(position);
  if (status == OK) {
    // writeNonBlocking reads frameCount after getPosition. A recreated track
    // can have a different capacity.
    vt->frameCount = vt->track->frameCount();
  }
  return status;
}

status_t cezanne_vt_track_start(VtTrack* vt) { return vt->track->start(); }
uint32_t cezanne_vt_track_latency(VtTrack* vt) { return vt->track->latency(); }
uint32_t cezanne_vt_track_rate(const VtTrack* vt) { return vt->track->getSampleRate(); }
ssize_t cezanne_vt_track_write(VtTrack* vt, const void* data, size_t size, bool blocking) {
  return vt->track->write(data, size, blocking);
}

VtMuxer* cezanne_vt_muxer_construct(void* storage, int fd, MediaMuxer::OutputFormat format) {
  return new (storage) VtMuxer(fd, format);
}

status_t cezanne_vt_muxer_start(VtMuxer* vt) {
  return vt->muxer ? vt->muxer->start() : NO_INIT;
}
status_t cezanne_vt_muxer_stop(VtMuxer* vt) {
  return vt->muxer ? vt->muxer->stop() : NO_INIT;
}
status_t cezanne_vt_muxer_orientation(VtMuxer* vt, int degrees) {
  return vt->muxer ? vt->muxer->setOrientationHint(degrees) : NO_INIT;
}
ssize_t cezanne_vt_muxer_add_track(VtMuxer* vt, const sp<AMessage>& format) {
  return vt->muxer ? vt->muxer->addTrack(format) : NO_INIT;
}
status_t cezanne_vt_muxer_write(VtMuxer* vt, const sp<ABuffer>& buffer, size_t track,
                                int64_t timeUs, uint32_t flags) {
  return vt->muxer ? vt->muxer->writeSampleData(buffer, track, timeUs, flags) : NO_INIT;
}

Surface* _ZN7android7SurfaceC1ERKNS_2spINS_22IGraphicBufferProducerEEEb(
    void* storage, const sp<IGraphicBufferProducer>& producer, bool controlledByApp) {
  return new (storage) Surface(producer, controlledByApp, nullptr);
}
}
