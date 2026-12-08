# Markdown document threads (agent guide)

**Trigger:** a terminal message names a markdown document, its `-comments.json`
store, and an open-thread count. Unlike a review — which you start yourself, so
you know where everything lives — this loop starts host-side (the user opened
the document in their viewer), so that message is your introduction to the
document: read both paths from it rather than assuming any prior context. The
user is reading — and editing — the document live while you work; their
comments and edits arrive as threads. Being pointed this way means the host
supports the protocol; just work the threads.

The two files, how you write to them, and the status lifecycle are the
shared contract in **`../contract.md`** — read it first. This runbook is
what's specific to the markdown surface.

A later terminal correction to a sent comment or edit continues the same
thread, even without a new host pointer. Follow `../contract.md` (Terminal
corrections).

## Where things live

For a document at `/path/NAME.md`, the pair sits in a folder beside it:

```
/path/.agent-threads/NAME-comments.json   # the store — the viewer writes it, you read it
/path/.agent-threads/NAME-agent.jsonl     # your journal — ../journal.py writes it
```

`NAME` is the document's basename verbatim (no case or character transformation);
the markdown extension is replaced by `-comments.json`, matching the review
store's derivation. `/docs/launch-plan.md` →
`/docs/.agent-threads/launch-plan-comments.json`.

The folder keeps the store next to its document without putting an untracked
file beside every document that has one, so a single `.agent-threads/` line in a
global gitignore covers the surface everywhere. Read the path from the trigger
message rather than deriving it.

The viewer creates the store; a missing store means no threads yet — never
create it yourself. The journal is yours: your first write creates it.

To see what needs you, run the tool beside this runbook rather than reading
the store and journal whole — the trigger message gives this runbook's path,
and the tool sits in the same directory:

```
python3 <runbook dir>/open-threads.py /path/.agent-threads/NAME-comments.json
```

It merges the pair per `../contract.md` and prints only the threads that need
you, each with its reference (`ref: anchor:14`), its anchor and full message
history; `--all` prints one line per thread instead. The files stay the
truth — the tool only reads them.

## Anchors on this surface

Markdown anchors are prose anchors: `snippet` (exact text in the document),
optional `context`, and `heading` (the nearest heading above) — no
`path`/`side`/`line`, and no `anchor_status` to act on here. The viewer places
each thread by finding its `snippet` in the live document, and shows one whose
text is gone as an orphan; it never asks you to repoint an anchor, because you
re-read the document from disk each pass (below) and work from the live text,
not a stored position. Keep `snippet` current when your own edits change the
anchored text so the thread stays placed; if that would leave it trivially short
or common (a single stopword), widen it to the surrounding phrase.

A quote from a **table** says where it sits: `context` is the text of its
row, and a quote from inside one cell also carries `column`, the header of
its column. A cell's text ("Yes", "0") repeats down a column and along a row,
so read the three together to find the cell: the row, the column, then the
quote in it. When your edit changes that row, update `context` along with
`snippet`, so the viewer still finds the cell.

