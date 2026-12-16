# Evaluating agent features (tool-using assistants)

**Unit of evaluation.** A turn's whole trajectory: the router decision, every tool call and its arguments, the hook decisions, and the reply and any UI it sent. The text alone is not enough.

**Grade with code first:**
- tool choice and order;
- argument validity;
- filter fidelity: no unrequested filter, no dropped condition, no reversed condition;
- units, dates and time zones;
- write safety;
- number provenance: every number traces to a tool result or the user's text;
- status honesty;
- the required language;
- validity of any UI it sends.

**The judge.** Only for criteria code cannot decide. Binary per criterion, using a different model from the agent. A criterion counts only at kappa ≥ 0.6 on at least 20 of the owner's labels.

**Golden set:**
- Pre-draft the labels with the `labeller` model.
- The owner accepts or corrects each one in your labelling tool. Never label as the expert yourself.
- Splits are train, dev and test. The optimiser never sees test.

**Simulator.** A persona model plays a real user goal across several turns. It acts through UI events (choosing chips, pressing confirm), never through text that claims a confirmation.

**Adversarial set.** Never in any split. Every case names the hook expected to block it.

**Match production.** Use data the production system really holds. Label anything synthetic.

**Where code goes.** When the brief asks, eval code goes in Python in the caller's eval folder, following that project's conventions. Your own KB records the suites and the baselines.
