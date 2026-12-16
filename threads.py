#!/usr/bin/env python3
"""List the threads sent to you on a document or a review.

    python3 threads.py <path/to/NAME-comments.json> [--all | --round | --thread ID]
                       [--sweep <path/to/NAME.md>]

Reads the store and the journal beside it (NAME-agent.jsonl), merges them
per contract.md, and prints the sent threads: those whose newest message is
the user's. Each comes with its reference (`ref: anchor:14`, the word that
names it in the terminal), its anchor, field by field, and its message
history. The user's drafts, which they have not sent, are left out. A
message the user began before your reply on its block was shown to them
says so, by the threads it names (`unseen_replies`, format.md).

  --all            one line per thread, answered ones included: its id,
                   reference, state (sent or answered), anchor status when
                   it is not ok, where it is, and its snippet
  --round          the threads the latest send handed you, answered ones
                   included: before you hand back, check each has the
                   change its reply describes
  --thread ID      one thread, in any state
  --sweep NAME.md  after editing a document: the threads whose snippet no
                   longer appears in an approximation of its rendered text

Reads only; never writes. Exit 0 on success, 1 when the store cannot be
read, 2 on usage error.
"""
import argparse
import json
import math
import re
import sys
from pathlib import Path

STORE_SUFFIX = "-comments.json"
JOURNAL_SUFFIX = "-agent.jsonl"
ANCHOR_STATUSES = ("ok", "moved", "lost")
REF_WORD = "anchor"  # a thread's reference in the terminal: anchor:14
# Where the history points to the terminal: a reply with `via`.
IN_TERMINAL = "(in the terminal)"
ALL_SNIPPET = 80     # --all shortens snippets to this
# The anchor's fields, in the order they print.
ANCHOR_FIELDS = ("path", "side", "line", "heading", "snippet", "occurrence",
                 "src", "context", "column")


def warn(message):
    print(f"warning: {message}", file=sys.stderr)


