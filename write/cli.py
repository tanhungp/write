from __future__ import annotations

import argparse
import datetime as dt
import glob
import hashlib
import html
import json
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
from pathlib import Path
from typing import List, Optional

from . import __version__


BOOK_YAML = """title: "Untitled Book"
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
"""


SKILL_MD = """# Write Skill

You are assisting with a repo-native book writing project.

## Prime Directive

The human is the author. Do not write full manuscript prose unless explicitly asked. Do not edit files under `manuscript/` directly unless the user explicitly requests direct editing.

## Source Of Truth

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

## Command Namespace

Use `/write`.

Supported commands:

- `/write help`
- `/write work`
- `/write review`
- `/write research`
- `/write check`
- `/write export`
- `/write log`

## VS Code/Copilot Prompt Shortcuts

GitHub Copilot prompt files in `.github/prompts/` are exposed by filename, so they use hyphenated shortcuts:

- `/write-help` maps to `/write help`
- `/write-review` maps to `/write review`
- `/write-check` maps to `/write check`

## AI Output Rules

- Put AI suggestions in `suggestions/ai/`.
- Put reviews in `reviews/`.
- Reviews must include YAML frontmatter with `status: open`, `addressed`, `superseded`, or `archived`.
- Treat `open` reviews as actionable. Skip `addressed`, `superseded`, and `archived` reviews unless the user asks to inspect review history.
- Put research notes in `research/`.
- Do not silently create canon.
- Mark uncertain ideas as proposed.
- Ask before turning a proposal into canon.
- Prefer questions, options, and critique over ghostwriting.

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

## Git Journal Rules

Git history is the primary activity journal. Commit messages should explain intent, story changes, canon changes, open questions, and next steps.

Recommended commit types:

- `draft(scope): ...`
- `revise(scope): ...`
- `canon(scope): ...`
- `research(scope): ...`
- `review(scope): ...`
- `structure(scope): ...`
- `export(scope): ...`
- `chore(scope): ...`

## Default Behavior

When unsure what to do, run the mental equivalent of `/write help`:

- inspect current state
- identify likely next useful action
- recommend a small number of options
- avoid writing manuscript prose
"""


AGENTS_MD = """# Agent Instructions

This repository uses the Write framework for human-led book writing.

Read first:

- `skills/write/SKILL.md`
- `book.yaml`
- `story/open-questions.md`
- `journal/decisions.md`

Important rule:

The human is the author. Do not write or rewrite manuscript prose directly unless explicitly requested. Put suggestions in `suggestions/ai/` and reviews in `reviews/`.
"""


CLAUDE_MD = """# Claude Project Memory

This repository uses the Write framework.

Read and follow:

- `skills/write/SKILL.md`
- `book.yaml`

The manuscript is human-authored. AI assistance should focus on planning, research, review, continuity checking, summarizing Git history, and export support.
"""


COPILOT_INSTRUCTIONS = """This repository uses the Write framework for human-led book writing.

Before assisting, read `skills/write/SKILL.md`.

Canonical Write commands use `/write help`, `/write review`, and `/write check`. The prompt shortcuts exposed by `.github/prompts/` appear as `/write-help`, `/write-review`, and `/write-check`.

Do not generate full manuscript prose unless explicitly asked. Prefer planning, review, research, continuity checking, and export support. Keep AI suggestions outside `manuscript/` unless the user explicitly requests a direct edit.
"""


PROMPTS = {
    ".github/prompts/write-help.prompt.md": """Inspect the current Write project and recommend the next useful writing action.

Read:
- `book.yaml`
- `story/`
- `journal/`
- recent Git history
- `manuscript/draft/`
- open `reviews/` items (`status: open`)

Return:
- current state summary
- risks or gaps
- 1 to 3 recommended next actions
- the best canonical `/write ...` command to use next
- if relevant, the matching Copilot prompt shortcut such as `/write-review`

Do not write manuscript prose.
""",
    ".github/prompts/write-review.prompt.md": """Review the selected manuscript file according to the Write skill.

If writing the review into `reviews/`, start with YAML frontmatter:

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

Focus on:
- what works
- clarity
- pacing
- character motivation
- emotional turn
- continuity risks
- revision suggestions

Do not rewrite the full scene. Provide critique and optional small phrasing suggestions only.
""",
    ".github/prompts/write-check.prompt.md": """Check the selected scope for continuity, timeline, character knowledge, object state, contradiction risks, and unresolved promises.

Return:
- issue
- evidence
- severity
- possible fixes
- recommended next step

Do not edit manuscript files.
""",
}


