"""Map generation: start -> 4~6 floors of branching paths -> Boss.

How: walk 4 bottom-to-top paths over 7 "lanes", each step going left / straight / right,
never letting two links cross; every cell a path visits is a node, every step it takes is a link.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

LANES = 7
PATHS = 4

# node types
START, ENEMY, ELITE, UNKNOWN, MERCHANT, CHEST, REST, BOSS = (
    "start", "enemy", "elite", "unknown", "merchant", "chest", "rest", "boss")
KIND_NAMES = {START: "Start", ENEMY: "Enemy", ELITE: "Elite", UNKNOWN: "Unknown", MERCHANT: "Merchant",
              CHEST: "Treasure", REST: "Rest", BOSS: "Boss"}
LEGEND = [UNKNOWN, CHEST, REST, ENEMY, ELITE]      # the merchant no longer appears on the map: it is the Shop button in the top bar (needs the Key relic)
SPECIAL = {ELITE, CHEST, REST}


@dataclass
class MapNode:
    id: int
    row: int                      # 0 = start, 1..layers = normal floors, layers+1 = Boss
    lane: int
    kind: str = ENEMY
    x: float = 0.0                # 0~1 relative coordinates (converted by the UI)
    y: float = 0.0
    children: Set[int] = field(default_factory=set)
    parents: Set[int] = field(default_factory=set)


@dataclass
class GameMap:
    layers: int
    nodes: Dict[int, MapNode]
    start: int
    boss: int

    def row(self, r: int) -> List[MapNode]:
        return sorted((n for n in self.nodes.values() if n.row == r), key=lambda n: n.lane)

    def edges(self) -> List[Tuple[int, int]]:
        return [(n.id, c) for n in self.nodes.values() for c in sorted(n.children)]

    def path_between(self, a: int, b: int) -> Optional[List[int]]:
        """A path from a to b (going up), or None if unreachable."""
        if a == b:
            return [a]
        frontier = [[a]]
        while frontier:
            path = frontier.pop(0)
            for c in sorted(self.nodes[path[-1]].children):
                if c == b:
                    return path + [c]
                if self.nodes[c].row < self.nodes[b].row:
                    frontier.append(path + [c])
        return None


def _crosses(edges: Set[Tuple[int, int, int]], r: int, a: int, b: int) -> bool:
    for (er, c, d) in edges:
        if er == r and ((a < c and b > d) or (a > c and b < d)):
            return True
    return False


def _kind_for(row: int, layers: int, rng: random.Random, parent_kinds: Set[str]) -> str:
    if row == 1:
        return ENEMY
    if row == layers:
        return REST
    table = [(ENEMY, 46), (UNKNOWN, 26), (ELITE, 12 if row >= 3 else 0), (CHEST, 10),
             (REST, 6 if row < layers - 1 else 0)]
    for _ in range(20):
        total = sum(w for _, w in table)
        x = rng.uniform(0, total)
        for k, w in table:
            x -= w
            if x <= 0:
                break
        if not (k in SPECIAL and k in parent_kinds):     # don't place the same special node twice in a row
            return k
    return ENEMY


def generate(layers: int = 5, seed: Optional[int] = None) -> GameMap:
    layers = max(4, min(6, layers))
    rng = random.Random(seed)
    cells: Dict[Tuple[int, int], int] = {}
    nodes: Dict[int, MapNode] = {}
    edge_set: Set[Tuple[int, int, int]] = set()

    def node_at(r, lane) -> MapNode:
        if (r, lane) not in cells:
            nid = len(nodes)
            cells[(r, lane)] = nid
            nodes[nid] = MapNode(nid, r, lane)
        return nodes[cells[(r, lane)]]

    start_lanes = rng.sample(range(LANES), PATHS)
    start_lanes[1] = start_lanes[0] if rng.random() < 0.3 else start_lanes[1]   # sometimes two paths share a start
    for lane in start_lanes:
        node_at(1, lane)
        for r in range(1, layers):
            moves = [-1, 0, 1]
            rng.shuffle(moves)
            nxt = None
            for m in moves:
                b = min(LANES - 1, max(0, lane + m))
                if not _crosses(edge_set, r, lane, b):
                    nxt = b
                    break
            if nxt is None:
                nxt = lane
            edge_set.add((r, lane, nxt))
            a, bnode = node_at(r, lane), node_at(r + 1, nxt)
            a.children.add(bnode.id)
            bnode.parents.add(a.id)
            lane = nxt

    start = MapNode(len(nodes), 0, LANES // 2, START)
    nodes[start.id] = start
    boss = MapNode(len(nodes), layers + 1, LANES // 2, BOSS)
    nodes[boss.id] = boss
    for n in list(nodes.values()):
        if n.row == 1:
            start.children.add(n.id)
            n.parents.add(start.id)
        if n.row == layers:
            n.children.add(boss.id)
            boss.parents.add(n.id)

    # node types (assigned floor by floor from the bottom, checking parents to avoid repeats)
    for r in range(1, layers + 1):
        for n in sorted((n for n in nodes.values() if n.row == r), key=lambda n: n.lane):
            n.kind = _kind_for(r, layers, rng, {nodes[p].kind for p in n.parents})
    mids = [n for n in nodes.values() if 2 <= n.row <= layers - 1]
    for need in (CHEST, ELITE if layers >= 4 else None):
        if need and mids and not any(n.kind == need for n in mids):
            cand = [n for n in mids if n.kind in (ENEMY, UNKNOWN) and (need != ELITE or n.row >= 3)]
            if cand:
                rng.choice(cand).kind = need

    # coordinates: 0~1, with a little hand-drawn jitter
    for n in nodes.values():
        n.x = (n.lane + 0.5) / LANES + (rng.uniform(-0.025, 0.025) if n.kind not in (START, BOSS) else 0)
        n.y = 1 - n.row / (layers + 1) + (rng.uniform(-0.018, 0.018) if n.kind not in (START, BOSS) else 0)
    return GameMap(layers, nodes, start.id, boss.id)
