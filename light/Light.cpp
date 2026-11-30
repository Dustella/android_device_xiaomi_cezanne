/*
 * Copyright (C) 2019 The Android Open Source Project
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *      http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

#include "Light.h"

#include <android-base/file.h>
#include <android-base/logging.h>
#include <fcntl.h>

#include <cstdlib>
#include <iterator>

using ::android::base::ReadFileToString;
using ::android::base::WriteStringToFile;

namespace aidl {
namespace android {
namespace hardware {
namespace light {

#define LED_PATH(led)                       "/sys/class/leds/" led "/"

#define LED_BRIGHTNESS 255
#define BRIGHTNESS_CLONE_PATH "/sys/class/drm/card0-DSI-1/brightness_clone"

static const std::string led_paths[] {
    [BACKLIGHT] = LED_PATH("lcd-backlight"),
    [RED] = LED_PATH("red"),
    [GREEN] = LED_PATH("green"),
    [BLUE] = LED_PATH("blue"),
};

// AW2015 pattern time steps in ms; the index is what led_time takes
// (kernel drivers/leds/leds-aw2015.c, aw2015_ton_toff[]).
static const int32_t kPatternTimesMs[] = {
    40, 130, 260, 380, 510, 770, 1040, 1600,
    2100, 2600, 3100, 4200, 5200, 6200, 7300, 8300,
};

static uint32_t PatternTimeIndex(int32_t ms) {
    uint32_t best = 0;
    for (uint32_t i = 1; i < std::size(kPatternTimesMs); i++) {
        if (std::abs(kPatternTimesMs[i] - ms) < std::abs(kPatternTimesMs[best] - ms))
            best = i;
    }
    return best;
}

#define AutoHwLight(light) {.id = (int)light, .type = light, .ordinal = 0}

// List of supported lights
const static std::vector<HwLight> kAvailableLights = {
    AutoHwLight(LightType::BACKLIGHT),
    AutoHwLight(LightType::BATTERY),
    AutoHwLight(LightType::NOTIFICATIONS)
};

// AIDL methods
ndk::ScopedAStatus Lights::setLightState(int id, const HwLightState& state) {
    switch (id) {
        case (int)LightType::BACKLIGHT:
            handleBacklight(state);
            break;
        case (int)LightType::BATTERY:
            mBattery = state;
            handleSpeakerBatteryLocked();
            break;
        case (int)LightType::NOTIFICATIONS:
            mNotification = state;
            handleSpeakerBatteryLocked();
            break;
        default:
            return ndk::ScopedAStatus::fromExceptionCode(EX_UNSUPPORTED_OPERATION);
            break;
    }

    return ndk::ScopedAStatus::ok();
}

ndk::ScopedAStatus Lights::getLights(std::vector<HwLight>* lights) {
    for (auto i = kAvailableLights.begin(); i != kAvailableLights.end(); i++) {
        lights->push_back(*i);
    }
    return ndk::ScopedAStatus::ok();
}

void Lights::handleBacklight(const HwLightState& state) {
    std::string value;
    if (!ReadFileToString((led_paths[BACKLIGHT] + "max_brightness").c_str(), &value)) {
           LOG(INFO) << "Failed reading file=" << (led_paths[BACKLIGHT] + "max_brightness").c_str();
    }
    int maxBrightness = stoi(value);
    LOG(INFO) << "max_brightness" << maxBrightness;
    if (maxBrightness < 0) {
        maxBrightness = LED_BRIGHTNESS;
    }
    uint32_t sentBrightness = RgbaToBrightness(state.color);
    uint32_t brightness = sentBrightness * maxBrightness / LED_BRIGHTNESS;
    WriteToFile((led_paths[BACKLIGHT] + "brightness").c_str(), brightness);
    // The stock MIUI lights HAL mirrors every backlight level to brightness_clone. The
    // displayfeature HAL polls that node; it is the only brightness input for DC dimming on
    // this 12-bit panel, where the kernel never updates it (leds-mtk-disp.c skips
    // mtk_notify_backlight_node when is_12bit_support). Written after the real level so the
    // HAL's DC re-send through mipi_reg lands last.
    WriteToFile(BRIGHTNESS_CLONE_PATH, brightness);
}

// device methods
void Lights::setSpeakerLightLocked(const HwLightState& state) {
    uint32_t alpha, red, green, blue;

    // Extract brightness from AARRGGBB
    alpha = (state.color >> 24) & 0xFF;
    red = (state.color >> 16) & 0xFF;
    green = (state.color >> 8) & 0xFF;
    blue = state.color & 0xFF;

    // Scale RGB brightness if Alpha brightness is not 0xFF
    if (alpha != 0xFF) {
        red = (red * alpha) / 0xFF;
        green = (green * alpha) / 0xFF;
        blue = (blue * alpha) / 0xFF;
    }

    bool blink = (state.flashMode == FlashMode::TIMED || state.flashMode == FlashMode::HARDWARE) &&
                 state.flashOnMs > 0 && state.flashOffMs > 0;

    if (blink) {
        bool rc = setLedBreath(RED, red, state.flashOnMs, state.flashOffMs);
        rc &= setLedBreath(GREEN, green, state.flashOnMs, state.flashOffMs);
        rc &= setLedBreath(BLUE, blue, state.flashOnMs, state.flashOffMs);
        if (rc)
            return;
        LOG(ERROR) << "Failed to program LED breathing, falling back to solid color";
    }

    setLedBrightness(RED, red);
    setLedBrightness(GREEN, green);
    setLedBrightness(BLUE, blue);
}

void Lights::handleSpeakerBatteryLocked() {
    if (IsLit(mBattery.color))
        return setSpeakerLightLocked(mBattery);
    else
        return setSpeakerLightLocked(mNotification);
}

// The AW2015 driver has no "blink" node. A breathing pattern is programmed
// through led_time ("delay rise hold fall slot off", pattern time indexes),
// currents (LED current used by the pattern) and breath (1 starts it).
bool Lights::setLedBreath(led_type led, uint32_t value, int32_t onMs, int32_t offMs) {
    if (!value)
        return setLedBrightness(led, 0);

    const std::string ramp = std::to_string(PatternTimeIndex(onMs / 2));
    const std::string ledTime =
            "0 " + ramp + " 0 " + ramp + " 0 " + std::to_string(PatternTimeIndex(offMs));

    LOG(INFO) << "Writing to file=" << led_paths[led] << "led_time,  " << ledTime;
    return WriteStringToFile(ledTime, led_paths[led] + "led_time") &&
           WriteToFile(led_paths[led] + "currents", value) &&
           WriteToFile(led_paths[led] + "breath", 1);
}

bool Lights::setLedBrightness(led_type led, uint32_t value) {
    return WriteToFile(led_paths[led] + "brightness", value);
}

// Utils
bool Lights::IsLit(uint32_t color) {
    return color & 0x00ffffff;
}

uint32_t Lights::RgbaToBrightness(uint32_t color) {
    // Extract brightness from AARRGGBB.
    uint32_t alpha = (color >> 24) & 0xFF;

    // Retrieve each of the RGB colors
    uint32_t red = (color >> 16) & 0xFF;
    uint32_t green = (color >> 8) & 0xFF;
    uint32_t blue = color & 0xFF;

    // Scale RGB colors if a brightness has been applied by the user
    if (alpha != 0xFF) {
        red = red * alpha / 0xFF;
        green = green * alpha / 0xFF;
        blue = blue * alpha / 0xFF;
    }

    return (77 * red + 150 * green + 29 * blue) >> 8;
}

// Write value to path and close file.
bool Lights::WriteToFile(const std::string& path, uint32_t content) {
    LOG(INFO) << "Writing to file=" << path << ",  " << content;
    return WriteStringToFile(std::to_string(content), path);
}

}  // namespace light
}  // namespace hardware
}  // namespace android
}  // namespace aidl