WORKFLOWS = {
    "skills/write/workflows/help.md": """# /write help

Inspect `book.yaml`, `story/`, `journal/`, `manuscript/`, open `reviews/` items, `suggestions/`, and recent Git history. Summarize state, name risks, and recommend 1 to 3 next actions. Treat `addressed`, `superseded`, and `archived` reviews as history, not active work. Do not write manuscript prose.
""",
    "skills/write/workflows/work.md": """# /write work

Use for planning, brainstorming, structure, scene cards, character work, theme work, and bridging gaps. Prefer questions, options, and critique. Do not write full manuscript prose by default.
""",
    "skills/write/workflows/review.md": """# /write review

Critique existing writing. Cover what works, unclear areas, continuity risks, motivation, emotional turn, pacing, line-level notes, author questions, and a revision plan. Output to `reviews/` or display it.

When creating a review file, include YAML frontmatter:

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

Review statuses:

- `open`: actionable review still needs attention.
- `addressed`: useful parts have been handled.
- `superseded`: a newer review replaces it.
- `archived`: kept for history, not relevant to current work.

When deciding what to do next, treat only `open` reviews as actionable unless the user asks to inspect review history.
""",
    "skills/write/workflows/research.md": """# /write research

Research plausibility, facts, genre conventions, technical details, cultural background, historical context, or scientific realism. Output to `research/` with sources and caveats.
""",
    "skills/write/workflows/check.md": """# /write check

Check continuity, canon, timeline, character knowledge, object state, promises, payoffs, and contradiction risks. Report issues with evidence and possible fixes. Do not edit manuscript files.
""",
    "skills/write/workflows/export.md": """# /write export

Compile readable outputs into `exports/`. Supported CLI exports are Markdown and standalone HTML. The HTML reader should be self-contained and iOS-safe: readable without JavaScript, with CSS-first chapter links, font-size controls, and dark mode, plus optional JavaScript enhancements. Do not require Pandoc.
""",
    "skills/write/workflows/log.md": """# /write log

Summarize writing history from Git using `git log`, `git diff`, and `git show`. Git is the primary activity journal.
""",
}


PROJECT_README = """# Untitled Book

This is a Write project: a local-first book writing workspace where Markdown and YAML are the source of truth, Git tracks the work, and AI assists without taking over authorship.

## Daily Flow

```bash
write-book status
write-book new chapter "Opening"
# write manually in your editor
/write review manuscript/draft/chapter-001-opening.md
# revise, then mark useful review files as status: addressed
git add .
git commit
write-book export html
```

## Project Layout

- `book.yaml` stores book metadata and policy.
- `manuscript/draft/` contains human-authored draft chapters.
- `story/` stores premise, structure, timeline, characters, places, objects, and canon notes.
- `research/`, `reviews/`, and `suggestions/ai/` store AI-assisted work outside the manuscript.
- `journal/` keeps durable decisions and open questions.
- `exports/` contains compiled outputs.
- `.write/` contains rebuildable derived artifacts such as indexes and hook scripts.
- `skills/write/SKILL.md` is the canonical instruction file for AI agents.

## AI Authorship Policy

The human writes the manuscript. AI should plan, review, research, check continuity, summarize, and organize. AI must not silently write into `manuscript/`; suggestions belong in `suggestions/ai/`, and critique belongs in `reviews/`.

## Slash Command Model

Canonical agent commands:

- `/write help` decides what to do next.
- `/write work` plans, brainstorms, and structures.
- `/write review` critiques existing draft.
- `/write research` investigates facts and plausibility.
- `/write check` checks continuity, canon, promises, and timeline.
- `/write export` compiles readable outputs.
- `/write log` summarizes Git-backed writing history.

VS Code/Copilot prompt shortcuts:

- `/write-help` maps to `/write help`.
- `/write-review` maps to `/write review`.
- `/write-check` maps to `/write check`.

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

## Git Journal

Use structured commit messages:

```text
draft(chapter-001): write opening image
revise(chapter-002): sharpen midpoint turn
canon(ari): clarify what Ari knows
research(memory): add smell-memory notes
review(chapter-004): capture pacing review
```

Install the helper hook:

```bash
write-book install-hooks
```

The hook pre-fills a structured message based on staged files. It does not call external AI APIs.

## Export

```bash
write-book export markdown
write-book export html
```

Markdown writes `exports/manuscript.md`. HTML writes a standalone `exports/manuscript.html` reader with CSS-first chapter links, font-size controls, and dark mode. If JavaScript is available, it adds smoother chapter paging.

## Refresh Instructions

After upgrading Write, refresh generated instruction files safely:

```bash
write-book refresh-instructions
```

Existing edited files are not overwritten. Write creates `.new` sidecar files when a managed file differs.
"""


