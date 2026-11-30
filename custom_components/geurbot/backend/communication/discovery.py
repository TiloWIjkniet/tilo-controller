
import asyncio
import inspect
import logging

import aiohttp

from zeroconf import ServiceStateChange
from zeroconf.asyncio import (
    AsyncServiceBrowser,
    AsyncServiceInfo,
)

from homeassistant.components import zeroconf as ha_zeroconf
from homeassistant.helpers.aiohttp_client import async_get_clientsession


_LOGGER = logging.getLogger(__name__)

SERVICE_TYPE = "_geurbot._tcp.local."

HTTP_TIMEOUT = aiohttp.ClientTimeout(total=3)


async def scan_devices(hass, timeout=20, on_device_found=None):
    """Discover GeurBot devices using Home Assistant's shared Zeroconf."""

    # Gebruik de bestaande Zeroconf-instantie van Home Assistant.
    aiozc = await ha_zeroconf.async_get_async_instance(hass)
    zc = aiozc.zeroconf

    # Gebruik ook de gedeelde HTTP-sessie van Home Assistant.
    session = async_get_clientsession(hass)

    devices = {}
    tasks = set()
    discovered = set()

    async def resolve_device(name):
        """Resolve an mDNS service and retrieve device information."""

        info = AsyncServiceInfo(SERVICE_TYPE, name)

        try:
            if not await info.async_request(zc, 3000):
                return

            properties = {
                key.decode(): (
                    value.decode() if value is not None else ""
                )
                for key, value in info.properties.items()
            }

            addresses = info.parsed_addresses()

            # Gebruik IPv4, net als in de oorspronkelijke implementatie.
            ip = next(
                (
                    address
                    for address in addresses
                    if ":" not in address
                ),
                None,
            )

            device_id = properties.get("device_id")
            hostname = info.server.rstrip(".")

            if not device_id or not ip:
                return

            device = {
                "device_id": device_id,
                "name": hostname.split(".")[0],
                "hostname": hostname,
                "ip": ip,
                "port": info.port,
                "api_version": properties.get("api_version"),
                "connected": None,
                "ssid": None,
                "rssi": None,
            }

            # Haal aanvullende netwerkgegevens op via HTTP.
            try:
                url = (
                    f"http://{ip}:{info.port}"
                    "/api/network/status"
                )

                async with session.get(
                    url,
                    timeout=HTTP_TIMEOUT,
                ) as response:

                    if response.ok:
                        network = await response.json(
                            content_type=None
                        )

                        device["connected"] = network.get("connected")
                        device["ssid"] = network.get("ssid")
                        device["rssi"] = network.get("rssi")

            except (
                aiohttp.ClientError,
                asyncio.TimeoutError,
                ValueError,
            ):
                pass

            # Bewaar het gevonden apparaat.
            devices[device_id] = device

            # Geef het apparaat direct door aan de callback.
            if on_device_found:
                result = on_device_found(device)

                if inspect.isawaitable(result):
                    await result

        except asyncio.CancelledError:
            raise

        except Exception:
            _LOGGER.exception(
                "Discovery error bij apparaat %s",
                name,
            )

    def on_service_state_change(
        zeroconf,
        service_type,
        name,
        state_change,
    ):
        """Handle newly discovered mDNS services."""

        if state_change != ServiceStateChange.Added:
            return

        if name in discovered:
            return

        discovered.add(name)

        task = asyncio.create_task(resolve_device(name))
        tasks.add(task)
        task.add_done_callback(tasks.discard)

    browser = AsyncServiceBrowser(
        zc,
        SERVICE_TYPE,
        handlers=[on_service_state_change],
    )

    try:
        # Blijf zoeken totdat de scantijd verstreken is.
        await asyncio.sleep(timeout)

    finally:
        # Stop alleen onze eigen browser.
        await browser.async_cancel()

        # Wacht tot alle gevonden apparaten verwerkt zijn.
        if tasks:
            await asyncio.gather(
                *tasks,
                return_exceptions=True,
            )

    return list(devices.values())
