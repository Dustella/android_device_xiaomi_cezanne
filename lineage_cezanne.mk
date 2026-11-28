#
# Copyright (C) 2023 The LineageOS Project
#
# SPDX-License-Identifier: Apache-2.0
#

# Inherit from those products. Most specific first.
$(call inherit-product, $(SRC_TARGET_DIR)/product/core_64_bit.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/full_base_telephony.mk)

# Inherit common PixelExperience configurations
$(call inherit-product, vendor/lineage/config/common_full_phone.mk)

# Inherit from cezanne device
$(call inherit-product, device/xiaomi/cezanne/device.mk)

# # Inherit from lindroid
# $(call inherit-product, vendor/lindroid/lindroid.mk)

PRODUCT_DEVICE := cezanne
PRODUCT_NAME := lineage_cezanne
PRODUCT_BRAND := Redmi
PRODUCT_MODEL := M2006J10C
PRODUCT_MANUFACTURER := Xiaomi

PRODUCT_CHARACTERISTICS := nosdcard

ifeq ($(TARGET_BUILD_VARIANT),userdebug)
# Init loads the saved USB configuration over this default once /data is available.
PRODUCT_SYSTEM_PROPERTIES += \
    ro.adb.usb_only=1 \
    persist.sys.usb.config=adb
endif

# The port targets FCM 5. Its matrix is based on MIUI V12.5.11.0.RJNCNXM.
PRODUCT_PACKAGES += cezanne_framework_compatibility_matrix.5.xml

TARGET_BOOT_ANIMATION_RES := 1080
TARGET_INCLUDE_LIVE_WALLPAPERS := true
TARGET_SUPPORTS_QUICK_TAP := true

PRODUCT_GMS_CLIENTID_BASE := android-xiaomi

PRODUCT_BUILD_PROP_OVERRIDES += \
    DeviceProduct=cezanne \
    BuildDesc="cezanne-user 11 RP1A.200720.011 V12.5.11.0.RJNCNXM release-keys"

BUILD_FINGERPRINT := Redmi/cezanne/cezanne:11/RP1A.200720.011/V12.5.11.0.RJNCNXM:user/release-keys