HOOK_SCRIPT = """#!/bin/sh
set -eu

MSG_FILE="$1"
SOURCE="${2:-}"

if [ "$SOURCE" = "message" ]; then
  exit 0
fi

if grep -v '^[[:space:]]*#' "$MSG_FILE" | grep -q '[^[:space:]]'; then
  exit 0
fi

STAGED="$(git diff --cached --name-only)"
TYPE="chore"
SCOPE="project"
PRIORITY=0

set_candidate() {
  candidate_type="$1"
  candidate_scope="$2"
  candidate_priority="$3"
  if [ "$candidate_priority" -gt "$PRIORITY" ]; then
    TYPE="$candidate_type"
    SCOPE="$candidate_scope"
    PRIORITY="$candidate_priority"
  fi
}

for file in $STAGED; do
  case "$file" in
    manuscript/draft/*)
      base="$(basename "$file" .md)"
      set_candidate "draft" "$base" 80
      ;;
    manuscript/final/*)
      base="$(basename "$file" .md)"
      set_candidate "revise" "$base" 70
      ;;
    story/characters/*)
      base="$(basename "$file" .md)"
      set_candidate "canon" "$base" 60
      ;;
    story/*)
      base="$(basename "$file" .md)"
      set_candidate "structure" "$base" 50
      ;;
    research/*)
      base="$(basename "$file" .md)"
      set_candidate "research" "$base" 40
      ;;
    reviews/*)
      base="$(basename "$file" .md)"
      set_candidate "review" "$base" 30
      ;;
    exports/*)
      set_candidate "export" "manuscript" 20
      ;;
  esac
done

{
  printf '%s(%s): <summary>\\n\\n' "$TYPE" "$SCOPE"
  printf 'Changed files:\\n'
  if [ -n "$STAGED" ]; then
    printf '%s\\n' "$STAGED" | sed 's/^/- /'
  else
    printf -- '- <none staged>\\n'
  fi
  printf '\\nIntent:\\n-\\n\\n'
  printf 'Story changes:\\n-\\n\\n'
  printf 'Canon changes:\\n-\\n\\n'
  printf 'Open questions:\\n-\\n\\n'
  printf 'Next:\\n-\\n'
} > "$MSG_FILE"
"""


GITIGNORE = """.write/cache/
.write/index.sqlite
exports/*.pdf
exports/*.docx
exports/*.epub
.DS_Store
"""


STARTER_FILES = {
    "book.yaml": BOOK_YAML,
    "manuscript/draft/chapter-001.md": """---
id: chapter-001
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
""",
    "story/premise.md": "# Premise\n\nWrite the core premise here.\n",
    "story/themes.md": "# Themes\n\n- \n",
    "story/structure.md": "# Structure\n\nCapture acts, beats, chapter plans, or any structure that helps.\n",
    "story/timeline.md": "# Timeline\n\nTrack story chronology here.\n",
    "story/rules.md": "# Rules\n\nCanon rules, world rules, and constraints.\n",
    "story/open-questions.md": "# Open Questions\n\n- \n",
    "story/characters/protagonist.md": "# Protagonist\n\n## Wants\n\n## Needs\n\n## Contradictions\n",
    "journal/decisions.md": "# Decisions\n\nLong-lived story decisions that should remain visible.\n",
    "journal/open-questions.md": "# Open Questions\n\nActive unresolved questions.\n",
    "skills/write/SKILL.md": SKILL_MD,
    "AGENTS.md": AGENTS_MD,
    "CLAUDE.md": CLAUDE_MD,
    ".github/copilot-instructions.md": COPILOT_INSTRUCTIONS,
    ".write/manifest.json": json.dumps(
        {"name": "Write", "version": __version__, "derived_artifacts": [".write/index.sqlite", ".write/cache/"]},
        indent=2,
    )
    + "\n",
    ".write/hooks/prepare-commit-msg": HOOK_SCRIPT,
    ".gitignore": GITIGNORE,
    "README.md": PROJECT_README,
}

STARTER_FILES.update(PROMPTS)
STARTER_FILES.update(WORKFLOWS)

DIRECTORIES = [
    "manuscript/draft",
    "manuscript/final",
    "manuscript/scraps",
    "story/characters",
    "story/places",
    "story/objects",
    "research/notes",
    "research/sources",
    "research/fact-checks",
    "research/literary-survey",
    "reviews",
    "suggestions/ai",
    "journal/sessions",
    "exports",
    ".write/cache",
    ".write/hooks",
    "skills/write/workflows",
    ".github/prompts",
]

REFRESH_MANAGED_FILES = [
    "README.md",
    "skills/write/SKILL.md",
    "skills/write/workflows/help.md",
    "skills/write/workflows/work.md",
    "skills/write/workflows/review.md",
    "skills/write/workflows/research.md",
    "skills/write/workflows/check.md",
    "skills/write/workflows/export.md",
    "skills/write/workflows/log.md",
    "AGENTS.md",
    "CLAUDE.md",
    ".github/copilot-instructions.md",
    ".github/prompts/write-help.prompt.md",
    ".github/prompts/write-review.prompt.md",
    ".github/prompts/write-check.prompt.md",
    ".write/hooks/prepare-commit-msg",
]

REVIEW_STATUSES = {"open", "addressed", "superseded", "archived"}


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except WriteError as exc:
        print(f"write: {exc}", file=sys.stderr)
        return 1


