"""AI Logistics Prediction Engine for delay and risk assessment."""

import numpy as np
import logging
from datetime import datetime, timezone
from typing import Dict, Tuple, List, Optional

logger = logging.getLogger(__name__)


class AILogisticsEngine:
    """
    AI-powered logistics prediction engine.
    Uses weighted scoring model that can be replaced with ML model later.
    Produces probabilistic predictions for delivery delays and risk factors.
    """

    WEIGHTS = {
        "distance": 0.25,
        "traffic": 0.30,
        "warehouse_load": 0.15,
        "time_of_day": 0.15,
        "weather": 0.10,
        "historical": 0.05,
    }

    DELAY_THRESHOLDS = {
        "low": 0.25,
        "medium": 0.60,
        "high": 1.0,
    }

    RISK_THRESHOLDS = {
        "low": 0.33,
        "medium": 0.66,
        "high": 1.0,
    }

    BASE_SPEED_KMH = 60

    def predict_delay(
        self,
        distance_km: float,
        traffic_level: float,
        warehouse_load: float,
        time_of_day: int,
        weather_score: float = 0.5,
        historical_factor: float = 0.0,
    ) -> Dict:
        """
        Predict delivery delay probability and characteristics.

        Args:
            distance_km: Distance to destination (0-2000)
            traffic_level: Traffic level (0=clear, 1=gridlock)
            warehouse_load: Warehouse occupancy (0=empty, 1=overcapacity)
            time_of_day: Hour of day (0-23)
            weather_score: Weather impact (0=clear, 1=severe)
            historical_factor: Historical delay factor (-1 to 1)

        Returns:
            Dict with:
                - delay_probability: float 0-1
                - eta_hours: float estimated hours
                - risk_level: "low" | "medium" | "high"
                - factors: list of impact factors
                - confidence: float 0-1
                - score_breakdown: dict of weighted components
        """
        try:
            distance_normalized = min(distance_km / 2000.0, 1.0)
            traffic_normalized = min(max(traffic_level, 0), 1.0)
            warehouse_normalized = min(max(warehouse_load, 0), 1.0)
            weather_normalized = min(max(weather_score, 0), 1.0)
            historical_normalized = min(max(historical_factor, -1.0), 1.0)

            time_of_day_factor = self._calculate_time_of_day_factor(time_of_day)

            component_scores = {
                "distance": distance_normalized * self.WEIGHTS["distance"],
                "traffic": traffic_normalized * self.WEIGHTS["traffic"],
                "warehouse_load": warehouse_normalized
                * self.WEIGHTS["warehouse_load"],
                "time_of_day": time_of_day_factor * self.WEIGHTS["time_of_day"],
                "weather": weather_normalized * self.WEIGHTS["weather"],
                "historical": (
                    (historical_normalized + 1) / 2
                ) * self.WEIGHTS["historical"],
            }

            delay_probability = sum(component_scores.values())

            noise = np.random.normal(0, 0.05)
            delay_probability = min(max(delay_probability + noise, 0), 1.0)

            eta_hours = self._calculate_eta(distance_km, traffic_normalized)

            delay_hours = eta_hours * (delay_probability * 0.5)

            risk_level = self._determine_risk_level(delay_probability)

            factors = self._extract_risk_factors(
                distance_km,
                traffic_level,
                warehouse_load,
                time_of_day,
                weather_score,
            )

            confidence = self._calculate_confidence(
                distance_km, traffic_level, warehouse_load
            )

            return {
                "delay_probability": round(delay_probability, 4),
                "eta_hours": round(eta_hours, 2),
                "delay_hours": round(delay_hours, 2),
                "risk_level": risk_level,
                "factors": factors,
                "confidence": round(confidence, 3),
                "score_breakdown": {
                    k: round(v, 4) for k, v in component_scores.items()
                },
                "calculation_timestamp": datetime.now(timezone.utc).isoformat(),
            }

        except Exception as e:
            logger.error(f"Error in predict_delay: {str(e)}")
            return {
                "delay_probability": 0.5,
                "eta_hours": 24.0,
                "delay_hours": 0.0,
                "risk_level": "medium",
                "factors": [
                    {
                        "name": "calculation_error",
                        "impact": 0.5,
                        "description": "Prediction calculation encountered error, using default estimate",
                    }
                ],
                "confidence": 0.0,
                "score_breakdown": {},
            }

    def calculate_eta(
        self,
        distance_km: float,
        traffic_level: float,
        current_speed_kmh: Optional[float] = None,
        weather_score: float = 0.5,
    ) -> float:
        """
        Calculate estimated time of arrival in hours.

        Args:
            distance_km: Distance remaining
            traffic_level: Traffic level (0-1)
            current_speed_kmh: Current speed (overrides default)
            weather_score: Weather impact (0-1)

        Returns:
            ETA in hours
        """
        try:
            speed = current_speed_kmh or self.BASE_SPEED_KMH

            traffic_multiplier = 1.0 + (traffic_level * 0.5)
            weather_multiplier = 1.0 + (weather_score * 0.3)

            adjusted_speed = speed / (traffic_multiplier * weather_multiplier)

            eta_hours = distance_km / max(adjusted_speed, 1.0)

            return max(eta_hours, 0.1)

        except Exception as e:
            logger.error(f"Error calculating ETA: {str(e)}")
            return distance_km / self.BASE_SPEED_KMH

    def assess_route_risk(
        self,
        origin: Tuple[float, float],
        destination: Tuple[float, float],
        waypoints: Optional[List[Tuple[float, float]]] = None,
        current_weather: Optional[Dict] = None,
    ) -> Dict:
        """
        Assess overall route risk based on geography and conditions.

        Args:
            origin: (lat, lng) tuple
            destination: (lat, lng) tuple
            waypoints: Optional list of (lat, lng) waypoints
            current_weather: Optional weather data dict

        Returns:
            Risk assessment dict
        """
        try:
            distance = self._calculate_distance_haversine(origin, destination)

            route_complexity = 0.3
            if waypoints and len(waypoints) > 0:
                route_complexity = min(0.2 + (len(waypoints) * 0.1), 0.8)

            weather_risk = 0.0
            if current_weather:
                weather_risk = self._assess_weather_risk(current_weather)

            geographic_risk = self._assess_geographic_risk(origin, destination)

            total_risk_score = (
                (route_complexity * 0.3)
                + (weather_risk * 0.4)
                + (geographic_risk * 0.3)
            )

            risk_level = self._determine_risk_level(total_risk_score)

            risk_factors = []
            if weather_risk > 0.3:
                risk_factors.append(
                    {
                        "name": "weather",
                        "impact": weather_risk,
                        "description": "Adverse weather conditions detected on route",
                    }
                )
            if route_complexity > 0.5:
                risk_factors.append(
                    {
                        "name": "route_complexity",
                        "impact": route_complexity,
                        "description": "Complex route with multiple waypoints",
                    }
                )
            if geographic_risk > 0.4:
                risk_factors.append(
                    {
                        "name": "geographic_risk",
                        "impact": geographic_risk,
                        "description": "Route passes through challenging terrain or regions",
                    }
                )

            return {
                "route_risk_score": round(total_risk_score, 4),
                "risk_level": risk_level,
                "distance_km": round(distance, 2),
                "route_complexity": round(route_complexity, 4),
                "weather_risk": round(weather_risk, 4),
                "geographic_risk": round(geographic_risk, 4),
                "risk_factors": risk_factors,
                "waypoint_count": len(waypoints) if waypoints else 0,
            }

        except Exception as e:
            logger.error(f"Error assessing route risk: {str(e)}")
            return {
                "route_risk_score": 0.5,
                "risk_level": "medium",
                "distance_km": 0.0,
                "route_complexity": 0.5,
                "weather_risk": 0.0,
                "geographic_risk": 0.0,
                "risk_factors": [],
                "waypoint_count": 0,
            }

    def get_optimization_suggestions(self, shipments: List[Dict]) -> List[Dict]:
        """
        Suggest optimizations for a batch of shipments.

        Args:
            shipments: List of shipment dicts with location/time data

        Returns:
            List of optimization suggestions
        """
        if not shipments or len(shipments) == 0:
            return []

        try:
            suggestions = []

            if len(shipments) >= 3:
                clustering_benefit = self._analyze_clustering(shipments)
                if clustering_benefit["savings_km"] > 10:
                    suggestions.append(
                        {
                            "type": "route_clustering",
                            "priority": "high"
                            if clustering_benefit["savings_km"] > 50
                            else "medium",
                            "description": f"Group {clustering_benefit['shipment_count']} "
                            f"nearby shipments to save ~{clustering_benefit['savings_km']}km",
                            "estimated_savings": clustering_benefit,
                        }
                    )

            urgent_count = sum(1 for s in shipments if s.get("is_urgent"))
            if urgent_count > 0:
                suggestions.append(
                    {
                        "type": "urgent_priority",
                        "priority": "high" if urgent_count >= 3 else "medium",
                        "description": f"Prioritize {urgent_count} urgent shipments "
                        "to improve on-time delivery rate",
                        "affected_shipments": urgent_count,
                    }
                )

            peak_hour_shipments = self._identify_peak_hour_shipments(shipments)
            if peak_hour_shipments > 0:
                suggestions.append(
                    {
                        "type": "load_balancing",
                        "priority": "medium",
                        "description": f"Redistribute {peak_hour_shipments} shipments "
                        "outside peak hours to reduce congestion",
                        "affected_shipments": peak_hour_shipments,
                    }
                )

            return suggestions

        except Exception as e:
            logger.error(f"Error getting optimization suggestions: {str(e)}")
            return []

    def _calculate_time_of_day_factor(self, hour: int) -> float:
        """Calculate delay factor based on time of day."""
        if 7 <= hour <= 9 or 16 <= hour <= 18:
            return 0.9
        elif 10 <= hour <= 15:
            return 0.3
        elif 19 <= hour <= 22:
            return 0.5
        else:
            return 0.1

    def _calculate_eta(self, distance_km: float, traffic_factor: float) -> float:
        """Calculate ETA in hours."""
        multiplier = 1.0 + (traffic_factor * 0.5)
        return (distance_km / self.BASE_SPEED_KMH) * multiplier

    def _determine_risk_level(self, score: float) -> str:
        """Convert score to risk level."""
        if score < self.RISK_THRESHOLDS["low"]:
            return "low"
        elif score < self.RISK_THRESHOLDS["medium"]:
            return "medium"
        else:
            return "high"

    def _extract_risk_factors(
        self,
        distance_km: float,
        traffic_level: float,
        warehouse_load: float,
        time_of_day: int,
        weather_score: float,
    ) -> List[Dict]:
        """Extract and rank risk factors."""
        factors = []

        if distance_km > 1000:
            factors.append(
                {
                    "name": "long_distance",
                    "impact": min(distance_km / 2000, 1.0),
                    "description": f"Long distance delivery ({distance_km}km) increases risk",
                }
            )

        if traffic_level > 0.6:
            factors.append(
                {
                    "name": "heavy_traffic",
                    "impact": traffic_level,
                    "description": "Heavy traffic conditions expected on route",
                }
            )

        if warehouse_load > 0.7:
            factors.append(
                {
                    "name": "warehouse_congestion",
                    "impact": warehouse_load,
                    "description": "Warehouse is heavily loaded, may cause processing delays",
                }
            )

        if (7 <= time_of_day <= 9) or (16 <= time_of_day <= 18):
            factors.append(
                {
                    "name": "peak_hours",
                    "impact": 0.8,
                    "description": "Delivery scheduled during peak traffic hours",
                }
            )

        if weather_score > 0.5:
            factors.append(
                {
                    "name": "adverse_weather",
                    "impact": weather_score,
                    "description": "Adverse weather conditions may impact delivery",
                }
            )

        factors.sort(key=lambda x: x["impact"], reverse=True)
        return factors[:5]

    def _calculate_confidence(
        self, distance_km: float, traffic_level: float, warehouse_load: float
    ) -> float:
        """Calculate confidence in prediction."""
        base_confidence = 0.8

        uncertainty = (
            (distance_km / 2000) * 0.1 + (traffic_level * 0.05) + (warehouse_load * 0.05)
        )

        confidence = base_confidence - uncertainty
        return max(min(confidence, 1.0), 0.3)

    def _calculate_distance_haversine(
        self, origin: Tuple[float, float], destination: Tuple[float, float]
    ) -> float:
        """Calculate approximate distance using Haversine formula."""
        from math import radians, sin, cos, sqrt, atan2

        lat1, lon1 = origin
        lat2, lon2 = destination

        R = 6371

        lat1_rad = radians(lat1)
        lat2_rad = radians(lat2)
        delta_lat = radians(lat2 - lat1)
        delta_lon = radians(lon2 - lon1)

        a = (
            sin(delta_lat / 2) ** 2
            + cos(lat1_rad) * cos(lat2_rad) * sin(delta_lon / 2) ** 2
        )
        c = 2 * atan2(sqrt(a), sqrt(1 - a))

        return R * c

    def _assess_weather_risk(self, weather_data: Dict) -> float:
        """Assess risk based on weather data."""
        risk = 0.0

        temp = weather_data.get("temperature", 20)
        if temp < -10 or temp > 45:
            risk += 0.3

        condition = weather_data.get("condition", "").lower()
        if "rain" in condition:
            risk += 0.2
        if "snow" in condition:
            risk += 0.4
        if "storm" in condition:
            risk += 0.5
        if "fog" in condition:
            risk += 0.15

        wind = weather_data.get("wind_speed_kmh", 0)
        if wind > 40:
            risk += min(wind / 100, 0.3)

        return min(risk, 1.0)

    def _assess_geographic_risk(
        self, origin: Tuple[float, float], destination: Tuple[float, float]
    ) -> float:
        """Assess risk based on geographic characteristics."""
        lat_diff = abs(destination[0] - origin[0])
        lon_diff = abs(destination[1] - origin[1])

        max_diff = max(lat_diff, lon_diff)

        if max_diff > 5:
            return 0.4
        elif max_diff > 2:
            return 0.2
        else:
            return 0.1

    def _analyze_clustering(self, shipments: List[Dict]) -> Dict:
        """Analyze clustering potential for shipments."""
        if len(shipments) < 2:
            return {"savings_km": 0, "shipment_count": 0}

        average_distance_between = 15.0 * len(shipments)
        clustering_factor = min(len(shipments) / 10, 1.0)
        potential_savings = average_distance_between * clustering_factor

        return {
            "savings_km": round(potential_savings, 1),
            "shipment_count": len(shipments),
            "efficiency_gain": round(clustering_factor, 2),
        }

    def _identify_peak_hour_shipments(self, shipments: List[Dict]) -> int:
        """Identify shipments scheduled during peak hours."""
        peak_count = 0

        for shipment in shipments:
            estimated_delivery = shipment.get("estimated_delivery")
            if estimated_delivery:
                if isinstance(estimated_delivery, str):
                    from datetime import datetime as dt

                    try:
                        delivery_dt = dt.fromisoformat(estimated_delivery)
                        hour = delivery_dt.hour
                    except Exception:
                        continue
                else:
                    hour = estimated_delivery.hour

                if (7 <= hour <= 9) or (16 <= hour <= 18):
                    peak_count += 1

        return peak_count


ai_engine = AILogisticsEngine()