A comment on an **image** is the exception: an image carries no text, so its
anchor uses `src` (the image's path as authored in the document) with `snippet`
holding the image's alt text as a label. Read it as a comment on that image; if
your edit replaces or moves the image, update `src` to keep the thread placed.

## Threads born from user edits

A thread whose first message carries an `[Edit]` block is the user marking a
change on the document. The marks are the passage as the user sees it
(rendered, without markdown syntax) with their suggestions in place: `<del>` is
text they struck to remove, `<ins>` is text they added — `The polling
<del>utilizes</del><ins>uses</ins> a timer`. A pure deletion carries only
`<del>`, a pure insertion only `<ins>`. Every edit arrives this way, markup
blocks included — the marks always sit over the rendered text, never the
markdown source.

A mark can carry real newlines. In a **fenced code block** —
`<ins>const x = 1;\nconsole.log(x);</ins>` — the break is part of the
suggestion: reproduce it exactly. In **prose**, a newline inside `<ins>` is
the user starting a new line on the rendered surface, where block structure
is invisible: the break's position is theirs, its markdown form is yours.
Choose the form from the content and its surroundings — a short title-shaped
line before related prose may become a heading, an enumeration becomes list
items, otherwise a new paragraph or a continuation of the block. Keep the
user's words verbatim and never fold their lines back together.

**The edit is not applied — it is a suggestion for you to make.** Re-read the
document from disk and apply the marks to the source: struck text is removed,
inserted text is added, and you decide how it lands in the markdown (which
syntax to keep or drop, since the marks are over rendered text). A second user
message on the same thread, when present, is the user's note about the edit —
read the two together.

**The user's words express intent, not final wording.** Re-read the document
from disk, then apply the intent: fix grammar and spelling, complete
fragments, and adjust surrounding text for consistency. Keep the user's
meaning and voice. This holds for an edit that arrives with no note as much
as for one with a question attached: the absence of a note does not make the
wording decided, so an awkward phrase is revised the same way, and the reply
names what changes so the user can push back. Reply describing what you are
changing, make the change, then resolve.

**Keep the edit's footprint small, and check one paragraph back and one
forward.** The change lands in the sentence the user marked and in the
sentences connected to it, up to one paragraph before and after: the
ones that now repeat, contradict, or dangle off it, such as two paragraphs in a
row opening with the same word. Anything wider you would change goes to the
user as numbered proposals, each with its intention, in the terminal under the
thread's reference (Threads and the terminal, below), and the thread is left
`"open"` so the user sees them; when they answer, apply what they took and
resolve. A wider change buries the user's own edit inside yours, and they
cannot evaluate what they cannot track. This is a soft rule: when the note or
the marks themselves ask for a larger change, make it directly.

**Every reply carries your judgment.** "Applied" alone tells the user nothing
about whether you weighed the edit. When you apply one, say in a clause what
it gains, or what it costs if you saw a cost and applied it anyway. When you
change the wording, say what you changed and why. When you decline, say why.
One or two sentences: the document shows what you did; the reply is for a
shared understanding of why, and brevity is part of the value. What needs
more than that is not a reply (next).

## Threads and the terminal

A thread sits beside its passage, in a narrow space, and stays with the
document: it is for the short reply above. The terminal is where the user
talks with you. So on a document these go to the terminal, under the
thread's reference, and not into a reply:

- a question the user has to answer, or a choice between options;
- proposals for wider changes (above);
- what the terminal's formatting carries and a thread's plain text does not:
  a diff, code, colour.

**Name the thread.** The host numbers each thread (`ref` in the store), and
the tool prints its reference as `ref: anchor:14`. Open what you say about
that thread with the reference, exactly as printed, at the start of a
paragraph of its own:

```
Worked 3 comments. One needs you:

anchor:14  Per request, or per session? Per request closes the replay
window; per session keeps the login count where it is.
```

The host makes the reference a link to the thread in the document, so the
question needs no quote of the passage. Several threads each get a paragraph
under their own reference.

**Mark the thread.** `block` it with `--terminal` in place of a text:

```
python3 <runbook dir>/../journal.py /path/.agent-threads/NAME-comments.json block THREAD --terminal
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
login."), make the change, then `resolve`. `--all` lists each thread with
its reference, to find it again.

When you show something in the terminal and need nothing back, the thread
still gets its ordinary reply and `resolve`. Add `--terminal` to that `reply`,
or to the `resolve` when the thread has no other reply, and the thread shows
a row that leads to what you showed.

## Round trip

Write the journal with `journal.py` (`../contract.md`, Writing the journal),
one directory up from this runbook:

```
python3 <runbook dir>/../journal.py /path/.agent-threads/NAME-comments.json reply THREAD -
```

Work thread by thread. For each thread needing work, including one continued
by a terminal correction, do these in one step, back to back: `reply`, saying
what you are changing and why; the edit to the document; `anchor` when the
edit changed the thread's anchored text; then `resolve THREAD` with no text,
since the reply carries your words, or `block THREAD --terminal` when you
need the user (Threads and the terminal). The user sees your words and the
change together, and the status lands last, so `resolved` never claims a
change the user cannot see yet. A thread with nothing to change takes one
`resolve THREAD TEXT`, or the `block`.

Hold the status of the round's last thread until after the sweep: once the
edits are done, run the tool with `--sweep /path/NAME.md`, repoint each
thread it prints with `anchor` at its passage's current text (snippets match
rendered text, never markdown source; the tool's check is an approximation
of the rendering, so look at the passage before you repoint), then set that
last status. Orphaned resolved threads fall to an unlabeled pile at the
article end, where the user will not find your replies. Hand back one brief
terminal line, not a restatement (`../contract.md`); what you ask in the
terminal follows that line.

`block` a thread only when you are genuinely **blocked** — you cannot
do what they asked without a decision or an answer from them — and say
exactly what you need, in the terminal under the thread's reference (Threads
and the terminal). Everything you resolved folds into a
single line under its block, so an open thread is the one thing the user must
look at. Blocking on an **edit** also keeps its block locked: while the thread
is open the user cannot revise that suggestion in place, only answer you. So
resolve an edit whenever you reasonably can. Do their ask when you can; ask
only when you must.
