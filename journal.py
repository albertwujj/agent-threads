#!/usr/bin/env python3
"""Write to a thread journal: your replies, anchors and titles.

    python3 journal.py STORE reply   THREAD TEXT
    python3 journal.py STORE reply   THREAD [TEXT] --terminal
    python3 journal.py STORE anchor  THREAD [THREAD ...] --snippet TEXT
                       [--context TEXT] [--heading TEXT] [--occurrence N]
                       [--src PATH] [--path PATH] [--side old|new] [--line N]
    python3 journal.py STORE title   THREAD TEXT

STORE is the NAME-comments.json path; the journal is NAME-agent.jsonl beside
it. TEXT given as - is read from stdin. Each call appends its events in one
write, stamped with the time and the store's current turn.

  reply    your words on the thread, as soon as they are ready, before or
           after the change they explain; they answer it. A sentence or
           two: one past 500 characters, or in paragraphs, is refused,
           and the rest goes to the terminal under the thread's reference
  --terminal  you talk about this thread in the terminal, under its
           reference; the thread shows the way there. TEXT is optional
           then, since what you say is in the terminal
  anchor   repoint the threads at their passage's current text; an empty
           --side '' and --line '' clear them, for a quote on prose.
           --occurrence N says which of several blocks that read alike
           under the heading the thread is on, counted from 1 at the top
  title    the thread's short label (review)

Exit 0 on success, 1 when the store or a thread is not usable, 2 on usage
error.
"""
import argparse
import json
import os
import re
import sys
import time

STORE_SUFFIX = "-comments.json"
JOURNAL_SUFFIX = "-agent.jsonl"
REPLY_LIMIT = 500  # characters: two long sentences (contract.md, Thread or terminal)
REF_WORD = "anchor"


def fail(msg, code=1):
    sys.stderr.write("journal.py: %s\n" % msg)
    sys.exit(code)


def text_arg(value, what, hint=""):
    text = sys.stdin.read() if value == "-" else value
    text = text.strip()
    if not text:
        fail("%s is empty%s" % (what, hint), 2)
    return text


def read_store(path):
    if not path.endswith(STORE_SUFFIX):
        fail("%s is not a NAME%s store" % (path, STORE_SUFFIX), 2)
    if not os.path.exists(path):
        fail("%s does not exist: the viewer creates the store, never you" % path)
    try:
        with open(path, encoding="utf-8") as f:
            store = json.load(f)
    except (OSError, ValueError) as e:
        fail("cannot read %s: %s" % (path, e))
    if not isinstance(store, dict) or not isinstance(store.get("threads"), list):
        fail("%s is not a thread store" % path)
    return store


def parse(argv):
    p = argparse.ArgumentParser(prog="journal.py", add_help=True)
    p.add_argument("store")
    sub = p.add_subparsers(dest="action", required=True)
    s = sub.add_parser("reply")
    s.add_argument("thread")
    s.add_argument("text", nargs="?")
    s.add_argument("--terminal", action="store_true")
    s = sub.add_parser("title")
    s.add_argument("thread")
    s.add_argument("text")
    s = sub.add_parser("anchor")
    s.add_argument("threads", nargs="+")
    s.add_argument("--snippet", required=True)
    s.add_argument("--context")
    s.add_argument("--heading")
    s.add_argument("--occurrence")
    s.add_argument("--src")
    s.add_argument("--path")
    s.add_argument("--side", choices=("old", "new", ""))
    s.add_argument("--line")
    try:
        return p.parse_args(argv)
    except SystemExit as e:
        sys.exit(2 if e.code else 0)


def events(args):
    if args.action == "reply":
        event = {"thread": args.thread}
        if args.text is not None:
            event["body"] = text_arg(args.text, "the reply",
                                     "; with --terminal, leave TEXT out instead" if args.terminal else "")
        elif not args.terminal:
            fail("reply needs TEXT, or --terminal when what you say is in the terminal", 2)
        if args.terminal:
            event["via"] = "terminal"
        return [event]
    if args.action == "title":
        return [{"thread": args.thread, "title": text_arg(args.text, "the title")}]
    anchor = {"snippet": text_arg(args.snippet, "the snippet")}
    for key in ("context", "heading", "src", "path", "side"):
        value = getattr(args, key)
        if value is not None:
            anchor[key] = value
    if args.occurrence is not None:
        if not args.occurrence.isdigit() or int(args.occurrence) < 1:
            fail("--occurrence must be a count from 1", 2)
        anchor["occurrence"] = int(args.occurrence)
    if args.line is not None:
        if args.line and not args.line.isdigit():
            fail("--line must be a line number, or empty to clear it", 2)
        anchor["line"] = args.line
    return [{"thread": t, "anchor": dict(anchor)} for t in args.threads]


def check_length(event, store):
    """A reply is a sentence or two; the journal only grows, so a longer one
    is refused before it is written, not shortened after."""
    body = event.get("body")
    if body is None:
        return
    if re.search(r"\n\s*\n", body):
        what = "is in paragraphs"
    elif len(body) > REPLY_LIMIT:
        what = "runs %d characters, past %d" % (len(body), REPLY_LIMIT)
    else:
        return
    thread = next(t for t in store["threads"] if isinstance(t, dict) and t.get("id") == event["thread"])
    ref = thread.get("ref")
    line = ("the line %s:%d" % (REF_WORD, ref) if type(ref) is int and ref > 0
            else "the thread's reference as threads.py prints it")
    fail("a reply is a sentence or two of why (contract.md, Thread or terminal), and this one %s; "
         "nothing was written. In your own message to the user in this session, write %s "
         "by itself as a paragraph, which links your answer to the thread, and your full "
         "answer below it. Then reply here again "
         "with a sentence or two, or no text, and --terminal, so the thread points the user "
         "there." % (what, line), 2)


def main(argv):
    args = parse(argv)
    store = read_store(args.store)
    known = {t.get("id") for t in store["threads"] if isinstance(t, dict)}
    out = events(args)
    unknown = sorted({e["thread"] for e in out} - known)
    if unknown:
        fail("no such thread in the store: %s" % ", ".join(unknown))
    for event in out:
        check_length(event, store)
    ts = time.time_ns() // 1_000_000
    turn = store.get("turn")
    lines = []
    for event in out:
        event["ts"] = ts
        if isinstance(turn, int):
            event["turn"] = turn
        lines.append(json.dumps(event, ensure_ascii=False) + "\n")
    journal = args.store[:-len(STORE_SUFFIX)] + JOURNAL_SUFFIX
    with open(journal, "a", encoding="utf-8") as f:
        f.write("".join(lines))
    for event in out:
        print("%s %s" % (args.action, event["thread"]))


if __name__ == "__main__":
    main(sys.argv[1:])
