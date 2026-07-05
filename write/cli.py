from __future__ import annotations

import argparse
import datetime as dt
import glob
import hashlib
import json
import os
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
- Put research notes in `research/`.
- Do not silently create canon.
- Mark uncertain ideas as proposed.
- Ask before turning a proposal into canon.
- Prefer questions, options, and critique over ghostwriting.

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

Return:
- current state summary
- risks or gaps
- 1 to 3 recommended next actions
- the best canonical `/write ...` command to use next
- if relevant, the matching Copilot prompt shortcut such as `/write-review`

Do not write manuscript prose.
""",
    ".github/prompts/write-review.prompt.md": """Review the selected manuscript file according to the Write skill.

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

Inspect `book.yaml`, `story/`, `journal/`, `manuscript/`, `reviews/`, `suggestions/`, and recent Git history. Summarize state, name risks, and recommend 1 to 3 next actions. Do not write manuscript prose.
""",
    "skills/write/workflows/work.md": """# /write work

Use for planning, brainstorming, structure, scene cards, character work, theme work, and bridging gaps. Prefer questions, options, and critique. Do not write full manuscript prose by default.
""",
    "skills/write/workflows/review.md": """# /write review

Critique existing writing. Cover what works, unclear areas, continuity risks, motivation, emotional turn, pacing, line-level notes, author questions, and a revision plan. Output to `reviews/` or display it.
""",
    "skills/write/workflows/research.md": """# /write research

Research plausibility, facts, genre conventions, technical details, cultural background, historical context, or scientific realism. Output to `research/` with sources and caveats.
""",
    "skills/write/workflows/check.md": """# /write check

Check continuity, canon, timeline, character knowledge, object state, promises, payoffs, and contradiction risks. Report issues with evidence and possible fixes. Do not edit manuscript files.
""",
    "skills/write/workflows/export.md": """# /write export

Compile readable outputs into `exports/`. MVP targets are Markdown manuscript, plain text manuscript, chapter bundle, and beta reader pack. Do not require Pandoc.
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
git add .
git commit
write-book export markdown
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
```

This writes `exports/manuscript.md` from `manuscript/draft/*.md` in filename order.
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
    export_p.add_argument("target", choices=["markdown"])
    export_p.set_defaults(func=cmd_export)

    log_p = sub.add_parser("log", help="Summarize Git writing history.")
    log_p.add_argument("--chapter", help="Only show commits touching a chapter identifier or path.")
    log_p.add_argument("--since", help="Only show commits since a Git date expression.")
    log_p.set_defaults(func=cmd_log)

    hooks_p = sub.add_parser("install-hooks", help="Install Write Git hooks.")
    hooks_p.set_defaults(func=cmd_install_hooks)

    index_p = sub.add_parser("index", help="Build the rebuildable SQLite document index.")
    index_p.set_defaults(func=cmd_index)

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
    review_count = len(list((root / "reviews").glob("*.md"))) if (root / "reviews").exists() else 0
    dirty = git_output(["git", "status", "--short"], cwd=root)
    dirty_count = len([line for line in dirty.splitlines() if line.strip()])

    print(f"Title: {book.get('title', 'Untitled Book')}")
    print(f"Draft chapters: {len(chapters)}")
    print(f"Manuscript words: {total_words}")
    print(f"Latest commit: {latest}")
    print(f"Open questions: {open_questions}")
    print(f"Review files: {review_count}")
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
    if args.target != "markdown":
        raise WriteError(f"unsupported export target: {args.target}")
    root = Path.cwd()
    book = read_book_yaml(root / "book.yaml")
    export_dir = root / "exports"
    export_dir.mkdir(parents=True, exist_ok=True)
    output = export_dir / "manuscript.md"
    chapters = sorted(glob.glob(str(root / "manuscript/draft/*.md")))

    lines = [f"# {book.get('title', 'Untitled Book')}", ""]
    if book.get("author"):
        lines.extend([f"By {book['author']}", ""])
    lines.extend(["---", ""])

    for chapter in chapters:
        path = Path(chapter)
        body = strip_front_matter(path.read_text(encoding="utf-8")).strip()
        if body:
            lines.extend([body, "", "---", ""])

    output.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    print(f"Exported {output.relative_to(root)}")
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
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith(" ") or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        data[key.strip()] = value.strip().strip('"').strip("'")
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
