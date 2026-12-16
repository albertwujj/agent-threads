# Store and journal format

The two files of a conversation, line by line: what the host writes, what
`journal.py` writes, and how every reader merges them. An agent writes the
journal by hand only when the user has asked for that (`troubleshooting.md`).

## Store: `<stem>-comments.json` (the host writes it)

```jsonc
{ "version": 1,
  "turn": 4,                     // logical clock: count of user send-batches;
                                 // the host ticks it, the agent stamps it on events
  "threads": [
  { "id": "t…",
    "ref": 14,                   // the thread's number: anchor:14 names it
                                 // in the terminal
    "title": "",                 // short intent summary; the agent sets it (review)
    "anchor": {
      "snippet": "if tokens <= 0:",  // exact text on the surface
      "context": ""                  // only when snippet is short/repeated
    },
    "anchor_status": "ok",       // ok | moved | lost — review stamps it;
                                 // markdown anchors by snippet live
    "messages": [ { "author": "user", "body": "…", "ts": 1719500000000, "turn": 4,
                    "quote": "if tokens <= 0:",   // the anchor's text when sent
                    "unseen_replies": ["t…"] } ]   // only when there are some
  } ] }
```

Anchors carry the surface fields in `contract.md` (Anchors). A user message
carries `turn` once a send has handed it to the agent; a draft the user
has not sent has none. There is no `status` field in the store.

A user message may carry `unseen_replies`: the threads on its block (on
code, its line), its own among them, whose reply the user had not seen when
they began writing it, because it was not written yet or not shown to them
yet. The host writes it, on a document and a review alike; `threads.py`
prints it beside the message.

A sent user message carries `quote`, the words it was about: the text its
thread was anchored to when the user sent it. That is the text the user
selected or, if the agent had repointed the thread by then, the text the
agent named in its last repoint. `threads.py` prints it beside the message
whenever the thread's snippet differs from it. When a repoint has widened
the snippet to the passage around the quote, the quote shows which part of
that passage the message was about.

## Journal: `<stem>-agent.jsonl` (the agent writes it)

One JSON object per line, appended:

```jsonc
{ "thread": "t…",               // required: the store thread id
  "body": "…",                  // a reply on that thread
  "via": "terminal",            // a reply whose matter is in the terminal,
                                // under the thread's reference
  "title": "…",                 // the thread's title (review)
  "anchor": { "snippet": "…" }, // fields merged into the thread's anchor
  "ts": 1719500000000,          // real epoch milliseconds, at write time
  "turn": 4 }                   // the store's current `turn`, read at write time
```

One event may carry several fields; a reply with its `via` is one line.
Write each line whole, in one append, and never edit earlier lines. For `ts`,
`date +%s%3N` works on Linux; on macOS use
`perl -MTime::HiRes=time -e 'printf "%d\n", time*1000'`. The thread id must
be one the store holds.

## The merge

A thread's truth is the store thread with its journal events applied in file
order: a `body` becomes an agent message, placed among the user's messages
by `ts`, and so does a `via`, which the host shows as the way to the
terminal; later `title` and `anchor` fields win. A torn final line, and an
event for a thread the store no longer holds, are skipped.

A thread is sent while its newest message is the user's, and answered once
the agent's is (by `ts`). Nothing else in the journal sets a thread's state.
