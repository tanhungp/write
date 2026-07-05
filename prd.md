# PRD: Write — Local-First Repo Framework for Human-Led Book Writing

## 1. Product summary

Build **Write**, a local-first, repo-native framework for writing novels/books with AI assistance.

The framework should help a non-professional writer plan, write, research, review, check continuity, track history, and export a manuscript while preserving the rule that the **human writes the book** and AI remains a collaborator, reviewer, researcher, and organizer.

The framework should be usable inside VSCode or any code editor. No custom UI is required.

The command namespace for agent interaction is:

```text
/write
```

The CLI command can be:

```bash
write
```

If `write` conflicts with system tools, the implementation may expose:

```bash
python -m write
```

as the reliable fallback.

---

## 2. Core philosophy

The framework must follow these rules:

```text
Markdown/YAML files are the source of truth.
Git history is the primary activity journal.
AI suggestions are advisory unless explicitly accepted by the human.
The manuscript is human-authored by default.
Local indexes, SQLite DBs, embeddings, and graph files are rebuildable derived artifacts.
```

AI must not silently write into manuscript files. When AI suggests prose, rewrites, or alternatives, it must place them in `suggestions/ai/` or `reviews/`, not directly into `manuscript/`.

---

## 3. Target user

The user is a technical person who wants to start writing books/novels seriously but is not a professional writer.

The user wants:

```text
- a lightweight writing framework
- VSCode-friendly files
- Git-backed writing history
- AI help for planning, reviewing, research, continuity, and export
- no fancy UI
- no overly complicated multi-agent system
- a portable skill pack usable by Codex, Claude, GitHub Copilot, and similar coding agents
```

---

## 4. Non-goals

Do not build:

```text
- a full writing app UI
- a web app
- a database-first manuscript editor
- a giant multi-agent orchestration platform
- automatic AI ghostwriting
- mandatory embeddings or graph DB in the MVP
```

Optional future features may include embeddings, graph search, Graphify integration, and richer export formats.

---

## 5. Agent portability requirements

The framework must include portable instruction files for common AI coding/writing agents.

Create these files:

```text
AGENTS.md
CLAUDE.md
.github/copilot-instructions.md
skills/write/SKILL.md
```

Rationale:

Codex supports project instructions through `AGENTS.md`; Claude Code supports persistent project instructions through `CLAUDE.md`; GitHub Copilot supports repository custom instructions via `.github/copilot-instructions.md`; Git hooks can be used to prepare structured commit messages. Use these files as adapters that point back to the canonical `skills/write/SKILL.md`.

The canonical skill file is:

```text
skills/write/SKILL.md
```

All adapter files should tell agents to read this file first.

---

## 6. User-facing command model

Keep the command surface small.

The public command namespace should be:

```text
/write help
/write work
/write review
/write research
/write check
/write export
/write log
```

Do not expose many tiny commands like:

```text
/write timeline-check
/write character-knowledge
/write contradiction-report
/write scene-continuity
```

Those should be internal behaviors under `/write check`.

---

## 7. Command behavior

### 7.1 `/write help`

Purpose: decide what the writer should do next.

The agent should inspect:

```text
- book.yaml
- manuscript/
- story/
- journal/
- recent git commits
- reviews/
- suggestions/
- open questions
```

Then recommend the most useful next action.

Example user command:

```text
/write help
```

Expected behavior:

```text
- summarize current project state
- identify unfinished or risky areas
- recommend 1 to 3 next actions
- suggest the most relevant Write command
- do not write prose
```

Example output:

```text
You recently drafted chapter 8 before chapter 4. The main risk is that Ari appears to know about the letter before the discovery scene exists.

Recommended next step:
/write check Ari --through chapter-08

Alternative:
Draft chapter 4 manually, then run /write review chapter-04.
```

---

### 7.2 `/write work`

Purpose: planning, brainstorming, structure, scene cards, character work, theme work.

Allowed behavior:

```text
- ask clarifying questions
- propose scene cards
- propose character questions
- map beats
- help bridge missing chapters
- suggest options
- challenge weak assumptions
```