class WriteError(Exception):
    pass


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="write", description="Local-first book writing framework.")
    parser.add_argument("--version", action="version", version=f"write {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    init_p = sub.add_parser("init", help="Create a Write project structure.")
    init_p.add_argument("path", nargs="?", default=".", help="Project directory to initialize.")
    init_p.set_defaults(func=cmd_init)

    status_p = sub.add_parser("status", help="Show project status.")
    status_p.set_defaults(func=cmd_status)

    new_p = sub.add_parser("new", help="Create a new writing artifact.")
    new_p.add_argument("kind", choices=["chapter"])
    new_p.add_argument("title", nargs="+")
    new_p.set_defaults(func=cmd_new)

    wc_p = sub.add_parser("wordcount", help="Count manuscript words.")
    wc_p.set_defaults(func=cmd_wordcount)

    export_p = sub.add_parser("export", help="Compile outputs.")
    export_p.add_argument("target", choices=["markdown", "html"])
    export_p.set_defaults(func=cmd_export)

    log_p = sub.add_parser("log", help="Summarize Git writing history.")
    log_p.add_argument("--chapter", help="Only show commits touching a chapter identifier or path.")
    log_p.add_argument("--since", help="Only show commits since a Git date expression.")
    log_p.set_defaults(func=cmd_log)

    hooks_p = sub.add_parser("install-hooks", help="Install Write Git hooks.")
    hooks_p.set_defaults(func=cmd_install_hooks)

    index_p = sub.add_parser("index", help="Build the rebuildable SQLite document index.")
    index_p.set_defaults(func=cmd_index)

    refresh_p = sub.add_parser("refresh-instructions", help="Safely refresh generated Write instruction files.")
    refresh_p.set_defaults(func=cmd_refresh_instructions)

    return parser


def cmd_init(args: argparse.Namespace) -> int:
    root = Path(args.path).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)

    for directory in DIRECTORIES:
        (root / directory).mkdir(parents=True, exist_ok=True)

    for relative, content in STARTER_FILES.items():
        write_text_once(root / relative, content)

    hook = root / ".write/hooks/prepare-commit-msg"
    make_executable(hook)

    if not (root / ".git").exists():
        run_git(["git", "init"], cwd=root, quiet=True)
        print("Initialized Git repository.")

    print(f"Initialized Write project at {root}")
    print("Next: write-book new chapter \"Opening\"")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    root = Path.cwd()
    book = read_book_yaml(root / "book.yaml")
    chapters = sorted((root / "manuscript/draft").glob("*.md"))
    total_words = sum(count_words(strip_front_matter(path.read_text(encoding="utf-8"))) for path in chapters)
    latest = git_output(["git", "log", "-1", "--pretty=%h %s"], cwd=root) or "No commits yet"
    open_questions = count_open_questions(root / "journal/open-questions.md") + count_open_questions(
        root / "story/open-questions.md"
    )
    review_counts = count_reviews_by_status(root / "reviews")
    review_count = sum(review_counts.values())
    dirty = git_output(["git", "status", "--short"], cwd=root)
    dirty_count = len([line for line in dirty.splitlines() if line.strip()])

    print(f"Title: {book.get('title', 'Untitled Book')}")
    print(f"Draft chapters: {len(chapters)}")
    print(f"Manuscript words: {total_words}")
    print(f"Latest commit: {latest}")
    print(f"Open questions: {open_questions}")
    print(f"Review files: {review_count}")
    print(f"Open reviews: {review_counts['open']}")
    print(f"Addressed reviews: {review_counts['addressed']}")
    print(f"Superseded/archived reviews: {review_counts['superseded'] + review_counts['archived']}")
    print(f"Uncommitted changes: {dirty_count}")
    return 0


def cmd_new(args: argparse.Namespace) -> int:
    if args.kind == "chapter":
        title = " ".join(args.title).strip()
        path = create_chapter(Path.cwd(), title)
        print(f"Created {path}")
        return 0
    raise WriteError(f"unsupported new artifact: {args.kind}")


def cmd_wordcount(args: argparse.Namespace) -> int:
    root = Path.cwd()
    rows = []
    total = 0
    for path in sorted((root / "manuscript/draft").glob("*.md")):
        words = count_words(strip_front_matter(path.read_text(encoding="utf-8")))
        rows.append((path, words))
        total += words
    for path, words in rows:
        print(f"{words:6d}  {path.relative_to(root)}")
    print(f"{total:6d}  total")
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    if args.target == "markdown":
        return export_markdown(Path.cwd())
    if args.target == "html":
        return export_html(Path.cwd())
    raise WriteError(f"unsupported export target: {args.target}")


def export_markdown(root: Path) -> int:
    book = read_book_yaml(root / "book.yaml")
    export_dir = root / "exports"
    export_dir.mkdir(parents=True, exist_ok=True)
    output = export_dir / "manuscript.md"
    chapters = chapter_paths(root, book)

    lines = [f"# {book.get('title', 'Untitled Book')}", ""]
    if book.get("author"):
        lines.extend([f"By {book['author']}", ""])
    lines.extend(["---", ""])

    for path in chapters:
        body = strip_front_matter(path.read_text(encoding="utf-8")).strip()
        if body:
            lines.extend([body, "", "---", ""])

    output.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    print(f"Exported {output.relative_to(root)}")
    return 0


