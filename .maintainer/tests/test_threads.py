#!/usr/bin/env python3
"""Tests for threads.py on a document's store. From the repo root:

    python3 -m unittest discover -s .maintainer/tests
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOL = os.path.join(REPO, "threads.py")


def user(body, ts, turn=None):
    m = {"author": "user", "body": body, "ts": ts}
    if turn is not None:
        m["turn"] = turn
    return m


def thread(tid, snippet, messages, heading="Intro", context="", src=None, column=None, ref=None, occurrence=None):
    anchor = {"snippet": snippet, "context": context, "heading": heading}
    if src:
        anchor["src"] = src
    if column:
        anchor["column"] = column
    if occurrence:
        anchor["occurrence"] = occurrence
    t = {"id": tid, "title": "", "anchor": anchor, "anchor_status": "ok",
         "messages": messages}
    if ref is not None:
        t["ref"] = ref
    return t


class Pair:
    """A NAME-comments.json / NAME-agent.jsonl / NAME.md trio in a temp dir."""

    def __init__(self, tmp, name="doc"):
        self.store = os.path.join(tmp, name + "-comments.json")
        self.journal = os.path.join(tmp, name + "-agent.jsonl")
        self.doc = os.path.join(tmp, name + ".md")

    def write_store(self, threads, turn=3):
        with open(self.store, "w", encoding="utf-8") as f:
            json.dump({"version": 1, "turn": turn, "threads": threads}, f)

    def write_journal(self, lines):
        with open(self.journal, "w", encoding="utf-8") as f:
            for line in lines:
                f.write(line if isinstance(line, str) else json.dumps(line))
                f.write("\n")

    def write_doc(self, text):
        with open(self.doc, "w", encoding="utf-8") as f:
            f.write(text)

    def run(self, *args):
        return subprocess.run([sys.executable, TOOL, self.store] + list(args),
                              capture_output=True, text=True)


class ThreadsTest(unittest.TestCase):

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pair = Pair(tmp.name)

    # 1
    def test_user_only_thread_is_sent(self):
        edit = "[Edit]\nThe <del>old</del><ins>new</ins> text\n[/Edit]"
        self.pair.write_store([
            thread("t1", "The old text", [user(edit, 100, 1), user("prefer new", 100, 1)]),
        ], turn=1)
        r = self.pair.run()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stderr, "")
        self.assertEqual(r.stdout,
            "store: %s  turn 1  1 threads: 1 sent, 0 answered\n"
            "=== t1 [sent]\n"
            "heading: Intro\n"
            "snippet: The old text\n"
            "[user turn 1] %s\n"
            "[user turn 1] prefer new\n" % (self.pair.store, edit))

    def test_context_printed_when_the_store_has_it(self):
        self.pair.write_store([
            thread("t1", "phone", [user("a", 1, 1)], context="the phone view"),
            thread("t2", "a passage long enough to stand alone", [user("b", 2, 1)]),
        ])
        out = self.pair.run().stdout
        self.assertIn("snippet: phone\ncontext: the phone view\n", out)
        self.assertIn("snippet: a passage long enough to stand alone\n[user turn 1] b", out)
        self.assertEqual(out.count("context:"), 1)

    # 2
    def test_answered_not_listed(self):
        self.pair.write_store([thread("t1", "s", [user("do it", 100, 1)])])
        self.pair.write_journal([
            {"thread": "t1", "body": "Done.", "ts": 200, "turn": 1},
        ])
        r = self.pair.run()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, "store: %s  turn 3  1 threads: 0 sent, 1 answered\n" % self.pair.store)
        self.assertIn("t1  answered  Intro | s\n", self.pair.run("--all").stdout)

    # 3
    def test_user_follow_up_sends_it_again(self):
        self.pair.write_store([
            thread("t1", "s", [user("do it", 100, 1), user("not quite", 300, 2)]),
        ])
        self.pair.write_journal([
            {"thread": "t1", "body": "Done.", "ts": 200, "turn": 1},
        ])
        r = self.pair.run()
        self.assertIn("1 threads: 1 sent, 0 answered", r.stdout)
        self.assertIn("[user turn 1] do it\n[agent turn 1] Done.\n[user turn 2] not quite\n", r.stdout)
        self.assertIn("t1  sent  Intro", self.pair.run("--all").stdout)

    def test_drafts_are_left_out(self):
        # What the user has not sent yet: a comment, an edit, a reply's words.
        edit = "[Edit]\nThe <del>old</del><ins>new</ins> text\n[/Edit]"
        self.pair.write_store([
            thread("t1", "s", [user("do it", 100, 1), user("and one more thing", 300)]),
            thread("draft-comment", "Unsent", [user("not sent yet", 250)]),
            thread("draft-edit", "The old text", [user(edit, 260)]),
        ], turn=1)
        self.pair.write_journal([{"thread": "t1", "body": "Done.", "ts": 200, "turn": 1}])
        r = self.pair.run()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, "store: %s  turn 1  1 threads: 0 sent, 1 answered\n" % self.pair.store)
        listing = self.pair.run("--all").stdout
        self.assertIn("t1  answered  Intro | s\n", listing)
        self.assertNotIn("draft-", listing)
        one = self.pair.run("--thread", "t1").stdout
        self.assertIn("[agent turn 1] Done.", one)
        self.assertNotIn("and one more thing", one)

    # 4: a status from an older journal is not read
    def test_status_is_not_read(self):
        self.pair.write_store([thread("t1", "s", [user("do it", 100, 1)])])
        self.pair.write_journal([{"thread": "t1", "status": "resolved", "ts": 200, "turn": 1}])
        self.assertIn("1 threads: 1 sent, 0 answered", self.pair.run().stdout)

    # 4b: a thread prints the word that names it in the terminal
    def test_thread_prints_its_reference(self):
        self.pair.write_store([
            thread("t1", "The old text", [user("which scope?", 100, 1)], ref=14),
            thread("t2", "s", [user("b", 101, 1)]),
            thread("t3", "s", [user("c", 102, 1)], ref="14"),
            thread("t4", "s", [user("d", 103, 1)], ref=0),
        ], turn=1)
        r = self.pair.run()
        self.assertEqual(r.stderr, "")
        self.assertIn("=== t1 [sent]\nref: anchor:14\nheading: Intro\nsnippet: The old text\n", r.stdout)
        self.assertEqual(r.stdout.count("ref: "), 1)  # only a number makes one
        out = self.pair.run("--all").stdout
        self.assertIn("t1  anchor:14  sent  Intro | The old text\n", out)
        self.assertIn("t2  sent  Intro | s\n", out)

    # 4c: talked over in the terminal, the thread is answered with the way there
    def test_reply_in_the_terminal_answers_it(self):
        self.pair.write_store([
            thread("t1", "s", [user("do it", 100, 1)], ref=14),
            thread("t2", "s", [user("and this", 100, 1)], ref=15),
        ], turn=1)
        self.pair.write_journal([
            {"thread": "t1", "via": "terminal", "ts": 200, "turn": 1},
        ])
        r = self.pair.run()
        self.assertIn("2 threads: 1 sent, 1 answered", r.stdout)
        self.assertNotIn("=== t1", r.stdout)
        self.assertIn("t1  anchor:14  answered  Intro | s\n",
                      self.pair.run("--all").stdout)

    # 4d: the user's answer on the thread sends it again, the terminal in its history
    def test_follow_up_after_the_terminal_is_sent(self):
        self.pair.write_store([
            thread("t1", "s", [user("do it", 100, 1), user("per session", 300, 2)], ref=14),
        ], turn=2)
        self.pair.write_journal([
            {"thread": "t1", "via": "terminal", "ts": 200, "turn": 1},
        ])
        r = self.pair.run()
        self.assertIn("1 threads: 1 sent, 0 answered\n", r.stdout)
        self.assertIn("ref: anchor:14\n", r.stdout)
        self.assertIn("[user turn 1] do it\n[agent turn 1] (in the terminal)\n[user turn 2] per session\n",
                      r.stdout)

    # 4e: words beside the way to the terminal
    def test_reply_with_words_and_the_terminal(self):
        self.pair.write_store([
            thread("t1", "s", [user("show me the change", 100, 1), user("and the old one?", 400, 2)], ref=14),
        ], turn=2)
        self.pair.write_journal([
            {"thread": "t1", "body": "Tightened it.", "via": "terminal", "ts": 200, "turn": 1},
        ])
        r = self.pair.run()
        self.assertIn("1 threads: 1 sent, 0 answered\n", r.stdout)
        self.assertIn("[user turn 1] show me the change\n[agent turn 1] Tightened it. (in the terminal)\n"
                      "[user turn 2] and the old one?\n", r.stdout)

    # 5
    def test_image_thread_prints_src(self):
        self.pair.write_store([
            thread("t1", "the dock", [user("crop it", 1, 1)], src="assets/dock.png"),
        ])
        out = self.pair.run().stdout
        self.assertIn("snippet: the dock\nsrc: assets/dock.png\n[user turn 1] crop it\n", out)

    # 5b: a quote from a table cell names its row and its column
    def test_table_cell_thread_prints_row_and_column(self):
        self.pair.write_store([
            thread("t1", "Yes", [user("should be No", 1, 1)],
                   context="Search Yes Yes Works on every page", column="Beta"),
        ])
        out = self.pair.run().stdout
        self.assertIn("snippet: Yes\ncontext: Search Yes Yes Works on every page\n"
                      "column: Beta\n[user turn 1] should be No\n", out)

    # 5c: one of several blocks that read alike says which it is, and a
    # repoint's count reaches the printout through the merge
    def test_like_block_thread_prints_its_occurrence(self):
        self.pair.write_store([
            thread("t1", "Answer: waiting.", [user("yes, retake it", 1, 1)],
                   heading="Proposals", occurrence=2),
            thread("t2", "Answer: waiting.", [user("not tested", 2, 1)], heading="Proposals"),
        ])
        out = self.pair.run().stdout
        self.assertIn("=== t1 [sent]\nheading: Proposals\nsnippet: Answer: waiting.\n"
                      "occurrence: 2\n[user turn 1] yes, retake it\n", out)
        self.assertIn("=== t2 [sent]\nheading: Proposals\nsnippet: Answer: waiting.\n"
                      "[user turn 1] not tested\n", out)
        self.pair.write_journal([{"thread": "t2", "anchor": {"snippet": "Answer: pending.", "occurrence": 3},
                                  "ts": 5, "turn": 1}])
        out = self.pair.run().stdout
        self.assertIn("snippet: Answer: pending.\noccurrence: 3\n", out)

    # 6
    def test_malformed_journal_line_skipped_with_warning(self):
        self.pair.write_store([thread("t1", "s", [user("do it", 100, 1)])])
        self.pair.write_journal([
            "{not json",
            {"thread": "t1", "body": "Done.", "ts": 200, "turn": 1},
        ])
        r = self.pair.run()
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stderr.count("warning:"), 1)
        self.assertIn("%s:1: malformed line skipped" % self.pair.journal, r.stderr)
        self.assertIn("0 sent", r.stdout)

    # 7
    def test_missing_journal_means_no_events(self):
        self.pair.write_store([thread("t1", "s", [user("do it", 100, 1)])])
        self.assertFalse(os.path.exists(self.pair.journal))
        r = self.pair.run()
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stderr, "")
        self.assertIn("1 threads: 1 sent, 0 answered\n=== t1", r.stdout)

    # 8
    def test_missing_store(self):
        r = self.pair.run()
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, "no store yet: no threads\n")
        self.assertEqual(r.stderr, "")

    # 9
    def test_sweep_matches_rendered_text(self):
        self.pair.write_store([
            thread("t1", "The relay runs on a machine you own, and the config key is hubUrl.",
                   [user("a", 1, 1)]),
            thread("t2", "This sentence was deleted.", [user("b", 2, 1)]),
            thread("t3", "a dock", [user("c", 3, 1)], src="assets/dock.png"),
        ])
        self.pair.write_journal([{"thread": "t2", "body": "ok", "ts": 9, "turn": 1}])
        self.pair.write_doc(
            "# Title\n\n"
            "The **relay** runs on a [machine you\n"
            "own](https://example.com), and the config key is `hubUrl`.\n\n"
            "![a dock](assets/dock.png)\n")
        r = self.pair.run("--sweep", self.pair.doc)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout,
            "t2  answered  This sentence was deleted.\n"
            "sweep: 1 of 2 anchors orphaned\n")

    # 10
    def test_sweep_uses_journal_anchor(self):
        self.pair.write_store([thread("t1", "old wording", [user("a", 1, 1)])])
        self.pair.write_doc("Some new wording here.\n")
        self.assertIn("t1  sent  old wording\nsweep: 1 of 1", self.pair.run("--sweep", self.pair.doc).stdout)
        self.pair.write_journal([{"thread": "t1", "anchor": {"snippet": "new wording"}, "ts": 5, "turn": 1}])
        self.assertEqual(self.pair.run("--sweep", self.pair.doc).stdout, "sweep: 0 of 1 anchors orphaned\n")
        self.assertIn("snippet: new wording", self.pair.run().stdout)

    # --round: what the latest send handed over, answered or not
    def test_round_lists_the_latest_send_answered_ones_included(self):
        self.pair.write_store([
            thread("old", "s", [user("earlier ask", 100, 2)]),
            thread("done", "s", [user("do it", 300, 3)]),
            thread("open", "s", [user("and this", 300, 3)]),
            thread("back", "s", [user("first", 100, 2), user("follow-up", 300, 3)]),
        ], turn=3)
        self.pair.write_journal([
            {"thread": "old", "body": "Done before.", "ts": 200, "turn": 2},
            {"thread": "back", "body": "First answer.", "ts": 200, "turn": 2},
            {"thread": "done", "body": "Done, before its change.", "ts": 400, "turn": 3},
        ])
        out = self.pair.run("--round").stdout
        self.assertIn("=== done", out)
        self.assertIn("[user turn 3] do it\n[agent turn 3] Done, before its change.\n", out)
        self.assertIn("=== open", out)
        self.assertIn("=== back", out)
        self.assertNotIn("=== old", out)
        self.assertEqual(self.pair.run("--all", "--round").returncode, 2)

    def test_one_thread_in_any_state(self):
        self.pair.write_store([
            thread("t1", "s", [user("do it", 100, 1)], ref=14),
            thread("t2", "s", [user("and this", 100, 1)]),
        ], turn=1)
        self.pair.write_journal([{"thread": "t1", "body": "Done.", "ts": 200, "turn": 1}])
        out = self.pair.run("--thread", "t1").stdout
        self.assertIn("=== t1 [answered]\nref: anchor:14\nheading: Intro\nsnippet: s\n"
                      "[user turn 1] do it\n[agent turn 1] Done.\n", out)
        self.assertNotIn("=== t2", out)
        self.assertIn("no thread matches t9", self.pair.run("--thread", "t9").stdout)

    def test_a_message_begun_before_a_reply_was_shown_says_so(self):
        stamped = user("Is once a second enough?", 300, 2)
        stamped["unseen_replies"] = ["t-edit", "t-gone"]
        follow = user("Twice is too often.", 250, 2)
        follow["unseen_replies"] = ["t-edit"]
        self.pair.write_store([
            thread("t-edit", "The poller", [user("[Edit]\nThe <del>reads</del><ins>polls</ins>\n[/Edit]", 100, 1), follow], ref=12),
            thread("t-new", "The poller", [stamped], ref=13),
            thread("t-plain", "The poller", [user("Fine.", 300, 2)]),
        ], turn=2)
        self.pair.write_journal([{"thread": "t-edit", "body": "Changed it.", "ts": 200, "turn": 1}])
        out = self.pair.run().stdout
        self.assertIn("[user turn 2, begun before your replies on anchor:12, t-gone were shown to the user, "
                      "so they may have written it without seeing them] Is once a second enough?", out)
        self.assertIn("[user turn 2, begun before your reply on this thread was shown to the user, "
                      "so they may have written it without seeing that reply] Twice is too often.", out)
        self.assertIn("[user turn 2] Fine.", out)

    def test_a_message_about_text_since_rewritten_quotes_it(self):
        first = user("Is three seconds enough?", 100, 1)
        first["quote"] = "back off for three seconds"
        follow = user("Shorter, please.", 300, 2)
        follow["quote"] = "Retries back off for five seconds."
        word = user("Why this word?", 300, 2)
        word["quote"] = "five"
        self.pair.write_store([
            thread("t1", "back off for three seconds", [first, follow]),
            thread("t2", "five", [word]),
        ], turn=2)
        self.pair.write_journal([
            {"thread": "t1", "body": "Five.", "ts": 200, "turn": 1},
            {"thread": "t1", "anchor": {"snippet": "Retries back off for five seconds."}, "ts": 201, "turn": 1},
            {"thread": "t2", "anchor": {"snippet": "five seconds"}, "ts": 201, "turn": 1},
        ])
        out = self.pair.run().stdout
        self.assertIn('[user turn 1, about the text as it read then: "back off for three seconds"] '
                      "Is three seconds enough?", out)
        self.assertIn("[user turn 2] Shorter, please.", out,
                      "a message about the snippet as it reads needs no note")
        self.assertIn('[user turn 2, about the text as it read then: "five"] Why this word?', out,
                      "a widened snippet still says which part the message meant")

    def test_usage_errors_exit_2(self):
        r = subprocess.run([sys.executable, TOOL], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        r = subprocess.run([sys.executable, TOOL, "threads.json"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.pair.write_store([])
        r = self.pair.run("--sweep", os.path.join(os.path.dirname(self.pair.doc), "absent.md"))
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
