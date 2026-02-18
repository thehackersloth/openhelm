#!/usr/bin/env python3
"""
Example: Publish sensor data to MQTT.

This example demonstrates how to:
- Read temperature sensors (1-Wire)
- Publish sensor data to MQTT broker
- Use the OpenHelm library for sensor monitoring
"""

import argparse
import logging
import signal
import sys
import time

from openhelm import (
    Config,
    load_config,
    MQTTClient,
    OneWireTemperature,
    PowerMonitor,
)
from openhelm.sensors import SensorManager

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


def main():
    global running

    parser = argparse.ArgumentParser(
        description="Publish sensor data to MQTT"
    )
    parser.add_argument(
        "--config",
        "-c",
        help="Path to config file",
    )
    parser.add_argument(
        "--broker",
        "-b",
        default="localhost",
        help="MQTT broker host",
    )
    parser.add_argument(
        "--port",
        "-p",
        type=int,
        default=1883,
        help="MQTT broker port",
    )
    parser.add_argument(
        "--node-id",
        "-n",
        default="sensor-node-1",
        help="Node identifier",
    )
    parser.add_argument(
        "--interval",
        "-i",
        type=float,
        default=5.0,
        help="Publish interval in seconds",
    )
    parser.add_argument(
        "--power",
        action="store_true",
        help="Also read power monitor (INA3221)",
    )
    args = parser.parse_args()

    # Set up signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # Load configuration
    if args.config:
        config = load_config(args.config)
    else:
        config = Config()
        config.mqtt.host = args.broker
        config.mqtt.port = args.port

    node_id = args.node_id

    # Create sensor manager and discover sensors
    sensor_manager = SensorManager()

    # Discover 1-Wire temperature sensors
    temp_sensors = sensor_manager.discover_1wire()
    if temp_sensors:
        logger.info(f"Discovered {len(temp_sensors)} temperature sensor(s)")
    else:
        logger.warning("No 1-Wire temperature sensors found")

    # Initialize power monitor if requested
    power_monitor = None
    if args.power:
        power_monitor = PowerMonitor(config.power)
        if power_monitor.initialize():
            logger.info("Power monitor initialized")
        else:
            logger.warning("Failed to initialize power monitor")
            power_monitor = None

    # Connect to MQTT broker
    mqtt = MQTTClient(config.mqtt)

    if not mqtt.connect():
        logger.error("Failed to connect to MQTT broker")
        sys.exit(1)

    logger.info(f"Connected to MQTT broker at {config.mqtt.host}:{config.mqtt.port}")

    # Publish initial status
    mqtt.publish_status(node_id, "online", sensors=len(temp_sensors))

    try:
        while running:
            # Read and publish all sensor values
            readings = sensor_manager.read_all()

            for sensor_id, reading in readings.items():
                mqtt.publish_sensor(
                    node_id=node_id,
                    sensor_type=reading.sensor_type,
                    sensor_id=sensor_id,
                    value=reading.value,
                    unit=reading.unit,
                )
                logger.info(
                    f"Published: {sensor_id} = {reading.value:.2f} {reading.unit}"
                )

            # Read and publish power data
            if power_monitor:
                power_readings = power_monitor.read_all_channels()
                for channel, reading in power_readings.items():
                    # Publish voltage
                    mqtt.publish(
                        mqtt.topics.power(node_id, f"ch{channel}_voltage"),
                        {
                            "value": reading.voltage,
                            "unit": "V",
                            "channel": reading.channel_name,
                            "timestamp": reading.timestamp,
                        },
                    )
                    # Publish current
                    mqtt.publish(
                        mqtt.topics.power(node_id, f"ch{channel}_current"),
                        {
                            "value": reading.current,
                            "unit": "A",
                            "channel": reading.channel_name,
                            "timestamp": reading.timestamp,
                        },
                    )
                    # Publish power
                    mqtt.publish(
                        mqtt.topics.power(node_id, f"ch{channel}_power"),
                        {
                            "value": reading.power,
                            "unit": "W",
                            "channel": reading.channel_name,
                            "timestamp": reading.timestamp,
                        },
                    )
                    logger.info(
                        f"Published power: {reading.channel_name} = "
                        f"{reading.voltage:.2f}V, {reading.current:.3f}A, "
                        f"{reading.power:.2f}W"
                    )

            # Wait for next interval
            time.sleep(args.interval)

    except Exception as e:
        logger.error(f"Error in main loop: {e}")
        raise

    finally:
        # Clean shutdown
        mqtt.publish_status(node_id, "offline")
        mqtt.disconnect()
        if power_monitor:
            power_monitor.close()
        logger.info("Shutdown complete")


if __name__ == "__main__":
    main()
