// SPDX-License-Identifier: Apache-2.0

#include <grallocusage/GrallocUsageConversion.h>
#include <ui/Gralloc.h>
#include <ui/GraphicBufferMapper.h>

extern "C" android::status_t cezanne_softomx_mapper_lock(
        android::GraphicBufferMapper* mapper, buffer_handle_t handle, uint32_t usage,
        const android::Rect& bounds, void** address, int32_t* bytesPerPixel,
        int32_t* bytesPerStride) {
    // Stock passes the same mask as producer and consumer, then sign-extends the result.
    const int64_t cpuUsage = android_convertGralloc1To0Usage(usage, usage);
    return mapper->getGrallocMapper().lock(handle, static_cast<uint64_t>(cpuUsage), bounds, -1,
                                           address, bytesPerPixel, bytesPerStride);
}

extern "C" android::status_t cezanne_softomx_mapper_unlock(
        android::GraphicBufferMapper* mapper, buffer_handle_t handle) {
    // A null fence output selects libui's synchronous wait-and-close path.
    return mapper->unlock(handle, nullptr);
}
