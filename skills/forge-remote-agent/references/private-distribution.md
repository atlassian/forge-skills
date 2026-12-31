# Production environment, private installs, and sharing by link (phases 5 and 6)

Goal: after the POC passed on the test site (phase 5), the agent runs from the **production** Forge environment on the company's own site or a partner's, used by real people, while the app stays unlisted. Option A: a site where the developer is admin. Option B: someone else's site by private link.

The target site must have Rovo active, which needs an organization admin on a verified company domain (see platform-facts). The agent must be hosted at a stable HTTPS URL ([reachability](reachability.md) → Hosted); before installing on a site with real users, say what that means (the site's users can see and invoke the agent; work-item text goes to the agent host) and get a yes. Sources: developer.atlassian.com "Distribute your apps" (updated 2026-10-30), "Staging and production apps", "Forge remote agents in Jira" (updated 2026-11-27).

## Before you start

- Both options need a **stable HTTPS host** you control (not a tunnel). Either way the agent runs with `AUTH_MODE=fit` and `FORGE_APP_ID` set. Choose the final hostname now: the remote URL is part of the deployed app, and changing it later means a new deploy that installed sites may have to approve.
- `forge-app/.env.production` holds `AGENT_BASE_URL=<that host>`.
- Rovo and AI features are enabled on the target site.
- For option B, save `answers.share_site` and `answers.prod_base_url` in state.

## Option A: a company site where you are admin

You (an app contributor) are a site admin of the target site. No sharing setup is needed: "If you want to use your Forge app on your own Atlassian site, you can install it directly using the Forge CLI without enabling sharing."

```bash
cd PROJECT_DIR/forge-app
python3 SKILL_DIR/scripts/forge_run.py --project PROJECT_DIR deploy
python3 SKILL_DIR/scripts/forge_run.py --project PROJECT_DIR install --site <prod-site>.atlassian.net
```

Use the production environment, not development, for anything other people will use: "Non-production apps might fail during the invocation if the user triggering the agent is not a contributor to the app."

## Option B: someone else's site (a design partner or pilot customer)

1. Deploy to production as above.
2. developer.atlassian.com → Developer console → your app → **Distribution** → Edit → choose a sharing status:
   - *Sharing within organization*: installers from your Atlassian organization only.
   - *Sharing*: anyone with the link; the installer must be a site admin.
3. Fill in the app details the form asks for and save. Copy the **installation link**.
4. Send the link privately to the partner's site admin. They install from it and accept the scopes.

The app is still not listed: it appears on Marketplace only if you submit a listing. Apps with a license in the manifest, or already submitted to Marketplace, cannot be shared by link.

## Checks for this phase

`TESTING.md` section 2 (option A) and section 3 (option B).

## Undo

`forge uninstall -e production --product jira --site <site>` removes it from your site. For a shared link, switch Distribution back to *Not sharing*; existing installs stay until their admins uninstall.
