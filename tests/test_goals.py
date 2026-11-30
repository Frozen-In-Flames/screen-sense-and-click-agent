"""Tests for goal parsing and the goal graph (goals.py).

The same NLTK phrase pipeline that generates sentences parses goal
statements into noun phrases (things) and verb phrases (actions).
Goals sharing a noun phrase connect; the goal that targets the shared
phrase runs before the goal that only names it as context.
"""

import unittest

from screen_sense.goals import execution_order, goal_edges, parse_goal


class TestParseGoal(unittest.TestCase):
    def test_parse_extracts_things_and_actions(self):
        goal = parse_goal("open the settings panel")
        self.assertIn("the settings panel", goal.noun_phrases)
        self.assertTrue(any("open" in vp for vp in goal.verb_phrases))
        self.assertEqual(goal.primary_noun_phrase, "the settings panel")

    def test_criterion_derived_from_primary_noun_phrase(self):
        self.assertEqual(parse_goal("open the settings panel").criterion,
                         "settings")
        self.assertEqual(
            parse_goal("click the save button in the settings panel").criterion,
            "save",
        )

    def test_explicit_find_overrides_derived_criterion(self):
        goal = parse_goal("open the settings panel", find="Preferences")
        self.assertEqual(goal.criterion, "Preferences")


class TestGoalGraph(unittest.TestCase):
    def test_connected_goals_reorder_from_shared_noun_phrase(self):
        """Wrong-order input: the opener is derived to run first."""
        goals = [
            parse_goal("click the save button in the settings panel"),
            parse_goal("open the settings panel"),
        ]
        order, edges = execution_order(goals)
        self.assertEqual(order, [1, 0])
        self.assertEqual(len(edges), 1)
        self.assertEqual(edges[0].before, 1)
        self.assertEqual(edges[0].after, 0)
        self.assertEqual(edges[0].shared, "the settings panel")

    def test_already_ordered_goals_keep_order(self):
        goals = [
            parse_goal("open the settings panel"),
            parse_goal("click the save button in the settings panel"),
        ]
        order, edges = execution_order(goals)
        self.assertEqual(order, [0, 1])
        self.assertEqual(len(edges), 1)

    def test_unrelated_goals_have_no_edges_and_keep_order(self):
        """Negative control: no shared noun phrase, no reordering."""
        goals = [
            parse_goal("open the settings panel"),
            parse_goal("water the plants"),
        ]
        order, edges = execution_order(goals)
        self.assertEqual(edges, [])
        self.assertEqual(order, [0, 1])

    def test_single_goal_no_edges(self):
        order, edges = execution_order([parse_goal("open the settings panel")])
        self.assertEqual(order, [0])
        self.assertEqual(edges, [])


if __name__ == "__main__":
    unittest.main()
