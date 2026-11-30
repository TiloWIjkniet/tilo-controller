
"""Coordinator for polling registered GeurBot devices."""
from __future__ import annotations

from datetime import timedelta
import logging

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .backend.communication.esp_client import EspClient


_LOGGER = logging.getLogger(__name__)


class GeurBotCoordinator(DataUpdateCoordinator):
    """Poll registered GeurBot devices without blocking integration setup."""

    def __init__(self, hass: HomeAssistant, device: dict) -> None:
        """Initialize the GeurBot coordinator."""

        self.hass = hass
        self.device = device
        self.device_id = device["device_id"]

        super().__init__(
            hass,
            _LOGGER,
            name=f"GeurBot {device.get('name', self.device_id)}",
            update_interval=timedelta(seconds=30),
        )

    async def _async_update_data(self):
        """Fetch fragrance data from the ESP32."""

        try:
            result = await EspClient(self.device).request(
                "GET",
                "/api/device/fragrances/get-all",
            )

            if not isinstance(result, dict):
                raise UpdateFailed(
                    "Ongeldig antwoord ontvangen van GeurBot"
                )

            if not result.get("success"):
                raise UpdateFailed(
                    result.get("error")
                    or f"ESP HTTP {result.get('status', 'onbekend')}"
                )

            payload = result.get("data")

            if isinstance(payload, list):
                fragrances = payload

            elif (
                isinstance(payload, dict)
                and isinstance(payload.get("fragrances"), list)
            ):
                fragrances = payload["fragrances"]

            else:
                fragrances = []

            # Existing Home Assistant fragrance data.
            existing_fragrances = {
                fragrance["mac_address"]: fragrance
                for fragrance in self.device.get("fragrances", [])
                if (
                    isinstance(fragrance, dict)
                    and isinstance(
                        fragrance.get("mac_address"),
                        str,
                    )
                    and fragrance.get("mac_address")
                )
            }

            updated_fragrances = []
            returned_mac_addresses = set()

            for fragrance in fragrances:
                if not isinstance(fragrance, dict):
                    continue

                mac_address = fragrance.get("mac_address")

                if not isinstance(mac_address, str) or not mac_address:
                    updated_fragrances.append(fragrance)
                    continue

                returned_mac_addresses.add(mac_address)

                existing = existing_fragrances.get(
                    mac_address,
                    {},
                )

                updated_fragrance = {
                    **existing,
                    **fragrance,
                }

                # Preserve Home Assistant-managed values.
                if "schedule" in existing:
                    updated_fragrance["schedule"] = existing["schedule"]

                # Mark the fragrance as reachable again.
                updated_fragrance["unreachable"] = False

                updated_fragrances.append(updated_fragrance)

            # Keep fragrances that are temporarily missing from the ESP.
            for mac_address, existing in existing_fragrances.items():
                if mac_address not in returned_mac_addresses:
                    missing_fragrance = dict(existing)
                    missing_fragrance["unreachable"] = True

                    updated_fragrances.append(missing_fragrance)

            # Update the shared device data.
            self.device["fragrances"] = updated_fragrances

            # Successful communication.
            self.device["connected"] = True

            return {
                "online": True,
                "fragrances": updated_fragrances,
            }

        except UpdateFailed:
            self.device["connected"] = False
            raise

        except Exception as err:
            self.device["connected"] = False

            _LOGGER.warning(
                "GeurBot %s is momenteel niet bereikbaar: %s",
                self.device_id,
                err,
            )

            raise UpdateFailed(
                f"GeurBot {self.device_id} is niet bereikbaar: {err}"
            ) from err
