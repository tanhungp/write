# Write

Write is a local-first, repo-native framework for human-led book writing. Markdown and YAML are the source of truth, Git is the primary writing journal, and AI agents help with planning, review, research, continuity, and export without silently taking over the manuscript.

## Install

From this repository:

```bash
python -m pip install .
```

For an isolated command-line install:

```bash
pipx install .
```

With uv:

```bash
uv tool install .
```

The reliable fallback, useful during development or before installation, is:

```bash
python -m write --help
```

## Start A New Book Project

```bash
mkdir my-book
cd my-book
write init
write new chapter "Opening"
```

Then write manually in VSCode or another editor:

```bash
# edit manuscript/draft/chapter-001-opening.md
/write review manuscript/draft/chapter-001-opening.md
git add .
git commit
write export markdown
```

If the `write` command is not installed, run the same commands through Python:

```bash
python -m write init
python -m write new chapter "Opening"
python -m write export markdown
```

## Folder Structure

`write init` creates:

```text
book.yaml
manuscript/draft/
manuscript/final/
manuscript/scraps/
story/
research/
reviews/
suggestions/ai/
journal/
exports/
.write/
skills/write/SKILL.md
.github/copilot-instructions.md
AGENTS.md
CLAUDE.md
```

The generated `skills/write/SKILL.md` is the canonical instruction file for AI agents. `AGENTS.md`, `CLAUDE.md`, and `.github/copilot-instructions.md` are adapters that point agents back to that skill.

## Slash Command Model

Use these commands with Codex, Claude, Copilot, or another agent inside the project:

```text
/write help      decide what to do next
/write work      plan, brainstorm, structure
/write review    critique draft
/write research  investigate plausibility
/write check     continuity, timeline, canon
/write export    compile manuscript
/write log       summarize Git history
```

The CLI intentionally stays smaller:

```bash
write status
write new chapter "Chapter Title"
write wordcount
write export markdown
write log
write install-hooks
write index
```

## Git As Journal

Git history is the primary activity journal. Recommended commit messages:

```text
draft(chapter-008): write Ari and Minh argument
revise(chapter-002): sharpen opening tension
canon(ari): clarify what Ari knows about the letter
research(memory): add smell-memory notes
review(chapter-004): add pacing review
```

Install the commit-message helper:

```bash
write install-hooks
```

It installs `.git/hooks/prepare-commit-msg` from `.write/hooks/prepare-commit-msg`, inspects staged files, and pre-fills a structured message with intent, story changes, canon changes, open questions, and next steps. It does not call external AI APIs.

## Export

```bash
write export markdown
```

This compiles `manuscript/draft/*.md` in filename order into `exports/manuscript.md`, with a title page from `book.yaml`. YAML front matter stays out of the exported manuscript.

## AI Authorship Policy

The human writes the book. By default, AI should not write or rewrite files under `manuscript/`. AI suggestions belong in `suggestions/ai/`; reviews belong in `reviews/`; research belongs in `research/`. The `.write/` directory contains rebuildable derived artifacts, not source of truth.
