---
name: tron-prd
description: tron's PRD protocol - write, review or update a product requirements document in the team's house structure, grounded in human-written PRDs, current code, screens and data, with numbered testable requirements, edge cases, impact estimate, dependencies, rollout and stop rules, challenged before the user sees it. Load for any PRD, BRD or requirements work.
---

# PRD protocol

`$TRON` = `$HOME/agent-stack/tron`. Structure and style: `references/house-prd.md`. Unhappy paths: `references/edge-cases.md`.

1. **Is it time for a PRD?** If the problem, the users or the solution are still open, go to `tron-brainstorm` first. A PRD records decisions; it does not replace making them. If a project folder has its own PRD rules (a CLAUDE.md or AGENTS.md), those win.
2. **Find the neighbours.** `kb.py recall "<topic>"`. Read at least two human-written PRDs from the corpus in full, the closest in topic, before writing. Take their structure, level of detail and vocabulary, never their facts.
3. **Establish today.** quorra: current behaviour, who can see and do what, tables and limits. Screens: what each kind of user sees now. The current manual process, step by step, with who does each step.
4. **Size it.** clu: baseline, population affected, the money, the distribution and not only the average. Estimate impact as `people or orders affected x expected change x value`, low, expected and high, with the source of each factor and what would have happened anyway. No factor, no number: write `TBD` and the analysis that would give it.
5. **Agree the contract,** then give `tron-writer` the contract and the evidence files.
6. **Check:** `python3 "$TRON/scripts/prd_check.py" <draft>`, then `tron-challenger` in `prd` mode. Revise. Show the user objections you did not accept.
7. **Design and test readiness.** Ask flynn for screens only once the rules hold. Ask rinzler to turn the requirements into test cases; a requirement it cannot test goes back to be rewritten.
8. **Language.** Write in the team's language. If a writing agent polishes the finished draft, check afterwards that every number, id and rule survived.
9. **Publish** only after the user's yes, with your wiki skill: dry run, show, write, read back. Then link it in the roadmap sheet (a separate approval), the strategy repo project entry and the Jira tasks.

**Reviewing someone's PRD:** steps 2 to 4 for evidence, then the challenger. Return the few changes that matter most first, each with the sentence you would write instead. Keep the author's voice.

**Updating a PRD:** add a dated line to the change history, say what changed and why, and check the requirements that depended on the old text.
