#!/usr/bin/env python3
"""
Example: Read data from Signal K server.

This example demonstrates how to:
- Connect to a Signal K server
- Read navigation data via REST API
- Stream live updates via WebSocket
- Use the OpenHelm Signal K client
"""

import argparse
import asyncio
import logging
import signal
import sys
import time

from openhelm import SignalKClient, load_config
from openhelm.signalk import SignalKPaths

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Global flag for graceful shutdown
running = True


def signal_handler(signum, frame):
    """Handle shutdown signals."""
    global running
    logger.info("Shutdown requested...")
    running = False


def on_position_update(path: str, value: dict, timestamp: float):
    """Callback for position updates."""
    if value:
        lat = value.get("latitude", 0)
        lon = value.get("longitude", 0)
        logger.info(f"Position: {lat:.6f}, {lon:.6f}")


def on_speed_update(path: str, value: float, timestamp: float):
    """Callback for speed updates."""
    if value is not None:
        # Convert m/s to knots
        knots = value * 1.94384
        logger.info(f"Speed: {knots:.1f} knots")


def on_depth_update(path: str, value: float, timestamp: float):
    """Callback for depth updates."""
    if value is not None:
        logger.info(f"Depth: {value:.1f} m")


def demo_rest_api(client: SignalKClient):
    """Demonstrate REST API usage."""
    print("\n=== Signal K REST API Demo ===\n")

    # Get position
    position = client.get_position()
    if position:
        print(f"Position: {position['latitude']:.6f}, {position['longitude']:.6f}")
    else:
        print("Position: Not available")

    # Get navigation data
    nav = client.get_navigation()
    print("\nNavigation Data:")
    for key, value in nav.items():
        if value and value.value is not None:
            if isinstance(value.value, dict):
                print(f"  {key}: {value.value}")
            elif isinstance(value.value, float):
                print(f"  {key}: {value.value:.2f}")
            else:
                print(f"  {key}: {value.value}")

    # Get specific values
    print("\nSpecific Values:")

    # Heading
    heading = client.get_value(SignalKPaths.HEADING_TRUE)
    if heading and heading.value is not None:
        import math
        degrees = math.degrees(heading.value)
        print(f"  Heading: {degrees:.1f} degrees")

    # Wind
    wind_speed = client.get_value(SignalKPaths.WIND_SPEED_APPARENT)
    wind_angle = client.get_value(SignalKPaths.WIND_ANGLE_APPARENT)
    if wind_speed and wind_speed.value is not None:
        knots = wind_speed.value * 1.94384
        print(f"  Wind Speed: {knots:.1f} knots")
    if wind_angle and wind_angle.value is not None:
        import math
        degrees = math.degrees(wind_angle.value)
        print(f"  Wind Angle: {degrees:.1f} degrees")

    # Water temperature
    water_temp = client.get_value(SignalKPaths.WATER_TEMPERATURE)
    if water_temp and water_temp.value is not None:
        celsius = water_temp.value - 273.15  # Convert Kelvin to Celsius
        print(f"  Water Temp: {celsius:.1f} C")

    # Battery (example)
    battery = client.get_value(SignalKPaths.battery_voltage("house"))
    if battery and battery.value is not None:
        print(f"  House Battery: {battery.value:.2f} V")


def demo_websocket_streaming(client: SignalKClient, duration: int = 30):
    """Demonstrate WebSocket streaming."""
    print(f"\n=== Signal K WebSocket Demo (running for {duration}s) ===\n")

    # Subscribe to updates
    client.subscribe(SignalKPaths.POSITION, on_position_update)
    client.subscribe(SignalKPaths.SPEED_OVER_GROUND, on_speed_update)
    client.subscribe(SignalKPaths.DEPTH, on_depth_update)

    # Start streaming
    client.start_streaming()

    # Wait for duration or until interrupted
    start_time = time.time()
    while running and (time.time() - start_time) < duration:
        time.sleep(1)

    # Stop streaming
    client.stop_streaming()


async def demo_async_streaming(client: SignalKClient, duration: int = 30):
    """Demonstrate async WebSocket streaming."""
    print(f"\n=== Async Signal K Streaming Demo (running for {duration}s) ===\n")

    paths = [
        SignalKPaths.POSITION,
        SignalKPaths.SPEED_OVER_GROUND,
        SignalKPaths.HEADING_TRUE,
        SignalKPaths.DEPTH,
    ]

    start_time = time.time()

    try:
        async for value in client.stream_async(paths):
            if (time.time() - start_time) > duration:
                break

            # Format the value based on path
            if value.path == SignalKPaths.POSITION and value.value:
                lat = value.value.get("latitude", 0)
                lon = value.value.get("longitude", 0)
                print(f"[{value.path}] {lat:.6f}, {lon:.6f}")

            elif value.path == SignalKPaths.SPEED_OVER_GROUND and value.value:
                knots = value.value * 1.94384
                print(f"[{value.path}] {knots:.1f} knots")

            elif value.path == SignalKPaths.HEADING_TRUE and value.value:
                import math
                degrees = math.degrees(value.value)
                print(f"[{value.path}] {degrees:.1f} degrees")

            elif value.path == SignalKPaths.DEPTH and value.value:
                print(f"[{value.path}] {value.value:.1f} m")

    except asyncio.CancelledError:
        pass


def main():
    parser = argparse.ArgumentParser(
        description="Read data from Signal K server"
    )
    parser.add_argument(
        "--config",
        "-c",
        help="Path to config file",
    )
    parser.add_argument(
        "--host",
        "-H",
        default="localhost",
        help="Signal K server host",
    )
    parser.add_argument(
        "--port",
        "-p",
        type=int,
        default=3000,
        help="Signal K server port",
    )
    parser.add_argument(
        "--token",
        "-t",
        help="Authentication token",
    )
    parser.add_argument(
        "--stream",
        "-s",
        action="store_true",
        help="Demo WebSocket streaming",
    )
    parser.add_argument(
        "--async-stream",
        "-a",
        action="store_true",
        help="Demo async WebSocket streaming",
    )
    parser.add_argument(
        "--duration",
        "-d",
        type=int,
        default=30,
        help="Streaming duration in seconds",
    )
    args = parser.parse_args()

    # Set up signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # Create client
    if args.config:
        config = load_config(args.config)
        client = SignalKClient(config.signalk)
    else:
        client = SignalKClient(
            host=args.host,
            port=args.port,
            token=args.token,
        )

    print(f"Connecting to Signal K server at {client.base_url}")

    # Check connection by getting self data
    self_data = client.get_self()
    if self_data:
        print("Connected successfully!")
        mmsi = self_data.get("mmsi", "N/A")
        name = self_data.get("name", "N/A")
        print(f"Vessel: {name} (MMSI: {mmsi})")
    else:
        print("Warning: Could not retrieve vessel data (server may be empty)")

    # Run demos
    if args.async_stream:
        asyncio.run(demo_async_streaming(client, args.duration))
    elif args.stream:
        demo_websocket_streaming(client, args.duration)
    else:
        demo_rest_api(client)

    print("\nDone!")


if __name__ == "__main__":
    main()
