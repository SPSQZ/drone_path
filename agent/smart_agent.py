"""Unified Single Drone Path Smart Agent.

This module provides a comprehensive autonomous agent for a single drone,
integrating 3D path generation, multi-objective cost optimization, reactive
obstacle avoidance, frontier-based autonomous exploration, search & rescue target
investigation, adverse weather adaptation, and fail-safe return-to-base behaviors.
"""

from enum import Enum
from math import hypot
from typing import Dict, List, Optional, Tuple, Any

from state.drone_state import DroneState
from simulation.world import World
from planner.generator import PathGenerator, Trajectory
from planner.cost_function import PathCostFunction
from planner.path_selector import PathSelector
from planner.validator import validate_trajectory, filter_feasible_paths
from exploration.frontier import FrontierDetector
from exploration.exploration_scorer import ExplorationScorer
from exploration.coverage_manager import CoverageManager
from rescue.target_detector import TargetDetector
from rescue.investigation_planner import InvestigationPlanner
from resilience.adaptive_controller import AdaptiveController
from resilience.sensor_failures import SensorFailureManager
from resilience.communication_failures import CommunicationFailureManager
from resilience.weather_simulator import WeatherSimulator


class AgentMissionMode(str, Enum):
    IDLE = "idle"
    NAVIGATE = "navigate"
    EXPLORE = "explore"
    RESCUE = "rescue"
    WEATHER_ADAPT = "weather_adapt"
    FAILSAFE_RTB = "failsafe_rtb"
    HOLD = "hold"
    LANDED = "landed"


