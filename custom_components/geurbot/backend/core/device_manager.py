
"""Manage discovered and registered GeurBot devices."""

from __future__ import annotations

import inspect
import logging

from ..communication.discovery import scan_devices
from .device_registry import DeviceRegistry


_LOGGER = logging.getLogger(__name__)


class DeviceManager:
    """Manage GeurBot device discovery and registration."""

    def __init__(self, hass):
        self.hass = hass
        self.registry = DeviceRegistry()

        # Tijdelijk gevonden apparaten.
        # Deze zijn nog niet automatisch gekoppeld.
        self.discovered_devices = {}

        self.on_device_found = None
        self.on_devices_changed = None

    # ==================================================
    # DEVICE DISCOVERY
    # ==================================================

    async def scan(self, timeout=10):
        """Scan the network for GeurBot devices."""

        async def handle_device(device):
            """Handle a discovered GeurBot device."""

            if not isinstance(device, dict):
                _LOGGER.warning(
                    "Discovery heeft een ongeldig apparaat gevonden: %s",
                    device,
                )
                return

            device_id = device.get("device_id")

            if not device_id:
                _LOGGER.warning(
                    "Discovery: apparaat heeft geen device_id: %s",
                    device,
                )
                return

            device_id = str(device_id)

            # Bestaande gegevens ophalen zonder het apparaat
            # automatisch permanent te registreren.
            existing = self.registry.get(device_id)

            if existing:
                for key, value in existing.items():

                    # Bestaande fragrancegegevens behouden.
                    if key == "fragrances":
                        device[key] = value

                    # Andere opgeslagen gegevens alleen aanvullen
                    # wanneer discovery geen waarde heeft gevonden.
                    elif key not in device or device[key] is None:
                        device[key] = value

            _LOGGER.debug(
                "GeurBot ontdekt: %s (%s)",
                device.get("name", device_id),
                device.get("ip"),
            )

            # Bewaar het apparaat tijdelijk als ontdekt apparaat.
            self.discovered_devices[device_id] = device

            # Geef het apparaat door aan de ingestelde callback.
            if self.on_device_found:
                try:
                    result = self.on_device_found(device)

                    if inspect.isawaitable(result):
                        await result

                except Exception:
                    _LOGGER.exception(
                        "Fout bij verwerken van ontdekt GeurBot-apparaat %s",
                        device_id,
                    )
                    raise

        return await scan_devices(
            self.hass,
            timeout=timeout,
            on_device_found=handle_device,
        )

    # ==================================================
    # DEVICE REGISTRY
    # ==================================================

    def get_device(self, device_id):
        """Return a registered device."""

        return self.registry.get(device_id)

    def get_devices(self):
        """Return all registered devices."""

        return self.registry.get_all()

    def remove_device(self, device_id):
        """Remove a registered device."""

        return self.registry.remove(device_id)

    # ==================================================
    # DEVICE INFORMATION
    # ==================================================

    def update_device_name(self, device_id, name):
        """Update the name of a registered device."""

        device = self.get_device(device_id)

        if not device:
            return None

        if not isinstance(name, str) or not name.strip():
            return None

        device["name"] = name.strip()

        return device

    def update_device_fragrances(self, device_id, fragrances):
        """Update the fragrances of a registered device."""

        device = self.get_device(device_id)

        if not device:
            return None

        if not isinstance(fragrances, list):
            _LOGGER.warning(
                "Ongeldige fragrancegegevens voor GeurBot %s",
                device_id,
            )
            return None

        device["fragrances"] = fragrances

        return device

    # ==================================================
    # DISCOVERED DEVICES
    # ==================================================

    def get_discovered_device(self, device_id):
        """Return a temporarily discovered device."""

        return self.discovered_devices.get(device_id)

    # ==================================================
    # FRAGRANCE MANAGEMENT
    # ==================================================

    def remove_device_fragrance(self, device_id, mac_address):
        """Remove a fragrance from a registered device."""

        device = self.get_device(device_id)

        if not device:
            return False

        fragrances = device.get("fragrances", [])

        if not isinstance(fragrances, list):
            _LOGGER.warning(
                "Ongeldige fragrancegegevens voor GeurBot %s",
                device_id,
            )
            return False

        original_count = len(fragrances)

        device["fragrances"] = [
            fragrance
            for fragrance in fragrances
            if (
                not isinstance(fragrance, dict)
                or fragrance.get("mac_address") != mac_address
            )
        ]

        return len(device["fragrances"]) < original_count

    # ==================================================
    # PERSISTENCE
    # ==================================================

    async def async_save(self):
        """Save registered device changes."""

        if not self.on_devices_changed:
            return

        result = self.on_devices_changed()

        if inspect.isawaitable(result):
            await result
