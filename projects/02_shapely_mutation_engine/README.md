# 02 · Shapely: mutation (intiqal) geometry engine

The geometry rules behind a land mutation, as pure functions with tests.

| Function | Land-record use |
| --- | --- |
| `split_by_area(poly, shares)` | Taqseem: divide a khasra by owners' shares, cut across the longer side, exact to 0.01 m² |
| `merge(polys)` | Combine adjoining khasras; refuses parcels that don't touch |
| `repair(poly)` | Fix a self-intersecting (bow-tie) boundary |
| `snap_to_neighbours(poly, nbs, 5)` | Close digitising slips: unshared vertices snap to the nearest neighbour vertex |
| `mutation_checks(parent, children, nbs)` | Validity, area conservation, no overlaps, minimum 1 marla |
| `next_khasra_numbers("41//7", existing, 2)` | New khasra numbers that never reuse a retired one |

```bash
python mutation_engine.py 41//8 0.4     # split a real parcel of the demo mauza 40/60
pytest tests/
```

**Skills shown:** Shapely 2 (vectorised `distance`, `make_valid`, `normalize`), computational geometry, test-driven rules.
