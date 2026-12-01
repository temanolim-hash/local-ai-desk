import unittest

import launcher_gui


class LauncherGuiTests(unittest.TestCase):
    def test_builds_local_url_for_default_and_wildcard_binds(self):
        self.assertEqual(
            launcher_gui.LauncherWindow._make_web_url([]),
            "http://127.0.0.1:5000",
        )
        self.assertEqual(
            launcher_gui.LauncherWindow._make_web_url(
                ["--web-host", "0.0.0.0", "--web-port=5123"]
            ),
            "http://127.0.0.1:5123",
        )
        self.assertEqual(
            launcher_gui.LauncherWindow._make_web_url(
                ["--web-host", "::", "--web-port", "7000"]
            ),
            "http://[::1]:7000",
        )


if __name__ == "__main__":
    unittest.main()
