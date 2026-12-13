#!/usr/bin/env python3
"""List the markdown document threads sent to you.

    python3 threads.py <path/to/NAME-comments.json> [--sweep <path/to/NAME.md>] [--all | --round]

Reads the store and the journal beside it (NAME-agent.jsonl), merges them
per ../contract.md, and prints the sent threads: those whose newest message
is the user's. Each comes with its reference
(`ref: anchor:14`, the word that names it in the terminal: ../contract.md,
"Thread or terminal"), its anchor, field by field (`snippet`, and
`occurrence`, `src`, `context` or `column` where it has them), and its full
message history. A message the user began before your reply on its block was
shown to them says so, by the threads it names (`unseen_replies`,
../format.md).

  --all            one line per thread: id, reference, state (sent or
                   answered), heading, snippet
  --round          the threads the latest send handed you, answered ones
                   included, printed as the sent ones are: before you hand
                   back, check each has the change its reply describes
  --sweep NAME.md  after your edits: print the threads whose snippet no
                   longer appears in an approximation of the rendered text

Reads only; never writes. Exit 0 on success, 2 on usage error.
"""
import json
import os
import re
import sys

USAGE = ("usage: threads.py <path/to/NAME-comments.json> "
         "[--sweep <path/to/NAME.md>] [--all | --round]")
STORE_SUFFIX = "-comments.json"
JOURNAL_SUFFIX = "-agent.jsonl"
SHORT_SNIPPET = 60   # below this, the context line is printed too
ALL_SNIPPET = 80     # --all truncates snippets to this
REF_WORD = "anchor"  # a thread's reference in the terminal: anchor:14
# Where the history points to the terminal: a reply with `via`.
IN_TERMINAL = "(in the terminal)"


def warn(msg):
    sys.stderr.write("warning: %s\n" % msg)


def usage_error(msg):
    sys.stderr.write("%s\n%s\n" % (msg, USAGE))
    sys.exit(2)


def ts_of(obj):
    ts = obj.get("ts")
    return ts if isinstance(ts, (int, float)) else 0


def collapse(text):
    return re.sub(r"\s+", " ", text).strip()


def ref_of(thread):
    """The thread's reference as it is written in the terminal, or ""."""
    return "%s:%d" % (REF_WORD, thread["ref"]) if thread["ref"] else ""


# --- reading ------------------------------------------------------------

def read_store(path):
    with open(path, encoding="utf-8") as f:
        store = json.load(f)
    if not isinstance(store, dict) or not isinstance(store.get("threads"), list):
        sys.stderr.write("%s: not a thread store\n" % path)
        sys.exit(1)
    return store


def read_journal(path):
    """Well-formed events in file order, as (line_no, event). A malformed
    line is skipped with a warning; a missing journal has no events."""
    events = []
    if not os.path.exists(path):
        return events
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                ev = json.loads(line)
            except ValueError:
                ev = None
            if not isinstance(ev, dict) or not isinstance(ev.get("thread"), str):
                warn("%s:%d: malformed line skipped" % (path, n))
                continue
            events.append((n, ev))
    return events


# --- merge (contract.md) ------------------------------------------------

def merge(store, events, journal_path):
    """A thread's truth is the store thread with its journal events applied
    in file order. A thread is sent while its newest message is the user's,
    and answered once yours is."""
    threads = []
    by_id = {}
    for t in store["threads"]:
        if not isinstance(t, dict):
            continue
        ref = t.get("ref")
        thread = {
            "id": str(t.get("id", "")),
            "ref": ref if type(ref) is int and ref > 0 else None,
            "anchor": dict(t.get("anchor") or {}),
            "messages": [],
        }
        for m in t.get("messages") or []:
            if isinstance(m, dict):
                unseen = m.get("unseen_replies")
                thread["messages"].append({
                    "author": m.get("author") or "user",
                    "body": m.get("body") or "",
                    "ts": ts_of(m),
                    "turn": m.get("turn"),
                    "unseen": [str(i) for i in unseen] if isinstance(unseen, list) else [],
                })
        threads.append(thread)
        by_id[thread["id"]] = thread

    # Events for threads the viewer has since discarded are normal on a
    # long-lived store (the journal is append-only); count them, one line.
    gone = {}
    for n, ev in events:
        thread = by_id.get(ev["thread"])
        if thread is None:
            gone[ev["thread"]] = gone.get(ev["thread"], 0) + 1
            continue
        if isinstance(ev.get("anchor"), dict):
            thread["anchor"].update(ev["anchor"])
        # A `via` event says what you said is in the terminal, under the
        # thread's reference: it stands in the history where a reply
        # would, or beside one.
        shown = ev.get("via") == "terminal"
        said = isinstance(ev.get("body"), str) and ev["body"]
        if said or shown:
            body = ev["body"] if said else ""
            if shown:
                body = "%s %s" % (body, IN_TERMINAL) if body else IN_TERMINAL
            thread["messages"].append({
                "author": "agent",
                "body": body,
                "ts": ts_of(ev),
                "turn": ev.get("turn"),
                "unseen": [],
            })

    if gone:
        warn("%s: %d events for %d threads no longer in the store, skipped"
             % (journal_path, sum(gone.values()), len(gone)))

    for thread in threads:
        msgs = thread["messages"]
        msgs.sort(key=lambda m: m["ts"])  # stable: store order, then journal order, on ties
        last = msgs[-1]["author"] if msgs else None
        thread["state"] = {"user": "sent", "agent": "answered"}.get(last)
    return threads


