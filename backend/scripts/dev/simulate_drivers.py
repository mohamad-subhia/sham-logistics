"""
Driver simulation script for testing real-time tracking.

Simulates multiple drivers moving along routes and sending GPS updates via WebSocket.

Usage:
    python scripts/simulate_drivers.py --token <jwt_token> --shipments 5 --interval 2.0
"""

import asyncio
import json
import argparse
import sys
from datetime import datetime, timezone
from uuid import uuid4
import random
import math

import websockets

from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.models.shipment import ShipmentStatus


class DriverSimulator:
    """Simulates a driver movement along a route."""

    def __init__(
        self,
        driver_id: str,
        shipment_id: str,
        origin: tuple,
        destination: tuple,
        interval: float = 3.0,
        num_points: int = 20,
    ):
        self.driver_id = driver_id
        self.shipment_id = shipment_id
        self.origin = origin
        self.destination = destination
        self.interval = interval
        self.num_points = num_points
        self.is_running = False
        self.current_index = 0
        self.waypoints = self._interpolate_route()

    def _interpolate_route(self) -> list:
        """Generate waypoints along the route."""
        points = []
        lat_start, lng_start = self.origin
        lat_end, lng_end = self.destination

        for i in range(self.num_points):
            t = i / (self.num_points - 1) if self.num_points > 1 else 0

            lat = lat_start + (lat_end - lat_start) * t
            lng = lng_start + (lng_end - lng_start) * t

            noise_lat = random.uniform(-0.002, 0.002)
            noise_lng = random.uniform(-0.002, 0.002)

            points.append((lat + noise_lat, lng + noise_lng))

        return points

    def _calculate_heading(self, from_point: tuple, to_point: tuple) -> float:
        """Calculate bearing between two points."""
        lat1, lng1 = from_point
        lat2, lng2 = to_point

        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        delta_lng = math.radians(lng2 - lng1)

        x = math.sin(delta_lng) * math.cos(lat2_rad)
        y = math.cos(lat1_rad) * math.sin(lat2_rad) - math.sin(lat1_rad) * math.cos(
            lat2_rad
        ) * math.cos(delta_lng)

        bearing = math.atan2(x, y)
        bearing_degrees = (math.degrees(bearing) + 360) % 360

        return bearing_degrees

    async def run(self, websocket):
        """Run the simulation."""
        self.is_running = True
        print(
            f"[Driver {self.driver_id}] Starting simulation for shipment {self.shipment_id}"
        )

        try:
            while self.is_running and self.current_index < len(self.waypoints):
                point = self.waypoints[self.current_index]
                lat, lng = point

                status = (
                    ShipmentStatus.DELIVERED
                    if self.current_index == len(self.waypoints) - 1
                    else ShipmentStatus.IN_TRANSIT
                )

                speed = random.uniform(45, 85)
                prev_point = (
                    self.waypoints[self.current_index - 1]
                    if self.current_index > 0
                    else self.origin
                )
                heading = self._calculate_heading(prev_point, point)

                update = {
                    "type": "location_update",
                    "payload": {
                        "shipment_id": self.shipment_id,
                        "latitude": lat,
                        "longitude": lng,
                        "status": status.value,
                        "speed": round(speed, 1),
                        "heading": round(heading, 1),
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "driver_id": self.driver_id,
                    },
                }

                try:
                    await websocket.send(json.dumps(update))
                    print(
                        f"[Driver {self.driver_id}] "
                        f"Location update sent: ({lat:.4f}, {lng:.4f}) "
                        f"Speed: {speed:.1f} km/h"
                    )

                    if status == ShipmentStatus.DELIVERED:
                        print(
                            f"[Driver {self.driver_id}] Delivery completed!"
                        )

                except Exception as e:
                    print(f"[Driver {self.driver_id}] Error sending update: {e}")
                    break

                self.current_index += 1
                await asyncio.sleep(self.interval)

        finally:
            self.is_running = False
            print(f"[Driver {self.driver_id}] Simulation completed")

    def stop(self):
        """Stop the simulation."""
        self.is_running = False


class SimulationManager:
    """Manages multiple driver simulations."""

    def __init__(self, token: str, num_shipments: int = 5, interval: float = 3.0):
        self.token = token
        self.num_shipments = num_shipments
        self.interval = interval
        self.simulators = []

    async def connect_and_simulate(self):
        """Connect to WebSocket and run simulations."""
        locations = [
            ("New York", 40.7128, -74.0060),
            ("Los Angeles", 34.0522, -118.2437),
            ("Chicago", 41.8781, -87.6298),
            ("Houston", 29.7604, -95.3698),
            ("Phoenix", 33.4484, -112.0742),
            ("Miami", 25.7617, -80.1918),
            ("Seattle", 47.6062, -122.3321),
            ("Boston", 42.3601, -71.0589),
            ("Denver", 39.7392, -104.9903),
            ("San Francisco", 37.7749, -122.4194),
        ]

        try:
            uri = f"ws://localhost:8000/ws?token={self.token}"
            print(f"Connecting to WebSocket: {uri}")

            async with websockets.connect(uri) as websocket:
                print("Connected to WebSocket")

                connection_msg = await websocket.recv()
                print(f"Connection message: {connection_msg}")

                for i in range(self.num_shipments):
                    shipment_id = str(uuid4())
                    driver_id = f"driver_{i+1}"

                    origin = locations[i % len(locations)]
                    dest = locations[(i + 1) % len(locations)]

                    simulator = DriverSimulator(
                        driver_id=driver_id,
                        shipment_id=shipment_id,
                        origin=(origin[1], origin[2]),
                        destination=(dest[1], dest[2]),
                        interval=self.interval,
                        num_points=15,
                    )

                    self.simulators.append(simulator)

                    asyncio.create_task(simulator.run(websocket))

                print(f"Started {len(self.simulators)} driver simulations")

                try:
                    while True:
                        msg = await websocket.recv()
                        print(f"Server message: {msg}")
                except Exception:
                    pass

        except Exception as e:
            print(f"Connection error: {e}")
            import traceback

            traceback.print_exc()

    def stop_all(self):
        """Stop all simulations."""
        for simulator in self.simulators:
            simulator.stop()
        print("All simulations stopped")


async def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Simulate driver movements and send location updates"
    )
    parser.add_argument(
        "--token",
        required=True,
        help="JWT authentication token",
    )
    parser.add_argument(
        "--shipments",
        type=int,
        default=5,
        help="Number of shipments to simulate (default: 5)",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=3.0,
        help="Seconds between location updates (default: 3.0)",
    )
    parser.add_argument(
        "--host",
        default="localhost",
        help="WebSocket server host (default: localhost)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="WebSocket server port (default: 8000)",
    )

    args = parser.parse_args()

    manager = SimulationManager(
        token=args.token,
        num_shipments=args.shipments,
        interval=args.interval,
    )

    try:
        await manager.connect_and_simulate()
    except KeyboardInterrupt:
        print("\nShutting down...")
        manager.stop_all()


if __name__ == "__main__":
    print("Sham Logistics - Driver Simulator")
    print("=" * 50)
    print()
    print("Usage example:")
    print(
        "  python scripts/simulate_drivers.py --token <JWT_TOKEN> --shipments 5"
    )
    print()

    if len(sys.argv) > 1:
        asyncio.run(main())
    else:
        print("Please provide a JWT token via --token argument")
        sys.exit(1)
