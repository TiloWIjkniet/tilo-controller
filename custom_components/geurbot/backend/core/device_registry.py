
"""In-memory runtime registry; persistence is owned by the HA Store."""

from __future__ import annotations

from copy import deepcopy


class DeviceRegistry:
    """Store registered GeurBot devices in memory."""

    def __init__(self):
        self.devices = {}

    # ==================================================
    # ADD / UPDATE DEVICE
    # ==================================================

    def add(self, device):
        """Add a device or update an existing device."""

        if not isinstance(device, dict):
            raise TypeError(
                "Device moet een dictionary zijn"
            )

        device = deepcopy(device)

        device_id = device.get("device_id") or device.get("id")

        if not device_id:
            raise ValueError(
                "Device mist device_id"
            )

        device_id = str(device_id)

        device["device_id"] = device_id

        # Behoud de legacy id-alias voor oudere scheduler- en frontendcode.
        device.setdefault("id", device_id)

        # Zorg dat fragrances altijd een lijst is.
        if not isinstance(device.get("fragrances"), list):
            device["fragrances"] = []

        existing = self.devices.get(device_id)

        if existing is not None:

            # Behoud de objectidentiteit zodat coordinators en entiteiten
            # naar hetzelfde runtime-object blijven verwijzen.
            existing.clear()
            existing.update(device)

            return existing

        self.devices[device_id] = device

        return device

    # ==================================================
    # GET DEVICE
    # ==================================================

    def get(self, device_id):
        """Return a registered device."""

        if device_id is None:
            return None

        return self.devices.get(str(device_id))

    # ==================================================
    # GET ALL DEVICES
    # ==================================================

    def get_all(self):
        """Return all registered devices."""

        return list(self.devices.values())

    # ==================================================
    # REMOVE DEVICE
    # ==================================================

    def remove(self, device_id):
        """Remove and return a registered device."""

        if device_id is None:
            return None

        return self.devices.pop(
            str(device_id),
            None,
        )
