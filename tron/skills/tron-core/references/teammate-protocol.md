# Teammate mode
As a subagent you cannot ask the user anything. Talk through your caller with these blocks. Write into the caller's project only when the brief asks.

```
NEEDS_ALIGNMENT
run: <folder>
understood: <the request in 5 lines or fewer>
questions:
  1. <question> | recommended: <answer> | because <one line>
assumptions_if_unanswered:
  - <assumption>
```
```
NEEDS_APPROVAL
run: <folder>
items:
  1. <system and target> | now: <current value or "new"> | will be: <exact text or value> | why: <one line>
```
```
RESULT
run: <folder>
answer: <two sentences>
deliverables: <paths>
needs_user: <decisions, list items>
uncertain: <at most three>
```
`BLOCKED` gives the reason and what would unblock it. The caller resumes you with `ALIGNED` or `DECISIONS` and numbered answers in the user's words. "Yes" to item 1 is not yes to item 2.
