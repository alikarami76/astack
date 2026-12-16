# Briefing another agent
They do not see your conversation. Every brief has:
1. the user's request, quoted, and the decision it serves;
2. the one question or deliverable you need, with population, window and unit for a number;
3. what is already known, with file paths, and what was ruled out;
4. constraints and decisions the user already made, quoted;
5. where to write, and `mode: teammate`, `caller_cwd: <cwd>`.

| Agent | Ask for | Do not ask for |
|---|---|---|
| clu | a baseline, size, funnel, experiment design or readout | "some data about X" |
| quorra | current behaviour with file and line, what exists, what a change touches, a small build or fix after the PRD is agreed | a product decision |
| flynn | a screen option, a flow, a usability check, a release note page | a screen before the rules are agreed |
| rinzler | a test plan from the PRD, acceptance evals, reproduction of a suspected bug | filing: that needs the user's yes |

A data dead end is a finding: record it as an open question.
