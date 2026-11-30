/*
 * SPDX-FileCopyrightText: 2026 The LineageOS Project
 * SPDX-License-Identifier: Apache-2.0
 */

package org.lineageos.settings.display;

import android.app.Service;
import android.content.Intent;
import android.hardware.display.DisplayManager;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.view.Display;

/**
 * Tells the displayfeature HAL about panel power state changes of the built-in display.
 * Stock MIUI does this from SurfaceFlinger; nothing in Lineage does.
 */
public class DisplayStateService extends Service {

    private DisplayManager mDisplayManager;
    private int mLastState = -1;

    private final DisplayManager.DisplayListener mDisplayListener =
            new DisplayManager.DisplayListener() {
        @Override
        public void onDisplayAdded(int displayId) {}

        @Override
        public void onDisplayRemoved(int displayId) {}

        @Override
        public void onDisplayChanged(int displayId) {
            if (displayId == Display.DEFAULT_DISPLAY) {
                reportState();
            }
        }
    };

    @Override
    public void onCreate() {
        super.onCreate();
        mDisplayManager = getSystemService(DisplayManager.class);
        mDisplayManager.registerDisplayListener(mDisplayListener, new Handler(Looper.getMainLooper()));
        reportState();
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        return START_STICKY;
    }

    @Override
    public void onDestroy() {
        mDisplayManager.unregisterDisplayListener(mDisplayListener);
        super.onDestroy();
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    private void reportState() {
        final Display display = mDisplayManager.getDisplay(Display.DEFAULT_DISPLAY);
        if (display == null) {
            return;
        }
        final int state = toDisplayFeatureState(display.getState());
        if (state < 0 || state == mLastState) {
            return;
        }
        mLastState = state;
        DcDimmingUtils.sendDisplayState(state);
    }

    // Same mapping as stock SurfaceFlinger (HWC OFF/ON/DOZE/DOZE_SUSPEND -> 0/1/2/3).
    private static int toDisplayFeatureState(int displayState) {
        switch (displayState) {
            case Display.STATE_OFF:
                return 0;
            case Display.STATE_ON:
            case Display.STATE_VR:
                return 1;
            case Display.STATE_DOZE:
                return 2;
            case Display.STATE_DOZE_SUSPEND:
                return 3;
            default:
                return -1;
        }
    }
}