def is_number(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


def is_user(message):
    return (message.get("author") or "user") == "user"


def collapse(text):
    return re.sub(r"\s+", " ", text).strip()


def ref_of(thread):
    """The thread's reference as it is written in the terminal, or ""."""
    return f"{REF_WORD}:{thread['ref']}" if thread["ref"] else ""


# --- reading ------------------------------------------------------------

def journal_events(path):
    """Well-formed events in file order. A malformed line is skipped with a
    warning; a missing journal has no events."""
    try:
        journal = path.open(encoding="utf-8")
    except FileNotFoundError:
        return
    with journal:
        for line_number, line in enumerate(journal, 1):
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except ValueError:
                event = None
            if not isinstance(event, dict) or not isinstance(event.get("thread"), str):
                warn(f"{path}:{line_number}: malformed line skipped")
                continue
            yield event


# --- merge (contract.md) ------------------------------------------------

def merge(store, events, journal_path):
    """A thread's truth is the store thread with its journal events applied
    in file order. Only what a send has handed over counts: a user message
    without a turn is a draft, and a thread with nothing sent is left
    out. A thread is sent while its newest message is the user's, and
    answered once yours is."""
    threads = []
    by_id = {}
    held = set()
    for item in store["threads"]:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            continue
        held.add(item["id"])
        messages = []
        for message in item.get("messages") or []:
            if not isinstance(message, dict) or (is_user(message) and not is_number(message.get("turn"))):
                continue
            unseen = message.get("unseen_replies")
            quote = message.get("quote")
            messages.append({
                "author": message.get("author") or "user",
                "body": message.get("body") or "",
                "ts": message.get("ts"),
                "turn": message.get("turn"),
                "unseen": [str(i) for i in unseen] if isinstance(unseen, list) else [],
                "quote": quote if isinstance(quote, str) else "",
            })
        if not any(m["author"] == "user" for m in messages):
            continue
        ref = item.get("ref")
        thread = {
            "id": item["id"],
            "ref": ref if type(ref) is int and ref > 0 else None,
            "title": item.get("title") or "",
            "anchor": dict(item.get("anchor") or {}),
            "anchor_status": item.get("anchor_status"),
            "messages": messages,
        }
        threads.append(thread)
        by_id[thread["id"]] = thread

    # Events for threads the viewer has since discarded are normal on a
    # long-lived store (the journal is append-only); count them, one line.
    gone = {}
    for event in events:
        thread_id = event["thread"]
        thread = by_id.get(thread_id)
        if thread is None:
            if thread_id not in held:
                gone[thread_id] = gone.get(thread_id, 0) + 1
            continue
        # A `via` event says what you said is in the terminal, under the
        # thread's reference: it stands in the history where a reply
        # would, or beside one.
        body = event.get("body")
        said = isinstance(body, str) and body.strip()
        shown = event.get("via") == "terminal"
        if said or shown:
            text = body if said else ""
            if shown:
                text = f"{text} {IN_TERMINAL}" if text else IN_TERMINAL
            thread["messages"].append({"author": "agent", "body": text, "ts": event.get("ts"),
                                       "turn": event.get("turn"), "unseen": []})
        if isinstance(event.get("title"), str):
            thread["title"] = event["title"]
        if isinstance(event.get("anchor"), dict):
            thread["anchor"].update(event["anchor"])
        if event.get("anchor_status") in ANCHOR_STATUSES:
            thread["anchor_status"] = event["anchor_status"]

    if gone:
        warn(f"{journal_path}: {sum(gone.values())} events for {len(gone)} threads "
             "no longer in the store, skipped")

    for thread in threads:
        # Stable: store order, then journal order, on a tie; a message
        # without a time goes last, as the journal only appends.
        thread["messages"].sort(key=lambda m: m["ts"] if is_number(m["ts"]) else math.inf)
        last = thread["messages"][-1]["author"]
        thread["state"] = "answered" if last == "agent" else "sent"
    return threads


# --- listing ------------------------------------------------------------

def print_header(path, store, threads):
    turn = store.get("turn")
    counts = ", ".join(f"{sum(1 for t in threads if t['state'] == state)} {state}"
                       for state in ("sent", "answered"))
    print(f"store: {path}  turn {turn if turn is not None else '-'}  {len(threads)} threads: {counts}")


def in_round(thread, turn):
    """Did the latest send hand this thread over: does it hold a user
    message stamped with the store's current turn?"""
    return turn is not None and any(
        m["author"] == "user" and m["turn"] == turn for m in thread["messages"])


def unseen_note(thread, ids, by_id):
    """Where a user message was begun before your reply was shown: the
    threads it names, by reference, this one as "this thread"."""
    names = []
    for thread_id in ids:
        other = by_id.get(thread_id)
        if thread_id == thread["id"]:
            names.append("this thread")
        elif other and other["ref"]:
            names.append(ref_of(other))
        else:
            names.append(thread_id)
    if not names:
        return ""
    if len(names) == 1:
        return (f", begun before your reply on {names[0]} was shown to the user, "
                "so they may have written it without seeing that reply")
    return (f", begun before your replies on {', '.join(names)} were shown to the user, "
            "so they may have written it without seeing them")


def quote_note(thread, message):
    """The words a message was about, once the thread's snippet differs from
    them: an edit since it was sent changed the text, or a repoint widened
    the snippet, where the quote says which part the message meant."""
    quote = collapse(message.get("quote") or "")
    if not quote or quote == collapse(thread["anchor"].get("snippet") or ""):
        return ""
    return f', about the text as it read then: "{quote}"'


def message_label(thread, message, by_id):
    turn = f" turn {message['turn']}" if is_number(message["turn"]) else ""
    note = ""
    if message["author"] == "user":
        note = unseen_note(thread, message["unseen"], by_id) + quote_note(thread, message)
    return f"[{message['author']}{turn}{note}]"


def print_threads(threads, selected, by_id):
    for index, thread in enumerate(selected):
        if index:
            print()
        title = f" {thread['title']}" if thread["title"] else ""
        print(f"=== {thread['id']} [{thread['state']}]{title}")
        if thread["ref"]:
            print(f"ref: {ref_of(thread)}")
        anchor = thread["anchor"]
        for field in ANCHOR_FIELDS:
            value = anchor.get(field)
            if field == "snippet" or (value is not None and value != ""):
                print(f"{field}: {value if value is not None else ''}")
        if thread["anchor_status"] in ("moved", "lost"):
            print(f"anchor status: {thread['anchor_status']}")
        for message in thread["messages"]:
            print(f"{message_label(thread, message, by_id)} {message['body']}")


def where_of(anchor):
    """Where a thread is, in one line: a code line, else its heading."""
    if anchor.get("line"):
        side = f" ({anchor['side']})" if anchor.get("side") else ""
        return f"{anchor.get('path') or ''}:{anchor['line']}{side}"
    return anchor.get("heading") or anchor.get("path") or ""


def print_all(threads):
    for thread in threads:
        snippet = collapse(thread["anchor"].get("snippet") or "")
        if len(snippet) > ALL_SNIPPET:
            snippet = snippet[:ALL_SNIPPET - 1] + "…"
        words = [thread["id"]]
        if thread["ref"]:
            words.append(ref_of(thread))
        words.append(thread["state"])
        if thread["anchor_status"] in ("moved", "lost"):
            words.append(thread["anchor_status"])
        words.append(where_of(thread["anchor"]))
        print(f"{'  '.join(words)} | {snippet}")


# --- sweep --------------------------------------------------------------

FENCE = re.compile(r"^\s{0,3}(```|~~~)")
RULE_ROW = re.compile(r"^(?=.*-)[\s|:\-]+$")      # |---|:--:| rows, horizontal rules
BLOCKQUOTE = re.compile(r"^\s*(>\s?)+")
HEADING = re.compile(r"^\s{0,3}#{1,6}\s+")
LIST_MARKER = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
IMAGE = re.compile(r"!\[([^\]]*)\]\([^)]*\)")
LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
HTML_TAG = re.compile(r"<[^<>]+>")
EMPHASIS_OPEN = re.compile(r"(?<!\w)[*_](?=\w)")
EMPHASIS_CLOSE = re.compile(r"(?<=\w)[*_](?!\w)")


def render(markdown):
    """Approximate the viewer's rendered text: markup stripped, fenced code
    kept verbatim, all whitespace collapsed. The viewer's own matching is
    the truth; this is a cheap first pass."""
    parts = []
    prose = []
    in_fence = False

    def flush():
        if prose:
            parts.append(render_inline("\n".join(prose)))
            del prose[:]

    for line in markdown.splitlines():
        if FENCE.match(line):
            flush()
            in_fence = not in_fence
            continue
        if in_fence:
            parts.append(line)
        else:
            prose.append(render_block_line(line))
    flush()
    return collapse("\n".join(parts))


def render_block_line(line):
    """Line-level markup: headings, list markers, blockquotes, table rules."""
    if RULE_ROW.match(line):
        return ""
    line = BLOCKQUOTE.sub("", line)
    line = HEADING.sub("", line)
    return LIST_MARKER.sub("", line)


def render_inline(text):
    """Inline markup over a whole prose run, so a link or emphasis that
    wraps across source lines still flattens."""
    text = IMAGE.sub(r"\1", text)
    text = LINK.sub(r"\1", text)
    text = HTML_TAG.sub("", text)
    text = text.replace("`", "").replace("**", "").replace("__", "")
    text = EMPHASIS_OPEN.sub("", text)
    text = EMPHASIS_CLOSE.sub("", text)
    return text.replace("|", " ")


def sweep(threads, doc_path):
    rendered = render(doc_path.read_text(encoding="utf-8"))
    checked = orphaned = 0
    for thread in threads:
        anchor = thread["anchor"]
        if anchor.get("src"):
            continue  # an image thread is placed by src, not by text
        checked += 1
        snippet = collapse(anchor.get("snippet") or "")
        if snippet and snippet in rendered:
            continue
        orphaned += 1
        print(f"{thread['id']}  {thread['state']}  {snippet}")
    print(f"sweep: {orphaned} of {checked} anchors orphaned")


# --- main ---------------------------------------------------------------

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("store", type=Path, help="path to the NAME-comments.json file")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--all", action="store_true", help="one line per thread, in any state")
    selection.add_argument("--round", action="store_true",
                           help="the threads the latest send handed over, answered ones included")
    selection.add_argument("--thread", metavar="ID", help="one thread, in any state")
    parser.add_argument("--sweep", metavar="NAME.md", type=Path,
                        help="the threads whose snippet is gone from the document")
    args = parser.parse_args(argv)
    if not args.store.name.endswith(STORE_SUFFIX):
        parser.error("store path must end in " + STORE_SUFFIX)
    if args.sweep is not None and not args.sweep.is_file():
        parser.error(f"no such document: {args.sweep}")

    try:
        store = json.loads(args.store.read_text(encoding="utf-8"))
    except FileNotFoundError:
        print("no store yet: no threads")
        return 0
    except (OSError, ValueError) as error:
        print(f"{args.store}: {error}", file=sys.stderr)
        return 1
    if not isinstance(store, dict) or not isinstance(store.get("threads"), list):
        print(f"{args.store}: not a thread store", file=sys.stderr)
        return 1

    journal = args.store.with_name(args.store.name[:-len(STORE_SUFFIX)] + JOURNAL_SUFFIX)
    try:
        threads = merge(store, journal_events(journal), journal)
    except (OSError, UnicodeError) as error:
        print(f"{journal}: {error}", file=sys.stderr)
        return 1
    by_id = {thread["id"]: thread for thread in threads}

    listing = args.sweep is None or args.all or args.round or args.thread is not None
    if listing:
        print_header(args.store, store, threads)
        if args.all:
            print_all(threads)
        else:
            if args.thread is not None:
                selected = [thread for thread in threads if thread["id"] == args.thread]
                if not selected:
                    print(f"no thread matches {args.thread}")
            elif args.round:
                turn = store.get("turn")
                selected = [thread for thread in threads if in_round(thread, turn)]
            else:
                selected = [thread for thread in threads if thread["state"] == "sent"]
            print_threads(threads, selected, by_id)
    if args.sweep is not None:
        if listing and (args.all or args.round or args.thread is not None):
            print()
        sweep(threads, args.sweep)
    return 0


if __name__ == "__main__":
    sys.exit(main())
