import io
import unittest

from git_rewind import ui


class PickerTests(unittest.TestCase):
    def run_pick(self, keys, count=3, rows=24):
        it = iter(keys)
        out = io.StringIO()
        result = ui.pick(count,
                         lambda i, sel, w: "row%d%s" % (i, "*" if sel else ""),
                         lambda i, w: ["preview%d" % i],
                         "footer", read=lambda: next(it), out=out, rows=rows)
        return result, out.getvalue()

    def test_down_down_enter(self):
        self.assertEqual(self.run_pick(["down", "down", "enter"])[0], 2)

    def test_up_wraps_to_last(self):
        self.assertEqual(self.run_pick(["up", "enter"])[0], 2)

    def test_quit_returns_none(self):
        self.assertIsNone(self.run_pick(["quit"])[0])

    def test_unknown_keys_are_ignored(self):
        self.assertEqual(self.run_pick(["other", "down", "other", "enter"])[0], 1)

    def test_preview_follows_selection_and_cursor_is_restored(self):
        _, text = self.run_pick(["down", "enter"])
        self.assertIn("preview1", text)
        self.assertTrue(text.startswith("\033[?25l"))
        self.assertTrue(text.endswith("\033[?25h"))

    def test_long_lists_scroll_in_a_small_window(self):
        picked, text = self.run_pick(["down"] * 30 + ["enter"], count=50, rows=14)
        self.assertEqual(picked, 30)
        self.assertIn("(31/50)", text)

    def test_clip(self):
        self.assertEqual(ui.clip("short", 10), "short")
        self.assertLessEqual(len(ui.clip("x" * 50, 10)), 10)


if __name__ == "__main__":
    unittest.main()
