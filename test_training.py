import unittest

from rating import compute_ratings
from training import DRILL_IDS, FOCUS_IDS, catalog, coach_notes, progress_board

SINCE = "2026-11-12 00:00:00"


def _m(mid, day, side_a, side_b, winner, sets):
    return {"id": mid, "played_at": f"{day} 20:00:00", "side_a": side_a, "side_b": side_b, "winner": winner, "set_scores": sets}


def _notes(matches, member_id=1, name="An"):
    return coach_notes(matches, compute_ratings(matches)["deltas"], member_id, name, SINCE)


class CatalogTests(unittest.TestCase):
    def test_every_focus_has_two_drills_with_search_links(self):
        self.assertEqual(len(FOCUS_IDS), len(set(FOCUS_IDS)))
        self.assertEqual(len(DRILL_IDS), len(set(DRILL_IDS)))
        for focus in catalog():
            self.assertEqual(len(focus["drills"]), 2, focus["id"])
            for drill in focus["drills"]:
                self.assertTrue(drill["tiktok"].startswith("https://www.tiktok.com/search/video?q="))
                self.assertTrue(drill["youtube"].startswith("https://www.youtube.com/results?search_query="))
                self.assertFalse(drill["tiktok_chosen"])
                self.assertTrue(drill["how"] and drill["title"])

    def test_every_drill_names_its_technique_and_has_three_searches(self):
        for focus in catalog():
            for drill in focus["drills"]:
                self.assertTrue(drill["term"] and drill["term_en"], drill["id"])
                self.assertEqual(len(drill["searches"]), 3, drill["id"])
                self.assertEqual(drill["searches"][0]["label"], "Cách làm")
                self.assertEqual(drill["searches"][-1]["label"], "Video quốc tế")
                self.assertTrue(drill["searches"][-1]["query"].startswith("badminton "))
                for s in drill["searches"]:
                    self.assertTrue(s["tiktok"].startswith("https://www.tiktok.com/search/video?q="))
                    self.assertTrue(s["youtube"].startswith("https://www.youtube.com/results?search_query="))
                self.assertEqual(drill["tiktok_search"], drill["searches"][0]["tiktok"])
        queries = [s["query"] for f in catalog() for d in f["drills"] for s in d["searches"]]
        self.assertEqual(len(queries), len(set(queries)))

    def test_owner_videos_replace_the_search(self):
        video = "https://www.tiktok.com/@coach/video/123"
        drills = {d["id"]: d for f in catalog({"serve-short": {"tiktok": video, "youtube": ""}}) for d in f["drills"]}
        self.assertEqual(drills["serve-short"]["tiktok"], video)
        self.assertTrue(drills["serve-short"]["tiktok_chosen"])
        self.assertFalse(drills["serve-short"]["youtube_chosen"])
        self.assertFalse(drills["serve-return"]["tiktok_chosen"])


class CoachTests(unittest.TestCase):
    def test_no_matches_no_notes(self):
        r = _notes([])
        self.assertEqual(r["notes"], [])
        self.assertEqual(r["progress"]["matches"], 0)

    def test_close_losses_point_to_the_end_of_the_game(self):
        games = [_m(i, "2026-12-0%d" % i, [1], [2], "B", [[19, 21]]) for i in range(1, 4)]
        r = _notes(games)
        focus = [n for n in r["notes"] if n["tone"] == "focus"]
        self.assertEqual(len(focus), 1)
        self.assertIn("3 ván thua", focus[0]["text"])
        self.assertTrue(focus[0]["question"])
        self.assertEqual(r["suggested"][:2], ["endgame", "stamina"])
        # Few matches: says so instead of pretending to know.
        self.assertTrue(any("mới có 3 trận" in n["text"] for n in r["notes"]))

    def test_heavy_losses_and_turned_matches(self):
        games = [
            _m(1, "2026-12-01", [1], [2], "B", [[8, 21]]),
            _m(2, "2026-12-02", [1], [2], "B", [[21, 15], [9, 21], [10, 21]]),
            _m(3, "2026-12-03", [1], [2], "B", [[21, 17], [15, 21], [18, 21]]),
        ]
        r = _notes(games)
        texts = " | ".join(n["text"] for n in r["notes"])
        self.assertIn("3 ván thua cách từ 10 điểm", texts)
        self.assertIn("2 lần thắng ván đầu", texts)
        self.assertIn("serve", r["suggested"])

    def test_progress_and_a_win_over_a_stronger_side(self):
        # Bình (2) beats Chi (3) four times first, then An (1) beats Bình.
        games = [_m(i, "2026-12-01", [2], [3], "A", [[21, 10 + i]]) for i in range(1, 5)]
        games += [_m(10, "2026-12-05", [1], [2], "A", [[21, 19]]), _m(11, "2026-12-06", [1], [3], "A", [[21, 12]])]
        r = _notes(games)
        good = [n["text"] for n in r["notes"] if n["tone"] == "good"]
        self.assertTrue(any(t.startswith("30 ngày qua An +") for t in good), good)
        self.assertTrue(any("thắng 1 trận trước đội có điểm cao hơn" in t for t in good), good)
        self.assertEqual(r["notes"][0]["tone"], "good")  # good news first

    def test_doubles_much_better_than_singles(self):
        games = [_m(i, "2026-12-01", [1, 4], [2, 3], "A", [[21, 15]]) for i in range(1, 4)]
        games += [_m(10 + i, "2026-12-02", [1], [2], "B", [[15, 21]]) for i in range(1, 4)]
        r = _notes(games)
        self.assertTrue(any("Đánh đôi An thắng 100%, đánh đơn 0%" in n["text"] for n in r["notes"]))
        self.assertIn("footwork", r["suggested"])

    def test_matches_before_the_window_do_not_count_as_progress(self):
        games = [_m(1, "2026-10-01", [1], [2], "A", [[21, 5]]), _m(2, "2026-10-02", [1], [2], "A", [[21, 6]])]
        r = _notes(games)
        self.assertEqual(r["progress"]["matches"], 0)
        self.assertFalse(any(n["text"].startswith("30 ngày qua") for n in r["notes"]))


class ProgressBoardTests(unittest.TestCase):
    def test_everyone_starts_the_window_at_zero(self):
        old = [_m(i, "2026-10-01", [1], [2], "A", [[21, 5]]) for i in range(1, 6)]  # An far ahead before
        recent = [_m(10, "2026-12-01", [2], [1], "A", [[21, 18]]), _m(11, "2026-12-02", [2], [3], "A", [[21, 18]])]
        matches = old + recent
        board = progress_board(matches, compute_ratings(matches)["deltas"], SINCE, [1, 2, 3])
        self.assertEqual(board[0]["member_id"], 2)
        self.assertEqual((board[0]["matches"], board[0]["wins"], board[0]["rank"]), (2, 2, 1))
        self.assertGreater(board[0]["change"], 0)
        self.assertEqual({r["member_id"] for r in board}, {1, 2, 3})
        # Hidden players are left out.
        self.assertEqual({r["member_id"] for r in progress_board(matches, compute_ratings(matches)["deltas"], SINCE, [1, 3])}, {1, 3})


if __name__ == "__main__":
    unittest.main()
