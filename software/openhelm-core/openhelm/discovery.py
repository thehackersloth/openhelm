"""
Service discovery for OpenHelm.

Provides mDNS/Avahi based service discovery:
- Find nodes on network
- Service registration
- Node health monitoring
"""

import logging
import socket
import threading
import time
from typing import Any, Callable, Dict, List, Optional
from dataclasses import dataclass, field

from zeroconf import (
    ServiceBrowser,
    ServiceInfo,
    ServiceListener,
    Zeroconf,
    IPVersion,
)

from openhelm.config import DiscoveryConfig

logger = logging.getLogger(__name__)

# Default service type for OpenHelm nodes
OPENHELM_SERVICE_TYPE = "_openhelm._tcp.local."
SIGNALK_SERVICE_TYPE = "_signalk-http._tcp.local."


@dataclass
class DiscoveredService:
    """Container for a discovered service."""
    name: str
    service_type: str
    host: str
    port: int
    addresses: List[str] = field(default_factory=list)
    properties: Dict[str, str] = field(default_factory=dict)
    discovered_at: float = field(default_factory=time.time)

    @property
    def url(self) -> str:
        """Get HTTP URL for service."""
        host = self.addresses[0] if self.addresses else self.host
        return f"http://{host}:{self.port}"


ServiceCallback = Callable[[DiscoveredService], None]


class _ServiceListenerImpl(ServiceListener):
    """Internal service listener implementation."""

    def __init__(
        self,
        on_added: Optional[ServiceCallback] = None,
        on_removed: Optional[ServiceCallback] = None,
        on_updated: Optional[ServiceCallback] = None,
    ):
        self.on_added = on_added
        self.on_removed = on_removed
        self.on_updated = on_updated
        self.services: Dict[str, DiscoveredService] = {}
        self._lock = threading.Lock()

    def add_service(self, zc: Zeroconf, type_: str, name: str) -> None:
        """Handle service addition."""
        info = zc.get_service_info(type_, name)
        if info:
            service = self._info_to_service(info, name, type_)
            with self._lock:
                self.services[name] = service
            if self.on_added:
                self.on_added(service)
            logger.info(f"Discovered service: {name} at {service.host}:{service.port}")

    def remove_service(self, zc: Zeroconf, type_: str, name: str) -> None:
        """Handle service removal."""
        with self._lock:
            service = self.services.pop(name, None)
        if service and self.on_removed:
            self.on_removed(service)
        logger.info(f"Service removed: {name}")

    def update_service(self, zc: Zeroconf, type_: str, name: str) -> None:
        """Handle service update."""
        info = zc.get_service_info(type_, name)
        if info:
            service = self._info_to_service(info, name, type_)
            with self._lock:
                self.services[name] = service
            if self.on_updated:
                self.on_updated(service)

    def _info_to_service(
        self, info: ServiceInfo, name: str, type_: str
    ) -> DiscoveredService:
        """Convert ServiceInfo to DiscoveredService."""
        addresses = [
            socket.inet_ntoa(addr) for addr in info.addresses
        ] if info.addresses else []

        properties = {}
        if info.properties:
            for key, value in info.properties.items():
                if isinstance(key, bytes):
                    key = key.decode("utf-8", errors="replace")
                if isinstance(value, bytes):
                    value = value.decode("utf-8", errors="replace")
                properties[key] = value

        return DiscoveredService(
            name=name.replace(f".{type_}", ""),
            service_type=type_,
            host=info.server or "",
            port=info.port or 0,
            addresses=addresses,
            properties=properties,
        )


