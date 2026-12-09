# The thread store (shared contract)

One thread model carries the human↔agent conversation on two surfaces: a
**review package** (see `code/produce-review.md`) and a **live markdown
document** (see `md/user-intent.md`). Each conversation is a pair of files;
where they live is surface-specific and defined in each runbook. This doc is
the shared contract: the files, how you write to them, and the status
lifecycle. If a helper here fails, see `troubleshooting.md`.

## Two files, one writer each

- `<stem>-comments.json` — the **store**: threads, the user's messages,
  anchors. The viewer writes it; you only read it.
- `<stem>-agent.jsonl` — your **journal**, beside the store: everything you
  say or set. You are its only writer, through `journal.py` (below). It may
  not exist yet; your first write creates it.

A thread's truth is the store with the journal applied in order. Every
reader, the viewer included, merges the two at read time, so a write is all
it takes for your reply to surface. Your own statuses live only in the
journal; each surface's tool reads the two together.

**A thread's state is whose move it is:**

- **sent** — yours. The user sent it or followed up, and you have set no
  status since their last message. A reply with no status after it leaves it
  sent.
- **asked** — the user's. You need something from them and asked in the
  terminal (Thread or terminal, below).
- **resolved** — no one's. You did what they requested.

You set `asked` and `resolved`; a thread is sent when neither stands. A user
message newer than your status takes it back, and the thread is sent again.

## Anchors

An anchor places a thread on the surface:

- `snippet` — the exact text the thread is about, as the user sees it.
- `context` — only when the snippet is short or repeated: the line or
  paragraph it sits in.
- Review code adds `path`, `side` and `line`. Markdown adds `heading`, the
  nearest heading above; a quote from inside one **table cell** adds `column`,
  the header of its column, beside `context`, which holds its row; a markdown
  comment on an **image** adds `src`, the image's authored path, with
  `snippet` holding its alt text as a label. Read it as a comment on that
  image, and update `src` if you move or replace it.

## Writing the journal

Write through `journal.py`, beside this file. It stamps each event with the
time and the store's current turn:

```
python3 journal.py STORE reply   THREAD TEXT [--terminal]    # your words, ahead of the change
python3 journal.py STORE resolve THREAD [TEXT] [--terminal]  # done, with your words if given
python3 journal.py STORE ask     THREAD                      # you need the user: asked
python3 journal.py STORE anchor  THREAD... --snippet TEXT [--context ...] [--heading ...]
                                 [--src ...] [--path ...] [--side old|new] [--line N]
python3 journal.py STORE title   THREAD TEXT      # review only
```

`STORE` is the `-comments.json` path. A `TEXT` of `-` is read from stdin;
use it for anything with quotes or several lines.

- **Write per thread, as you finish it** — never one batch at the end. Each
  write streams into the open viewer while you work.
- The journal only grows. Correct yourself with a further call (later
  events win); never edit the journal, and never write the store.
- Keep anchors current: when your own edit changes the anchored text,
  repoint the thread with `anchor` so it stays placed. Check every thread in
  the store, not only the one you are working: chained edits on one passage
  orphan every earlier thread anchored to it.
- Per thread, in this order: your reply (what you are changing and why),
  then the change and its anchor updates, then the status, the last thing you
  write for it. The user reads why with the change, and the status says it is
  done. A thread with nothing to change takes its words and status in one
  call.
- When no thread is sent, each asked or resolved, the turn is over: no
  further writes to the document, the code under review, or the journal until
  the user's next send or terminal follow-up about that work.

## Status lifecycle

A user follow-up sends a thread back to you: the follow-up is the whole
action, with nothing else to do. The store-level `turn` is the viewer's
alone; never change it.

### Asked, or resolved

Every thread you work ends in exactly one of two states, and you set it
(`resolve` or `ask`):

- `resolved` — you did what the user requested. Nothing is needed from them.
- `asked` — you cannot finish without the user. Ask exactly what you need,
  in the terminal (Thread or terminal, below).

**Replying is not resolving.** A reply that answers the question and needs
nothing back is `resolved`. There is no `read` and no `answered`: "I said
something" is not a state the user can act on, and only you know whether their
ask is actually done. That is the whole reason this is yours to set — nothing
else in the system can see it.

Be honest about asking. An asked thread is the user's worklist and the
viewer spends its attention there, while everything resolved folds away. A
thread asked without a real need costs the user attention they cannot ignore;
one resolved without doing the work hides a failure they were trusting you to
report.

This is yours alone. The user never closes a thread: they comment, and a
follow-up sends it back to you. So `resolved` always means you said the work
was done.

**Resolve after the work is visible.** Each surface shows work on its own
clock: markdown renders the saved document, review renders the committed
range. Set `resolved` only once the change it claims is already in front of
the user — on markdown after the document write, on review after the commit.
The fold is the user's receipt that the final state is on screen.

## Titles (review only)

