# Folio design

Status: agreed 2026-12-14. Slices 1 and 2 are settled. Everything after
them is a starting point to revisit when we get there, not a plan to
execute.

## 1. What Folio is and why

Folio is a local-first agent that builds a knowledge base (KB) of my career
(projects, roles, education, skills) from the documents and notes I give it,
and later uses that KB to tailor resumes, review them, and assess job fit.

Why: one resume doesn't hold enough about a person to tailor against a job
description. A richer KB built from many sources does. Today I run this as
an "LLM wiki" maintained by Claude Code through prose rules. Those rules
are Folio's spec: never invent a fact, ask instead
of guessing, flag conflicts instead of overwriting, no duplicate entities,
store facts not wording. The weakness is that prose rules hold only if the
model follows them in that session. Folio enforces them in code where it can
and measures them with evals where it can't.

## 2. Goals, non-goals, anti-goals

Goals
- Ingest works as naturally as my current Claude Code workflow: an ongoing
  chat, not one-shot commands.
- Something I can interact with from the first commits onward.
- The KB rules are enforced by typed tools, and their effectiveness is
  measured by an eval harness.
- It's a vehicle for learning tool-calling agents and eval pipelines.

Non-goals (for now)
- Multi-user use, hosting, or a server. A future public release may allow
  bring-your-own-key. A hosted "my key plus a subscription" option would
  need a server that sees user content, so it's out of scope.
- An Obsidian panel or my own desktop app. Decided later, after using the
  terminal (see §10).

Anti-goals (failure even if it technically works)
- Changes too large for me to review, so I lose track of the code.
- Core logic first and UX last, so there's nothing to try until late.
- A one-shot CLI I never want to use.
- A fact in the KB that I never said or uploaded.

## 3. Decisions

| # | Topic | Decision | Alternatives considered |
|---|---|---|---|
| 1 | App shape | Staged: a Python core with no UI plus a terminal chat (a session like Claude Code); the KB folder is opened in Obsidian | Obsidian plugin now (UI before the agent works); own desktop app (rebuilds Obsidian); local web app (duplicates Obsidian) |
| 2 | Language | Python for everything until/unless an Obsidian panel (TypeScript) | TypeScript everywhere (no process boundary, weaker eval ecosystem, .docx editing); Go (thinnest AI ecosystem) |
| 3 | Agent loop | Own loop on Pydantic AI's `direct` API; Anthropic is the only provider configured | Raw Anthropic SDK behind our own boundary; Pydantic AI `Agent` (hides the loop); Claude Agent SDK (file/shell tools to remove) |
| 4 | Default model | Sonnet 5.5, a setting recorded with every eval run | Opus 5.5 (stronger judgement, 2x cost); Haiku 5.5 (for comparison only) |
| 5 | Provenance | Each fact carries a quote, checked against the source at write time and stored | Check but don't store; no quotes (as in the current wiki) |
| 6 | Storage | YAML in `.folio/data/` is the source of truth; markdown pages are generated and read-only | Markdown as the source of truth (needs a strict parser, cluttered pages) |
| 7 | Review | Write tools stage a changeset per turn; I accept all/some/none; Folio commits the KB repo when I accept | Approve each write (fatigue); apply now and review in git (bad facts land first) |
| 8 | Ambiguity | The agent keeps going, holds back dependent facts, and batches questions into the changeset | Stop at the first doubt |

Debugging habit (from 4): when a fixture fails on Sonnet, rerun that one
case on Opus. If Opus passes too → likely the model. If both fail → likely
the design.

## 4. Architecture

```
terminal chat ─┐
eval runner  ──┼──> core (agent loop, tools, KB store, renderer)
(later) panel ─┘         │ emits events: text delta, tool call,
                         │ changeset, question
                         └──> Pydantic AI direct API ──> Anthropic
```

- The core has no UI dependency and exposes a stream of events. The
  terminal chat consumes it in-process; a later panel would consume the same
  events across a process boundary.
- Only the agent-loop module imports `pydantic_ai`. Pydantic AI's message
  types are the boundary to providers. Anthropic-only settings (prompt
  caching, thinking) stay inside that module.
- Tool inputs are Pydantic models. An invalid or rule-breaking call is
  rejected and returned to the model as a tool error, never applied.

## 5. KB storage

```
<kb>/                       Obsidian vault, its own git repo
  .folio/data/<type>/<id>.yaml   source of truth (hidden from Obsidian)
  .folio/hashes.json             hash of each page Folio last wrote
  experience/ projects/ education/ awards/ ...   generated .md pages
```

- `<kb>` is `$FOLIO_PARENT/Folio/kb` (default `~/Folio/kb`). Folio creates
  it only where nothing exists; an existing `Folio/` without `kb/.folio/`
  is refused, never adopted.
- Entity YAML: id, type, title, aliases, facts, links. Each fact: id,
  field, value, source {label, quote}, plus `as_of` for dated history.
- Values are always strings, kept exactly as I gave them (no date
  normalisation). The serializer quotes everything to avoid YAML type
  coercion.
- Quotes live only in YAML. Pages show plain facts, links, and a "generated
  by Folio, don't edit" notice.
