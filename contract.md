# The thread store (shared contract)

One thread model carries the human↔agent conversation on two surfaces: a
**review package** (see `code/produce-review.md`) and a **live markdown
document** (see `md/user-intent.md`). Each conversation is a pair of files;
where they live is surface-specific and defined in each runbook. This doc is
the shared contract: the files, how you write to them, and how a thread
goes back and forth. If a helper here fails, see `troubleshooting.md`.

## Two files, one writer each

- `<stem>-comments.json` — the **store**: threads, the user's messages,
  anchors. The viewer writes it; you only read it.
- `<stem>-agent.jsonl` — your **journal**, beside the store: everything you
  say, and where your threads are anchored. You are its only writer, through `journal.py` (below). It may
  not exist yet; your first write creates it.

A thread's truth is the store with the journal applied in order. Every
reader, the viewer included, merges the two at read time, so a write is all
it takes for your reply to surface.

**A thread's state is whose move it is, read from who spoke last:**

- **sent** — yours. The user's message is the newest: they sent the thread,
  or followed up on it.
- **answered** — the user's. Your reply is the newest.

There is nothing else to set. You follow up until the user is satisfied, and
a user who is not follows up, which sends the thread back to you.

## Anchors

An anchor places a thread on the surface:

- `snippet` — the exact text the thread is about, as the user sees it.
- `context` — only when the snippet is short or repeated: the line or
  paragraph it sits in.
- Review code adds `path`, `side` and `line`. Markdown adds `heading`, the
  nearest heading above, and `occurrence` where several blocks under that
  heading read alike: which of them the thread is on, counted from 1 at the
  top. A quote from inside one **table cell** adds `column`,
  the header of its column, beside `context`, which holds its row; a markdown
  comment on an **image** adds `src`, the image's authored path, with
  `snippet` holding its alt text as a label. Read it as a comment on that
  image, and update `src` if you move or replace it.

## Writing the journal

Write through `journal.py`, beside this file. It stamps each event with the
time and the store's current turn:

```
python3 journal.py STORE reply   THREAD TEXT               # your words: they answer it
python3 journal.py STORE reply   THREAD [TEXT] --terminal  # you talk it over in the terminal
python3 journal.py STORE anchor  THREAD... --snippet TEXT [--context ...] [--heading ...]
                                 [--occurrence N] [--src ...]
                                 [--path ...] [--side old|new] [--line N]
python3 journal.py STORE title   THREAD TEXT               # review only
```

`STORE` is the `-comments.json` path. A `TEXT` of `-` is read from stdin;
use it for anything with quotes or several lines.

- **Write per thread, as you finish it** — never one batch at the end. Each
  write streams into the open viewer while you work.
- The journal only grows. Correct yourself with a further call (later
  events win); never edit the journal, and never write the store.
- Keep anchors current: when your own edit changes the anchored text,
  repoint the thread with `anchor` once the edit is made, so it stays
  placed. Check every thread in the store, not only the one you are
  working: chained edits on one passage orphan every earlier thread
  anchored to it.
- Keep the user's wait short, replying before the change or after it.
  Either order shows: the user reads each reply as it is posted, and sees
  the change when it is saved or committed.
- When no thread is sent, the turn is over: no further writes to the
  document, the code under review, or the journal until the user's next send
  or terminal follow-up about that work.

## Answering

A user follow-up sends a thread back to you: the follow-up is the whole
action, with nothing else to do. The store-level `turn` is the viewer's
alone; never change it.

Every sent thread gets a reply before your turn ends, including one you talk
over in the terminal (Thread or terminal, below). A thread left sent keeps
the viewer waiting on you.

**A reply promises its change.** Each surface shows work on its own
clock: markdown renders the saved document, review renders the committed
range. A reply can land before the change it describes, so make every
change a reply describes before you hand back (Handing back).

The user never closes a thread: they comment, and follow up when they are
not satisfied. So say plainly what you did, and when you did not do what
they asked, say so and why. A reply that sounds finished over work that is
not hides a failure the user was trusting you to report.

## Titles (review only)