# --- listing ------------------------------------------------------------

def print_header(path, store, threads):
    turn = store.get("turn")
    counts = ", ".join("%d %s" % (sum(1 for t in threads if t["state"] == s), s)
                       for s in ("sent", "answered"))
    print("store: %s  turn %s  %d threads: %s" % (
        path, turn if turn is not None else "-", len(threads), counts))


def in_round(thread, turn):
    """Did the latest send hand this thread over: does it hold a user
    message stamped with the store's current turn?"""
    return turn is not None and any(
        m["author"] == "user" and m["turn"] == turn for m in thread["messages"])


def unseen_note(thread, ids, by_id):
    """Where a user message was begun before your reply was shown: the
    threads it names, by reference, this one as "this thread"."""
    names = []
    for i in ids:
        other = by_id.get(i)
        if i == thread["id"]:
            names.append("this thread")
        else:
            names.append(ref_of(other) if other and other["ref"] else i)
    if not names:
        return ""
    if len(names) == 1:
        return ", begun before your reply on %s was shown to the user, so they may have written it without seeing that reply" % names[0]
    return ", begun before your replies on %s were shown to the user, so they may have written it without seeing them" % ", ".join(names)


def print_sent(threads, pick=lambda t: t["state"] == "sent"):
    by_id = {t["id"]: t for t in threads}
    first = True
    for t in threads:
        if not pick(t):
            continue
        if not first:
            print()
        first = False
        a = t["anchor"]
        heading = a.get("heading") or ""
        print("=== %s  heading: %s" % (t["id"], heading) if heading else "=== %s" % t["id"])
        if t["ref"]:
            print("ref: %s" % ref_of(t))
        snippet = a.get("snippet") or ""
        print("snippet: %s" % snippet)
        if a.get("occurrence"):
            print("occurrence: %s" % a["occurrence"])
        if a.get("src"):
            print("src: %s" % a["src"])
        context = a.get("context") or ""
        if len(snippet) < SHORT_SNIPPET and context:
            print("context: %s" % context)
        if a.get("column"):
            print("column: %s" % a["column"])
        for m in t["messages"]:
            if m["author"] == "user" and m["turn"] is not None:
                label = "[user turn %s%s]" % (m["turn"], unseen_note(t, m["unseen"], by_id))
            else:
                label = "[%s]" % m["author"]
            print("%s %s" % (label, m["body"]))


def print_all(threads):
    for t in threads:
        a = t["anchor"]
        snippet = collapse(a.get("snippet") or "")
        if len(snippet) > ALL_SNIPPET:
            snippet = snippet[:ALL_SNIPPET - 1] + "…"
        print("%s  %s%s  %s | %s" % (
            t["id"], ref_of(t) + "  " if t["ref"] else "", t["state"] or "-",
            a.get("heading") or "", snippet))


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
    with open(doc_path, encoding="utf-8") as f:
        rendered = render(f.read())
    checked = orphaned = 0
    for t in threads:
        a = t["anchor"]
        if a.get("src"):
            continue  # an image thread is placed by src, not by text
        checked += 1
        snippet = collapse(a.get("snippet") or "")
        if snippet and snippet in rendered:
            continue
        orphaned += 1
        print("%s  %s  %s" % (t["id"], t["state"] or "-", snippet))
    print("sweep: %d of %d anchors orphaned" % (orphaned, checked))


# --- main ---------------------------------------------------------------

def main(argv):
    store_path = None
    doc_path = None
    show_all = False
    show_round = False
    args = list(argv)
    while args:
        a = args.pop(0)
        if a in ("-h", "--help"):
            print(__doc__.strip())
            return 0
        if a == "--all":
            show_all = True
        elif a == "--round":
            show_round = True
        elif a == "--sweep":
            if not args:
                usage_error("--sweep needs a document path")
            doc_path = args.pop(0)
        elif a.startswith("-"):
            usage_error("unknown option: " + a)
        elif store_path is None:
            store_path = a
        else:
            usage_error("unexpected argument: " + a)
    if store_path is None:
        usage_error("missing store path")
    if show_all and show_round:
        usage_error("--all and --round do not go together")
    if not store_path.endswith(STORE_SUFFIX):
        usage_error("store path must end in " + STORE_SUFFIX)
    if doc_path is not None and not os.path.isfile(doc_path):
        usage_error("no such document: " + doc_path)
    if not os.path.exists(store_path):
        print("no store yet: no threads")
        return 0

    journal_path = store_path[:-len(STORE_SUFFIX)] + JOURNAL_SUFFIX
    store = read_store(store_path)
    threads = merge(store, read_journal(journal_path), journal_path)

    if doc_path is None or show_all or show_round:
        print_header(store_path, store, threads)
        if show_all:
            print_all(threads)
        elif show_round:
            turn = store.get("turn")
            print_sent(threads, lambda t: in_round(t, turn))
        else:
            print_sent(threads)
    if doc_path is not None:
        if show_all or show_round:
            print()
        sweep(threads, doc_path)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
