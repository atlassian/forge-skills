# Module picker

Read this reference when a new app, or a module added to an existing app, still needs a product and location the user hasn't confirmed. A request that already names both, such as "a Jira issue panel", skips the picker and goes straight to [module selection](module-selection.md).

The picker settles where the app appears, then adds that module with `forge module add`. Once you've told the user a pick does this, the click is their go-ahead. Registering a new app, accepting the Forge terms, overwriting files, deploying, installing, and site access keep their own gates.

## Bundled files

- `assets/module-picker/catalog.json`: the product list, 14 starter modules (six Jira, six Confluence, one Global, one Rovo), placement descriptions, and official docs links.
- `assets/module-picker/light/` and `dark/`: one approved wireframe SVG per module and theme.
- `assets/module-picker/ui/` and `server/`: prebuilt click-to-select views for Claude, Codex, and MCP Apps hosts (VS Code / GitHub Copilot, Cursor, Claude Desktop).
- `scripts/module_picker.py`: a read-only resolver. Run it from the skill directory; `--help` lists its commands.

The wireframes and views are fixed, approved files: use them exactly as shipped. Bitbucket, Compass, Jira Service Management, and Customer Service Management have no wireframes yet, so their locations are always text choices taken from current docs.

## 1. Ask for the product

Reuse a product the user already confirmed in this conversation. Otherwise run `python3 -m scripts.module_picker products` and ask its `question` (**"What product would you like your app to appear in?"**) in normal chat, offering the product labels.

Use the host's native single-choice question when there is one, or a numbered list. If the native tool holds fewer options than there are products, put the wireframed products (Jira, Confluence, Global, Rovo) in the options and name the rest in the question text so the user can type one. Global is a suite-level destination rather than a product.

This step is done when the user has answered with a catalog product.

## 2. Ask for the location

For a wireframed product, the clickable picker is the main experience. Read [host presentation](module-picker-hosts.md) and use the first section the current host supports: an inline Claude widget, Codex inline visualization, or an MCP Apps view. Use static previews or text only where none of those is available. Ask the product's location question from `previews --product <id>` (**"Where in <product> would you like your app to appear?"**, or **"Choose your Rovo starting point"**). Offer **Show more locations** and **Help me choose** in chat alongside the view.

Before the view, tell the user in one line what a pick does, so the click itself is their go-ahead: "Pick a location and I'll add it to your app with `forge module add` (a Preview command), checking a dry run first." For a new app, add that you'll create the app first and confirm its name, Developer Space, and the Forge terms before you do. If the user has asked to avoid Preview features, say instead that a pick only chooses the location, and skip `forge module add` in step 4.

For a text-only product, build a numbered list of locations from its official module index (the product's `docs` link). When a native choice tool can't hold every module, present the full numbered list and accept a typed number or name, so every choice stays available.

- **Show more locations:** list further modules for the product from its official module index, verified against current docs. These are text-only choices.
- **Help me choose:** explain how the placements differ and recommend one, drawing on any outcome the user has already described. Keep it about placement rather than interviewing them about the app idea. A recommendation is not a selection: wait for the user to pick.
- When a choice needs extra setup, such as an administrator adding a custom field to an issue screen, say so.

This step is done when the user's own message carries their choice: a click's "Add … to my Forge app" message, a number, a module name, or a native-choice answer.

## 3. Resolve and check the choice

Run `python3 -m scripts.module_picker resolve --product <id> --module <key>`. It rejects unknown modules and modules from another product. For a location outside the catalog, confirm its module key and availability in official documentation, then record it yourself with `"source": "official-docs"`.

Then follow [module selection](module-selection.md) for the chosen module. Retrieve its exact current reference and check lifecycle status (the catalog marks `global:ui` as Preview), supported rendering (UI Kit or Custom UI), template availability, and the installation target. Where step 4 will use `forge module add`, run the `show` command from `python3 -m scripts.module_picker command --product <id> --module <key>` to confirm the CLI has a template for the module and which UI types it offers. A wireframe only illustrates placement. A template, CLI flag, entitlement, or install target exists only once current docs or the CLI confirm it. If the location can't support the requested outcome, explain the concrete constraint and return to step 2.

This step is done when the capability check has a verified result, or the user has picked again.

## 4. Record and add the module

Acknowledge the choice once, and keep the record in the conversation's working state. Write it to a file only if the user asks.

```json
{
  "schemaVersion": 1,
  "pickerVersion": "1.0.0",
  "productId": "jira",
  "product": "Jira",
  "moduleId": "jira-custom-field",
  "moduleKey": "jira:customField",
  "moduleName": "Custom field",
  "source": "bundled-catalog",
  "docs": "https://developer.atlassian.com/platform/forge/manifest-reference/modules/jira-custom-field/",
  "availability": "verify-at-selection",
  "selectionMethod": "user-click",
  "capabilityCheck": "verified"
}
```

Set `selectionMethod` to what actually happened: `user-click`, `native-choice`, or `typed`. Set `capabilityCheck` to `verified` or `unsupported` from step 3, and note the docs URL you checked and any setup requirements beside the record. `pending` means unchecked.

Then add the module without asking again. The user's pick, made after step 2's line, is their agreement to `forge module add` and its Preview status.

1. **Get to an app.** In an existing app, work from its directory. For a new app, follow [create a new app](create-new-app.md) to register a blank app: the pick doesn't cover the app's name, Developer Space, or the Forge terms, so confirm those in one question first.
2. **Dry run.** Run `python3 -m scripts.module_picker command --product <id> --module <key> --ui-type <ui-kit|custom-ui|none>`, then run its `dryRun` argv with its `env` from the app directory. Use `ui-kit` unless the user asked for Custom UI, or `show` offers only one UI type (`none` when the module has no UI). Summarize the files the run would create or edit.
3. **Apply.** If the dry run only adds the module's own files and merges it into the manifest, run the `apply` argv straight away. If it would overwrite existing files, upgrade dependencies, or needs `--force`, show exactly what changes and get the user's OK for those specific changes first.
4. **Validate.** Run `forge lint`, report what changed, and continue with the user's request through [extend an existing app](extend-existing-app.md). Deploying and installing keep their own gates.

Keep this choice for the rest of the conversation unless the user changes it or a verified incompatibility forces a revisit.