Disallowed by default:

```text
- writing full manuscript prose
- continuing a scene directly
- replacing the author's voice
```

Examples:

```text
/write work premise
/write work character Ari
/write work scene chapter-04
/write work "I drafted chapter 8 first; help me figure out what chapter 4 needs to establish"
```

---

### 7.3 `/write review`

Purpose: critique existing writing.

Supported review modes:

```text
- developmental
- pacing
- character
- emotional arc
- theme
- line-level
- clarity
- prose rhythm
```

Examples:

```text
/write review manuscript/draft/chapter-04.md
/write review chapter-08 --pacing
/write review Ari arc
```

Output must go to:

```text
reviews/
```

or be displayed to the user. It must not rewrite manuscript files directly.

Review output format:

```text
What works
What feels unclear
Continuity risks
Character motivation
Emotional turn
Pacing
Line-level notes
Questions for the author
Suggested revision plan
```

---

### 7.4 `/write research`

Purpose: research facts, plausibility, literature comparisons, genre conventions, technical details, cultural background, historical context, or scientific realism.

Examples:

```text
/write research "Could this memory disorder work this way?"
/write research chapter-05 --technical-plausibility
/write research "adult quiet speculative novels about memory and parenthood"
```

Output should go under:

```text
research/
```

Research output format:

```text
Question
Short answer
Confidence
Relevant findings
Sources
How this affects the story
Possible fictional liberties
Risks / caveats
```

---

### 7.5 `/write check`

Purpose: continuity, canon, timeline, character knowledge, contradictions, object state, promises/payoffs.

Examples:

```text
/write check chapter-08
/write check Ari --through chapter-08
/write check timeline
/write check manuscript --all
```

Internal checks may include:

```text
- timeline consistency
- character knowledge
- character motivation
- object state
- location consistency
- unresolved promises
- contradiction risks
- canon drift
```

Output format:

```text
Issue
Evidence
Why it matters
Severity
Possible fixes
Recommended next step
```

Do not directly edit manuscript files.

---

### 7.6 `/write export`

Purpose: compile readable outputs.

MVP export targets:

```text
- Markdown manuscript
- plain text manuscript
- chapter bundle
- beta reader pack
```

Optional if dependencies are available:

```text
- DOCX
- EPUB
- PDF
```

Examples:

```text
/write export manuscript
/write export beta-reader-pack
/write export docx
/write export epub
```

Compiled outputs should go to:

```text
exports/
```

The MVP should not require Pandoc, but may use it if available.

---

### 7.7 `/write log`

Purpose: summarize writing history using Git.

Examples:

```text
/write log
/write log chapter-08
/write log Ari
/write log decisions
```

The agent or CLI should use:

```bash
git log
git diff
git show
```

to summarize project history.

The framework should treat Git commits as the primary activity journal.

---

## 8. Git-as-journal design

Git should be the main source of writing activity history.

Commit messages should use a structured writing format.

Recommended commit types:

```text
draft(scope): ...
revise(scope): ...
canon(scope): ...
research(scope): ...
review(scope): ...
structure(scope): ...
export(scope): ...
chore(scope): ...
```

Examples:

```text
draft(chapter-08): write Ari and Minh argument
revise(chapter-02): sharpen opening scene tension
canon(ari): clarify what Ari knows about the letter
research(memory): add notes on smell and autobiographical memory
review(chapter-04): add pacing review
```

Commit body template:

```text
Intent:
-

Story changes:
-

Canon changes:
-

Open questions:
-

Next:
-
```

---

## 9. Git hook requirement

Implement a Git hook installer.

Command:

```bash
write install-hooks
```

This should install a `prepare-commit-msg` hook.

Do not use `pre-commit` for the main journal behavior because `pre-commit` runs before the commit message is created. `prepare-commit-msg` is better because it runs after the default commit message is created but before the editor opens, so it can pre-fill a structured commit template.

The hook should:

```text
- inspect staged files
- infer a likely commit type and scope
- pre-fill a commit message template
- list changed manuscript/story/research files
- prompt the user to fill in intent, story changes, canon changes, open questions, and next steps
```

