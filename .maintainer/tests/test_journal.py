#!/usr/bin/env python3
"""Tests for journal.py. From the repo root:

    python3 -m unittest discover -s .maintainer/tests
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOL = os.path.join(REPO, "journal.py")
THREADS = os.path.join(REPO, "threads.py")


class JournalTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = os.path.join(self.tmp.name, "doc-comments.json")
        self.journal = os.path.join(self.tmp.name, "doc-agent.jsonl")
        with open(self.store, "w", encoding="utf-8") as f:
            json.dump({"version": 1, "turn": 4, "threads": [
                {"id": "t1", "anchor": {"snippet": "old words", "heading": "Intro"},
                 "messages": [{"author": "user", "body": "fix it", "ts": 1, "turn": 4}]},
                {"id": "t2", "anchor": {"snippet": "old words"},
                 "messages": [{"author": "user", "body": "and this", "ts": 1, "turn": 4}]},
            ]}, f)

    def tearDown(self):
        self.tmp.cleanup()

    def run_tool(self, *args, stdin=None):
        return subprocess.run([sys.executable, TOOL, self.store] + list(args),
                              capture_output=True, text=True, input=stdin)

    def lines(self):
        if not os.path.exists(self.journal):
            return []
        with open(self.journal, encoding="utf-8") as f:
            return [json.loads(line) for line in f]

    def test_reply_is_stamped_with_time_and_turn(self):
        before = time.time_ns() // 1_000_000
        r = self.run_tool("reply", "t1", "Tightening it: the clause repeats.")
        self.assertEqual(r.returncode, 0, r.stderr)
        [event] = self.lines()
        self.assertEqual(event["thread"], "t1")
        self.assertEqual(event["body"], "Tightening it: the clause repeats.")
        self.assertEqual(event["turn"], 4)
        self.assertGreaterEqual(event["ts"], before)
        self.assertNotIn("status", event)

    def test_the_terminal_with_or_without_words(self):
        self.run_tool("reply", "t1", "Tightened it; the diff is there.", "--terminal")
        r = self.run_tool("reply", "t2", "--terminal")
        self.assertEqual(r.returncode, 0, r.stderr)
        said, shown = self.lines()
        self.assertEqual((said["body"], said["via"]), ("Tightened it; the diff is there.", "terminal"))
        self.assertEqual(shown, {"thread": "t2", "via": "terminal", "ts": shown["ts"], "turn": 4})
        r = subprocess.run([sys.executable, THREADS, self.store, "--all"], capture_output=True, text=True)
        self.assertIn("0 sent, 2 answered\n", r.stdout)
        self.assertIn("t2  answered  ", r.stdout)

    def test_a_reply_needs_words_away_from_the_terminal(self):
        r = self.run_tool("reply", "t1")
        self.assertEqual(r.returncode, 2)
        self.assertIn("--terminal", r.stderr)
        self.assertEqual(self.lines(), [])

    def test_a_reply_is_a_sentence_or_two(self):
        with open(self.store, encoding="utf-8") as f:
            store = json.load(f)
        store["threads"][0]["ref"] = 7
        with open(self.store, "w", encoding="utf-8") as f:
            json.dump(store, f)
        self.assertEqual(self.run_tool("reply", "t1", "x" * 500).returncode, 0)
        for body, said in (("x" * 501, "runs 501 characters, past 500"),
                           ("Yes.\n\nThe rest of it.", "is in paragraphs"),
                           ("Yes.\n \nThe rest of it.", "is in paragraphs")):
            for extra in ([], ["--terminal"]):
                r = self.run_tool("reply", "t1", body, *extra)
                self.assertEqual(r.returncode, 2, (body, extra))
                self.assertIn(said, r.stderr)
                self.assertIn("nothing was written", r.stderr)
                self.assertIn("your own message to the user in this session, write the line anchor:7 "
                              "by itself as a paragraph, which links your answer to the thread, and your full "
                              "answer below it", r.stderr)
                self.assertIn("--terminal", r.stderr)
        r = self.run_tool("reply", "t2", "x" * 501)
        self.assertIn("write the thread's reference as threads.py prints it by itself", r.stderr)
        self.assertEqual(len(self.lines()), 1, "a refused reply writes nothing")

    def test_no_statuses(self):
        for gone in ("resolve", "ask", "block"):
            self.assertEqual(self.run_tool(gone, "t1").returncode, 2)
        self.assertEqual(self.lines(), [])

    def test_text_from_stdin_keeps_quotes(self):
        text = 'Using "now" and it\'s shorter.\nSecond line.'
        r = self.run_tool("reply", "t1", "-", stdin=text + "\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.lines()[0]["body"], text)

    def test_anchor_repoints_several_threads_in_one_write(self):
        r = self.run_tool("anchor", "t1", "t2", "--snippet", "new words", "--heading", "Intro")
        self.assertEqual(r.returncode, 0, r.stderr)
        events = self.lines()
        self.assertEqual([e["thread"] for e in events], ["t1", "t2"])
        self.assertEqual(events[0]["anchor"], {"snippet": "new words", "heading": "Intro"})
        self.assertEqual(events[0]["ts"], events[1]["ts"])

    def test_occurrence_is_a_count(self):
        self.run_tool("anchor", "t1", "--snippet", "Answer: waiting.", "--heading", "Proposals",
                      "--occurrence", "2")
        self.assertEqual(self.lines()[0]["anchor"],
                         {"snippet": "Answer: waiting.", "heading": "Proposals", "occurrence": 2})
        for bad in ("0", "-1", "two", ""):
            r = self.run_tool("anchor", "t1", "--snippet", "x", "--occurrence", bad)
            self.assertEqual(r.returncode, 2, bad)
            self.assertIn("--occurrence", r.stderr)
        self.assertEqual(len(self.lines()), 1)

    def test_review_anchor_fields(self):
        self.run_tool("anchor", "t1", "--snippet", "if x:", "--path", "src/a.py",
                      "--side", "new", "--line", "42")
        self.assertEqual(self.lines()[0]["anchor"],
                         {"snippet": "if x:", "path": "src/a.py", "side": "new", "line": "42"})

    def test_empty_side_and_line_clear_them_for_a_quote_on_prose(self):
        self.run_tool("anchor", "t1", "--snippet", "the hand-back", "--path", "contract.md",
                      "--side", "", "--line", "")
        self.assertEqual(self.lines()[0]["anchor"],
                         {"snippet": "the hand-back", "path": "contract.md", "side": "", "line": ""})

    def test_title(self):
        self.run_tool("title", "t1", "Tighten wording")
        self.assertEqual(self.lines()[0]["title"], "Tighten wording")

    def test_unknown_thread_fails_and_writes_nothing(self):
        r = self.run_tool("anchor", "t1", "t9", "--snippet", "x")
        self.assertEqual(r.returncode, 1)
        self.assertIn("t9", r.stderr)
        self.assertEqual(self.lines(), [])

    def test_missing_store_fails_and_is_never_created(self):
        os.remove(self.store)
        r = self.run_tool("reply", "t1", "hi")
        self.assertEqual(r.returncode, 1)
        self.assertFalse(os.path.exists(self.store))
        self.assertFalse(os.path.exists(self.journal))

    def test_usage_errors(self):
        self.assertEqual(self.run_tool("reply", "t1", "   ").returncode, 2)
        self.assertEqual(self.run_tool("anchor", "t1", "--snippet", "x", "--line", "4a").returncode, 2)
        self.assertEqual(subprocess.run([sys.executable, TOOL, os.path.join(self.tmp.name, "doc.md"), "reply", "t1", "x"],
                                        capture_output=True).returncode, 2)

    def test_what_it_writes_reads_back_through_the_merge(self):
        self.run_tool("reply", "t1", "Done.")
        r = subprocess.run([sys.executable, THREADS, self.store, "--all"], capture_output=True, text=True)
        self.assertIn("t1  answered", r.stdout)
        self.assertIn("t2  sent", r.stdout)
        self.assertIn("1 sent, 1 answered", r.stdout)


if __name__ == "__main__":
    unittest.main()
