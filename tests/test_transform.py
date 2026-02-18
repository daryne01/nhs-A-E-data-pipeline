"""Unit tests for the transform module."""

import sys
import os
import pandas as pd
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from transform import haversine_distance, find_nearest_station


def test_haversine_distance():
    """Test distance calculation between London and Manchester."""
    # London to Manchester is roughly 260 km
    dist = haversine_distance(51.5, -0.12, 53.48, -2.24)
    assert 250 < dist < 270, f"Expected ~260 km, got {dist:.1f}"
    print("✓ test_haversine_distance passed")


def test_haversine_same_point():
    """Distance from a point to itself should be 0."""
    dist = haversine_distance(51.5, -0.12, 51.5, -0.12)
    assert dist < 0.01, f"Expected ~0 km, got {dist}"
    print("✓ test_haversine_same_point passed")


def test_find_nearest_station_london():
    """A London hospital should match to Heathrow."""
    station = find_nearest_station(51.5, -0.1)  # Central London
    assert station == "heathrow", f"Expected heathrow, got {station}"
    print("✓ test_find_nearest_station_london passed")


def test_find_nearest_station_manchester():
    """A Manchester hospital should match to Manchester Ringway."""
    station = find_nearest_station(53.48, -2.24)  # Central Manchester
    assert station == "manchester", f"Expected manchester, got {station}"
    print("✓ test_find_nearest_station_manchester passed")


def test_find_nearest_station_missing():
    """Missing coordinates should return None."""
    result = find_nearest_station(np.nan, np.nan)
    assert result is None
    print("✓ test_find_nearest_station_missing passed")


if __name__ == "__main__":
    test_haversine_distance()
    test_haversine_same_point()
    test_find_nearest_station_london()
    test_find_nearest_station_manchester()
    test_find_nearest_station_missing()
    print("\n✅ All tests passed!")
