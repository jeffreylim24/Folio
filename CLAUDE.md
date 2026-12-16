# Folio

A local-first agent that builds and maintains a knowledge base (KB) of my
projects, roles, education and skills from documents and notes I give it,
and later uses it to tailor resumes. The eval harness is a first-class part
of the project. See docs/design.md for the design and docs/roadmap.md for
the slices and where we are.

## How we work

- I build this part-time. Keep each session's goal small.
- I write as much of the code as possible. Default to guiding: explain,
  point me in a direction, review my code. Write code only when I ask, in
  small pieces with a stated purpose.
- Build what's needed when it's needed. docs/design.md is a starting point
  for anything past the current slice, not a plan to execute; revisit it
  when we get there instead of building ahead.
- docs/roadmap.md tracks progress. When a step lands on main, tick it
  there and note anything deferred to a later step.
- One branch per feature, even when it spans several sessions.
- Every session is either brainstorming or building, never both, so
  building always starts with a fresh context.

Brainstorming sessions
- Use the superpowers brainstorming skill, but not its plan-execution or
  subagent-driven-development flows. Don't invoke writing-plans after the
  note is approved.
- Always end with a note at
  docs/superpowers/specs/<date>-<topic>-design.md. It covers scope, the
  calls made, the branch name (<type>/<feature>) and an ordered list of
  small commits. It is gitignored: never stage it. Once I approve it,
  suggest the building session.

Building sessions
- Start in /ub-mode. Read the note, the progress log (if there is one
  yet), the roadmap and this file. Don't brainstorm again.
- The progress log, docs/superpowers/specs/<date>-<feature>-progress.md,
  sits next to the note and is gitignored too. Once I've committed, append
  one entry: the commit's subject and hash, what was built, calls made
  beyond the note, checks run and anything deferred. Then suggest the
  next building session, telling it to do the same.
- Make it work, then make it right.
- One commit at a time. Stop after each one. I review the diff and commit
  myself; you draft the commit message. Never commit or push anything
  without my explicit approval.
- Every change must be small enough that I understand it, can test it, and
  can say what it's for.
- Once it works and is right, open a PR to main, with my approval to push.
- Review loop: spawn two subagents to review the whole PR, one with
  superpowers:requesting-code-review and one in /ub-mode. Both read the
  note and the progress log, and judge the PR against what the branch
  set out to do, not only the diff. The main session
  compares the two results: what each missed, and what either overstated.
  It gives me one judged list of findings. We fix them and run the review
  again, until only minor findings remain and the PR is ready to merge.
- Never run anything that carries out several commits' worth of work in
  one go.

## Commands

- `uv run folio`: start the chat
- `uv run pytest`: run the tests
- `uv run ruff check . && uv run ruff format .`: lint and format

## Project structure

```
Folio/
├── src/folio/         the package; core and UI in one place for now
│   ├── agent.py       chat core and agent loop (only pydantic_ai importer)
│   └── cli.py         terminal UI, the `folio` entry point
├── tests/             pytest, one test_<module>.py per module, no model calls
├── docs/
│   ├── design.md      what Folio is and why; revisit, don't execute
│   ├── roadmap.md     slices and progress; tick steps here
│   └── superpowers/specs/   brainstorm notes for build sessions (gitignored)
├── .env.example       which env vars to set (ANTHROPIC_API_KEY, FOLIO_PARENT)
└── pyproject.toml     deps, the `folio` script, ruff rules
```

## Stack

- Python, managed with uv. Tests with pytest, lint and format with ruff.
- LLM calls go through Pydantic AI's direct API (`pydantic_ai.direct`), with
  our own tool-calling loop. Anthropic (Sonnet 5.5) is the only provider
  configured for now.
- Terminal chat UI in Python. An Obsidian panel (TypeScript) may come later.

## Architecture rules

- The agent core has no UI dependency. The terminal chat, any later UI and
  the eval runner all call the same core, which emits a stream of events
  (text, tool call, proposed change, question).
- Only the agent-loop module imports `pydantic_ai`.
- The agent changes the KB only through typed tools. Rules that code can
  enforce (quote must appear in the source, no silent overwrite of a
  single-value field, no duplicate entities) live in the tools, not only in
  the prompt.
- YAML in `<kb>/.folio/data/` is the KB's source of truth. Markdown pages are
  generated from it and never parsed back. Never overwrite a page whose hash
  differs from what Folio last wrote.
- Write tools stage changes into a changeset. Nothing reaches the KB until I
  accept it.

## Data and privacy

- No real personal data in this repo. Eval fixtures use synthetic personas.
  KB folders, captured real cases and `.env` are gitignored.
- API keys come from the environment, never from committed files.
- Unit tests for tools, storage and rendering make no model calls.
