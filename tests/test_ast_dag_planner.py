"""Hermetic L1 tests for scripts/ast_dag_planner.py (Tarjan SCC & bottom-up waves)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import ast_dag_planner as planner


class AstDagPlannerTests(unittest.TestCase):
    def test_pure_dag_bottom_up_waves(self) -> None:
        # top -> mid_a, mid_b; mid_a -> leaf_1; mid_b -> leaf_1, leaf_2
        graph = {
            "top": {"mid_a", "mid_b"},
            "mid_a": {"leaf_1"},
            "mid_b": {"leaf_1", "leaf_2"},
            "leaf_1": set(),
            "leaf_2": set(),
        }
        plan = planner.build_bottom_up_waves(graph)
        self.assertEqual(plan["cycle_count"], 0)
        self.assertEqual(len(plan["waves"]), 3)
        wave0_nodes = {n for u in plan["waves"][0]["units"] for n in u["nodes"]}
        wave1_nodes = {n for u in plan["waves"][1]["units"] for n in u["nodes"]}
        wave2_nodes = {n for u in plan["waves"][2]["units"] for n in u["nodes"]}
        self.assertEqual(wave0_nodes, {"leaf_1", "leaf_2"})
        self.assertEqual(wave1_nodes, {"mid_a", "mid_b"})
        self.assertEqual(wave2_nodes, {"top"})

    def test_mutual_recursion_scc_cycle_condensation(self) -> None:
        # entry -> a -> b -> a (mutual cycle), b -> leaf
        graph = {
            "entry": {"a"},
            "a": {"b"},
            "b": {"a", "leaf"},
            "leaf": set(),
        }
        plan = planner.build_bottom_up_waves(graph)
        self.assertEqual(plan["cycle_count"], 1)
        self.assertEqual(plan["cycles"][0]["nodes"], ["a", "b"])
        self.assertEqual(len(plan["waves"]), 3)
        self.assertEqual(plan["waves"][0]["units"][0]["nodes"], ["leaf"])
        self.assertEqual(plan["waves"][1]["units"][0]["nodes"], ["a", "b"])
        self.assertTrue(plan["waves"][1]["units"][0]["is_cycle"])
        self.assertEqual(plan["waves"][2]["units"][0]["nodes"], ["entry"])

    def test_empty_graph_and_self_recursion(self) -> None:
        empty = planner.build_bottom_up_waves({})
        self.assertEqual(empty["total_nodes"], 0)
        self.assertEqual(empty["waves"], [])

        rec = planner.build_bottom_up_waves({"fact": {"fact"}})
        self.assertEqual(rec["cycle_count"], 1)
        self.assertTrue(rec["waves"][0]["units"][0]["is_cycle"])

    def test_multilanguage_source_extraction_in_tempdir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "math_ops.py").write_text(
                "def leaf_add(a, b):\n    return a + b\n\ndef compute(x):\n    return leaf_add(x, 1)\n",
                encoding="utf-8",
            )
            (root / "service.go").write_text(
                "package svc\nfunc helper() int { return 1 }\nfunc Handle() int { return helper() }\n",
                encoding="utf-8",
            )
            graph = planner.extract_combined_graph(root)
            self.assertIn("math_ops.py::leaf_add", graph["math_ops.py::compute"])
            self.assertIn("service.go::helper", graph["service.go::Handle"])


if __name__ == "__main__":
    unittest.main()
