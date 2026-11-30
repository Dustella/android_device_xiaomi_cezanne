/*
 * SPDX-FileCopyrightText: 2026 The LineageOS Project
 * SPDX-License-Identifier: Apache-2.0
 */

package org.lineageos.settings.display;

import android.service.quicksettings.Tile;
import android.service.quicksettings.TileService;

public class DcDimmingTileService extends TileService {

    private void updateUI(boolean enabled) {
        final Tile tile = getQsTile();
        tile.setState(enabled ? Tile.STATE_ACTIVE : Tile.STATE_INACTIVE);
        tile.updateTile();
    }

    @Override
    public void onStartListening() {
        super.onStartListening();
        updateUI(DcDimmingUtils.isEnabled(this));
    }

    @Override
    public void onClick() {
        super.onClick();
        final boolean enabled = !DcDimmingUtils.isEnabled(this);
        DcDimmingUtils.setEnabled(this, enabled);
        updateUI(enabled);
    }
}
