# Evals for maintainers

Not read by the agent using the skill. Run these after changing the skill.

**How (clean room):** start a fresh agent session that has only this skill, an empty project folder, a Jira site with Rovo (a Forge demo site is easiest), and credentials in files. Give it the eval's `query` plus the developer's answers, forbid edits to the skill folder, and ask for a report: verdict, phase table with quoted evidence, skill problems most severe first, what it had to work out itself, and `state.py get tests`. Compare against `expected_behavior`; every workaround it needed is a skill bug.

Test with every model the skill should support: a smaller model shows where instructions are too thin, a larger one where they over-explain.

Record each run (date, model, verdict, pass/fail counts) in `reference_runs` and fix what it found before the next run.
