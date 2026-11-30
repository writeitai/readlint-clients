"""Verify the fictional tutorial's HTTP behavior independently of prose checks."""

import unittest

from demo import local_server, request, run_demo


class ReleaseTests(unittest.TestCase):
    def test_failed_readiness_preserves_selection_and_previous(self) -> None:
        with local_server() as origin:
            _, initial = request(origin, "GET", "/version")
            status, rejected = request(origin, "POST", "/switch/green")
            self.assertEqual(status, 409)
            self.assertEqual(rejected, initial)
            self.assertEqual(request(origin, "GET", "/version"), (200, initial))

    def test_readiness_does_not_switch_and_repeated_switch_keeps_rollback(self) -> None:
        with local_server() as origin:
            _, ready = request(origin, "POST", "/fixture/green-ready")
            self.assertEqual((ready["active"], ready["previous"]), ("blue", None))
            status, switched = request(origin, "POST", "/switch/green")
            self.assertEqual(status, 200)
            self.assertEqual(
                (switched["version"], switched["previous"]), ("v2", "blue")
            )
            self.assertEqual(request(origin, "POST", "/switch/green"), (409, switched))
            status, rolled_back = request(origin, "POST", "/rollback")
            self.assertEqual(status, 200)
            self.assertEqual(
                (rolled_back["active"], rolled_back["version"]), ("blue", "v1")
            )
            self.assertIsNone(rolled_back["previous"])

    def test_rollback_without_a_previous_release_does_not_change_state(self) -> None:
        with local_server() as origin:
            _, initial = request(origin, "GET", "/version")
            self.assertEqual(request(origin, "POST", "/rollback"), (409, initial))

    def test_unknown_routes_do_not_change_state(self) -> None:
        with local_server() as origin:
            _, initial = request(origin, "GET", "/version")
            for method, path in [("GET", "/switch/green"), ("POST", "/switch/red")]:
                self.assertEqual(request(origin, method, path), (404, initial))

    def test_each_server_is_disposable_and_loopback_only(self) -> None:
        with local_server() as origin:
            self.assertTrue(origin.startswith("http://127.0.0.1:"))
            request(origin, "POST", "/fixture/green-ready")
            request(origin, "POST", "/switch/green")
        with local_server() as origin:
            _, state = request(origin, "GET", "/version")
            self.assertEqual(state["active"], "blue")
            self.assertEqual(state["ready"], {"blue": True, "green": False})

    def test_complete_walkthrough_returns_all_observed_versions(self) -> None:
        receipts = run_demo()
        self.assertEqual(
            [r["status"] for r in receipts], [200, 409, 200, 200, 200, 200, 200]
        )
        self.assertEqual(
            [r["version"] for r in receipts], ["v1", "v1", "v1", "v2", "v2", "v1", "v1"]
        )


if __name__ == "__main__":
    unittest.main()
