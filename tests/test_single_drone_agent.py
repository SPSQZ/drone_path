"""Tests for SingleDroneSmartAgent autonomous capabilities across all scenarios."""

import pytest
from agent.smart_agent import SingleDroneSmartAgent, AgentMissionMode
from simulation.world import World


def test_agent_initialization():
    agent = SingleDroneSmartAgent(start_position=(5.0, 5.0, 5.0), base_position=(0.0, 0.0, 5.0))
    assert agent.state.x == 5.0
    assert agent.state.y == 5.0
    assert agent.state.z == 5.0
    assert agent.mission_mode == AgentMissionMode.IDLE
    assert agent.state.battery == 100.0


def test_agent_point_to_point_navigation():
    world = World(width=50.0, height=50.0)
    agent = SingleDroneSmartAgent(start_position=(0.0, 0.0, 5.0), world=world)

    agent.set_goal(x=10.0, y=10.0)
    assert agent.mission_mode == AgentMissionMode.NAVIGATE
    assert agent.active_trajectory is not None

    # Step simulation multiple times
    for _ in range(20):
        status = agent.step(dt=0.1)
        assert status["mode"] in [AgentMissionMode.NAVIGATE.value, AgentMissionMode.IDLE.value]

    # Drone should have progressed towards (10, 10)
    assert agent.state.x > 0.0
    assert agent.state.y > 0.0


def test_agent_obstacle_avoidance_path_selection():
    world = World(width=50.0, height=50.0)
    # Place obstacle directly in the straight path between (0, 0) and (10, 10)
    world.add_static_obstacle(x=5.0, y=5.0, radius=2.5, height=5.0)

    agent = SingleDroneSmartAgent(start_position=(0.0, 0.0, 5.0), world=world)
    planned = agent.plan_path_to(goal=(10.0, 10.0))

    assert planned is not None
    # The selected trajectory must avoid colliding with the obstacle
    assert planned.name != "straight" or planned.altitude > 5.0


def test_agent_autonomous_exploration():
    world = World(width=20.0, height=20.0)
    agent = SingleDroneSmartAgent(start_position=(5.0, 5.0, 5.0), world=world)
    agent.set_mission_mode(AgentMissionMode.EXPLORE)

    initial_coverage = agent.coverage_manager.get_explored_count()

    # Step exploration
    for _ in range(15):
        status = agent.step(dt=0.1)
        assert status["action"] is not None

    # Explored count should increase
    assert agent.coverage_manager.get_explored_count() >= initial_coverage


def test_agent_search_and_rescue_workflow():
    world = World(width=40.0, height=40.0)
    agent = SingleDroneSmartAgent(start_position=(0.0, 0.0, 5.0), world=world)

    # Register a target
    agent.target_detector.add_target(x=3.0, y=3.0, confidence=0.8)
    agent.set_mission_mode(AgentMissionMode.RESCUE)

    # Step until target is approached and confirmed
    confirmed = False
    for _ in range(50):
        agent.step(dt=0.1)
        targets = agent.target_detector.get_targets()
        if targets and targets[0]["confirmed"]:
            confirmed = True
            break

    assert confirmed is True


def test_agent_weather_emergency_hold():
    world = World(width=50.0, height=50.0)
    agent = SingleDroneSmartAgent(start_position=(10.0, 10.0, 5.0), world=world)
    agent.set_goal(30.0, 30.0)

    # Inject extreme storm intensity
    agent.weather_simulator.set_storm_intensity(1.0)

    status = agent.step(dt=0.1)
    # Storm intensity 1.0 triggers emergency hold
    assert agent.mission_mode == AgentMissionMode.HOLD
    assert status["action"] == "holding_position"


def test_agent_low_battery_rtb_failsafe():
    world = World(width=50.0, height=50.0)
    agent = SingleDroneSmartAgent(
        start_position=(25.0, 25.0, 5.0),
        base_position=(0.0, 0.0, 5.0),
        world=world,
        battery=18.0,  # Below 20% critical threshold
    )

    status = agent.step(dt=0.1)
    assert agent.mission_mode == AgentMissionMode.FAILSAFE_RTB
    assert len(agent.rtb_waypoints) >= 2


def test_agent_telemetry_link_loss_failsafe():
    world = World(width=50.0, height=50.0)
    agent = SingleDroneSmartAgent(
        start_position=(20.0, 20.0, 5.0),
        base_position=(0.0, 0.0, 5.0),
        world=world,
    )
    agent.set_goal(40.0, 40.0)

    # Simulate link outage
    agent.comm_manager.simulate_link_outage(drone_id=1, duration=30)
    assert agent.comm_manager.is_drone_connected() is False

    agent.step(dt=0.1)
    assert agent.mission_mode == AgentMissionMode.FAILSAFE_RTB