class SingleDroneSmartAgent:
    """Autonomous single drone smart agent capable of executing complex missions

    across static/dynamic obstacles, rugged terrain, harsh weather, and system failures.
    """

    def __init__(
        self,
        start_position: Tuple[float, float, float] = (0.0, 0.0, 5.0),
        base_position: Tuple[float, float, float] = (0.0, 0.0, 5.0),
        world: Optional[World] = None,
        battery: float = 100.0,
    ):
        self.state = DroneState(
            x=start_position[0],
            y=start_position[1],
            z=start_position[2],
            battery=battery,
            mission_state=AgentMissionMode.IDLE.value,
        )
        self.base_position = base_position
        self.world = world or World(width=100.0, height=100.0)

        # Core Planning & Optimization Subsystems
        self.generator = PathGenerator()
        self.cost_function = PathCostFunction()
        self.selector = PathSelector(self.cost_function)

        # Mission Intelligence Subsystems
        self.frontier_detector = FrontierDetector(
            grid_width=int(self.world.width),
            grid_height=int(self.world.height),
            resolution=1.0,
        )
        self.exploration_scorer = ExplorationScorer(information_weight=0.6, distance_weight=0.4)
        self.coverage_manager = CoverageManager(
            grid_width=int(self.world.width),
            grid_height=int(self.world.height),
        )
        self.target_detector = TargetDetector()
        self.investigation_planner = InvestigationPlanner(inspect_altitude=5.0, inspect_hover_time=3.0)

        # Resilience & Failsafe Subsystems
        self.adaptive_controller = AdaptiveController()
        self.sensor_manager = SensorFailureManager()
        self.comm_manager = CommunicationFailureManager()
        self.weather_simulator = WeatherSimulator()

        # Operational State
        self.mission_mode = AgentMissionMode.IDLE
        self.current_goal: Optional[Tuple[float, float]] = None
        self.active_trajectory: Optional[Trajectory] = None
        self.active_trajectory_points: List[Tuple[float, float]] = []
        self.trajectory_index: int = 0
        self.rtb_waypoints: List[Tuple[float, float]] = []
        self.investigation_target: Optional[Dict[str, Any]] = None
        self.investigation_hover_counter: float = 0.0
        self.events_log: List[Dict[str, Any]] = []

    def set_goal(self, x: float, y: float, z: float = 5.0):
        """Set a navigational goal position and switch to NAVIGATE mode."""
        self.current_goal = (x, y)
        self.state.z = z
        self.mission_mode = AgentMissionMode.NAVIGATE
        self.state.set_mission_state(self.mission_mode.value)
        self._replan_towards(self.current_goal)

    def set_mission_mode(self, mode: AgentMissionMode):
        """Manually update the agent's mission mode."""
        self.mission_mode = mode
        self.state.set_mission_state(mode.value)

    def plan_path_to(self, goal: Tuple[float, float]) -> Optional[Trajectory]:
        """Generate, validate against obstacles, and select the optimal trajectory to goal."""
        start = (self.state.x, self.state.y)
        candidates = self.generator.generate_candidates(start, goal)
        feasible = filter_feasible_paths(candidates, self.world, min_clearance=1.0)

        if not feasible:
            # If standard candidates are blocked, try climb or alternative altitude
            climb_traj = self.generator.generate_climb(start, goal, altitude=self.state.z + 4.0)
            if validate_trajectory(climb_traj, self.world, min_clearance=0.8):
                return climb_traj
            return None

        best_trajectory = self.selector.select_best(feasible, goal)
        return best_trajectory

    def _replan_towards(self, goal: Tuple[float, float]) -> bool:
        """Plan and activate trajectory towards a specified 2D goal."""
        traj = self.plan_path_to(goal)
        if traj:
            self.active_trajectory = traj
            self.active_trajectory_points = self.generator.sample_trajectory(traj, steps=10)
            self.trajectory_index = 0
            return True
        return False

    def sense_and_perceive(self) -> Dict[str, Any]:
        """Perception step: reads weather, sensors, comms, and registers local coverage."""
        wind = self.weather_simulator.generate_wind_gust()
        visibility = self.weather_simulator.get_visibility()
        sensors_ok = self.sensor_manager.is_gps_healthy()
        connected = self.comm_manager.is_drone_connected()

        # Mark current cell in coverage manager
        self.coverage_manager.mark_explored(self.state.x, self.state.y)
        self.frontier_detector.mark_explored(int(self.state.x), int(self.state.y))

        # Check for targets in vicinity (within 8 units)
        for target in self.target_detector.get_targets():
            if not target["confirmed"]:
                dist = hypot(target["x"] - self.state.x, target["y"] - self.state.y)
                if dist < 8.0:
                    target["detected"] = True

        return {
            "wind": wind,
            "visibility": visibility,
            "gps_healthy": sensors_ok,
            "connected": connected,
            "battery": self.state.battery,
        }

    def assess_risk_and_contingencies(self, perception: Dict[str, Any]) -> Optional[AgentMissionMode]:
        """Evaluate risks and trigger emergency / fail-safe modes if thresholds are breached."""
        # 1. Critical Battery Failsafe
        if self.state.battery <= 20.0 and self.mission_mode != AgentMissionMode.FAILSAFE_RTB:
            self.trigger_rtb(reason="critically_low_battery")
            return AgentMissionMode.FAILSAFE_RTB

        # 2. Telemetry Link Loss Failsafe
        if not perception["connected"] and self.mission_mode != AgentMissionMode.FAILSAFE_RTB:
            self.trigger_rtb(reason="telemetry_link_loss")
            return AgentMissionMode.FAILSAFE_RTB

        # 3. Severe Weather Emergency Hold
        wind_speed = perception["wind"]["speed"]
        visibility = perception["visibility"]
        if self.adaptive_controller.should_trigger_emergency_hold(wind_speed, visibility, self.state.battery):
            if self.mission_mode != AgentMissionMode.HOLD:
                self.set_mission_mode(AgentMissionMode.HOLD)
                self.events_log.append({"event": "emergency_hold_weather", "wind": wind_speed, "vis": visibility})
            return AgentMissionMode.HOLD

        # 4. GPS Degradation -> Slow down for dead-reckoning caution
        if not perception["gps_healthy"]:
            self.state.vx *= 0.5
            self.state.vy *= 0.5

        return None

    def trigger_rtb(self, reason: str = "manual"):
        """Calculate and initiate Return-to-Base (RTB) failsafe trajectory."""
        self.set_mission_mode(AgentMissionMode.FAILSAFE_RTB)
        current_pos = (self.state.x, self.state.y)
        base_pos = (self.base_position[0], self.base_position[1])

        weather_risk = self.weather_simulator.storm_intensity
        route_plan = self.adaptive_controller.calculate_return_to_base_route(current_pos, base_pos, weather_risk)
        self.rtb_waypoints = route_plan["waypoints"]
        self.events_log.append({"event": "rtb_triggered", "reason": reason, "route": route_plan["route"]})

        # Head towards the first intermediate RTB waypoint
        if len(self.rtb_waypoints) > 1:
            self._replan_towards(self.rtb_waypoints[1])
        else:
            self._replan_towards(base_pos)

    def step(self, dt: float = 0.1) -> Dict[str, Any]:
        """Execute one autonomous control cycle: Sense -> Assess -> Plan -> Act."""
        perception = self.sense_and_perceive()
        contingency_mode = self.assess_risk_and_contingencies(perception)

        # Dynamic safe flight speed calculation based on wind and visibility
        safe_speed = self.adaptive_controller.calculate_safe_speed(
            wind_speed=perception["wind"]["speed"],
            visibility=perception["visibility"],
            base_speed=2.0,
        )

        # Execute behavior based on current mission mode
        step_action = "idle"

        if self.mission_mode == AgentMissionMode.HOLD:
            self.state.vx = 0.0
            self.state.vy = 0.0
            step_action = "holding_position"

        elif self.mission_mode == AgentMissionMode.FAILSAFE_RTB:
            step_action = self._step_rtb(safe_speed)

        elif self.mission_mode == AgentMissionMode.NAVIGATE:
            step_action = self._step_navigation(safe_speed)

        elif self.mission_mode == AgentMissionMode.EXPLORE:
            step_action = self._step_exploration(safe_speed)

        elif self.mission_mode == AgentMissionMode.RESCUE:
            step_action = self._step_rescue(safe_speed)

        # Battery consumption accounting
        speed = hypot(self.state.vx, self.state.vy)
        drain = (0.05 + 0.03 * speed) * dt
        self.state.battery = max(0.0, self.state.battery - drain)

        return {
            "mode": self.mission_mode.value,
            "position": (round(self.state.x, 2), round(self.state.y, 2), round(self.state.z, 2)),
            "velocity": (round(self.state.vx, 2), round(self.state.vy, 2)),
            "battery": round(self.state.battery, 2),
            "safe_speed": round(safe_speed, 2),
            "action": step_action,
        }

    def _step_navigation(self, speed: float) -> str:
        """Advance drone along active trajectory towards navigation goal."""
        if not self.active_trajectory_points or self.trajectory_index >= len(self.active_trajectory_points):
            if self.current_goal:
                dist_to_goal = hypot(self.current_goal[0] - self.state.x, self.current_goal[1] - self.state.y)
                if dist_to_goal < 1.0:
                    self.set_mission_mode(AgentMissionMode.IDLE)
                    return "goal_reached"
                else:
                    self._replan_towards(self.current_goal)
            return "no_active_path"

        # Advance along waypoint
        next_point = self.active_trajectory_points[self.trajectory_index]
        dx = next_point[0] - self.state.x
        dy = next_point[1] - self.state.y
        dist = hypot(dx, dy)

        if dist < 0.5:
            self.trajectory_index += 1
            if self.trajectory_index >= len(self.active_trajectory_points):
                if self.current_goal and hypot(self.current_goal[0] - self.state.x, self.current_goal[1] - self.state.y) < 1.0:
                    self.set_mission_mode(AgentMissionMode.IDLE)
                    return "goal_reached"
                return "trajectory_completed"

        if dist > 0:
            self.state.vx = (dx / dist) * speed
            self.state.vy = (dy / dist) * speed
            self.state.x += self.state.vx * 0.1
            self.state.y += self.state.vy * 0.1

        return "following_trajectory"

    def _step_exploration(self, speed: float) -> str:
        """Frontier exploration behavior: select best frontier and explore."""
        # If currently tracking path to a frontier
        if self.active_trajectory_points and self.trajectory_index < len(self.active_trajectory_points):
            return self._step_navigation(speed)

        # Detect new frontiers
        frontiers = self.frontier_detector.detect_frontiers()
        if not frontiers:
            # Check for any remaining unexplored cells
            unexplored = self.coverage_manager.get_unexplored_cells(limit=5)
            if unexplored:
                chosen = unexplored[0]
                self.current_goal = chosen
                self._replan_towards(chosen)
                return "targeting_unexplored_cell"
            else:
                self.set_mission_mode(AgentMissionMode.IDLE)
                return "exploration_complete"

        # Score candidate frontiers and pick highest score
        best_frontier = None
        best_score = -1.0

        for fx, fy in frontiers[:10]:
            dist = hypot(fx - self.state.x, fy - self.state.y)
            score = self.exploration_scorer.score_region({
                "x": fx,
                "y": fy,
                "unknown_count": 5,
                "distance": dist,
            })
            if score > best_score:
                best_score = score
                best_frontier = (fx, fy)

        if best_frontier:
            self.current_goal = best_frontier
            if self._replan_towards(best_frontier):
                return f"exploring_frontier_{best_frontier}"

        return "scanning_for_frontiers"

    def _step_rescue(self, speed: float) -> str:
        """Search and rescue behavior: locate targets, approach, hover, and confirm."""
        # If currently investigating a target
        if self.investigation_target:
            target_pos = (self.investigation_target["x"], self.investigation_target["y"])
            dist = hypot(target_pos[0] - self.state.x, target_pos[1] - self.state.y)

            if dist > 1.0:
                # Approach target
                return self._step_navigation(speed)
            else:
                # Hover and inspect
                self.state.vx = 0.0
                self.state.vy = 0.0
                self.investigation_hover_counter += 0.1

                if self.investigation_hover_counter >= 1.0:
                    self.target_detector.confirm_target(self.investigation_target["id"])
                    self.events_log.append({"event": "target_confirmed", "target_id": self.investigation_target["id"]})
                    self.investigation_target = None
                    self.investigation_hover_counter = 0.0
                    return "target_inspected_and_confirmed"
                return "hovering_and_inspecting"

        # Find next unconfirmed high priority target
        priority_targets = self.target_detector.get_priority_targets()
        unconfirmed = [t for t in priority_targets if not t["confirmed"]]

        if unconfirmed:
            target = unconfirmed[0]
            self.investigation_target = target
            self.investigation_hover_counter = 0.0
            plan = self.investigation_planner.plan_inspection(target)
            self.current_goal = plan["destination"]
            self._replan_towards(plan["destination"])
            return f"investigating_target_{target['id']}"

        self.set_mission_mode(AgentMissionMode.IDLE)
        return "rescue_mission_complete"

    def _step_rtb(self, speed: float) -> str:
        """Advance drone back to launch base along safe waypoints."""
        base_x, base_y = self.base_position[0], self.base_position[1]
        dist_to_base = hypot(base_x - self.state.x, base_y - self.state.y)

        if dist_to_base < 1.0:
            self.state.vx = 0.0
            self.state.vy = 0.0
            self.set_mission_mode(AgentMissionMode.LANDED)
            self.events_log.append({"event": "rtb_landed_safely"})
            return "rtb_landing_complete"

        # Move directly or via active trajectory
        return self._step_navigation(speed)
