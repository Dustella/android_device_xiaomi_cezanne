// SPDX-License-Identifier: Apache-2.0

#include <android-base/file.h>

#include <string_view>

namespace android::base {

std::string Basename(const std::string& path) {
    return Basename(std::string_view(path));
}

}  // namespace android::base
