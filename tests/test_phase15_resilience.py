"""Tests for storm and terrain resilience."""

from resilience.weather_simulator import WeatherSimulator
from resilience.terrain_risk_assessor import TerrainRiskAssessor
from resilience.adaptive_controller import AdaptiveController


def test_weather_simulator_generates_wind():
    weather = WeatherSimulator()
    wind = weather.generate_wind_gust()
    
    assert wind is not None
    assert "speed" in wind
    assert "direction" in wind
    assert wind["speed"] >= 0


def test_weather_simulator_generates_visibility_conditions():
    weather = WeatherSimulator()
    weather.set_storm_intensity(0.7)
    visibility = weather.get_visibility()
    
    assert isinstance(visibility, float)
    assert 0.0 <= visibility <= 1.0


def test_terrain_risk_assessor_calculates_exposure():
    assessor = TerrainRiskAssessor()
    
    risk_low = assessor.calculate_terrain_risk(slope=0.1, roughness=0.2, exposure=0.3)
    risk_high = assessor.calculate_terrain_risk(slope=0.8, roughness=0.9, exposure=0.95)
    
    assert risk_low < risk_high
    assert 0.0 <= risk_low <= 1.0
    assert 0.0 <= risk_high <= 1.0


def test_adaptive_controller_modifies_speed_for_weather():
    controller = AdaptiveController()
    
    normal_speed = controller.calculate_safe_speed(wind_speed=2.0, visibility=1.0)
    storm_speed = controller.calculate_safe_speed(wind_speed=15.0, visibility=0.3)
    
    assert normal_speed > storm_speed


def test_adaptive_controller_calculates_rtb_route():
    controller = AdaptiveController()
    route_info = controller.calculate_return_to_base_route(
        current_pos=(20.0, 30.0),
        base_pos=(0.0, 0.0),
        weather_risk=0.8
    )
    assert route_info is not None
    assert "waypoints" in route_info
    assert len(route_info["waypoints"]) >= 2
    assert route_info["detour_factor"] > 1.0


def test_adaptive_controller_triggers_emergency_hold():
    controller = AdaptiveController()
    
    should_hold = controller.should_trigger_emergency_hold(
        wind_speed=20.0,
        visibility=0.1,
        battery_level=50.0
    )
    
    assert should_hold is True
