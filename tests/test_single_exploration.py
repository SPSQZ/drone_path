"""Tests for single-drone autonomous exploration, coverage, and frontier detection."""

from exploration.frontier import FrontierDetector
from exploration.exploration_scorer import ExplorationScorer
from exploration.coverage_manager import CoverageManager


def test_coverage_manager_tracks_single_drone_coverage():
    manager = CoverageManager(grid_width=10, grid_height=10)
    assert manager.get_explored_count() == 0
    assert manager.get_exploration_percentage() == 0.0

    # Drone explores several cells
    manager.mark_explored(2, 3)
    manager.mark_explored(2, 4)
    manager.mark_explored(2, 5)

    assert manager.get_explored_count() == 3
    assert manager.is_explored(2, 3) is True
    assert manager.is_explored(0, 0) is False
    assert manager.get_exploration_percentage() == 3.0
    assert manager.has_incomplete_areas() is True


def test_coverage_manager_prevents_re_exploration():
    manager = CoverageManager(grid_width=5, grid_height=5)
    first_visit = manager.mark_explored(1, 1)
    second_visit = manager.mark_explored(1, 1)

    assert first_visit is True
    assert second_visit is False
    assert manager.get_explored_count() == 1


def test_coverage_manager_unexplored_cells_listing():
    manager = CoverageManager(grid_width=3, grid_height=3)
    manager.mark_explored(0, 0)
    manager.mark_explored(0, 1)

    unexplored = manager.get_unexplored_cells(limit=4)
    assert len(unexplored) == 4
    assert (0, 0) not in unexplored
    assert (0, 1) not in unexplored


def test_frontier_detection_for_single_drone():
    detector = FrontierDetector(grid_width=10, grid_height=10, resolution=1.0)

    # Current explored path
    detector.mark_explored(5, 5)
    detector.mark_explored(5, 6)

    # Unknown surroundings
    for x in range(4, 7):
        for y in range(4, 8):
            if (x, y) not in [(5, 5), (5, 6)]:
                detector.mark_unknown(x, y)

    frontiers = detector.detect_frontiers()
    assert len(frontiers) > 0
    # Any detected frontier must be an unknown cell neighboring an explored cell
    for fx, fy in frontiers:
        neighbors = detector._get_neighbors(fx, fy)
        assert any(n in detector.explored_cells for n in neighbors)


def test_single_drone_frontier_scoring_and_selection():
    scorer = ExplorationScorer(information_weight=0.6, distance_weight=0.4)

    # Close region with moderate unknown cells
    region_close = {"x": 5, "y": 6, "unknown_count": 8, "distance": 2.0}
    # Far region with fewer unknown cells
    region_far = {"x": 9, "y": 9, "unknown_count": 2, "distance": 10.0}

    score_close = scorer.score_region(region_close)
    score_far = scorer.score_region(region_far)

    assert score_close > score_far