def export_html(root: Path) -> int:
    book = read_book_yaml(root / "book.yaml")
    export_dir = root / "exports"
    export_dir.mkdir(parents=True, exist_ok=True)
    output = export_dir / "manuscript.html"
    chapters = []
    for index, path in enumerate(chapter_paths(root, book)):
        markdown = strip_front_matter(path.read_text(encoding="utf-8")).strip()
        if not markdown:
            continue
        chapters.append(
            {
                "index": index,
                "path": path.relative_to(root).as_posix(),
                "html": markdown_to_html(markdown),
            }
        )
    output.write_text(render_reader_html(book, chapters), encoding="utf-8")
    print(f"Exported {output.relative_to(root)}")
    return 0


def cmd_refresh_instructions(args: argparse.Namespace) -> int:
    root = Path.cwd()
    created = 0
    unchanged = 0
    sidecars = 0
    for relative in REFRESH_MANAGED_FILES:
        if relative not in STARTER_FILES:
            continue
        target = root / relative
        content = STARTER_FILES[relative]
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            if relative == ".write/hooks/prepare-commit-msg":
                make_executable(target)
            created += 1
            print(f"created {relative}")
            continue
        current = target.read_text(encoding="utf-8")
        if current == content:
            unchanged += 1
            continue
        sidecar = next_sidecar_path(target)
        sidecar.write_text(content, encoding="utf-8")
        if relative == ".write/hooks/prepare-commit-msg":
            make_executable(sidecar)
        sidecars += 1
        print(f"wrote {sidecar.relative_to(root)}")
    print(f"Refresh complete: {created} created, {sidecars} sidecar updates, {unchanged} unchanged.")
    return 0


def cmd_log(args: argparse.Namespace) -> int:
    root = Path.cwd()
    limit = "-50" if args.chapter else "-10"
    git_args = ["git", "log", limit, "--pretty=format:%H%x1f%s"]
    if args.since:
        git_args.insert(2, f"--since={args.since}")
    raw = git_output(git_args, cwd=root)
    if not raw:
        print("No commits found.")
        return 0

    shown = 0
    for line in raw.splitlines():
        if "\x1f" not in line:
            continue
        commit, subject = line.split("\x1f", 1)
        parsed = parse_commit_subject(subject)
        files = git_output(["git", "show", "--name-only", "--pretty=format:", commit], cwd=root)
        changed = [name for name in files.splitlines() if name.strip()]
        if args.chapter and args.chapter not in subject and not any(args.chapter in name for name in changed):
            continue
        print(f"- {commit[:7]} {parsed['type']}({parsed['scope']}): {parsed['subject']}")
        for name in changed[:8]:
            print(f"  - {name}")
        if len(changed) > 8:
            print(f"  - ... {len(changed) - 8} more")
        shown += 1
        if shown >= 10:
            break
    if shown == 0:
        print("No commits found.")
    return 0


def cmd_install_hooks(args: argparse.Namespace) -> int:
    root = Path.cwd()
    if not (root / ".git").exists():
        run_git(["git", "init"], cwd=root, quiet=True)
        print("Initialized Git repository.")

    source = root / ".write/hooks/prepare-commit-msg"
    if not source.exists():
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_text(HOOK_SCRIPT, encoding="utf-8")
    make_executable(source)

    git_dir = git_output(["git", "rev-parse", "--git-dir"], cwd=root)
    if not git_dir:
        raise WriteError("could not locate .git directory")
    target = (root / git_dir / "hooks/prepare-commit-msg").resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    make_executable(target)
    print(f"Installed {target}")
    return 0


