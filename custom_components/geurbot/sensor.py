
"""GeurBot sensor entities."""

from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up GeurBot sensors."""

    runtime = hass.data[DOMAIN]
    added = set()

    def add_for_coordinator(coordinator):
        """Add sensors for a GeurBot coordinator."""

        candidates = [
            GeurBotFragranceCountSensor(coordinator)
        ]

        for fragrance in coordinator.device.get("fragrances", []):
            if not isinstance(fragrance, dict):
                continue

            mac = fragrance.get("mac_address")

            if not isinstance(mac, str) or not mac:
                continue

            candidates.append(
                GeurBotRemainingSpraysSensor(
                    coordinator,
                    mac,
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

    runtime["entity_adders"]["sensor"] = add_for_coordinator

    for coordinator in runtime["coordinators"].values():
        add_for_coordinator(coordinator)


class GeurBotBaseEntity(CoordinatorEntity, SensorEntity):
    """Base class for GeurBot sensors."""

    def __init__(self, coordinator, suffix):
        """Initialize the base sensor."""

        super().__init__(coordinator)

        self.device = coordinator.device

        self._attr_has_entity_name = True

        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.device_id)},
            name=self.device.get(
                "name",
                coordinator.device_id,
            ),
            manufacturer="GeurBot",
            model="ESP32 GeurBot",
        )

        self._attr_unique_id = (
            f"{coordinator.device_id}_{suffix}"
        )


class GeurBotFragranceCountSensor(GeurBotBaseEntity):
    """Sensor showing the number of fragrance modules."""

    _attr_name = "Aantal geurmodules"
    _attr_icon = "mdi:air-freshener"

    def __init__(self, coordinator):
        super().__init__(
            coordinator,
            "fragrance_count",
        )

    @property
    def native_value(self):
        """Return the number of fragrance modules."""

        fragrances = (self.coordinator.data or {}).get(
            "fragrances",
            [],
        )

        return len(fragrances)


class GeurBotRemainingSpraysSensor(GeurBotBaseEntity):
    """Sensor showing the remaining estimated sprays."""

    _attr_name = "Resterende sprays"
    _attr_icon = "mdi:spray"

    def __init__(self, coordinator, mac):
        self.mac = mac

        super().__init__(
            coordinator,
            f"{mac}_remaining_sprays",
        )

        self._attr_name = f"{mac} resterende sprays"

    @property
    def native_value(self):
        """Return the estimated remaining sprays."""

        fragrances = (self.coordinator.data or {}).get(
            "fragrances",
            [],
        )

        for item in fragrances:
            if not isinstance(item, dict):
                continue

            if item.get("mac_address") != self.mac:
                continue

            estimated = item.get("estimated_sprays")
            total = item.get("total_sprays")

            if (
                isinstance(estimated, (int, float))
                and not isinstance(estimated, bool)
                and isinstance(total, (int, float))
                and not isinstance(total, bool)
            ):
                return max(0, estimated - total)

        return None
