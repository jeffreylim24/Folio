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

A deliberately simple first pass: chat about my resume, then write
markdown pages when I say so. CLAUDE.md's ingest rules (YAML source of
truth, staged changeset, quote checks) are relaxed for this slice and
come back in slice 3. The KBs it makes are test runs, cleared each time.

- [x] Find or create the KB folder: `$FOLIO_PARENT/Folio/kb`, marked by
      `.folio/`, created only after a yes and never adopted from a folder
      Folio didn't make. PR #2 (`feat/kb-setup`).
- [x] Read files into the chat with `/read <path>`: text from .pdf,
      .docx, .txt and .md, sent with my next message; drag files onto
      the prompt after `/read`, or tab-complete. PR #3
      (`feat/text-extraction`).
- [ ] Relax CLAUDE.md's ingest rules for this slice (docs, on main).
- [ ] The `ingest-resume` skill in the system prompt, and the KB path
      passed into `Chat`.
- [ ] Tool loop with `write_page`, which writes a .md page inside the
      KB only after a y/n in the terminal, and read tools that find and
      read files inside the Folio folder only (`feat/first-ingest`).

Done when: I `/read` my resume into the chat, the agent asks me
questions and shows a draft in chat, and after my yes the pages appear
in the KB and I browse them in Obsidian.

Decided (2026-12-16):
- Relax the ingest rules for a first spike, so there's a chat flow to try
  before the machinery.
- Files are attached the way Claude Code does it (drag and drop, `@`
  with completion), not by typing paths. No Finder picker for now.
  Revised the same day: an explicit `/read` instead, because spotting
  paths in every message lets a mistyped path through silently and
  takes `@` away from ordinary sentences. Files outside the Folio
  folder come in only through `/read`; the model's own read tools stay
  inside it.
- The `ingest-resume` skill isn't in the repo. If it holds personal
  data, it stays in a gitignored file that folio loads.

Carried into this slice:
- Tests for `cli.main`, the chat loop (CRAP 80.7), deferred from slice 1
  until the CLI grows.
- Splitting `setup_kb` (CRAP 8.0) if it grows.
- From PR #3, for the ingest step: text in a table nested inside a
  .docx table cell isn't read (check my resume in the done-when run),
  and there is no `/clear` for waiting files. The rest of what PR #3
  left is listed under its "Out of scope".

## Later slices (provisional)

3. The structured KB, deferred from slice 2: Pydantic models for Entity,
   Fact and Source with YAML save/load; pages rendered from YAML, with
   the hash check against hand edits; read tools; staged `create_entity`
   and `add_fact` with the quote check; a changeset view to accept or
   reject. CLAUDE.md's ingest rules apply again.
4. Ingest a second document properly: `find_similar`, the single-value
   rules, `flag_conflict`, `record_change`, `ask_user` with batched
   questions, committing the KB repo on accept.
5. Ingest parity with my current `ingest-resume` skill: the interview
   style for typed facts, open questions about gaps, edit detection.
   Keep the format of a PDF or .docx resume I give it, not only its
   text (slice 2 reads the text and drops the layout), so tailored
   resumes in slice 8 can follow it.
   Check-in: is the terminal still working for me, or is it time for a
   panel or my own app?
6. Evals: choose the runner, first persona, 3–5 fixtures, deterministic
   scorers, capturing real failures.
7. Model comparison (Opus/Sonnet/Haiku), then a provider comparison
   (e.g. OpenAI, Gemini, a local model through Ollama); LLM judge plus
   calibration.
8. Then: tailoring, tidying the KB, resume review, job-fit scoring.