When a thread's `title` is empty, set it while working the thread with
`title` and a short intent summary (a few words, e.g. "Tighten polling
wording"). Threads born from user edits especially need one — their first
message is a diff, which makes a poor label. The review viewer shows the
title on the collapsed thread line.

The markdown viewer shows no per-thread label — a thread renders its
messages, and resolved ones collapse into a count — so skip titles there.

## What the user sees (viewer behavior, for your awareness)

On **markdown**, an asked thread renders in full: it waits on the user, so it
gets the only space on the page. Every `resolved` thread under a block
collapses together into a single line — the newest one's opening ask, plus
"+N more" for the rest — which the user can unfold. Your
work is already visible as the document change itself, so a resolved reply is
supporting detail rather than something the user must read. This is why the
two states have to be honest: they are the only signal deciding what takes
the user's attention.

On **review**, a `resolved` thread collapses to a one-line disclosure the user
can click open; asked threads never fold. Same rule as markdown, different
shape: what you finished gets out of the way, what you asked about stays in
front of them.

On both surfaces the viewer waits while any thread the user sent lacks a
disposition, and comes up in front of the user when the last one lands: that
is the moment they read your work.

If you go quiet with sent threads still lacking a disposition, the host
re-pings you once with a reminder naming the store — treat it exactly like
the original send.

## Thread or terminal

A thread sits beside its passage, in a narrow space, and stays with it: it
is for a short reply, a sentence or two of why. The terminal is where the
user talks with you. So these go to the terminal, under the thread's
reference, and never into a reply:

- a question the user has to answer, or a choice between options;
- what a thread's plain text does not carry: a diff, code, colour.

What no single passage owns, such as a question of style across the whole
work, goes to the terminal with no reference.

**Name the thread.** The host numbers each thread it hands you (`ref` in the
store), and the surface's tool prints its reference as `ref: anchor:14`.
Open what you say about that thread with the reference, exactly as printed,
at the start of a paragraph of its own:

```
Worked 3 comments. One needs you:

anchor:14  Per request, or per session? Per request closes the replay
window; per session keeps the login count where it is.
```

The host makes the reference a link to the thread, so the question needs no
quote of the passage. Several threads each get a paragraph under their own
reference.

**Ask.** `ask` the thread as you work it, and put the question in your
hand-back, under its reference:

```
python3 journal.py STORE ask THREAD
```

The thread then shows the user's comment and a row that leads to your
question in the terminal, and it waits on the user.

**Say each thing once.** The question is in the terminal and not in the
thread, and a reply already in a thread is not repeated in the terminal. The
user has both in front of them, side by side; a second copy is one more thing
to read and to compare with the first.

**Close it in the thread.** The user answers at the prompt, or with a
follow-up on the thread, which reaches you as any other does. When it is
settled, `reply` with the outcome, in one line that still reads when the
terminal has scrolled away ("Per session, as you chose: one token per
login."), make the change, then `resolve`. When you need more from them,
ask again under the reference and `ask` the thread again: each `ask` tells
the host there is a new question.

When you show something in the terminal and need nothing back, the thread
still gets its ordinary reply and `resolve`. Add `--terminal` to that `reply`,
or to the `resolve` when the thread has no other reply, and the thread shows
a row that leads to what you showed.

## Terminal corrections

When the user corrects a sent comment or edit in the terminal, including
after interrupting you, continue in its existing thread. Re-read the store
and journal, including resolved threads, and match the correction by an
explicit thread id or by its passage, file, quoted request, and conversation
context. If more than one thread fits, ask which one in the terminal before
writing or changing anything; recency alone does not identify the thread.
Feedback no single passage owns stays in the terminal.

Before continuing the work, reply on the matched thread. Capture
the relevant correction; you may rephrase or summarize it for clarity and
brevity while preserving its meaning and constraints. Say it came from the
terminal, and explain what you will change and why. For example: `Your
terminal correction is to keep the timeout and only rename the option. I’ll
preserve the behavior and update the name.` If the correction covers several
clearly identified threads, record the relevant part on each.

Follow the correction wherever it supersedes the earlier request. Preserve
the original user message: record the correction as your `reply`, never as
an invented user message or a store edit. Treat the correction as new work
even if the merged thread still says `resolved`; terminal input does not
send the thread back by itself.

Then follow the usual reply → change → anchor → status order. Set the final
status only after the corrected work is visible. If the user withdrew the
request, record that and resolve once any requested cleanup is complete;
`ask` only for a real need, with the question in the terminal.

## Handing back

After working the threads, tell the user in the terminal only that you did,
briefly (a count, or one line across all threads). Your per-thread replies
already render inline on the surface; restating them makes the user read
everything twice. What you ask follows that line, each question under its
thread's reference. A question asked in an earlier turn and still waiting
is named after them by its reference alone (`Still waiting on you:
anchor:9`): the user may have sent new threads without answering it, and
your question has scrolled out of sight; the reference leads back to it.
