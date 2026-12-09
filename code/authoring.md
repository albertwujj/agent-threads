# Authoring a review package

A **review package** is a single markdown file you (the agent) write to make a
change easy to review. A user runs a tool that **combines your file with the git
diff** into one review, then reads it and **comments — on your explanations and on
the code.**

The diff already exists in git. **Your value is to surface what matters** — order,
group, and explain the parts that need a human's judgment, and leave out the parts
that don't. Aim to cost the reviewer the **least time** while leaving them confident
they understood the change. Since they comment on your **reasoning** as much as the
code, make your explanations clear and defensible. (The full review loop — how
comments come back and how you respond — is in `produce-review.md`.)

## Highlights, not completeness
A review is **not** a complete tour of the diff — it's the highlights. Show what helps
the reviewer understand the change and what needs their judgment; leave the rest out so
the important parts stand out — **don't aim for completeness.**

- **Skip the trivial.** Pure import add/remove, renames, formatting, boilerplate,
  generated files, mechanical refactors — don't embed or explain them. They cost the
  reviewer time and bury the signal.
- **Leave out moved code.** Code that only moved, or changed indentation without
  changing what it does (e.g. a body wrapped in a `with`/`try`), shows in the
  standard diff as all its lines removed and added again. Here, narrow the
  `:::diff` `L<start>-<end>` to the genuinely-new lines and say what moved where.
  If the move changes logic (e.g. execution order), it needs review: show it with
  `:::code` and explain it in the paragraph beside the code.
- **Lead with what needs judgment.** New behavior, non-obvious logic, anything risky or
  subtle — that *is* the review.
- **Surface trade-offs and seek confirmation — especially ones you haven't already
  discussed with the user.** If you chose between approaches, made an assumption, or
  accepted a downside, call it out and ask. A silent trade-off is the most expensive
  thing for the reviewer to discover later.

## The summary lives in the commit message — don't repeat it here
**Improve the commit message** — clear subject; body with the summary and any key
context, per the nearest `commit-message.md` or similar up the tree, if the project
has one. The package itself is
**only** the organized, explained diff.

## File format
Markdown with a small YAML frontmatter:

```markdown
---
range: origin/main..add-rate-limiter   # branch (or SHA) tip — pinned, not HEAD
---

## <section heading>
<your explanation — the *why*, and how this section relates to the others>

:::diff src/limiter.py L40-60
:::diff src/server.py L88-95
```

- **Frontmatter** — just the scope: a committed `range: A..B`. A `base: <ref>`
  scope (base → working tree) is **rejected** — it reviews the volatile working
  tree, where comment anchors drift. **Pin both ends** to stable refs — a branch
  (`origin/main`, your feature branch), a tag, or a SHA — and **never `HEAD` or a
  HEAD-relative ref** like `HEAD~1`: a moving base silently re-scopes as commits
  land, and a moving tip re-resolves on a branch switch, so a switched-away review
  still looks in sync. The review **always opens**; if it's out of date it shows a
  red banner — for uncommitted *tracked* changes (untracked are fine and expected),
  commits past the tip, or HEAD on a different branch — with a **Notify agent**
  button. If the user clicks it you're prompted to bring the review current; the
  open review then auto-refreshes and the banner clears. (Title comes from the
  commit; don't set one.)
- **Headings** (`##`, `###`, …) — your sections and their nesting. The order of
  sections **is** the reading order (see *Ordering*).
- **Prose** — your explanation, plain markdown.
- **`:::diff <path> L<start>-<end>`** — embed a selected new-side line range
  from the file's diff. A range is required for every file type, including
  Markdown; a directive without one is rejected. Choose the smallest coherent
  passage that supports one review point, including the surrounding context
  needed to judge it. The diff is pulled live from git; you only reference it.
  For a deletion, select the next surviving line or the gap after the last line;
  for a fully deleted file, use `L1-1`.
- **`:::code <path> L<start>-<end>`** — embed that slice of the file as it stands
  at the range tip, with no diff. Use it for code the change depends on or copies:
  a callee the new code calls, the existing shape a new block follows. Slice it as
  tight as a diff block; a range is required. The paragraph right before the
  directive renders beside the code, so put the why there. If the slice touches
  changed lines the viewer marks them; split it, with the changed lines in a
  `:::diff` and the unchanged ones left in `:::code`. Lines that only moved are
  not changes: the viewer marks them as moved and names where they came from.
- **Range form is exact**: `L<start>-<end>`, both ends, dash between. A single
  line is `L42-42`.

## Decision headings
The outline is the reviewer's map of decisions that need their input. Give each
one a heading with a state followed by the words the reader will see:

```markdown
## [unconfirmed] Decision: link lifetime
```

Once the user's answer settles it:

```markdown
## [confirmed] Decision: link lifetime
```

- **Keep the heading words fixed.** The viewer turns only the bracketed state
  into an amber circle or green check, in both the heading and outline. The
  user confirms by ticking the circle, which reaches you as a `[Confirm]`
  thread message naming the decision in those words.
- **One decision per heading.** State what you chose, what it costs, and what
  you'd do instead. "Is this OK?" gives the reviewer nothing to push against.
- **The user decides; you record it.** Their answer may be a `[Confirm]`, which
  keeps your choice as written, or words inline or in the terminal, including
  choosing an alternative to your proposal. Change the state
  to `[confirmed]` and update the explanation with the agreed choice. A question,
  an ambiguous answer, or your own preference does not settle it.
- Restore `[unconfirmed]` if the choice or a material assumption is reopened,
  and explain what needs deciding again.
- Leave ordinary headings unmarked, and say once near the top that only
  unconfirmed decisions need a response. Keep confirmed decisions as a record.
- Use the literal spelling above. `rg '^#+ \[unconfirmed\] Decision:'` lists
  outstanding decisions. The state belongs before `Decision:`, matching the
  order of the visible status mark and heading.

A confirmed decision records the user's choice. A `resolved` comment thread
records that you did what they requested, per `../contract.md`; neither state implies
the other. When a decision requires code edits, make the agreed result visible in
the committed review before resolving the thread.

## Ordering and grouping — your main levers
A diff arrives in a fixed, mechanical shape: file by file, top to bottom.
**Don't blindly follow it** — re-grouping and re-ordering the blocks into a
conceptual narrative is the point, and you have minimal restriction:

- **Group by concept, not by file.** Related blocks from *different* files belong
  under one heading if they're understood together (e.g. a new function and its
  call site). Put several `:::diff` from several files in one section.
