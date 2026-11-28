#pragma once

#include <media/AudioTrack.h>

#include <bit>
#include <cstddef>

using namespace android;

namespace {
using LegacyCallback = void (*)(int, void*, void*);

// Android 11 AudioTrack::Buffer, as passed by address to the stock callback.
struct LegacyBuffer {
  size_t frameCount;
  size_t size;
  void* data;
  uint32_t sequence;
};
static_assert(sizeof(LegacyBuffer) == 16 && offsetof(LegacyBuffer, size) == 4 &&
              offsetof(LegacyBuffer, data) == 8 && offsetof(LegacyBuffer, sequence) == 12);

class LegacyCallbackWrapper final : public AudioTrack::IAudioTrackCallback {
  const LegacyCallback mCallback;
  void *const mData;

  size_t dispatchBuffer(int event, const AudioTrack::Buffer& buffer) {
    // Both armeabi-v7a layouts contain the same four words. The callback may
    // change the legacy size field. AudioTrack consumes that byte count.
    auto legacy = std::bit_cast<LegacyBuffer>(buffer);
    mCallback(event, mData, &legacy);
    return legacy.size;
  }

public:
  LegacyCallbackWrapper(LegacyCallback callback, void *user)
      : mCallback(callback), mData(user) {}
  size_t onMoreData(const AudioTrack::Buffer &buffer) override {
    return dispatchBuffer(AudioTrack::EVENT_MORE_DATA, buffer);
  }
  void onUnderrun() override {
    mCallback(AudioTrack::EVENT_UNDERRUN, mData, nullptr);
  }
  void onLoopEnd(int32_t loopsRemaining) override {
    mCallback(AudioTrack::EVENT_LOOP_END, mData, &loopsRemaining);
  }
  void onMarker(uint32_t markerPosition) override {
    mCallback(AudioTrack::EVENT_MARKER, mData, &markerPosition);
  }
  void onNewPos(uint32_t newPos) override {
    mCallback(AudioTrack::EVENT_NEW_POS, mData, &newPos);
  }
  void onBufferEnd() override {
    mCallback(AudioTrack::EVENT_BUFFER_END, mData, nullptr);
  }
  void onNewIAudioTrack() override {
    mCallback(AudioTrack::EVENT_NEW_IAUDIOTRACK, mData, nullptr);
  }
  void onStreamEnd() override {
    mCallback(AudioTrack::EVENT_STREAM_END, mData, nullptr);
  }
  size_t onCanWriteMoreData(const AudioTrack::Buffer &buffer) override {
    return dispatchBuffer(AudioTrack::EVENT_CAN_WRITE_MORE_DATA, buffer);
  }
};

} // namespace