The hook must not call external AI APIs by default.

Example generated commit message:

```text
draft(chapter-08): <summary>

Changed files:
- manuscript/draft/chapter-08.md
- story/characters/ari.md

Intent:
-

Story changes:
-

Canon changes:
-

Open questions:
-

Next:
-
```

---

## 10. Minimal journal folder

Even though Git is the main journal, keep a small `journal/` folder for long-lived visible notes.

Create:

```text
journal/
  decisions.md
  open-questions.md
  sessions/
```

Definitions:

```text
journal/decisions.md
  Long-lived story decisions that should remain visible without inspecting git log.

journal/open-questions.md
  Active unresolved questions.

journal/sessions/
  Optional writing-session reflections. Not required for every commit.
```

The framework should not create noisy daily logs unless the user asks.

---

## 11. Project structure

The generated repo should look like:

```text
my-book/
  book.yaml

  manuscript/
    draft/
      chapter-01.md
    final/
    scraps/

  story/
    premise.md
    themes.md
    structure.md
    timeline.md
    rules.md
    open-questions.md
    characters/
      protagonist.md
    places/
    objects/

  research/
    notes/
    sources/
    fact-checks/
    literary-survey/

  reviews/

  suggestions/
    ai/

  journal/
    decisions.md
    open-questions.md
    sessions/

  exports/

  .write/
    manifest.json
    index.sqlite
    cache/

  skills/
    write/
      SKILL.md
      workflows/
        help.md
        work.md
        review.md
        research.md
        check.md
        export.md
        log.md

  .github/
    copilot-instructions.md
    prompts/
      write-help.prompt.md
      write-review.prompt.md
      write-check.prompt.md

  AGENTS.md
  CLAUDE.md
  README.md
  .gitignore
```

---

## 12. `book.yaml` schema

Create this file:

```yaml
title: "Untitled Book"
author: ""
genre: ""
target_length_words: 80000
status: "planning"

ai_policy:
  manuscript_is_human_authored: true
  default_assist_level: "advisory"
  allow_full_scene_generation: false
  allow_inline_manuscript_edits: false
  suggestion_output_dir: "suggestions/ai"

structure:
  method: "flexible"
  optional_frameworks:
    - three_act
    - snowflake
    - save_the_cat
    - hero_journey
    - character_arc

export:
  chapter_glob: "manuscript/draft/*.md"
  output_dir: "exports"

write:
  command_namespace: "/write"
  use_git_as_journal: true
```

---

## 13. Scene file format

Scene/chapter files should support YAML front matter.

Example:

```markdown
---
id: chapter-01
status: draft
pov: ""
timeline: ""
location: ""
characters: []
scene_goal: ""
conflict: ""
emotional_turn: ""
ai_assist_level: "review_only"
---

# Chapter 1

Write here.
```

The CLI should not require every field to be filled. Empty fields are acceptable.

---

## 14. CLI requirements

Implement a lightweight CLI in Python.

No heavy dependencies for MVP.

Required commands:

```bash
write init
write status
write new chapter "Chapter Title"
write wordcount
write export markdown
write log
write install-hooks
write index
```

### 14.1 `write init`

Creates the folder structure and starter files.

If run inside a non-Git repo, ask whether to initialize Git or print a recommendation. For one-shot implementation, default to initializing Git if no `.git/` exists.

### 14.2 `write status`

Shows:

```text
- book title
- number of draft chapters
- total word count
- latest commit
- open questions count
- review files count
- uncommitted changes
```

### 14.3 `write new chapter "Title"`

Creates a new Markdown file in:

```text
manuscript/draft/
```

Filename format:

```text
chapter-001-title.md
chapter-002-title.md
```

If existing chapters use a different numbering pattern, continue from the highest number.

### 14.4 `write wordcount`

Counts manuscript words only.

Default includes:

```text
manuscript/draft/*.md
```

Exclude YAML front matter.

### 14.5 `write export markdown`

Concatenates draft chapters in filename order into:

```text
exports/manuscript.md
```

Include title page from `book.yaml`.

