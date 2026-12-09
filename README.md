# Single Drone Path Smart Agent Autonomous System

![Done](https://img.shields.io/badge/Done-100%25-brightgreen)
![Future](https://img.shields.io/badge/Future%20Upgrade-Planned%20(Swarm)-blue)
![Scope](https://img.shields.io/badge/Scope-Standalone-blueviolet)
![Tests](https://img.shields.io/badge/Tests-60%2F60%20Passing-success)
![Platform](https://img.shields.io/badge/Platform-Cross--Platform%20(Python)-blue)
An intelligent autonomous system for single drone path planning, navigation, obstacle avoidance, frontier exploration, search & rescue, and contingency management across diverse operational environments.

## Features

- **6-DOF Kinematic Drone State**: Tracking position, velocity, acceleration, orientation, rates, battery, and health (`state.drone_state.DroneState`).
- **3D Trajectory Generation & Optimization**: 3D motion primitives (straight, turn, climb, descend, hover) evaluated using multi-objective cost optimization (distance, energy, obstacle proximity, terrain risk) (`planner.generator`, `planner.cost_function`, `planner.path_selector`).
- **Safety & Feasibility Validation**: Collision avoidance against static & dynamic obstacles, 3D terrain boundaries, and no-go zones (`planner.validator`).
- **Autonomous Frontier Exploration**: Systematic area coverage tracking and information-gain frontier detection (`exploration.frontier`, `exploration.exploration_scorer`, `exploration.coverage_manager`).
- **Search & Rescue Intelligence**: Target detection with confidence scoring and automated orbit/hover investigation planning (`rescue.target_detector`, `rescue.investigation_planner`).
- **Environmental & Failure Resilience**: Dynamic safe speed adaptation for wind gusts/visibility, storm emergency hold, sheltered route planning, sensor failure degradation, and telemetry loss Return-To-Base (RTB) failsafes (`resilience.adaptive_controller`, `resilience.weather_simulator`, `resilience.terrain_risk_assessor`, `resilience.sensor_failures`, `resilience.communication_failures`).
- **Unified Smart Agent**: Centralized autonomous decision loop (`agent.smart_agent.SingleDroneSmartAgent`) linking perception, planning, mission execution, and failsafes.
- **Evaluation Framework**: Standardized single-drone benchmarks, metrics collection, and report generation (`evaluation.scenario_runner`, `evaluation.metrics_collector`, `evaluation.evaluation_framework`).

## Quick Start

```bash
# Run the test suite
pytest

# Run the single drone scenarios
python -c "from evaluation.scenario_runner import ScenarioRunner, ScenarioBuilder; runner = ScenarioRunner(); results = runner.run_multiple_scenarios([ScenarioBuilder.single_drone_navigation(), ScenarioBuilder.obstacle_course(), ScenarioBuilder.autonomous_exploration(), ScenarioBuilder.search_and_rescue(), ScenarioBuilder.storm_resilience(), ScenarioBuilder.communication_failure()]); print([(r['scenario_name'], r['success']) for r in results])"
```
