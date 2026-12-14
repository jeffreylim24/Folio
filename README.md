# Folio

A local-first agent that builds and maintains a knowledge base of your
career (projects, roles, education, skills) from the documents and notes you
give it, and later uses that knowledge base to tailor resumes to job
descriptions.

> **Status: early design.** There is no runnable code yet. The design is in
> [DESIGN.md](DESIGN.md), and the first slice (a terminal chat, then a first
> ingest) is being built now.

## Why

One resume doesn't hold enough about a person to tailor it well against a
job description. Folio builds a richer knowledge base from many sources
(resumes, transcripts, notes, things you tell it in chat) and draws on that
instead.

Folio started from a set of prose rules for an LLM-maintained wiki: never
invent a fact, ask instead of guessing, flag conflicts instead of
overwriting, no duplicate entities, store facts rather than wording. Prose
rules only hold if the model happens to follow them. Folio enforces them in
code where it can, and measures them with evals where it can't.

## How it works (planned)

- **You chat with it.** `folio` opens an ongoing chat session in your
  terminal. You paste or upload a document, or just describe something, and
  the agent proposes what to add.
- **The agent can only change the knowledge base through typed tools.** Every
  fact must carry a quote from its source, and the code rejects any quote
  that isn't actually in the source. Conflicting values are flagged, not
  overwritten. Near-duplicate entities are caught before they're created.
- **You review before anything lands.** Each turn ends with a changeset of
  proposed entities, facts (with quotes), conflicts and questions. You accept
  all, some or none.
- **You browse the result in Obsidian.** The source of truth is YAML that only
  Folio writes. It renders plain, linked markdown pages you can open as an
  Obsidian vault, with graph view included.
- **The eval harness is a first-class part of the project.** Synthetic
  personas with known facts and planted traps (contradictions, inflated
  claims, near-duplicates) measure whether the agent follows the rules, and
  track quality, cost and latency across models and providers.

## Privacy

Your knowledge base stays on your machine as plain files in a local git
repo. Folio doesn't store anything in the cloud. It does send content to the
LLM provider you configure: the conversation, the documents you give it, and
the knowledge-base pages the agent reads. Eval fixtures in this repo use
synthetic personas only.

## Stack

Python (uv, pytest, ruff). LLM calls go through Pydantic AI's direct API with
a hand-written tool-calling loop. Anthropic is the first provider, with
others planned and compared using the same eval harness.

## Roadmap

1. Terminal chat with streamed replies
2. A first ingest into an empty knowledge base
3. Duplicates, conflicts, changes over time and batched questions
4. PDF and .docx input, gap questions, edit detection
5. Eval harness: personas, fixtures and scorers
6. Model and provider comparisons, and a calibrated LLM judge
7. Resume tailoring, knowledge-base tidying, resume review, job-fit scoring

Everything past the current slice is provisional. See
[DESIGN.md](DESIGN.md) for details.
