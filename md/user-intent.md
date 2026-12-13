# Markdown document threads (agent guide)

**Trigger:** a terminal message names a markdown document and its
`-comments.json` store, and asks you to address the sent threads. Unlike a review — which you start yourself, so
you know where everything lives — this loop starts host-side (the user opened
the document in their viewer), so that message is your introduction to the
document: read both paths from it rather than assuming any prior context. The
user is reading — and editing — the document live while you work; their
comments and edits arrive as threads. Being pointed this way means the host
supports the protocol; just work the threads.

The two files, how you write to them, and how a thread goes back and forth
are the shared contract in **`../contract.md`** — read it first. This runbook is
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

To see the threads sent to you, run `threads.py` rather than reading the
store and journal whole — the trigger message gives this runbook's path, and
the tool sits one directory up:

```
python3 <runbook dir>/../threads.py /path/.agent-threads/NAME-comments.json
```

It merges the pair per `../contract.md` and prints only the sent threads,
each with its reference (`ref: anchor:14`), its anchor and full message
history; `--all` prints one line per thread instead, with its state, and
`--thread ID` one thread whole. The files stay the truth — the tool only
reads them.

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

A document can say one line several times: the same "Answer: waiting."
under each of three questions. `heading` tells such blocks apart when they
stand under different headings. Under one heading the anchor also carries
`occurrence`: which of them it is, counted from 1 at the top. Read both
before you act, since a comment or an edit on the third of three like lines
is about the third. Keep the count current as you keep `snippet`: when your
edit adds or removes a like block above a thread's, or leaves a thread on
text that repeats under its heading, repoint the thread with
`--occurrence N`. Where nothing repeats, the count is ignored.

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
names what changes so the user can push back. Make the change, and reply
saying what you changed.

**Keep the edit's footprint small, and check one paragraph back and one
forward.** The change lands in the sentence the user marked and in the
sentences connected to it, up to one paragraph before and after: the
ones that now repeat, contradict, or dangle off it, such as two paragraphs in a
row opening with the same word. Anything wider you would change goes to the
user as numbered proposals, each with its intention, in the terminal under the
thread's reference (Threads and the terminal, below), and the thread's reply
carries `--terminal` so the user finds them; when they answer, apply what
they took and reply with the outcome. A wider change buries the user's own edit inside yours, and they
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

What a thread needs from the user goes to the terminal, under the thread's
reference, as `../contract.md` sets out (Thread or terminal). On a document
that includes your proposals for wider changes (above), and a diff of what
you changed when the reply alone would not show it. The tool's `--all` lists
each thread with its reference, to find it again.

## Round trip

Write the journal with `journal.py` (`../contract.md`, Writing the journal),
one directory up from this runbook:

```
python3 <runbook dir>/../journal.py /path/.agent-threads/NAME-comments.json reply THREAD -
```

Work thread by thread. For each thread needing work, including one continued
by a terminal correction: the edit to the document; `anchor` when the edit
changed the thread's anchored text; and `reply`, saying what you changed and
why, with `--terminal` when you talk it over there (Threads and the
terminal). Reply as soon as you know, before the edit or after it
(`../contract.md`). A thread with nothing to change takes its reply alone.

Once the edits are done, run the tool with `--sweep /path/NAME.md` and
repoint each thread it prints with `anchor` at its passage's current text
(snippets match rendered text, never markdown source; the tool's check is an
approximation of the rendering, so look at the passage before you repoint).
Orphaned threads fall to an unlabeled pile at the article end, where the
user will not find your replies. Then run it with `--round` and check that
each change a reply describes is in the document (`../contract.md`, Handing
back). Hand back one brief terminal line, not a restatement
(`../contract.md`); what you ask in the terminal follows that line.

Ask only when you cannot do what the user requested without a decision or
an answer from them, and ask exactly what you need, in the terminal under the
thread's reference. Do what they requested when you can; ask only when you
must.
