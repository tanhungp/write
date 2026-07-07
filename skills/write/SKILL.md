# Write Skill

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
