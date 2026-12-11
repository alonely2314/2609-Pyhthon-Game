import unittest

from game.map import generator as g
from game.run_state import RunState


class MapTests(unittest.TestCase):
    def test_layers_and_connectivity(self):
        for layers in (4, 5, 6):
            for seed in range(40):
                m = g.generate(layers, seed)
                self.assertEqual(m.layers, layers)
                self.assertEqual(max(n.row for n in m.nodes.values()), layers + 1)
                for n in m.nodes.values():
                    if n.id != m.boss:
                        self.assertTrue(n.children, f"{n} has no way forward")
                    if n.id != m.start:
                        self.assertTrue(n.parents)
                        self.assertIsNotNone(m.path_between(m.start, n.id))
                self.assertTrue(all(n.kind == g.REST for n in m.row(layers)))
                self.assertTrue(all(n.kind == g.ENEMY for n in m.row(1)))

    def test_no_crossing_edges(self):
        for seed in range(60):
            m = g.generate(6, seed)
            es = [(m.nodes[a], m.nodes[b]) for a, b in m.edges() if 1 <= m.nodes[a].row < m.layers]
            for a1, b1 in es:
                for a2, b2 in es:
                    if a1.row == a2.row:
                        self.assertFalse(a1.lane < a2.lane and b1.lane > b2.lane)

    def test_plan_route(self):
        run = RunState("hunter", 5, seed=3)
        target = run.map.row(3)[0].id
        self.assertTrue(run.plan_to(target))
        self.assertEqual(run.planned[-1], target)
        self.assertIn(run.planned[0], run.reachable())
        run.move_to(run.planned[0])
        self.assertEqual(run.planned[-1], target)


if __name__ == "__main__":
    unittest.main()
