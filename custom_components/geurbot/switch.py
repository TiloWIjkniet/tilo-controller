
"""GeurBot fragrance enable/disable switches."""

import logging

from homeassistant.components.switch import SwitchEntity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .esp_client import EspClient


_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up GeurBot fragrance switches."""

    runtime = hass.data[DOMAIN]
    added = set()

    def add_for_coordinator(coordinator):
        """Add switches for all fragrances belonging to a coordinator."""

        entities = []

        for fragrance in coordinator.device.get("fragrances", []):
            if not isinstance(fragrance, dict):
                continue

            mac = fragrance.get("mac_address")

            if not isinstance(mac, str) or not mac:
                continue

            name = fragrance.get("name") or mac

            entities.append(
                GeurBotFragranceSwitch(
                    coordinator,
                    mac,
                    name,
                )
            )

        fresh = [
            entity
            for entity in entities
            if entity.unique_id not in added
        ]

        added.update(
            entity.unique_id
            for entity in fresh
        )

        if fresh:
            async_add_entities(fresh)

    runtime["entity_adders"]["switch"] = add_for_coordinator

    for coordinator in runtime["coordinators"].values():
        add_for_coordinator(coordinator)


class GeurBotFragranceSwitch(CoordinatorEntity, SwitchEntity):
    """Switch to enable or disable a GeurBot fragrance."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:air-freshener"

    def __init__(self, coordinator, mac, name):
        """Initialize the fragrance switch."""

        super().__init__(coordinator)

        self.mac = mac

        self._attr_unique_id = (
            f"{coordinator.device_id}_{mac}_enabled"
        )

        self._attr_name = f"{name} ingeschakeld"

        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.device_id)},
            name=coordinator.device.get(
                "name",
                coordinator.device_id,
            ),
            manufacturer="GeurBot",
            model="ESP32 GeurBot",
        )

    @property
    def is_on(self):
        """Return whether the fragrance is enabled."""

        for item in (self.coordinator.data or {}).get(
            "fragrances",
            [],
        ):
            if item.get("mac_address") == self.mac:
                return bool(item.get("enabled", True))

        return None

    async def async_turn_on(self, **kwargs):
        """Enable the fragrance."""

        await self._set_enabled(True)

    async def async_turn_off(self, **kwargs):
        """Disable the fragrance."""

        await self._set_enabled(False)

    async def _set_enabled(self, enabled):
        """Send the enable/disable command to the ESP32."""

        try:
            result = await EspClient(
                self.hass,
                self.coordinator.device,
            ).request(
                "POST",
                "/api/device/fragrances/set-enabled",
                {
                    "mac_address": self.mac,
                    "enabled": enabled,
                },
            )

            if not isinstance(result, dict):
                raise RuntimeError(
                    "Ongeldig antwoord ontvangen van GeurBot"
                )

            if not result.get("success"):
                raise RuntimeError(
                    result.get("error")
                    or f"ESP HTTP {result.get('status', 'onbekend')}"
                )

            await self.coordinator.async_request_refresh()

        except Exception:
            _LOGGER.exception(
                "Instellen van fragrance %s op GeurBot %s mislukt",
                self.mac,
                self.coordinator.device_id,
            )
            raise
