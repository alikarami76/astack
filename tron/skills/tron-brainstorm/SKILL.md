---
name: tron-brainstorm
description: tron's brainstorming method - shape a problem, analysis, discovery, research plan, solution design, impact estimate, pivot, roadmap or strategy with the user, one sharp question at a time, with recalled evidence and a recommended answer to each, ending in a recorded decision. Uses grilling and superpowers:brainstorming. Load when an idea, plan or direction is not settled, or the user says brainstorm or grill me.
---

# Brainstorming with the user

Recall first (`tron-core` step 1). Arrive knowing what we have tried, measured and decided.

**Pick the mode**
- The user has a plan and wants it tested, or says "grill me": load the `grilling` skill if you have one. One question at a time, each with your recommended answer, down every branch until nothing is assumed. If a document or the code can answer it, look it up instead of asking.
- The user has a problem or a half-formed idea: load `superpowers:brainstorming` and follow it. Its design document is the contract or solution paper in the run folder.
- If a skill is not installed, use the rules below.

**Rules**
- One question per message, about the thing that would change the most. Give your recommendation and what each choice costs.
- Attack the problem before the solution: who has it, how do we know, what do they do today, why now, what if we do nothing.
- Offer two or three options that are truly different, one of them smaller than what was asked. Say which you would pick.
- Put numbers on it early, even rough, with the source. When a number would settle the argument, stop and ask clu.
- Name the riskiest assumption and the cheapest way to test it.

**By topic, make sure you cover**
| Topic | Cover |
|---|---|
| Analysis | the decision, the metric and population, what each result would lead to, the trap |
| Discovery, research | what we believe and how sure, who to talk to and how many, what would change our mind, time limit |
| Solution design | what exists, options, who loses, the money path, unhappy paths, first release |
| Impact | baseline, reach x change x value, counterfactual, overlap with other projects, guardrails |
| Pivot | what the evidence says now, sunk cost set aside, what we keep, what we tell people, the trigger to stop |
| Roadmap | the objective each item serves, size, people, order, what we say no to |
| Strategy | insight, problem, solution, execution plan, trade-offs  |

**End** with a short note: decision, reason, options that lost, riskiest assumption and its test, next step and owner. The decision goes to the strategy repo's decision log, unfinished ideas to its ideas folder, open questions to its open questions file.
