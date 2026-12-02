"""Measure level, dual-realm centreline spans in the authored main routes (Unreal centimetres)."""
from collections import defaultdict
from importlib import import_module
from math import dist
from pathlib import Path
import math
import random
import sys
import types


class Ground:
    def __init__(self, appears_after=""):
        self.spans = defaultdict(set)
        self.blockades = []
        self.springs = []

    def deck(self, side, a, b, *args, **kwargs):
        if abs(a[2] - b[2]) < 0.01:
            ends = tuple(tuple(round(x, 2) for x in point) for point in (a, b))
            self.spans[ends].add(side)

    def road(self, a, b, width, sides=("IRON", "CLOUD"), *args, **kwargs):
        for side in sides:
            self.deck(side, a, b)

    def box(self, side, material, center, dims, *args, **kwargs):
        if side == "IRON" and kwargs.get("solid") and dims[1] > 900 and dims[2] > 300 and abs(center[1]) < 10:
            self.blockades.append(center[0] - dims[0] / 2)

    def threat(self, kind, side, key, point, *args, **kwargs):
        self.springs.append(key)

    def __getattr__(self, name):
        return lambda *args, **kwargs: None


def measure(chapter, geometry):
    both = [pair for pair, sides in geometry.spans.items() if sides == {"IRON", "CLOUD"}]
    spans = []
    for a, b in both:
        if chapter == "bridge" and a[0] < 0:
            a = (0, 0, a[2])
        if chapter == "bridge" and geometry.blockades and a[0] < min(geometry.blockades) < b[0]:
            b = (min(geometry.blockades), b[1], b[2])
        spans.append((a, b))
    # Join successive horizontal spans, including turns, before comparing their total length.
    outgoing = defaultdict(list)
    for a, b in spans:
        outgoing[a].append(b)

    def run(start, seen):
        return max((dist(start, end) + run(end, seen | {end})
                    for end in outgoing[start] if end not in seen), default=0.)

    return max((run(a, {a}) for a, _ in spans), default=0.)


if __name__ == "__main__":
    art = Path(__file__).resolve().parents[1] / "Art"
    sys.path.insert(0, str(art))
    kit = types.ModuleType("citykit")
    kit.City, kit.math, kit.random = Ground, math, random
    kit.IRON, kit.CLOUD, kit.SHARED = "IRON", "CLOUD", "SHARED"
    sys.modules["citykit"] = kit
    import bridge_architecture
    bridge_architecture.vista = lambda c: None
    for chapter in ("bridge", "oldstreet", "waterworks", "tower"):
        geometry = Ground()
        import_module(chapter).build(geometry)
        cm = measure(chapter, geometry)
        print(f"{chapter}: longest shared level route {cm/100:.2f} m, {len(geometry.springs)} authored spring encounters")
        if cm > 1500.01:
            raise SystemExit("Shared, level centreline exceeds 15 metres")

