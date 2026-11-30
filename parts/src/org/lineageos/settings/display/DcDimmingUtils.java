/*
 * SPDX-FileCopyrightText: 2026 The LineageOS Project
 * SPDX-License-Identifier: Apache-2.0
 */

package org.lineageos.settings.display;

import android.content.Context;
import android.util.Log;

import androidx.preference.PreferenceManager;

import java.util.concurrent.Executor;
import java.util.concurrent.Executors;

import vendor.xiaomi.hardware.displayfeature.V1_0.IDisplayFeature;

/**
 * DC dimming through the stock displayfeature HAL.
 *
 * setFeature(displayId 0, caseId 20, modeId 1/0, cookie 255) is the call stock MiSettings makes
 * (DisplayFeatureManager.setScreenEffect(20, value)). The HAL handles it in
 * DisplayEffect::HandleDCBacklight: it stores persist.vendor.dc_backlight.enable, writes
 * DISPPARAM_DC_ON/OFF (0x40000/0x50000) to disp_param and, while enabled, re-sends the panel
 * brightness/gamma commands through mipi_reg for every level below the DC threshold.
 * The refresh rate is intentionally not touched.
 */
public final class DcDimmingUtils {

    private static final String TAG = "DcDimmingUtils";

    public static final String DC_ENABLE_KEY = "dc_dimming_mode";

    private static final int DISPLAY_ID = 0;
    private static final int CASE_DC_BACKLIGHT = 20;
    private static final int COOKIE = 255;

    // sendMessage index the HAL handles as a display state change (DisplayEffect::HandleDisplayState)
    private static final int MSG_DISPLAY_STATE = 13;

    // One thread keeps the HAL calls in submission order (display state vs. DC toggles).
    private static final Executor sExecutor = Executors.newSingleThreadExecutor();

    private DcDimmingUtils() {}

    public static boolean isEnabled(Context context) {
        return PreferenceManager.getDefaultSharedPreferences(context)
                .getBoolean(DC_ENABLE_KEY, false);
    }

    /** Stores the user choice and applies it. */
    public static void setEnabled(Context context, boolean enabled) {
        PreferenceManager.getDefaultSharedPreferences(context).edit()
                .putBoolean(DC_ENABLE_KEY, enabled).apply();
        apply(enabled);
    }

    /** Applies the state to the HAL without touching the stored choice (binder call off the main thread). */
    public static void apply(boolean enabled) {
        sExecutor.execute(() -> {
            try {
                IDisplayFeature displayFeature = IDisplayFeature.getService();
                displayFeature.setFeature(DISPLAY_ID, CASE_DC_BACKLIGHT, enabled ? 1 : 0, COOKIE);
            } catch (Exception e) {
                Log.e(TAG, "Failed to set DC dimming to " + enabled, e);
            }
        });
    }

    /**
     * Reports the panel state the way stock MIUI SurfaceFlinger does on every setPowerMode:
     * sendMessage(13, state, "") with 0 = off, 1 = on, 2 = doze, 3 = doze suspend.
     * On off -> on the HAL runs onResume(), which re-applies DC from
     * persist.vendor.dc_backlight.enable; processDCBacklight() only works while the state is 1.
     */
    public static void sendDisplayState(int state) {
        sExecutor.execute(() -> {
            try {
                IDisplayFeature displayFeature = IDisplayFeature.getService();
                displayFeature.sendMessage(MSG_DISPLAY_STATE, state, "");
            } catch (Exception e) {
                Log.e(TAG, "Failed to send display state " + state, e);
            }
        });
    }
}