class ServiceDiscovery:
    """
    Service discovery manager for finding OpenHelm nodes.

    Uses mDNS/Zeroconf to discover services on the local network.
    """

    def __init__(self):
        """Initialize service discovery."""
        self._zeroconf: Optional[Zeroconf] = None
        self._browsers: List[ServiceBrowser] = []
        self._listeners: Dict[str, _ServiceListenerImpl] = {}
        self._lock = threading.Lock()

    def start(self) -> None:
        """Start the Zeroconf service."""
        if self._zeroconf is None:
            self._zeroconf = Zeroconf(ip_version=IPVersion.All)
            logger.info("Started Zeroconf service discovery")

    def stop(self) -> None:
        """Stop the Zeroconf service and all browsers."""
        for browser in self._browsers:
            browser.cancel()
        self._browsers.clear()
        self._listeners.clear()

        if self._zeroconf:
            self._zeroconf.close()
            self._zeroconf = None
            logger.info("Stopped Zeroconf service discovery")

    def browse(
        self,
        service_type: str = OPENHELM_SERVICE_TYPE,
        on_added: Optional[ServiceCallback] = None,
        on_removed: Optional[ServiceCallback] = None,
        on_updated: Optional[ServiceCallback] = None,
    ) -> None:
        """
        Start browsing for services of a given type.

        Args:
            service_type: mDNS service type to browse
            on_added: Callback when service is discovered
            on_removed: Callback when service is removed
            on_updated: Callback when service is updated
        """
        self.start()

        listener = _ServiceListenerImpl(
            on_added=on_added,
            on_removed=on_removed,
            on_updated=on_updated,
        )

        with self._lock:
            self._listeners[service_type] = listener

        browser = ServiceBrowser(self._zeroconf, service_type, listener)
        self._browsers.append(browser)
        logger.info(f"Browsing for services: {service_type}")

    def find_openhelm_nodes(
        self,
        timeout: float = 5.0,
    ) -> List[DiscoveredService]:
        """
        Find OpenHelm nodes on the network.

        Args:
            timeout: How long to search in seconds

        Returns:
            List of discovered services
        """
        return self.find_services(OPENHELM_SERVICE_TYPE, timeout)

    def find_signalk_servers(
        self,
        timeout: float = 5.0,
    ) -> List[DiscoveredService]:
        """
        Find Signal K servers on the network.

        Args:
            timeout: How long to search in seconds

        Returns:
            List of discovered Signal K servers
        """
        return self.find_services(SIGNALK_SERVICE_TYPE, timeout)

    def find_services(
        self,
        service_type: str,
        timeout: float = 5.0,
    ) -> List[DiscoveredService]:
        """
        Find services of a given type.

        Args:
            service_type: mDNS service type
            timeout: How long to search in seconds

        Returns:
            List of discovered services
        """
        self.start()

        listener = _ServiceListenerImpl()
        browser = ServiceBrowser(self._zeroconf, service_type, listener)

        time.sleep(timeout)
        browser.cancel()

        with listener._lock:
            return list(listener.services.values())

    def get_discovered_services(
        self,
        service_type: Optional[str] = None,
    ) -> List[DiscoveredService]:
        """
        Get currently discovered services.

        Args:
            service_type: Filter by service type (None for all)

        Returns:
            List of discovered services
        """
        services = []
        with self._lock:
            for svc_type, listener in self._listeners.items():
                if service_type is None or svc_type == service_type:
                    with listener._lock:
                        services.extend(listener.services.values())
        return services

    def __enter__(self) -> "ServiceDiscovery":
        """Context manager entry."""
        self.start()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Context manager exit."""
        self.stop()


class ServiceRegistration:
    """
    Register services for discovery by other nodes.

    Allows this node to be discovered by other OpenHelm nodes.
    """

    def __init__(
        self,
        config: Optional[DiscoveryConfig] = None,
        service_name: Optional[str] = None,
        service_type: str = OPENHELM_SERVICE_TYPE,
        port: int = 8080,
        properties: Optional[Dict[str, str]] = None,
    ):
        """
        Initialize service registration.

        Args:
            config: DiscoveryConfig object (overrides other parameters)
            service_name: Name for this service (auto-generated if not provided)
            service_type: mDNS service type
            port: Service port
            properties: Additional TXT record properties
        """
        if config:
            self.service_name = config.service_name or self._generate_name()
            self.service_type = config.service_type
            self.port = config.port
            self.properties = config.properties.copy() if config.properties else {}
        else:
            self.service_name = service_name or self._generate_name()
            self.service_type = service_type
            self.port = port
            self.properties = properties.copy() if properties else {}

        self._zeroconf: Optional[Zeroconf] = None
        self._service_info: Optional[ServiceInfo] = None
        self._registered = False

    def _generate_name(self) -> str:
        """Generate a unique service name."""
        import uuid
        hostname = socket.gethostname()
        return f"openhelm-{hostname}-{uuid.uuid4().hex[:6]}"

    def register(self) -> bool:
        """
        Register the service for discovery.

        Returns:
            True if registered successfully
        """
        if self._registered:
            return True

        try:
            self._zeroconf = Zeroconf(ip_version=IPVersion.All)

            # Get local IP addresses
            addresses = self._get_local_addresses()

            # Build properties
            props = {
                "version": "1.0",
                **self.properties,
            }

            self._service_info = ServiceInfo(
                type_=self.service_type,
                name=f"{self.service_name}.{self.service_type}",
                port=self.port,
                properties=props,
                server=f"{socket.gethostname()}.local.",
                addresses=addresses,
            )

            self._zeroconf.register_service(self._service_info)
            self._registered = True
            logger.info(
                f"Registered service: {self.service_name} on port {self.port}"
            )
            return True

        except Exception as e:
            logger.error(f"Failed to register service: {e}")
            return False

    def unregister(self) -> None:
        """Unregister the service."""
        if self._zeroconf and self._service_info:
            self._zeroconf.unregister_service(self._service_info)
            self._registered = False
            logger.info(f"Unregistered service: {self.service_name}")

        if self._zeroconf:
            self._zeroconf.close()
            self._zeroconf = None

    def update_properties(self, properties: Dict[str, str]) -> None:
        """
        Update service TXT record properties.

        Args:
            properties: New properties to set
        """
        self.properties.update(properties)
        if self._registered and self._zeroconf and self._service_info:
            self._service_info.properties = {
                "version": "1.0",
                **self.properties,
            }
            self._zeroconf.update_service(self._service_info)

    def _get_local_addresses(self) -> List[bytes]:
        """Get local IP addresses as bytes."""
        addresses = []
        try:
            hostname = socket.gethostname()
            for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
                addr = info[4][0]
                if not addr.startswith("127."):
                    addresses.append(socket.inet_aton(addr))
        except Exception:
            pass

        # Fallback to getting default route IP
        if not addresses:
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.connect(("8.8.8.8", 80))
                addr = s.getsockname()[0]
                s.close()
                addresses.append(socket.inet_aton(addr))
            except Exception:
                pass

        return addresses or [socket.inet_aton("127.0.0.1")]

    def __enter__(self) -> "ServiceRegistration":
        """Context manager entry."""
        self.register()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Context manager exit."""
        self.unregister()


