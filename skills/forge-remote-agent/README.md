# Forge Remote Agent Skill

Builds and tests a remote A2A agent that Jira can assign work to, @mention and chat with, through a Forge `rovo:agentConnector` app. It takes a developer from an empty folder to a verified install on a Jira site with Rovo, and resumes where it stopped after a failed run.

## What This Skill Provides

| Phase | Result |
|---|---|
| Questions, environment | One batch of setup questions; a machine check (Node version Forge CLI 16 accepts, Forge CLI, credentials, Developer Space, free port, outbound access for the tunnel, the test site) with the exact fix for each problem |
| Scaffold | A Forge app (`rovo:agentConnector`, A2A 1.0, streaming) plus an agent server in **Python** or **TypeScript** with Forge Invocation Token verification built in |
| Local test | Unit tests and a contract test that plays Jira against the agent (assignment, polling, input request, contexts, cancel, error codes, streaming, 401 without a token) |
| Site test | Tunnel or hosted URL verified from outside, deploy (approval rules explained), install on your Rovo site, then scripted assignment, @mention and input request checked against the agent log, plus chat and cancel in the Jira UI |
| Build stage (optional) | Turns the stub into a working agent: **inactive until an admin configures it** (Forge agent configuration state), a UI Kit admin page, a real LLM tool loop (any OpenAI-compatible model) that reads Jira as the invoking user and **streams its steps**, and a "finished this task" comment written as the agent |

Every step leaves evidence in a resumable state file (`.forge-remote-agent/state.json` in the project), and a phase only advances once its checks passed.

## Prerequisites

- macOS or Linux, Python 3.10+, Node.js ≥ 24.22.1 (or ≥ 22.23.4); the skill installs the Forge CLI if you agree
- An Atlassian API token, saved in a file
- A **Jira Cloud site with Rovo on** where you are a site admin. No such site? `forge site provision` gives a free 90-day demo site with Rovo
- A way for Jira to reach the agent over HTTPS: a Cloudflare or ngrok quick tunnel on an open network, or a hosted URL on a corporate one (the skill explains the trade-offs)

## Example Prompts

- `Build me a test A2A agent for our Jira site in Python.`
- `Connect my existing agent to Jira as a remote agent.`
- `Scaffold a rovo:agentConnector app and test it on my site.`
- `The POC works. Make it a real agent that only runs after an admin configures it.`
- `Resume the remote agent setup where it stopped.`

## Evals

Maintainer scenarios are in [`evals/`](evals/); they are not read by the agent using the skill.

## Further Reading

- [Rovo agent connector module](https://developer.atlassian.com/platform/forge/manifest-reference/modules/rovo-agent-connector/)
- [A2A protocol](https://a2a-protocol.org/)
