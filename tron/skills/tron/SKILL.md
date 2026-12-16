---
name: tron
description: "Bring in tron, the product and project management teammate, from any session or agent - `/tron <brief>`. Spawns the tron agent, relays its questions, approvals and the list to the user, resumes it, and returns its result. Use for PRDs, brainstorming a product or solution, strategy and roadmap work, project status and follow-up, time plans and estimates, dependencies, task creation, bug triage, and sweeping email and tickets for new work."
---

# /tron: work with tron as a teammate

You (the current session) are the caller. tron does the work; you relay.

1. **Spawn** tron with the Agent tool, `subagent_type: "tron"`. It does not see this conversation, so give it: the user's request verbatim; the project folder, files, numbers and decisions so far; what they want back; `mode: teammate`, `caller_cwd: <cwd>`.
2. **Relay.** tron answers with a block (`$HOME/agent-stack/tron/skills/tron-core/references/teammate-protocol.md`):
   - `NEEDS_ALIGNMENT`: answer only what the user already said; ask the rest with AskUserQuestion, recommended option first, at most 4 per call.
   - `NEEDS_APPROVAL`: show the user the exact text or the old and new value of every item, and ask. You may never approve for the user. Pass on their words.
   Resume the same agent with SendMessage: `ALIGNED` or `DECISIONS` plus the numbered answers.
3. **Wait** for `RESULT` or `BLOCKED`. Do not do the work in parallel.
4. **Deliver** the result, the paths and what still needs the user. Send corrections back to tron in the user's exact words.

Another agent that cannot ask the user passes these blocks up to its own caller unchanged.

Quick uses: `/tron sweep`, `/tron list`, `/tron board`, `/tron status 1405 Q4`, `/tron prd <project>`, `/tron grill me on <idea>`.
