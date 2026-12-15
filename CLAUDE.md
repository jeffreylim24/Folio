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
- One branch per feature or slice of work, even when it spans several
  sessions. Each session starts with a short brainstorm: what we'll
  accomplish, what's needed, and how.
- One commit at a time. Stop after each one. I review the diff and commit
  myself; you draft the commit message. Never commit or push anything
  without my explicit approval.
- Every change must be small enough that I understand it, can test it, and
  can say what it's for.
- When a branch is done, I open a PR to main and an agent reviews the whole
  PR for correctness and code quality.
- Use /ub-mode principles when writing or reviewing code.
- The superpowers brainstorming skill is welcome. Do NOT use its
  plan-execution or subagent-driven-development flows, or anything else that
  carries out several commits' worth of work in one go.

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
