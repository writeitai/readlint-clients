import unittest

from refresh import Clock, Shelf, run_demo


class PreviewPolicyTests(unittest.TestCase):
    def test_observed_timeline(self) -> None:
        rows = run_demo()
        self.assertEqual([row["second"] for row in rows], [0, 2, 4, 5, 6])
        self.assertEqual([row["source"] for row in rows], ["v1"] + ["v2"] * 4)
        self.assertEqual([row["manual"] for row in rows], ["v1"] * 4 + ["v2"])
        self.assertEqual([row["timed"] for row in rows], ["v1"] * 3 + ["v2"] * 2)

    def test_manual_read_stays_saved_until_refresh(self) -> None:
        clock = Clock()
        shelf = Shelf(clock)
        shelf.source = "v2"
        clock.second = 100
        self.assertEqual(shelf.read_manual(), "v1")
        shelf.refresh_manual()
        self.assertEqual(shelf.read_manual(), "v2")
        shelf.source = "v3"
        self.assertEqual(shelf.read_manual(), "v2")

    def test_timed_refresh_is_lazy_and_inclusive(self) -> None:
        clock = Clock()
        shelf = Shelf(clock)
        shelf.source = "v2"
        clock.second = 4
        self.assertEqual(shelf.read_timed(), "v1")
        clock.second = 5
        self.assertEqual(shelf.timed, "v1")
        self.assertEqual(shelf.read_timed(), "v2")
        shelf.source = "v3"
        clock.second = 9
        self.assertEqual(shelf.read_timed(), "v2")
        clock.second = 10
        self.assertEqual(shelf.read_timed(), "v3")

    def test_manual_refresh_does_not_reset_timer(self) -> None:
        clock = Clock()
        shelf = Shelf(clock)
        clock.second = 4
        shelf.source = "v2"
        shelf.refresh_manual()
        self.assertEqual(shelf.read_manual(), "v2")
        self.assertEqual(shelf.read_timed(), "v1")
        clock.second = 5
        self.assertEqual(shelf.read_timed(), "v2")

    def test_each_run_starts_fresh(self) -> None:
        self.assertEqual(run_demo(), run_demo())


if __name__ == "__main__":
    unittest.main()
