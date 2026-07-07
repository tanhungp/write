# Write

Write is a local-first, repo-native framework for human-led book writing. Markdown and YAML are the source of truth, Git is the primary writing journal, and AI agents help with planning, review, research, continuity, and export without silently taking over the manuscript.

## Install

From GitHub:

```bash
python -m pip install git+ssh://git@github.com/tanhungp/write.git
```

Or from a local clone of this repository:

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

The package installs three equivalent commands:

```text
write
write-book
writefw
```

`write-book` is the safest command name on macOS because `/usr/bin/write` already exists. The reliable fallback, useful during development or when shell command lookup is confusing, is:

```bash
python -m write --help
```

## Start A New Book Project

Install Write once, then initialize each book in its own empty directory. `write-book init` creates a fresh Git repo for the book if one does not already exist; it does not copy this framework repository's Git history.

```bash
mkdir my-book
cd my-book
write-book init
write-book new chapter "Opening"
```

Then write manually in VSCode or another editor:

```bash
# edit manuscript/draft/chapter-001-opening.md
/write review manuscript/draft/chapter-001-opening.md
# revise, then mark useful review files as status: addressed
git add .
git commit
write-book export html
```

If the `write` command is not installed, run the same commands through Python:

```bash
python -m write init
python -m write new chapter "Opening"
python -m write export html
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

## Recommended Workflow

1. Fill `book.yaml`.
2. Capture premise and canon in `story/`.
3. Create or update draft chapters in `manuscript/draft/`.
4. Ask for `/write review` or Copilot `/write-review`.
5. Save reviews in `reviews/` with review frontmatter.
6. Revise the manuscript.
7. Mark handled reviews as `status: addressed`.
8. Commit with a Git journal message.
9. Export Markdown or HTML.

## Review Lifecycle

Reviews use YAML frontmatter as the source of truth:

```yaml
---
id: review-chapter-001-YYYY-MM-DD
target: manuscript/draft/chapter-001.md
target_id: chapter-001
review_type: developmental
status: open
created_at: YYYY-MM-DD
addressed_at:
supersedes:
reviewer: ai
---
```

Use `open` for actionable reviews, `addressed` after revision, `superseded` when a newer review replaces it, and `archived` for history.

## Slash Command Model

Use these canonical commands with Codex, Claude, or another agent inside the project:

```text
/write help      decide what to do next
/write work      plan, brainstorm, structure
/write review    critique draft
/write research  investigate plausibility
/write check     continuity, timeline, canon
/write export    compile manuscript
/write log       summarize Git history
```

VS Code/Copilot custom prompt files cannot expose a nested slash command like `/write help`, so they appear as hyphenated shortcuts:

```text
/write-help      maps to /write help
/write-review    maps to /write review
/write-check     maps to /write check
```

The CLI intentionally stays smaller:

```bash
write-book status
write-book new chapter "Chapter Title"
write-book wordcount
write-book export markdown
write-book export html
write-book log
write-book install-hooks
write-book index
write-book refresh-instructions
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
write-book install-hooks
```

It installs `.git/hooks/prepare-commit-msg` from `.write/hooks/prepare-commit-msg`, inspects staged files, and pre-fills a structured message with intent, story changes, canon changes, open questions, and next steps. It does not call external AI APIs.

## Export

```bash
write-book export markdown
write-book export html
```

Markdown compiles `manuscript/draft/*.md` in filename order into `exports/manuscript.md`. HTML writes a standalone `exports/manuscript.html` reader with CSS-first chapter links, font-size controls, and dark mode. If JavaScript is available, it adds smoother chapter paging. YAML front matter stays out of exported manuscripts.

## Refresh Instructions

After upgrading Write, refresh generated instruction files safely:

```bash
write-book refresh-instructions
```

Existing edited files are not overwritten. Write creates `.new` sidecar files when a managed file differs.

## AI Authorship Policy

The human writes the book. By default, AI should not write or rewrite files under `manuscript/`. AI suggestions belong in `suggestions/ai/`; reviews belong in `reviews/`; research belongs in `research/`. The `.write/` directory contains rebuildable derived artifacts, not source of truth.