- Drift: before rewriting a page, Folio compares its hash. On a mismatch it
  refuses to overwrite and tells me. Later (public release): treat a hand
  edit as an ingest source that goes through the same tools and review.

## 6. Ingest

Tools
- Read: `list_entities`, `read_entity`, `find_similar(name)` (deterministic
  fuzzy match on titles and aliases).
- Write (staged): `create_entity`, `add_fact`, `flag_conflict`,
  `record_change` (change over time, old value kept with its date), `link`,
  `add_open_question`.
- Ask: `ask_user(question, options?, about)`. A tool, so evals can count
  questions.

Rules enforced in code
- The quote must appear in the source (the pasted or uploaded text, or my
  chat message), after whitespace normalisation.
- `add_fact` on a single-value field holding a different value → rejected
  ("use flag_conflict or record_change"). Same value → no-op.
- `create_entity` close to an existing title or alias → rejected unless
  `distinct_from` is given.
- No delete or merge during ingest. A merge happens only after I confirm one.

Flow: the agent stages what it's sure of, holds back facts that depend on an
open question, and ends its turn with a changeset (entities, facts with
quotes, conflicts, questions). I accept all, some or none, or reply in chat.
My replies start the next turn.

What gets sent to the model provider: the conversation, the text of
documents I paste or upload, the KB pages the agent reads through tools, and
the tool definitions. Nothing else leaves the machine. Eval runs send
fixture content (synthetic, or my real data for private cases run locally).

## 7. Evals (proposed; runner choice deferred)

- Personas: ground-truth YAML in the KB format. Fixture documents are drafted
  from it by an LLM and checked by me, with planted traps: a contradiction,
  an inflated claim, a near-duplicate entity, a vague claim.
- Deterministic checks: fact precision/recall against ground truth,
  duplicate entities, planted conflicts flagged, planted ambiguities asked
  about, and the rate of tool calls the code rejected.
- LLM judge: does the quote support the fact, did an accomplishment keep
  every claim and add none, was the question worth asking. It's calibrated
  against 30–50 cases I label; agreement is re-checked whenever the judge
  prompt or model changes.
- Output: a JSON file per case (scores, tokens, cost, latency, model,
  effort, git commit) and a summary to compare runs over time.
- CI: unit tests on every push; LLM evals on manual trigger only.
- Open: our own runner vs Inspect AI (decide at the eval slice); how
  real-use failures become fixtures without real data entering the repo.

## 8. Tailoring (direction only)

- Tailoring produces structured content (entries, bullets, order, and the KB
  facts behind each bullet). That content is what the evals score (coverage
  of job-description requirements, fabrication, omission), separately from
  layout.
- Output: fill a template made from my own .docx (e.g. docxtpl), because I
  keep my resume in Word and sometimes edit it myself.
- Page fit is a standalone tool usable on any .docx, including my manual
  edits: render to PDF, count pages, flag orphaned last lines. Tailoring uses
  it in a bounded fit-and-revise loop.
- Later evals: an ablation comparing a single resume against the KB, and
  retrieval vs the whole KB in context, and at what KB size that changes.

## 9. Outcomes I could claim (provisional)

No unsupported facts reaching the KB; conflict detection rate; duplicate
handling; fact recall and precision; judge–human agreement; quality vs cost
vs latency per model and provider; KB vs single-resume coverage; the
retrieval crossover point; real failures turned into fixtures. Every claim
names its fixture set and size, synthetic numbers are labelled synthetic,
and nothing is rounded up.

## 10. Slices

Slice 1: terminal chat (settled)
1. Project skeleton (uv, pytest, ruff); `folio` starts a chat prompt.
2. Real streaming chat with Sonnet through Pydantic AI: a plain chatbot.
Done when: I run `folio`, type messages, and get streamed replies from
Sonnet in an ongoing conversation.

Slice 2: a first ingest (settled)
1. Pydantic models for Entity, Fact and Source, with YAML save/load
   (round-trip test).
2. Render an entity to markdown in the KB folder.
3. Tool loop with the read tools.
4. Staged `create_entity` and `add_fact`, with the quote check.
5. Changeset view: accept/reject, write YAML, render pages.
Done when: I paste my resume's text, review the proposed facts with their
quotes, accept, and browse the result in Obsidian.

Each slice gets its own feature branch, named for what it delivers.

Later slices (provisional)
3. Ingest a second document properly: `find_similar`, the single-value
   rules, `flag_conflict`, `record_change`, `ask_user` with batched
   questions, committing the KB repo on accept.
4. Ingest parity with my current `ingest-resume` skill: PDF and .docx input,
   the interview style for typed facts, open questions about gaps, edit
   detection. Check-in: is the terminal still working for me, or is it time
   for a panel or my own app?
5. Evals: choose the runner, first persona, 3–5 fixtures, deterministic
   scorers, capturing real failures.
6. Model comparison (Opus/Sonnet/Haiku), then a provider comparison
   (e.g. OpenAI, Gemini, a local model through Ollama); LLM judge plus
   calibration.
7. Then: tailoring, tidying the KB, resume review, job-fit scoring.
