"""
Watchdog management for OpenHelm.

Provides:
- Hardware watchdog control
- Service health checks
"""

import logging
import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from openhelm.config import WatchdogConfig

logger = logging.getLogger(__name__)


@dataclass
class HealthStatus:
    """Health status of a service."""
    name: str
    healthy: bool
    last_check: float
    last_healthy: float
    message: str = ""
    check_count: int = 0
    fail_count: int = 0


HealthCheckFunc = Callable[[], bool]


class HardwareWatchdog:
    """
    Hardware watchdog controller.

    Controls the Linux hardware watchdog device to ensure system recovery
    from hangs. The watchdog must be periodically pinged or the system
    will reboot.
    """

    def __init__(
        self,
        config: Optional[WatchdogConfig] = None,
        device: str = "/dev/watchdog",
        timeout: int = 60,
        ping_interval: int = 30,
    ):
        """
        Initialize hardware watchdog.

        Args:
            config: WatchdogConfig object
            device: Path to watchdog device
            timeout: Watchdog timeout in seconds
            ping_interval: How often to ping in seconds
        """
        if config:
            self.enabled = config.enabled
            self.device = config.device
            self.timeout = config.timeout
            self.ping_interval = config.ping_interval
        else:
            self.enabled = True
            self.device = device
            self.timeout = timeout
            self.ping_interval = ping_interval

        self._fd: Optional[int] = None
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._last_ping = 0.0

    def start(self) -> bool:
        """
        Start the watchdog.

        Returns:
            True if started successfully
        """
        if not self.enabled:
            logger.info("Watchdog disabled in configuration")
            return True

        if self._running:
            return True

        if not Path(self.device).exists():
            logger.error(f"Watchdog device not found: {self.device}")
            return False

        try:
            # Open watchdog device
            self._fd = os.open(self.device, os.O_WRONLY)

            # Set timeout via ioctl if supported
            # WDIOC_SETTIMEOUT = 0xC0045706
            # Note: This requires root privileges

            self._running = True
            self._thread = threading.Thread(target=self._ping_loop, daemon=True)
            self._thread.start()

            logger.info(f"Hardware watchdog started: {self.device}")
            return True

        except PermissionError:
            logger.error(f"Permission denied for watchdog device: {self.device}")
            return False
        except Exception as e:
            logger.error(f"Failed to start watchdog: {e}")
            return False

    def stop(self, disable: bool = True) -> None:
        """
        Stop the watchdog.

        Args:
            disable: Send magic close character to disable watchdog
        """
        self._running = False

        if self._thread:
            self._thread.join(timeout=5.0)
            self._thread = None

        if self._fd is not None:
            try:
                if disable:
                    # Write magic close character 'V' to disable watchdog
                    os.write(self._fd, b"V")
                    logger.info("Watchdog disabled with magic close")
                os.close(self._fd)
            except Exception as e:
                logger.error(f"Error closing watchdog: {e}")
            finally:
                self._fd = None

    def ping(self) -> bool:
        """
        Ping the watchdog to prevent reboot.

        Returns:
            True if successful
        """
        if self._fd is None:
            return False

        try:
            # Write any character to ping
            os.write(self._fd, b"\x00")
            self._last_ping = time.time()
            return True
        except Exception as e:
            logger.error(f"Failed to ping watchdog: {e}")
            return False

    def _ping_loop(self) -> None:
        """Background thread for periodic pings."""
        while self._running:
            self.ping()
            time.sleep(self.ping_interval)

    @property
    def is_running(self) -> bool:
        """Check if watchdog is running."""
        return self._running

    @property
    def last_ping_time(self) -> float:
        """Get timestamp of last ping."""
        return self._last_ping

    def __enter__(self) -> "HardwareWatchdog":
        """Context manager entry."""
        self.start()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Context manager exit."""
        self.stop()


class ServiceHealthCheck:
    """
    Service health monitoring system.

    Monitors the health of various services and can trigger actions
    when services become unhealthy.
    """

    def __init__(
        self,
        check_interval: float = 10.0,
        unhealthy_threshold: int = 3,
    ):
        """
        Initialize health check manager.

        Args:
            check_interval: How often to run checks in seconds
            unhealthy_threshold: Number of failed checks before marking unhealthy
        """
        self.check_interval = check_interval
        self.unhealthy_threshold = unhealthy_threshold

        self._checks: Dict[str, HealthCheckFunc] = {}
        self._status: Dict[str, HealthStatus] = {}
        self._callbacks: List[Callable[[str, bool], None]] = []
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

    def register_check(
        self,
        name: str,
        check_func: HealthCheckFunc,
    ) -> None:
        """
        Register a health check.

        Args:
            name: Name of the service/check
            check_func: Function that returns True if healthy
        """
        with self._lock:
            self._checks[name] = check_func
            self._status[name] = HealthStatus(
                name=name,
                healthy=True,
                last_check=0.0,
                last_healthy=time.time(),
            )
        logger.info(f"Registered health check: {name}")

    def unregister_check(self, name: str) -> None:
        """Remove a health check."""
        with self._lock:
            self._checks.pop(name, None)
            self._status.pop(name, None)

    def add_callback(
        self,
        callback: Callable[[str, bool], None],
    ) -> None:
        """
        Add callback for health status changes.

        Args:
            callback: Function called with (service_name, is_healthy)
        """
        self._callbacks.append(callback)

    def start(self) -> None:
        """Start health check monitoring."""
        if self._running:
            return

        self._running = True
        self._thread = threading.Thread(target=self._check_loop, daemon=True)
        self._thread.start()
        logger.info("Health check monitoring started")

    def stop(self) -> None:
        """Stop health check monitoring."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5.0)
            self._thread = None

    def check_now(self, name: Optional[str] = None) -> Dict[str, HealthStatus]:
        """
        Run health checks immediately.

        Args:
            name: Specific check to run (None for all)

        Returns:
            Dict of health statuses
        """
        with self._lock:
            checks_to_run = (
                {name: self._checks[name]}
                if name and name in self._checks
                else self._checks.copy()
            )

        results = {}
        for check_name, check_func in checks_to_run.items():
            status = self._run_check(check_name, check_func)
            results[check_name] = status

        return results

    def _check_loop(self) -> None:
        """Background thread for periodic health checks."""
        while self._running:
            with self._lock:
                checks = self._checks.copy()

            for name, check_func in checks.items():
                if not self._running:
                    break
                self._run_check(name, check_func)

            time.sleep(self.check_interval)

    def _run_check(
        self,
        name: str,
        check_func: HealthCheckFunc,
    ) -> HealthStatus:
        """Run a single health check."""
        now = time.time()
        healthy = False
        message = ""

        try:
            healthy = check_func()
        except Exception as e:
            message = str(e)
            logger.error(f"Health check '{name}' raised exception: {e}")

        with self._lock:
            status = self._status.get(name)
            if not status:
                status = HealthStatus(
                    name=name,
                    healthy=healthy,
                    last_check=now,
                    last_healthy=now if healthy else 0.0,
                )
                self._status[name] = status
            else:
                was_healthy = status.healthy
                status.last_check = now
                status.check_count += 1
                status.message = message

                if healthy:
                    status.last_healthy = now
                    status.fail_count = 0
                    status.healthy = True
                else:
                    status.fail_count += 1
                    if status.fail_count >= self.unhealthy_threshold:
                        status.healthy = False

                # Notify callbacks on state change
                if was_healthy != status.healthy:
                    self._notify_callbacks(name, status.healthy)

            return status

    def _notify_callbacks(self, name: str, healthy: bool) -> None:
        """Notify registered callbacks of health change."""
        state_str = "healthy" if healthy else "unhealthy"
        logger.warning(f"Service '{name}' is now {state_str}")

        for callback in self._callbacks:
            try:
                callback(name, healthy)
            except Exception as e:
                logger.error(f"Error in health callback: {e}")

    def get_status(self, name: str) -> Optional[HealthStatus]:
        """Get status of a specific service."""
        with self._lock:
            return self._status.get(name)

    def get_all_status(self) -> Dict[str, HealthStatus]:
        """Get status of all services."""
        with self._lock:
            return self._status.copy()

    def is_healthy(self, name: Optional[str] = None) -> bool:
        """
        Check if service(s) are healthy.

        Args:
            name: Specific service (None to check all)

        Returns:
            True if healthy
        """
        with self._lock:
            if name:
                status = self._status.get(name)
                return status.healthy if status else False
            else:
                return all(s.healthy for s in self._status.values())

    def __enter__(self) -> "ServiceHealthCheck":
        """Context manager entry."""
        self.start()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Context manager exit."""
        self.stop()


# Common health check functions
def create_http_check(
    url: str,
    timeout: float = 5.0,
    expected_status: int = 200,
) -> HealthCheckFunc:
    """
    Create an HTTP health check function.

    Args:
        url: URL to check
        timeout: Request timeout
        expected_status: Expected HTTP status code

    Returns:
        Health check function
    """
    import httpx

    def check() -> bool:
        try:
            response = httpx.get(url, timeout=timeout)
            return response.status_code == expected_status
        except Exception:
            return False

    return check


def create_tcp_check(
    host: str,
    port: int,
    timeout: float = 5.0,
) -> HealthCheckFunc:
    """
    Create a TCP connectivity check function.

    Args:
        host: Host to connect to
        port: Port to connect to
        timeout: Connection timeout

    Returns:
        Health check function
    """
    import socket

    def check() -> bool:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(timeout)
            result = sock.connect_ex((host, port))
            sock.close()
            return result == 0
        except Exception:
            return False

    return check


def create_process_check(process_name: str) -> HealthCheckFunc:
    """
    Create a process existence check function.

    Args:
        process_name: Name of process to check

    Returns:
        Health check function
    """
    def check() -> bool:
        import subprocess
        try:
            result = subprocess.run(
                ["pgrep", "-f", process_name],
                capture_output=True,
                timeout=5.0,
            )
            return result.returncode == 0
        except Exception:
            return False

    return check


def create_file_check(
    file_path: str,
    max_age: Optional[float] = None,
) -> HealthCheckFunc:
    """
    Create a file existence/freshness check.

    Args:
        file_path: Path to file
        max_age: Maximum age in seconds (None for existence only)

    Returns:
        Health check function
    """
    def check() -> bool:
        path = Path(file_path)
        if not path.exists():
            return False
        if max_age is not None:
            age = time.time() - path.stat().st_mtime
            return age <= max_age
        return True

    return check