When a thread's `title` is empty, set it while working the thread with
`title` and a short intent summary (a few words, e.g. "Tighten polling
wording"). Threads born from user edits especially need one — their first
message is a diff, which makes a poor label. The review viewer shows the
title on the collapsed thread line.

The markdown viewer shows no per-thread label — a thread renders its
messages, and answered ones collapse into a count — so skip titles there.

## What the user sees (viewer behavior, for your awareness)

Your answer to what the user sent stands in full beside its passage until
their next send, then folds, so what you answered gets out of the way. On
**markdown** every folded thread under a block collapses together into a
single line, the newest one's opening ask plus "+N more" for the rest; on
**review** each folds to a one-line disclosure. An answer already there
when the user opens the surface starts folded, and the user can open or
fold any of them.

On both surfaces the viewer waits while any thread the user sent lacks a
reply, and comes up in front of the user when the last one lands.

## Thread or terminal

A thread sits beside its passage, in a narrow space, and stays with it: it
is for a short reply, a sentence or two of why. The terminal is where the
user talks with you. So these go to the terminal, under the thread's
reference, and never into a reply:

- a question the user has to answer, or a choice between options;
- an answer that needs more than a sentence or two;
- what a thread's plain text does not carry: a diff, code, colour.

What no single passage owns, such as a question of style across the whole
work, goes to the terminal with no reference.

**Name the thread.** The host numbers each thread it hands you (`ref` in the
store), and the surface's tool prints its reference as `ref: anchor:14`.
Start what you say about that thread with the reference, exactly as printed,
alone on a line as a paragraph of its own, and say it below:

```
Worked 3 comments. One needs you:

anchor:14

Per request, or per session? Per request closes the replay
window; per session keeps the login count where it is.
```

The host makes the reference a link to the thread, so what you say needs no
quote of the passage. While the user reads the document beside the terminal,
the host keeps the terminal faint, and shows what follows a reference on its
own line at full contrast until the user goes back to the document. So put a
reference on its own line only where what follows is for the user to read
now. Elsewhere, name a thread inside a sentence (`Worked anchor:9 and
anchor:10.`), which leaves the terminal faint. Several threads each get
their own reference line.

**Reply in the thread too.** A thread you talk over in the terminal still
gets its reply, which answers it for this turn. Add `--terminal`, and the
thread shows a row that leads to what you say there. Leave out the text
when all you say is in the terminal:

```
python3 journal.py STORE reply THREAD --terminal
```

**Say each thing once.** What you say in the terminal is not repeated in the
thread, and a reply already in a thread is not repeated in the terminal. The
user has both in front of them, side by side; a second copy is one more thing
to read and to compare with the first.

**Close it in the thread.** The user answers at the prompt, or with a
follow-up on the thread, which reaches you as any other does. When it is
settled, make the change and `reply` with the outcome, in one line that
still reads when the terminal has scrolled away ("Per session, as you chose:
one token per login."). When you need more from them, put the reference on
its own line again, with the next question under it.

**One question at a time.** Of everything you would ask, ask one: the
question the user should settle now. Hold the rest, and work everything
else meanwhile. A held thread still gets its reply, saying a question about
it comes in the terminal, so the user knows and the thread does not wait on
you. New work goes first: when the user sends new threads or follow-ups
while a question waits, work them, and a question they raise is the one
you ask. Once it is settled, bring back what waits, the most recent first
and one at a time, each under its reference with a new `--terminal` reply.
Until then, do not repeat what waits.

## Terminal corrections

When the user corrects a sent comment or edit in the terminal, including
after interrupting you, continue in its existing thread. Re-read the store
and journal, including answered threads, and match the correction by an
explicit thread id or by its passage, file, quoted request, and conversation
context. If more than one thread fits, ask which one in the terminal before
writing or changing anything; recency alone does not identify the thread.
Feedback no single passage owns stays in the terminal.

Record the correction in your reply on the matched thread. Capture the
relevant correction; you may rephrase or summarize it for clarity and
brevity while preserving its meaning and constraints. Say it came from the
terminal, and what you changed and why.
For example: `Your terminal correction was to keep the timeout and only
rename the option, so I kept the behavior and renamed it.` If the correction
covers several clearly identified threads, record the relevant part on each.

Follow the correction wherever it supersedes the earlier request. Preserve
the original user message: record the correction as your `reply`, never as
an invented user message or a store edit. Treat the correction as new work
even if the thread is answered; terminal input does not send the thread back
by itself.

If the user withdrew the request, reply recording that, and do any cleanup
they asked for.

## Handing back

Before you hand back, list the threads the latest send handed you, with the
surface's tool and `--round`, answered ones included. Check that each
change a reply describes is made, and on a review committed. An interrupt,
a crash or a new session can cut a round short after a reply and before its
change: make the change, or correct the reply.

After working the threads, tell the user in the terminal only that you did,
briefly (a count, or one line across all threads). Your per-thread replies
already render inline on the surface; restating them makes the user read
everything twice. What you ask follows that line: the one question, under its
thread's reference on its own line (One question at a time). When nothing
newer needs the user, that is the most recent question still waiting, asked
again: the user may have sent new work without answering it, and it has
scrolled out of sight.