def cmd_index(args: argparse.Namespace) -> int:
    root = Path.cwd()
    db_path = root / ".write/index.sqlite"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS documents (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              path TEXT UNIQUE NOT NULL,
              kind TEXT NOT NULL,
              sha256 TEXT NOT NULL,
              word_count INTEGER NOT NULL,
              modified_at TEXT NOT NULL,
              indexed_at TEXT NOT NULL
            )
            """
        )
        indexed = 0
        for path in iter_indexable_documents(root):
            relative = path.relative_to(root).as_posix()
            data = path.read_bytes()
            text = data.decode("utf-8", errors="ignore")
            if path.suffix.lower() == ".md":
                text = strip_front_matter(text)
            stat_result = path.stat()
            conn.execute(
                """
                INSERT INTO documents(path, kind, sha256, word_count, modified_at, indexed_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(path) DO UPDATE SET
                  kind=excluded.kind,
                  sha256=excluded.sha256,
                  word_count=excluded.word_count,
                  modified_at=excluded.modified_at,
                  indexed_at=excluded.indexed_at
                """,
                (
                    relative,
                    document_kind(relative),
                    hashlib.sha256(data).hexdigest(),
                    count_words(text),
                    dt.datetime.fromtimestamp(stat_result.st_mtime, dt.timezone.utc).isoformat(),
                    dt.datetime.now(dt.timezone.utc).isoformat(),
                ),
            )
            indexed += 1
        conn.commit()
    finally:
        conn.close()
    print(f"Indexed {indexed} documents into {db_path.relative_to(root)}")
    return 0


def chapter_paths(root: Path, book: dict[str, str]) -> List[Path]:
    chapter_glob = book.get("export.chapter_glob") or book.get("chapter_glob") or "manuscript/draft/*.md"
    return [Path(path) for path in sorted(glob.glob(str(root / chapter_glob)))]


def render_reader_html(book: dict[str, str], chapters: List[dict]) -> str:
    title = book.get("title", "Untitled Book") or "Untitled Book"
    author = book.get("author", "")
    chapter_count = len(chapters)
    chapter_sections = []
    for display_index, chapter in enumerate(chapters):
        active = " active" if display_index == 0 else ""
        chapter_sections.append(
            f'<article id="chapter-{display_index + 1}" class="chapter{active}" '
            f'data-chapter="{display_index}" data-path="{html.escape(chapter["path"])}">'
            f'{chapter["html"]}</article>'
        )
    chapter_links = "".join(
        f'<a class="chapter-link" href="#chapter-{index + 1}">{index + 1}</a>' for index in range(chapter_count)
    )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>
html {{
  scroll-behavior: smooth;
}}
:root {{
  color-scheme: light;
  --bg: #f7f3eb;
  --text: #1f2522;
  --muted: #66706b;
  --panel: #fffaf2;
  --border: #d8d0c4;
  --accent: #2f6f73;
  --font-size: 20px;
}}
#theme-dark:checked ~ .reader-shell,
.reader-shell.dark {{
  color-scheme: dark;
  --bg: #141615;
  --text: #eeeeea;
  --muted: #a7aca7;
  --panel: #1f2220;
  --border: #373c38;
  --accent: #8fc9cc;
}}
#font-small:checked ~ .reader-shell {{ --font-size: 18px; }}
#font-normal:checked ~ .reader-shell {{ --font-size: 20px; }}
#font-large:checked ~ .reader-shell {{ --font-size: 23px; }}
#font-xl:checked ~ .reader-shell {{ --font-size: 26px; }}
* {{ box-sizing: border-box; }}
body {{
  margin: 0;
}}
.reader-shell {{
  background: var(--bg);
  color: var(--text);
  font-family: Georgia, "Times New Roman", serif;
  font-size: var(--font-size);
  line-height: 1.68;
  min-height: 100vh;
}}
.reader-options {{
  position: absolute;
  inline-size: 1px;
  block-size: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  clip-path: inset(50%);
  white-space: nowrap;
}}
.toolbar {{
  position: sticky;
  top: 0;
  z-index: 2;
  display: flex;
  gap: 0.5rem;
  align-items: center;
  justify-content: center;
  flex-wrap: wrap;
  padding: 0.65rem;
  background: var(--panel);
  border-bottom: 1px solid var(--border);
  font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  font-size: 0.82rem;
  line-height: 1.2;
}}
button,
.control-label,
.chapter-link {{
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 2.4rem;
  min-height: 2.2rem;
  border: 1px solid var(--border);
  border-radius: 6px;
  background: transparent;
  color: var(--text);
  cursor: pointer;
  font: inherit;
  text-decoration: none;
  padding: 0 0.55rem;
}}
button:hover,
.control-label:hover,
.chapter-link:hover {{ border-color: var(--accent); }}
button:disabled {{ cursor: not-allowed; opacity: 0.45; }}
.counter {{ color: var(--muted); min-width: 8rem; text-align: center; }}
.js-only {{ display: none; }}
.chapter-jump {{
  display: inline-flex;
  gap: 0.3rem;
  align-items: center;
  flex-wrap: wrap;
}}
#theme-light:checked ~ .reader-shell label[for="theme-light"],
#theme-dark:checked ~ .reader-shell label[for="theme-dark"],
#font-small:checked ~ .reader-shell label[for="font-small"],
#font-normal:checked ~ .reader-shell label[for="font-normal"],
#font-large:checked ~ .reader-shell label[for="font-large"],
#font-xl:checked ~ .reader-shell label[for="font-xl"] {{
  border-color: var(--accent);
  color: var(--accent);
}}
main {{
  width: min(760px, calc(100vw - 2rem));
  margin: 0 auto;
  padding: 3rem 0 5rem;
}}
.title-page {{
  margin-bottom: 3rem;
  text-align: center;
}}
.title-page h1 {{
  margin: 0 0 0.6rem;
  font-size: 2.2em;
  line-height: 1.15;
}}
.noscript-note {{
  margin: 1.25rem auto 0;
  max-width: 34rem;
  color: var(--muted);
  font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  font-size: 0.9rem;
  line-height: 1.45;
}}
.byline {{ color: var(--muted); font-style: italic; }}
.chapter {{
  display: block;
  scroll-margin-top: 5.5rem;
  margin-bottom: 3rem;
}}
body.js-enabled .chapter {{ display: none; }}
body.js-enabled .chapter.active {{ display: block; }}
body.js-enabled .js-only {{ display: inline-flex; }}
.chapter h1, .chapter h2, .chapter h3 {{
  line-height: 1.2;
  margin: 2rem 0 1rem;
}}
.chapter p {{ margin: 0 0 1.05rem; }}
.chapter hr {{
  border: 0;
  border-top: 1px solid var(--border);
  margin: 2rem 0;
}}
@media (max-width: 640px) {{
  body {{ font-size: calc(var(--font-size) - 2px); }}
  main {{ width: min(100vw - 1.25rem, 760px); padding-top: 2rem; }}
  .counter {{ order: 2; width: 100%; }}
}}
</style>
</head>
<body>
<input class="reader-options" type="radio" name="theme" id="theme-light" checked>
<input class="reader-options" type="radio" name="theme" id="theme-dark">
<input class="reader-options" type="radio" name="font-size" id="font-small">
<input class="reader-options" type="radio" name="font-size" id="font-normal" checked>
<input class="reader-options" type="radio" name="font-size" id="font-large">
<input class="reader-options" type="radio" name="font-size" id="font-xl">
<div class="reader-shell">
  <nav class="toolbar" aria-label="Reader controls">
    <button class="js-only" id="prevChapter" type="button" title="Previous chapter">Prev</button>
    <span class="counter js-only" id="chapterCounter">Chapter 0 of {chapter_count}</span>
    <button class="js-only" id="nextChapter" type="button" title="Next chapter">Next</button>
    <span class="chapter-jump" aria-label="Chapter links">{chapter_links}</span>
    <label class="control-label" for="font-small" title="Small text">A-</label>
    <label class="control-label" for="font-normal" title="Normal text">A</label>
    <label class="control-label" for="font-large" title="Large text">A+</label>
    <label class="control-label" for="font-xl" title="Extra large text">A++</label>
    <label class="control-label" for="theme-light" title="Light mode">Light</label>
    <label class="control-label" for="theme-dark" title="Dark mode">Dark</label>
    <button class="js-only" id="themeToggle" type="button" title="Toggle dark mode">Dark</button>
  </nav>
  <main>
    <section class="title-page">
      <h1>{html.escape(title)}</h1>
      {f'<div class="byline">By {html.escape(author)}</div>' if author else ''}
      <noscript><p class="noscript-note">JavaScript is off or unavailable. The full manuscript remains readable, and the chapter links, font controls, and theme controls use plain HTML and CSS.</p></noscript>
    </section>
    {''.join(chapter_sections)}
  </main>
</div>
<script>
(function () {{
  document.body.classList.add('js-enabled');
  var chapters = Array.prototype.slice.call(document.querySelectorAll('.chapter'));
  var current = 0;
  var counter = document.getElementById('chapterCounter');
  var prev = document.getElementById('prevChapter');
  var next = document.getElementById('nextChapter');
  var theme = document.getElementById('themeToggle');

  function show(index) {{
    if (!chapters.length) {{
      counter.textContent = 'No chapters';
      prev.disabled = true;
      next.disabled = true;
      return;
    }}
    current = Math.max(0, Math.min(index, chapters.length - 1));
    chapters.forEach(function (chapter, chapterIndex) {{
      chapter.classList.toggle('active', chapterIndex === current);
    }});
    counter.textContent = 'Chapter ' + (current + 1) + ' of ' + chapters.length;
    prev.disabled = current === 0;
    next.disabled = current === chapters.length - 1;
    window.scrollTo({{ top: 0, behavior: 'smooth' }});
  }}

  prev.addEventListener('click', function () {{ show(current - 1); }});
  next.addEventListener('click', function () {{ show(current + 1); }});
  Array.prototype.slice.call(document.querySelectorAll('.chapter-link')).forEach(function (link, index) {{
    link.addEventListener('click', function (event) {{
      event.preventDefault();
      show(index);
    }});
  }});
  theme.addEventListener('click', function () {{
    document.querySelector('.reader-shell').classList.toggle('dark');
    theme.textContent = document.querySelector('.reader-shell').classList.contains('dark') ? 'Light' : 'Dark';
  }});
  document.addEventListener('keydown', function (event) {{
    if (event.key === 'ArrowLeft') show(current - 1);
    if (event.key === 'ArrowRight') show(current + 1);
  }});
  show(0);
}}());
</script>
</body>
</html>
"""


def markdown_to_html(markdown: str) -> str:
    blocks = re.split(r"\n\s*\n", markdown.strip())
    rendered = []
    for block in blocks:
        lines = block.strip().splitlines()
        if not lines:
            continue
        first = lines[0].strip()
        if re.fullmatch(r"-{3,}", first):
            rendered.append("<hr>")
            continue
        heading = re.match(r"^(#{1,6})\s+(.+)$", first)
        if heading and len(lines) == 1:
            level = len(heading.group(1))
            rendered.append(f"<h{level}>{render_inline_markdown(heading.group(2))}</h{level}>")
            continue
        if all(line.strip().startswith("- ") for line in lines):
            items = [f"<li>{render_inline_markdown(line.strip()[2:])}</li>" for line in lines]
            rendered.append("<ul>" + "".join(items) + "</ul>")
            continue
        paragraph = " ".join(line.strip() for line in lines)
        rendered.append(f"<p>{render_inline_markdown(paragraph)}</p>")
    return "\n".join(rendered)


def render_inline_markdown(text: str) -> str:
    escaped = html.escape(text)
    escaped = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", escaped)
    return escaped


def count_reviews_by_status(reviews_dir: Path) -> dict:
    counts = {"open": 0, "addressed": 0, "superseded": 0, "archived": 0}
    if not reviews_dir.exists():
        return counts
    for path in reviews_dir.glob("*.md"):
        frontmatter = read_front_matter(path.read_text(encoding="utf-8"))
        status = frontmatter.get("status", "open").strip().lower() or "open"
        if status not in REVIEW_STATUSES:
            status = "open"
        counts[status] += 1
    return counts


def read_front_matter(text: str) -> dict:
    if not (text.startswith("---\n") or text.startswith("---\r\n")):
        return {}
    match = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, flags=re.DOTALL)
    if not match:
        return {}
    data = {}
    for line in match.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        data[key.strip()] = value.strip().strip('"').strip("'")
    return data


