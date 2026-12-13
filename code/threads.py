#!/usr/bin/env python3
"""List a review's threads with their references, diff anchors and conversation
history: by default the sent ones, those whose newest message is the user's
sent one. --round lists the threads the latest send handed over, answered
ones included: before you hand back, check each has the change its reply
describes. Drafts the user has not sent are left out. A message the user
began before your reply on its line or block was shown to them says so, by
the threads it names (`unseen_replies`, ../format.md)."""
import argparse
import json
import math
import sys
from pathlib import Path

STORE_SUFFIX = "-comments.json"
JOURNAL_SUFFIX = "-agent.jsonl"
ANCHOR_STATUSES = ("ok", "moved", "lost")
REF_WORD = "anchor"  # a thread's reference in the terminal: anchor:14
# Where the history points to the terminal: a reply with `via`.
IN_TERMINAL = "(in the terminal)"


def is_number(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


def is_user(message):
    return (message.get("author") or "user") == "user"


def journal_events(path):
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
                print(f"warning: {path}:{line_number}: malformed event skipped", file=sys.stderr)
                continue
            yield event


def merge_sent_threads(store, events):
    threads = {}
    for thread in store["threads"]:
        if not isinstance(thread, dict) or not isinstance(thread.get("id"), str):
            continue
        thread_id = thread["id"]
        messages = [message for message in thread.get("messages") or []
                    if isinstance(message, dict)
                    and (not is_user(message) or is_number(message.get("turn")))]
        last_sent = next((message for message in reversed(messages) if is_user(message)), None)
        if last_sent is None:
            continue
        ref = thread.get("ref")
        threads[thread_id] = {
            "id": thread_id,
            "ref": ref if type(ref) is int and ref > 0 else None,
            "title": thread.get("title") or "",
            "anchor": dict(thread.get("anchor") or {}),
            "anchor_status": thread.get("anchor_status"),
            "messages": messages,
            "last_sent_ts": last_sent.get("ts"),
            "answered_ts": None,
        }

    for event in events:
        thread_id = event["thread"]
        thread = threads.get(thread_id)
        if thread is None:
            continue
        body = event.get("body")
        said = isinstance(body, str) and body.strip()
        shown = event.get("via") == "terminal"
        if said or shown:
            text = body if said else ""
            if shown:
                text = f"{text} {IN_TERMINAL}" if text else IN_TERMINAL
            thread["messages"].append({"author": "agent", "body": text,
                                       "ts": event.get("ts"), "turn": event.get("turn")})
            timestamp = event.get("ts")
            if is_number(timestamp):
                thread["answered_ts"] = max(thread["answered_ts"] or 0, timestamp)
        if isinstance(event.get("title"), str):
            thread["title"] = event["title"]
        if isinstance(event.get("anchor"), dict):
            thread["anchor"].update(event["anchor"])
        if event.get("anchor_status") in ANCHOR_STATUSES:
            thread["anchor_status"] = event["anchor_status"]

    for thread in threads.values():
        # Answered once your reply is newer than the user's last sent
        # message; a draft does not count, and never displaces that message.
        sent = thread["last_sent_ts"]
        answered = thread["answered_ts"]
        thread["state"] = ("answered" if answered is not None
                           and (not is_number(sent) or answered >= sent) else "sent")
    return list(threads.values())


def message_time(message):
    timestamp = message.get("ts")
    return timestamp if is_number(timestamp) else math.inf


def unseen_note(thread, message, by_id):
    """Where a user message was begun before your reply was shown: the
    threads it names, by reference, this one as "this thread"."""
    ids = message.get("unseen_replies")
    if not is_user(message) or not isinstance(ids, list):
        return ""
    names = []
    for thread_id in ids:
        other = by_id.get(thread_id)
        if thread_id == thread["id"]:
            names.append("this thread")
        elif other and other["ref"]:
            names.append(f"{REF_WORD}:{other['ref']}")
        else:
            names.append(str(thread_id))
    if not names:
        return ""
    if len(names) == 1:
        return f", begun before your reply on {names[0]} was shown to the user, so they may have written it without seeing that reply"
    return f", begun before your replies on {', '.join(names)} were shown to the user, so they may have written it without seeing them"


def print_thread(thread, by_id):
    title = f" {thread['title']}" if thread["title"] else ""
    print(f"=== {thread['id']} [{thread['state']}]{title}")
    if thread["ref"]:
        print(f"ref: {REF_WORD}:{thread['ref']}")
    anchor = thread["anchor"]
    for field in ("path", "side", "line", "heading", "snippet", "context"):
        value = anchor.get(field)
        if value is not None and value != "":
            print(f"{field}: {value}")
    if thread["anchor_status"]:
        print(f"anchor status: {thread['anchor_status']}")
    for message in sorted(thread["messages"], key=message_time):
        author = message.get("author") or "user"
        turn = message.get("turn")
        label = f"{author} turn {turn}" if is_number(turn) else author
        print(f"[{label}{unseen_note(thread, message, by_id)}] {message.get('body') or ''}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("store", type=Path, help="path to the review's -comments.json file")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--all", action="store_true", help="show every thread, in any state")
    selection.add_argument("--thread", metavar="ID", help="show a single thread")
    selection.add_argument("--round", action="store_true",
                           help="show the threads the latest send handed over, answered ones included")
    args = parser.parse_args()
    if not args.store.name.endswith(STORE_SUFFIX):
        parser.error("store path must end in " + STORE_SUFFIX)

    try:
        store = json.loads(args.store.read_text(encoding="utf-8"))
    except FileNotFoundError:
        print("no store yet: no review threads")
        return 0
    except (OSError, ValueError) as error:
        print(f"{args.store}: {error}", file=sys.stderr)
        return 1
    if not isinstance(store, dict) or not isinstance(store.get("threads"), list):
        print(f"{args.store}: not a thread store", file=sys.stderr)
        return 1

    journal = args.store.with_name(args.store.name[:-len(STORE_SUFFIX)] + JOURNAL_SUFFIX)
    try:
        threads = merge_sent_threads(store, journal_events(journal))
    except (OSError, UnicodeError) as error:
        print(f"{journal}: {error}", file=sys.stderr)
        return 1

    sent = [thread for thread in threads if thread["state"] == "sent"]
    counts = ", ".join(f"{sum(1 for t in threads if t['state'] == state)} {state}"
                       for state in ("sent", "answered"))
    print(f"store: {args.store}  {len(threads)} threads: {counts}")
    if args.thread is not None:
        selected = [thread for thread in threads if thread["id"] == args.thread]
        if not selected:
            print(f"no thread matches {args.thread}")
    elif args.round:
        turn = store.get("turn")
        selected = [thread for thread in threads
                    if is_number(turn) and any(is_user(message) and message.get("turn") == turn
                                               for message in thread["messages"])]
    else:
        selected = threads if args.all else sent
    by_id = {thread["id"]: thread for thread in threads}
    for thread in selected:
        print()
        print_thread(thread, by_id)
    return 0


if __name__ == "__main__":
    sys.exit(main())