- **Put a unit test right after the code it tests** when the test shows that
  code's contract: what it accepts, what it refuses, its boundaries and edge
  cases. Embed only the tests for that block (`L<start>-<end>`), in the same
  section, with one line on what they pin. For example, the threshold parsing
  code is followed by its tests for valid values, refused values and the cap.
  The reviewer then checks the contract while the code is still in mind.
  Do this without being asked. Put the remaining tests in a final *Tests*
  section: end-to-end tests, expected-output files, fixtures, and tests that
  span several sections.
- **Order so the reader holds less in their head.** Put a change *before* the
  changes that depend on it — foundational first, dependents after.
- **Explain the order — the dependency narrative.** Because *you* control order,
  use it to tell the story, and name the relationships in one line:
  - *why-before*: "**used by** the *Wiring* change below."
  - *why-after*: "**builds on** the limiter from *Core* above."
  Order + these one-liners let a reviewer follow the change forward and backward.

## What to explain — and what not to
- **Do** explain the **why**, and **how blocks relate** (enables / builds-on /
  guards / replaces). Those relationships aren't visible in any single spot — they
  are exactly what you add.
- **Do not** restate **what** the code does.
- **Show, don't describe, the unchanged code a block leans on.** A callee the new
  code calls, or the shape it copies, is a `:::code` slice under your one-line why,
  not a paragraph restating it.
- **Do not** repeat **code comments.** Code comments describe the code; if it's
  already in a comment, the reviewer will read it in the diff. Your prose is for
  the reasoning and cross-block story that *isn't* in the code.
- **Explain the *change* in the package; explain the *code* in the code.** This
  split is the point of the package:
  - **Change-talk belongs here — and must never become a code comment.** A diff
    needs delta explanation: what this replaces, why this approach over the old
    one, what actually changed vs. what merely moved. Code comments can't hold
    it — a comment narrating the change ("now uses X", "was Y before") describes
    history, not the code, and is stale noise the moment it merges. The package
    is the home change-talk never had; that is what makes a diff reviewable.
  - **Code-talk belongs in the code, as part of the change.** When a block needs
    prose about what it does or why it's written that way, write it as a code
    comment — durable, serving every future reader, and read right in the diff.
    Often the better fix is clearer code — a better name, a constraint stated
    where it holds — and then nothing needs saying.
- **Prefer small, focused blocks** — slice the diff into the smallest coherent
  bites (`L<start>-<end>`) and put attention where it matters.

## Worked example
```markdown
---
range: origin/main..add-rate-limiter
---

## The limiter, and where it guards
The bucket admits a request only when it holds ≥ 1 token. Introduced first; **used
by** the server wiring below.

:::diff src/limiter.py L40-60

The tests pin that rule: admit at one token, refuse at zero, refill capped at
capacity.

:::diff tests/test_limiter.py L10-48

The check slots into `handle()` between parse and auth; the existing order below
(unchanged) is why it can sit there without touching auth.

:::code src/server.py L70-84
:::diff src/server.py L88-95

The server check sits *before* auth (it **builds on** the limiter above) so
unauthenticated floods are shed early.

## [unconfirmed] Decision: default refill rate
**Builds on** the limiter: exposes its capacity and refill rate as settings.

:::diff src/config.py L20-28

I defaulted the refill to 10/s, which sheds traffic on the current p99 burst. The
alternative is 25/s — never sheds, but a real flood reaches auth. Say which you
want; 10/s is the safer default and the one I'd keep.

## End-to-end tests
A flood against the running server, which no single section above covers.

:::diff tests/test_server_flood.py L10-42
```

## Quality bar — self-check before handing it over
- [ ] Commit message improved — summary + key context live **there**.
- [ ] **Highlights only** — trivial/mechanical changes (imports, renames, formatting) left out.
- [ ] **Trade-offs and undiscussed decisions called out** — each its own **`[unconfirmed] Decision:`** section, stating the choice, its cost, and the alternative.
- [ ] A line near the top says only unconfirmed decisions need a response; settled choices retain `[confirmed] Decision:` headings.
- [ ] Sections grouped **by concept**; related cross-file blocks together.
- [ ] A unit test that shows a block's **contract** sits **right after that block**; only end-to-end and cross-cutting tests are left for a final section.
- [ ] Order goes **foundational → dependent**; each section says **how it relates**.
- [ ] Prose adds **why/relationships** — no restated code, no repeated code comments.
- [ ] Change-talk (the delta's what/why) lives in the **package** — never as a code comment narrating the change.
- [ ] Code that needed explaining got a **code comment** (part of the change), not review prose.
- [ ] Every diff and context embed has an **explicit line range**, focused on one review point; routine changes that need no judgment are omitted.
- [ ] Unchanged code the reader needs to judge the change (a callee, a shape copied) shown with **`:::code`**, sliced tight, the why in the paragraph before it.