### 14.6 `write log`

Summarizes Git commit history.

MVP output:

```text
- latest 10 commits
- commit type
- scope
- subject
- changed files
```

Optional flags:

```bash
write log --chapter chapter-08
write log --since "2 weeks ago"
```

### 14.7 `write install-hooks`

Installs the `prepare-commit-msg` hook.

The hook should be stored in a tracked location first:

```text
.write/hooks/prepare-commit-msg
```

Then copied or symlinked to:

```text
.git/hooks/prepare-commit-msg
```

### 14.8 `write index`

For MVP, create/update a simple SQLite index.

The index should include:

```text
- document path
- document type
- hash
- word count
- modified time
```

No embeddings required in MVP.

---

## 15. SQLite MVP schema

Create:

```sql
CREATE TABLE IF NOT EXISTS documents (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  path TEXT UNIQUE NOT NULL,
  kind TEXT NOT NULL,
  sha256 TEXT NOT NULL,
  word_count INTEGER NOT NULL,
  modified_at TEXT NOT NULL,
  indexed_at TEXT NOT NULL
);
```

Optional FTS can be added if simple.

Do not make SQLite the source of truth.

---

## 16. Agent skill: `skills/write/SKILL.md`

Create a canonical skill file with these instructions:

```markdown
# Write Skill

You are assisting with a repo-native book writing project.

## Prime directive

The human is the author. Do not write full manuscript prose unless explicitly asked. Do not edit files under `manuscript/` directly unless the user explicitly requests direct editing.

## Source of truth

Trust files in this order:

1. `book.yaml`
2. `story/`
3. `manuscript/`
4. `journal/`
5. Git history
6. `research/`
7. `reviews/`
8. `suggestions/`
9. `.write/` derived indexes

If `.write/` conflicts with Markdown/YAML files, trust Markdown/YAML.

## Command namespace

Use `/write`.

Supported commands:

- `/write help`
- `/write work`
- `/write review`
- `/write research`
- `/write check`
- `/write export`
- `/write log`

## AI output rules

- Put AI suggestions in `suggestions/ai/`.
- Put reviews in `reviews/`.
- Put research notes in `research/`.
- Do not silently create canon.
- Mark uncertain ideas as proposed.
- Ask before turning a proposal into canon.
- Prefer questions, options, and critique over ghostwriting.

## Git journal rules

Git history is the primary activity journal. Commit messages should explain intent, story changes, canon changes, open questions, and next steps.

## Default behavior

When unsure what to do, run the mental equivalent of `/write help`:
- inspect current state
- identify likely next useful action
- recommend a small number of options
- avoid writing manuscript prose
```

---

## 17. Adapter files

### 17.1 `AGENTS.md`

```markdown
# Agent Instructions

This repository uses the Write framework for human-led book writing.

Read first:

- `skills/write/SKILL.md`
- `book.yaml`
- `story/open-questions.md`
- `journal/decisions.md`

Important rule:

The human is the author. Do not write or rewrite manuscript prose directly unless explicitly requested. Put suggestions in `suggestions/ai/` and reviews in `reviews/`.
```

### 17.2 `CLAUDE.md`

```markdown
# Claude Project Memory

This repository uses the Write framework.

Read and follow:

- `skills/write/SKILL.md`
- `book.yaml`

The manuscript is human-authored. AI assistance should focus on planning, research, review, continuity checking, summarizing Git history, and export support.
```

### 17.3 `.github/copilot-instructions.md`

```markdown
This repository uses the Write framework for human-led book writing.

Before assisting, read `skills/write/SKILL.md`.

Do not generate full manuscript prose unless explicitly asked. Prefer planning, review, research, continuity checking, and export support. Keep AI suggestions outside `manuscript/` unless the user explicitly requests a direct edit.
```

---

## 18. Copilot prompt files

Create these files:

```text
.github/prompts/write-help.prompt.md
.github/prompts/write-review.prompt.md
.github/prompts/write-check.prompt.md
```

### `write-help.prompt.md`

