import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


TOOL = Path(__file__).resolve().parents[2] / "threads.py"


def user(body, ts, turn=None):
    message = {"author": "user", "body": body, "ts": ts}
    if turn is not None:
        message["turn"] = turn
    return message


def review_thread(thread_id, *messages):
    return {
        "id": thread_id,
        "title": "Check the return value",
        "anchor": {"path": "src/example.py", "side": "old", "line": "17",
                   "snippet": "return result", "context": "The fallback branch"},
        "anchor_status": "lost",
        "messages": list(messages),
    }


class ReviewThreadsTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = Path(directory.name) / "topic-comments.json"
        self.journal = self.store.with_name("topic-agent.jsonl")

    def write_store(self, *threads):
        self.store.write_text(json.dumps({"version": 1, "turn": 3, "threads": threads}),
                              encoding="utf-8")

    def write_journal(self, *events):
        self.journal.write_text("".join(json.dumps(event) + "\n" for event in events),
                                encoding="utf-8")

    def listing(self, *args):
        result = subprocess.run([sys.executable, str(TOOL), str(self.store), *args],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def test_pending_listing_hides_drafts_and_keeps_the_sent_request(self):
        self.write_store(
            review_thread("sent", user("Check the fallback", 100, 1), user("Draft follow-up", 300)),
            review_thread("draft", user("Draft-only comment", 200)),
        )
        output = self.listing().stdout
        self.assertIn("1 threads: 1 sent, 0 answered", output)
        self.assertIn("=== sent [sent] Check the return value", output)
        self.assertIn("path: src/example.py\nside: old\nline: 17", output)
        self.assertIn("snippet: return result\ncontext: The fallback branch\nanchor status: lost", output)
        self.assertIn("[user turn 1] Check the fallback", output)
        self.assertNotIn("Draft", self.listing("--all").stdout)
        self.assertNotIn("Draft", output)
        self.assertIn("no thread matches draft", self.listing("--thread", "draft").stdout)
        self.assertFalse(self.journal.exists())

    def test_answered_only_show_with_all(self):
        terminal = review_thread("terminal", user("Which input?", 100, 1))
        terminal["ref"] = 14
        self.write_store(
            review_thread("done", user("Close this", 100, 1), user("Unsent change of mind", 300)),
            terminal,
        )
        self.write_journal(
            {"thread": "done", "body": "Closed it.", "ts": 200},
            {"thread": "terminal", "via": "terminal", "ts": 200},
        )
        output = self.listing().stdout
        self.assertIn("2 threads: 0 sent, 2 answered", output)
        self.assertNotIn("===", output)
        # Every thread, one line each, with its anchor status when not ok.
        index = self.listing("--all").stdout
        self.assertIn("done  answered  lost  src/example.py:17 (old) | return result\n", index)
        self.assertIn("terminal  anchor:14  answered  lost  src/example.py:17 (old) | return result\n", index)
        self.assertNotIn("Unsent change of mind", index)
        one_thread = self.listing("--thread", "done").stdout
        self.assertIn("=== done [answered]", one_thread)
        self.assertNotIn("=== terminal", one_thread)
        self.assertNotIn("Unsent change of mind", one_thread)
        # What was said is in the terminal, under the reference printed here.
        terminal = self.listing("--thread", "terminal").stdout
        self.assertIn("=== terminal [answered] Check the return value\nref: anchor:14\n", terminal)
        self.assertIn("[agent] (in the terminal)", terminal)

    def test_words_beside_the_way_to_the_terminal(self):
        self.write_store(review_thread("t1", user("Show me the call", 100, 1)))
        self.write_journal(
            {"thread": "t1", "body": "Printed the call site.", "via": "terminal", "ts": 200},
        )
        self.assertIn("[agent] Printed the call site. (in the terminal)",
                      self.listing("--thread", "t1").stdout)

    def test_sent_follow_up_sends_it_again_and_keeps_the_conversation(self):
        self.write_store(review_thread("t1", user("First request", 100, 1),
                                       user("[Confirm] Decision: Keep the fallback", 300, 2)))
        self.write_journal(
            {"thread": "t1", "body": "First reply", "ts": 200, "turn": 1},
        )
        output = self.listing().stdout
        self.assertIn("=== t1 [sent]", output)
        self.assertIn("[user turn 1] First request\n"
                      "[agent turn 1] First reply\n"
                      "[user turn 2] [Confirm] Decision: Keep the fallback\n", output)
        self.write_journal(
            {"thread": "t1", "body": "First reply", "ts": 200, "turn": 1},
            {"thread": "t1", "body": "Kept the fallback.", "ts": 400, "turn": 2},
        )
        self.assertIn("0 sent, 1 answered", self.listing().stdout)

    def test_anchor_and_title_events_merge_in_order_and_torn_append_is_skipped(self):
        edit = "[Edit]\n<del>Old</del><ins>New</ins> message\n[/Edit]"
        item = review_thread("t1", user(edit, 100, 1))
        item["anchor"] = {"path": "(commit message)", "snippet": "Old message"}
        self.write_store(item)
        self.write_journal(
            {"thread": "discarded", "body": "Earlier thread"},
            {"thread": "t1", "title": "Improve commit wording", "anchor": {"snippet": "New message"}},
            {"thread": "t1", "anchor": {"heading": "Commit"}, "anchor_status": "moved"},
        )
        with self.journal.open("a", encoding="utf-8") as handle:
            handle.write('{"thread":')
        before = (self.store.read_bytes(), self.journal.read_bytes())
        result = self.listing()
        self.assertIn("warning:", result.stderr)
        self.assertIn("=== t1 [sent] Improve commit wording", result.stdout)
        self.assertIn("path: (commit message)\nheading: Commit\nsnippet: New message", result.stdout)
        self.assertIn("anchor status: moved", result.stdout)
        self.assertIn(edit, result.stdout)
        self.assertNotIn("Earlier thread", result.stdout)
        self.assertEqual((self.store.read_bytes(), self.journal.read_bytes()), before)

    def test_round_lists_the_latest_send_answered_ones_included(self):
        self.write_store(
            review_thread("old", user("Earlier ask", 100, 2)),
            review_thread("done", user("Rename it", 300, 3)),
            review_thread("open", user("And this", 300, 3)),
            review_thread("draft", user("Not sent yet", 300)),
        )
        self.write_journal(
            {"thread": "old", "body": "Done before.", "ts": 200, "turn": 2},
            {"thread": "done", "body": "Renamed, before the commit.", "ts": 400, "turn": 3},
        )
        output = self.listing("--round").stdout
        self.assertIn("=== done [answered]", output)
        self.assertIn("[agent turn 3] Renamed, before the commit.", output)
        self.assertIn("=== open [sent]", output)
        self.assertNotIn("=== old", output)
        self.assertNotIn("Not sent yet", output)

    def test_a_message_begun_before_a_reply_was_shown_says_so(self):
        waiting = review_thread("waiting", user("Why twelve?", 100, 1))
        waiting["ref"] = 7
        stamped = user("Also name it.", 300, 2)
        stamped["unseen_replies"] = ["waiting"]
        draft = user("Unsent thought.", 400)
        draft["unseen_replies"] = ["waiting"]
        self.write_store(waiting, review_thread("new", stamped, draft))
        output = self.listing().stdout
        self.assertIn("[user turn 2, begun before your reply on anchor:7 was shown to the user, "
                      "so they may have written it without seeing that reply] Also name it.", output)
        self.assertIn("[user turn 1] Why twelve?", output)
        self.assertNotIn("Unsent thought.", output)

    def test_a_draft_is_held_not_gone(self):
        self.write_store(review_thread("draft", user("Not sent yet", 300)))
        self.write_journal({"thread": "draft", "title": "Early title"})
        result = self.listing()
        self.assertEqual(result.stderr, "")
        self.assertIn("0 threads: 0 sent, 0 answered", result.stdout)

    def test_missing_store_does_not_create_files(self):
        self.assertIn("no store yet: no threads", self.listing().stdout)
        self.assertFalse(self.store.exists())
        self.assertFalse(self.journal.exists())