def main() -> None:
    """CLI tool for service discovery."""
    import argparse
    import sys

    parser = argparse.ArgumentParser(description="OpenHelm Service Discovery")
    parser.add_argument(
        "--type",
        "-t",
        default=OPENHELM_SERVICE_TYPE,
        help="Service type to search for",
    )
    parser.add_argument(
        "--timeout",
        "-T",
        type=float,
        default=5.0,
        help="Search timeout in seconds",
    )
    parser.add_argument(
        "--signalk",
        "-s",
        action="store_true",
        help="Search for Signal K servers",
    )
    args = parser.parse_args()

    service_type = SIGNALK_SERVICE_TYPE if args.signalk else args.type

    print(f"Searching for {service_type} services...")

    with ServiceDiscovery() as discovery:
        services = discovery.find_services(service_type, args.timeout)

        if not services:
            print("No services found.")
            sys.exit(1)

        print(f"\nFound {len(services)} service(s):\n")
        for svc in services:
            print(f"  Name: {svc.name}")
            print(f"  Host: {svc.host}")
            print(f"  Port: {svc.port}")
            print(f"  Addresses: {', '.join(svc.addresses)}")
            print(f"  URL: {svc.url}")
            if svc.properties:
                print(f"  Properties:")
                for key, value in svc.properties.items():
                    print(f"    {key}: {value}")
            print()


if __name__ == "__main__":
    main()