```markdown
Inspect the current Write project and recommend the next useful writing action.

Read:
- `book.yaml`
- `story/`
- `journal/`
- recent Git history
- `manuscript/draft/`

Return:
- current state summary
- risks or gaps
- 1 to 3 recommended next actions
- the best `/write` command to use next

Do not write manuscript prose.
```

### `write-review.prompt.md`

```markdown
Review the selected manuscript file according to the Write skill.

Focus on:
- what works
- clarity
- pacing
- character motivation
- emotional turn
- continuity risks
- revision suggestions

Do not rewrite the full scene. Provide critique and optional small phrasing suggestions only.
```

### `write-check.prompt.md`

```markdown
Check the selected scope for continuity, timeline, character knowledge, object state, contradiction risks, and unresolved promises.

Return:
- issue
- evidence
- severity
- possible fixes
- recommended next step

Do not edit manuscript files.
```

---

## 19. README requirements

Create a `README.md` explaining:

```text
- what Write is
- how to initialize a project
- folder structure
- /write command model
- Git-as-journal convention
- how to install hooks
- how to export
- AI authorship policy
```

Include example flow:

```bash
write init
write new chapter "Opening"
# write manually in VSCode
/write review manuscript/draft/chapter-001-opening.md
git add .
git commit
write export markdown
```

---

## 20. `.gitignore`

Create:

```gitignore
.write/cache/
.write/index.sqlite
exports/*.pdf
exports/*.docx
exports/*.epub
.DS_Store
```

Do not ignore:

```text
book.yaml
story/
manuscript/
research/
reviews/
suggestions/
journal/
skills/
AGENTS.md
CLAUDE.md
.github/copilot-instructions.md
```

AI suggestions should be committed unless the user removes them.

---

## 21. Acceptance criteria

The implementation is complete when:

```text
1. Running `write init` creates a usable writing repo structure.
2. The repo includes `skills/write/SKILL.md`.
3. The repo includes `AGENTS.md`, `CLAUDE.md`, and `.github/copilot-instructions.md`.
4. Running `write new chapter "Opening"` creates a valid chapter Markdown file.
5. Running `write wordcount` counts manuscript words and excludes YAML front matter.
6. Running `write export markdown` creates `exports/manuscript.md`.
7. Running `write install-hooks` installs a working `prepare-commit-msg` hook.
8. The commit hook pre-fills a structured commit message based on staged files.
9. Running `write log` summarizes recent Git history.
10. The README explains the workflow clearly.
11. No feature requires external API keys.
12. No feature writes AI prose directly into `manuscript/` by default.
```

---

## 22. Nice-to-have features, only after MVP

Do not implement these unless the MVP is complete:

```text
- SQLite FTS full-text search
- local embeddings
- graph extraction
- Graphify integration
- Kuzu graph backend
- Pandoc-based DOCX/EPUB/PDF export
- VSCode tasks
- richer manuscript compile options
- beta-reader package generator
- character knowledge graph
```

---

## 23. Suggested implementation approach for the coding agent

Implement in this order:

```text
1. Create Python package/CLI.
2. Implement repo template generation.
3. Implement chapter creation.
4. Implement word count.
5. Implement Markdown export.
6. Implement Git log summary.
7. Implement prepare-commit-msg hook generation and installer.
8. Add skill/adapters/prompt files.
9. Add README.
10. Run a local smoke test.
```

Smoke test:

```bash
mkdir test-book
cd test-book
write init
write new chapter "Opening"
write wordcount
write export markdown
write install-hooks
git add .
git commit
write log
```

Expected result:

```text
- project initializes successfully
- chapter is created
- word count runs
- manuscript export is created
- commit message template appears
- git log summary works
```

---

## 24. Final product concept

Working name:

```text
Write
```

Tagline:

```text
A local-first writing framework where Git tracks the work, Markdown holds the book, and AI helps plan, review, research, check, and export without taking over authorship.
```

Core command model:

```text
/write help      decide what to do next
/write work      plan, brainstorm, structure
/write review    critique draft
/write research  investigate plausibility
/write check     continuity/timeline/canon
/write export    compile manuscript
/write log       summarize Git-based writing history
```
