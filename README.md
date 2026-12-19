# Folio

A local-first agent that builds and maintains a knowledge base of your
career (projects, roles, education, skills) from the documents and notes you
give it, and later uses that knowledge base to tailor resumes to job
descriptions.

> **Status: early.** The terminal chat works: `folio` holds an ongoing,
> streamed conversation with Claude, finds or creates the folder for your
> knowledge base, and reads files into the chat with `/read` (and drops
> them with `/unread`). It doesn't fill the knowledge base yet; a first
> ingest is next. The design is in [docs/design.md](docs/design.md).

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

## Run it

You need [uv](https://docs.astral.sh/uv/) and an Anthropic API key.

```sh
git clone https://github.com/jeffreylim24/Folio.git
cd Folio
uv sync
cp .env.example .env    # then put your key after ANTHROPIC_API_KEY=
uv run folio
```

uv installs the right Python version if you don't have it. Folio reads the
key from `.env` in the repo, or from `ANTHROPIC_API_KEY` in your shell if it's
set there.

On first run, folio asks to create its folder at `~/Folio`, with the
knowledge base in `~/Folio/kb` (the folder you open in Obsidian). To put it
somewhere else, set `FOLIO_PARENT` in `.env` or your shell (the shell wins)
to an absolute path or one starting with `~`: `FOLIO_PARENT=~/Documents`
gives `~/Documents/Folio`. If a `Folio` folder is already there and Folio
didn't create it, folio refuses to use it rather than write into it.

| Key | Does |
| --- | --- |
| Enter | Send |
| `\` then Enter, Ctrl+J, or Esc then Enter | New line |
| Tab | Complete a file path after `/read`, or a waiting file after `/unread` |
| Ctrl-C | Stop the reply or a `/read`, or clear what you're typing |
| Ctrl-D | Quit |

Shift+Enter sends the same signal as Enter in most terminals. To use it for
a new line, set your terminal to send Esc then Enter for Shift+Enter (in VS
Code, a keybinding for `workbench.action.terminal.sendSequence` with text
`\u001b\r`).

### Reading files into the chat

`/read` reads a file and sends its text with your next message:

```
> /read ~/Documents/Job\ Hunt/My\ CV.pdf
Read My CV.pdf (3,412 characters).
Waiting for your next message: My CV.pdf
> what stands out to you?
```

- It reads .pdf, .docx, .txt and .md files (text files as UTF-8).
- Type `/read `, then drag files onto the prompt or press Tab to complete
  a path. Spaces in a path need a backslash (`My\ CV.pdf`) or quotes
  around it; dragging and Tab do this for you. `~` is your home folder,
  and other relative paths start from the folder you ran folio in.
- Name several files on one line, or use `/read` more than once: every
  file waits and goes with your next message, in order. A file that's
  already waiting is held once. If that message fails with an error,
  they wait for the one after.
- If any file can't be read (missing, an unsupported type, a
  password-protected PDF, a scan with no text), folio says why and holds
  none of the files from that line.
- Folio never looks for paths in ordinary chat. A line starting with `/`
  is a command, so a mistyped one (`/raed`) is shown as an error, not
  sent.

To drop a file that's waiting (the wrong one, or one too big to send),
use `/unread` with its path:

```
> /unread ~/Documents/Job\ Hunt/My\ CV.pdf
Dropped My CV.pdf.
Waiting for your next message: notes.md
```

- Press Tab after `/unread ` to choose from the files waiting: each is
  shown by name with its path beside it, and choosing one fills in the
  path. Typing the start of its name, or of its path from `~` or `/`,
  narrows the list.
- Paths are written as for `/read`, and you can name several on one line.
  A file is known by its path, so of two files named `cv.pdf` in different
  folders only the one you name is dropped.
- Naming a file that isn't waiting does nothing. Either way, folio then
  shows what's still waiting, or `No files are waiting.`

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

1. Terminal chat with streamed replies (done)
2. A first ingest into an empty knowledge base (in progress)
3. Duplicates, conflicts, changes over time and batched questions
4. Keep the format of a PDF or .docx resume for tailored resumes to follow;
   gap questions, edit detection
5. Eval harness: personas, fixtures and scorers
6. Model and provider comparisons, and a calibrated LLM judge
7. Resume tailoring, knowledge-base tidying, resume review, job-fit scoring

Everything past the current slice is provisional. Progress is tracked in
[docs/roadmap.md](docs/roadmap.md), and the design is in
[docs/design.md](docs/design.md).
