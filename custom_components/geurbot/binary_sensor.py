
"""GeurBot connectivity and fragrance availability entities."""

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up GeurBot binary sensors."""

    runtime = hass.data[DOMAIN]
    added = set()

    def add_for_coordinator(coordinator):
        """Add binary sensors for a GeurBot coordinator."""

        entities = [
            GeurBotOnlineSensor(coordinator)
        ]

        for fragrance in coordinator.device.get("fragrances", []):
            if not isinstance(fragrance, dict):
                continue

            mac = fragrance.get("mac_address")

            if not isinstance(mac, str) or not mac:
                continue

            name = fragrance.get("name") or mac

            entities.append(
                GeurBotFragranceAvailableSensor(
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

    runtime["entity_adders"]["binary_sensor"] = add_for_coordinator

    for coordinator in runtime["coordinators"].values():
        add_for_coordinator(coordinator)


class GeurBotOnlineSensor(CoordinatorEntity, BinarySensorEntity):
    """Binary sensor showing whether the GeurBot is online."""

    _attr_name = "Online"
    _attr_device_class = "connectivity"
    _attr_has_entity_name = True

    def __init__(self, coordinator):
        """Initialize the online sensor."""

        super().__init__(coordinator)

        self._attr_unique_id = (
            f"{coordinator.device_id}_online"
        )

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
    def available(self):
        """Keep the online sensor available when the ESP32 is offline."""

        return True

    @property
    def is_on(self):
        """Return whether the GeurBot is online."""

        return bool(
            self.coordinator.data
            and self.coordinator.data.get("online")
        )


class GeurBotFragranceAvailableSensor(
    CoordinatorEntity,
    BinarySensorEntity,
):
    """Binary sensor showing whether a fragrance is available."""

    _attr_device_class = "connectivity"
    _attr_has_entity_name = True

    def __init__(self, coordinator, mac, name):
        """Initialize the fragrance availability sensor."""

        super().__init__(coordinator)

        self.mac = mac

        self._attr_unique_id = (
            f"{coordinator.device_id}_{mac}_available"
        )

        self._attr_name = f"{name} beschikbaar"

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
        """Return whether the fragrance is available."""

        fragrances = (self.coordinator.data or {}).get(
            "fragrances",
            [],
        )

        for item in fragrances:
            if not isinstance(item, dict):
                continue

            if item.get("mac_address") == self.mac:
                return bool(item.get("available", False))

        return None
