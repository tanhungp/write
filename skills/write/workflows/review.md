# /write review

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