def next_sidecar_path(path: Path) -> Path:
    candidate = path.with_name(path.name + ".new")
    if not candidate.exists():
        return candidate
    counter = 2
    while True:
        candidate = path.with_name(f"{path.name}.new.{counter}")
        if not candidate.exists():
            return candidate
        counter += 1


def create_chapter(root: Path, title: str) -> Path:
    draft_dir = root / "manuscript/draft"
    draft_dir.mkdir(parents=True, exist_ok=True)
    next_number = highest_chapter_number(draft_dir) + 1
    slug = slugify(title) or "chapter"
    filename = f"chapter-{next_number:03d}-{slug}.md"
    path = draft_dir / filename
    chapter_id = f"chapter-{next_number:03d}"
    heading = title if title else f"Chapter {next_number}"
    content = f"""---
id: {chapter_id}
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

# {heading}

Write here.
"""
    write_text_once(path, content)
    return path.relative_to(root)


def highest_chapter_number(draft_dir: Path) -> int:
    highest = 0
    for path in draft_dir.glob("*.md"):
        match = re.search(r"chapter[-_ ]?(\d+)", path.stem, re.IGNORECASE)
        if match:
            highest = max(highest, int(match.group(1)))
    return highest


def write_text_once(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        return
    path.write_text(content, encoding="utf-8")


def make_executable(path: Path) -> None:
    mode = path.stat().st_mode
    path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def strip_front_matter(text: str) -> str:
    if text.startswith("---\n") or text.startswith("---\r\n"):
        match = re.match(r"^---\r?\n.*?\r?\n---\r?\n", text, flags=re.DOTALL)
        if match:
            return text[match.end() :]
    return text


def count_words(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9]+(?:['-][A-Za-z0-9]+)?", text))


def read_book_yaml(path: Path) -> dict[str, str]:
    data: dict[str, str] = {}
    if not path.exists():
        return data
    current_section = ""
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line.lstrip().startswith("#") or ":" not in line:
            continue
        indent = len(line) - len(line.lstrip(" "))
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if indent == 0:
            current_section = key if not value else ""
            if value:
                data[key] = value
        elif current_section and value:
            data[f"{current_section}.{key}"] = value
    return data


def count_open_questions(path: Path) -> int:
    if not path.exists():
        return 0
    count = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("-") and stripped.strip("- ").strip():
            count += 1
    return count


def git_output(args: List[str], cwd: Path) -> str:
    try:
        proc = subprocess.run(args, cwd=cwd, text=True, capture_output=True, check=False)
    except FileNotFoundError:
        return ""
    if proc.returncode != 0:
        return ""
    return proc.stdout.strip()


def run_git(args: List[str], cwd: Path, quiet: bool = False) -> None:
    try:
        proc = subprocess.run(args, cwd=cwd, text=True, capture_output=True, check=False)
    except FileNotFoundError as exc:
        raise WriteError("Git is required for this command") from exc
    if proc.returncode != 0 and not quiet:
        raise WriteError(proc.stderr.strip() or "Git command failed")


def parse_commit_subject(subject: str) -> dict[str, str]:
    match = re.match(r"(?P<type>[a-z]+)(?:\((?P<scope>[^)]+)\))?:\s*(?P<subject>.*)", subject)
    if match:
        return {
            "type": match.group("type"),
            "scope": match.group("scope") or "project",
            "subject": match.group("subject") or subject,
        }
    return {"type": "commit", "scope": "project", "subject": subject}


def slugify(value: str) -> str:
    value = value.lower()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    return value.strip("-")


def iter_indexable_documents(root: Path):
    candidates = [
        "book.yaml",
        "AGENTS.md",
        "CLAUDE.md",
        ".github/copilot-instructions.md",
    ]
    for candidate in candidates:
        path = root / candidate
        if path.exists():
            yield path

    for directory in ["manuscript", "story", "research", "reviews", "suggestions", "journal", "skills"]:
        base = root / directory
        if not base.exists():
            continue
        for path in sorted(base.rglob("*")):
            if path.is_file() and path.suffix.lower() in {".md", ".yaml", ".yml", ".txt"}:
                yield path


def document_kind(relative_path: str) -> str:
    if relative_path == "book.yaml":
        return "metadata"
    return relative_path.split("/", 1)[0]
