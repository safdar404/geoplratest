import sys
from pathlib import Path

import pytest
from shapely.geometry import Polygon, box

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mutation_engine as m  # noqa: E402

KILLA = Polygon([(0, 0), (67.06, 0.8), (66.5, 60.35), (-0.4, 59.9)])   # a skewed killa


@pytest.mark.parametrize("shares", [[.5, .5], [.25, .75], [.2, .3, .5], [1 / 3] * 3])
def test_split_areas_follow_shares(shares):
    kids = m.split_by_area(KILLA, shares)
    for k, s in zip(kids, shares):
        assert abs(k.area - KILLA.area * s) < 0.05
    assert all(c.passed for c in m.mutation_checks(KILLA, kids, []))


def test_split_then_merge_gives_parent_back():
    kids = m.split_by_area(KILLA, [.4, .6])
    assert m.merge(kids).symmetric_difference(KILLA).area < 1e-6


def test_merge_refuses_non_adjoining():
    with pytest.raises(ValueError):
        m.merge([box(0, 0, 10, 10), box(20, 0, 30, 10)])


def test_repair_bow_tie():
    bow = Polygon([(0, 0), (10, 0), (0, 10), (10, 10)])
    fixed = m.repair(bow)
    assert fixed.is_valid and abs(fixed.area - 100) < 1e-6


def test_snap_closes_overlap():
    left = box(0, 0, 50, 50)
    slipped = Polygon([(50, 0), (100, 0), (100, 50), (46, 50)])          # one corner 4 m too far west
    assert slipped.intersection(left).area > 1
    fixed = m.snap_to_neighbours(slipped, [left], tolerance=5)
    assert fixed.intersection(left).area < 1e-6


def test_checks_catch_overlap_with_neighbour():
    kids = [box(0, 0, 10, 10), box(10, 0, 20, 10)]
    parent = box(0, 0, 20, 10)
    res = {c.name: c.passed for c in m.mutation_checks(parent, kids, [box(19, 0, 30, 10)])}
    assert res["no overlap with neighbours (>1 m2)"] is False


def test_next_numbers():
    assert m.next_khasra_numbers("41//7", ["41//6"], 2) == ["41//7/1", "41//7/2"]
    assert m.next_khasra_numbers("41//7/1", ["41//7/1", "41//7/2"], 2) == ["41//7/3", "41//7/4"]
