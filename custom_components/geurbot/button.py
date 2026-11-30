
"""GeurBot action buttons."""

from __future__ import annotations

import logging

from homeassistant.components.button import ButtonEntity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .esp_client import EspClient


_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up GeurBot action buttons."""

    runtime = hass.data[DOMAIN]

    added = set()

    def add_for_coordinator(coordinator):
        """Create buttons for a coordinator."""

        candidates = [
            GeurBotRestartButton(coordinator)
        ]

        fragrances = coordinator.device.get("fragrances", [])

        if not isinstance(fragrances, list):
            _LOGGER.warning(
                "Ongeldige fragrancegegevens voor GeurBot %s",
                coordinator.device_id,
            )
            fragrances = []

        for fragrance in fragrances:

            if not isinstance(fragrance, dict):
                continue

            mac = fragrance.get("mac_address")

            if not isinstance(mac, str) or not mac:
                continue

            fragrance_name = fragrance.get("name") or mac

            candidates.append(
                GeurBotSprayButton(
                    coordinator,
                    mac,
                    fragrance_name,
                )
            )

        fresh = [
            entity
            for entity in candidates
            if entity.unique_id not in added
        ]

        added.update(
            entity.unique_id
            for entity in fresh
        )

        if fresh:
            async_add_entities(fresh)

    runtime["entity_adders"]["button"] = add_for_coordinator

    for coordinator in runtime["coordinators"].values():
        add_for_coordinator(coordinator)


# ==================================================
# BASE BUTTON
# ==================================================

class GeurBotBaseButton(CoordinatorEntity, ButtonEntity):
    """Base class for GeurBot action buttons."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator,
        unique_suffix,
        name,
        icon,
    ):
        super().__init__(coordinator)

        self._attr_unique_id = (
            f"{coordinator.device_id}_{unique_suffix}"
        )

        self._attr_name = name
        self._attr_icon = icon

        self._attr_device_info = DeviceInfo(
            identifiers={
                (DOMAIN, coordinator.device_id)
            },
            name=coordinator.device.get(
                "name",
                coordinator.device_id,
            ),
            manufacturer="GeurBot",
            model="ESP32 GeurBot",
        )


# ==================================================
# RESTART BUTTON
# ==================================================

class GeurBotRestartButton(GeurBotBaseButton):
    """Button to restart the GeurBot ESP32."""

    def __init__(self, coordinator):
        super().__init__(
            coordinator,
            "restart",
            "Herstart apparaat",
            "mdi:restart",
        )

    async def async_press(self):
        """Restart the ESP32."""

        _LOGGER.info(
            "Herstart aangevraagd voor GeurBot %s",
            self.coordinator.device_id,
        )

        result = await EspClient(
            self.hass,
            self.coordinator.device,
        ).request(
            "POST",
            "/api/device/restart",
        )

        if not result.get("success"):
            error = (
                result.get("error")
                or f"ESP HTTP {result.get('status')}"
            )

            _LOGGER.error(
                "Herstart van GeurBot %s mislukt: %s",
                self.coordinator.device_id,
                error,
            )

            raise RuntimeError(error)

        _LOGGER.info(
            "Herstartcommando verzonden naar GeurBot %s",
            self.coordinator.device_id,
        )

        # De ESP32 kan direct na het restartcommando offline gaan.
        # Daarom is een mislukte refresh hier niet fataal.
        try:
            await self.coordinator.async_request_refresh()

        except Exception:
            _LOGGER.debug(
                "GeurBot %s is mogelijk aan het herstarten",
                self.coordinator.device_id,
            )


# ==================================================
# SPRAY BUTTON
# ==================================================

class GeurBotSprayButton(GeurBotBaseButton):
    """Button to activate a fragrance spray."""

    def __init__(
        self,
        coordinator,
        mac,
        fragrance_name,
    ):
        self.mac = mac

        super().__init__(
            coordinator,
            f"{mac}_spray",
            f"Spray {fragrance_name}",
            "mdi:spray",
        )

    async def async_press(self):
        """Activate the selected fragrance."""

        _LOGGER.info(
            "Spray aangevraagd: GeurBot %s, fragrance %s",
            self.coordinator.device_id,
            self.mac,
        )

        result = await EspClient(
            self.hass,
            self.coordinator.device,
        ).request(
            "POST",
            "/api/device/fragrances/spray",
            {
                "mac_address": self.mac,
            },
        )

        if not result.get("success"):
            error = (
                result.get("error")
                or f"ESP HTTP {result.get('status')}"
            )

            _LOGGER.error(
                "Spray mislukt voor GeurBot %s (%s): %s",
                self.coordinator.device_id,
                self.mac,
                error,
            )

            raise RuntimeError(error)

        await self.coordinator.async_request_refresh()
