# Folio roadmap

Where Folio is and what comes next. The design behind it is in
[design.md](design.md). Tick a step here when it lands on `main`.

Each slice is delivered on one or more feature branches, named for what
they deliver rather than for the slice number. Everything past the
current slice is provisional: revisit it when we get there.

## Slice 1: terminal chat (done)

- [x] Project skeleton (uv, pytest, ruff); `folio` starts a chat prompt.
- [x] Real streaming chat with Sonnet through Pydantic AI: a plain
      chatbot.

Done when: I run `folio`, type messages, and get streamed replies from
Sonnet in an ongoing conversation. Met in PR #1 (`feat/terminal-chat`).

## Slice 2: a first ingest (in progress)

- [x] Find or create the KB folder: `$FOLIO_PARENT/Folio/kb`, marked by
      `.folio/`, created only after a yes and never adopted from a folder
      Folio didn't make. PR #2 (`feat/kb-setup`).
- [ ] Pydantic models for Entity, Fact and Source, with YAML save/load
      (round-trip test).
- [ ] Render an entity to markdown in the KB folder.
- [ ] Tool loop with the read tools.
- [ ] Staged `create_entity` and `add_fact`, with the quote check.
- [ ] Changeset view: accept/reject, write YAML, render pages.

Done when: I paste my resume's text, review the proposed facts with their
quotes, accept, and browse the result in Obsidian.

Carried into this slice:
- Tests for `cli.main`, the chat loop (CRAP 80.7), deferred from slice 1
  until the CLI grows.
- Passing the KB path into `Chat`.
- Splitting `setup_kb` (CRAP 8.0) if it grows.

Open before starting:
- Keep CLAUDE.md's ingest rules (typed tools write YAML, staged
  changeset, quotes checked against the source), or relax them for a
  first spike where tools write pages directly? Relaxing needs a
  CLAUDE.md change.
- The old `ingest-resume` skill isn't in the repo. If the prompt is built
  from it, a committed copy can't contain personal data.

## Later slices (provisional)

3. Ingest a second document properly: `find_similar`, the single-value
   rules, `flag_conflict`, `record_change`, `ask_user` with batched
   questions, committing the KB repo on accept.
4. Ingest parity with my current `ingest-resume` skill: PDF and .docx
   input, the interview style for typed facts, open questions about gaps,
   edit detection. Check-in: is the terminal still working for me, or is
   it time for a panel or my own app?
5. Evals: choose the runner, first persona, 3–5 fixtures, deterministic
   scorers, capturing real failures.
6. Model comparison (Opus/Sonnet/Haiku), then a provider comparison
   (e.g. OpenAI, Gemini, a local model through Ollama); LLM judge plus
   calibration.
7. Then: tailoring, tidying the KB, resume review, job-fit scoring.
