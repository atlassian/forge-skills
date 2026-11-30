# Module picker host presentation

Read this reference at step 2 of the [module picker](module-picker.md). Find the first section whose capability the current host actually has, and use it. Each clickable view shows that product's wireframes as buttons. A click posts one plain message as the user's next turn:

```text
Add Confluence → Custom content (confluence:customContent) to my Forge app.
```

That message is the user's pick and, once you've told them what a pick does (see [step 2](module-picker.md#2-ask-for-the-location)), their go-ahead: carry on with step 3 and add the module with `forge module add` using the key in parentheses. Nothing before it counts: not the view rendering, the tool call, or a highlight. Confirm the product and key with `resolve` before running anything.

Get the view for the chosen product with `python3 -m scripts.module_picker fragment --product <id> --host <codex|claude|mcp>`, run from the skill directory. Use the file exactly as shipped. The views are prebuilt and self-contained, so they need no browser, npm install, or build. Load only the chosen product's view.

Put the location question and the **Show more locations** and **Help me choose** options in normal chat with the view, so a typed answer always works too.

## Claude: inline widget with `sendPrompt`

Use this when the host gives you a tool that renders an HTML fragment inline in the conversation and exposes a global `sendPrompt(text)` to it, such as the Claude app's visualize `show_widget`. Follow that tool's own setup rules first (for `show_widget`, its `read_me` call).

1. Write the location question in chat, then run `python3 -m scripts.module_picker widget --product <id>`.
2. If it returns `"mode": "loader"`, pass its `code` unchanged as the widget code. It's about 1 KB, so it appears almost at once: the widget fetches the view from jsDelivr, pinned to the last commit that changed that view (or `main`), and shows it only if its SHA-256 matches this skill's copy. If the fetch is blocked or the hash differs, the widget shows the choices as text to reply to.
3. If it returns `"mode": "inline"` (no published copy matches, such as unpushed changes or no network), read the returned `path` and pass its entire contents unchanged. That works anywhere but is slow to send: the Jira and Confluence views are about 30 KB.
4. Use a title such as `forge_jira_module_picker`. The view follows the host's light or dark theme.
5. End your turn. A click sends the selection as the user's next message. If `sendPrompt` is missing, the view asks the user to type their choice instead.

## Codex desktop: inline visualization

Use this when Codex desktop's inline visualization feature is available. It is a feature of that surface, not of the Codex CLI.

1. Ask the location question in chat, then run `fragment --host codex`.
2. In the same final response, reference the returned absolute path:

   ```text
   visualize{"path":"ABSOLUTE_PATH_RETURNED_BY_FRAGMENT"}
   ```

   If the host requires visualizations in a task-owned location, copy the file there unchanged and reference that path instead.
3. The view calls `window.openai.sendFollowUpMessage` only after a click. Restoring saved widget state re-highlights a choice without sending anything. Wait for the actual message.

## MCP Apps hosts: VS Code / GitHub Copilot, Cursor, Claude Desktop

Use this when the `forge-module-picker` MCP server is connected and the client renders MCP Apps. The server exposes `show_jira_modules`, `show_confluence_modules`, `show_global_modules`, and `show_rovo_modules`, plus `resolve_forge_module_selection` for validation.

1. Ask the location question in chat, then call the matching `show_<product>_modules` tool. The tool returns text choices plus the inline view. Calling it selects nothing.
2. Wait for the user's message. In VS Code the click fills the chat input rather than sending it, so the user has to press send.

If the server isn't connected, the clickable view isn't available in this conversation. Use the fallback below for this run, and offer to register the server for next time. Registration changes the user's editor configuration, so add it only with their agreement and through the host's supported MCP setup. `python3 -m scripts.module_picker server` prints the absolute command:

```json
{ "command": "node", "args": ["/ABSOLUTE/PATH/assets/module-picker/server/mcp-server.cjs"] }
```

- **VS Code / GitHub Copilot:** add a stdio server with that command through VS Code's MCP server setup ([docs](https://code.visualstudio.com/docs/agent-customization/mcp-servers)). MCP Apps behaviour: [VS Code MCP Apps](https://code.visualstudio.com/api/extension-guides/ai/mcp#MCP-apps).
- **Cursor:** add it under `mcpServers` in the project's `.cursor/mcp.json` ([docs](https://cursor.com/docs/mcp#MCP-apps)).
- **Claude Desktop:** add it under `mcpServers` in Claude Desktop's MCP configuration, then restart the app.

The server needs Node.js 20+ and has no runtime dependencies, network access, credentials, or Forge API calls. After registering, the user reloads the host, and the tools appear from then on. Configuration on disk isn't proof that the tools are connected.

## Fallback: static previews or text

Use this in a terminal, including Claude Code's, and in any host without one of the surfaces above. For a native choice question, Claude Code's is `AskUserQuestion`.

Run `previews --product <id> --theme <light|dark>` and present the numbered choices. Show each saved SVG beside its choice only where the user can actually see images. Being able to read the file yourself doesn't prove the user sees it. An image is a preview, not a control. Where previews aren't visible, say once that the visual picker isn't available in this surface, then carry on with text.

## Verification status

| Host | Evidence | Still to check |
| --- | --- | --- |
| Claude app widget | Bridge tested with a `sendPrompt` stub. A live click in the Claude desktop app's Code tab returned the selection message (2026-11-30). The 1 KB loader rendered the Confluence picker from jsDelivr at a pushed commit in a few seconds (2026-11-30), down from over 2 minutes inline. | A click through a loader-mounted view; Claude web and other Claude surfaces |
| Codex desktop | Original prototype click verified in Codex. Packaged callback tested with a stub. | A full run in a fresh Codex session |
| VS Code / GitHub Copilot, Cursor, Claude Desktop | The stdio server, rebuilt on MCP SDK 1.32.2 and ext-apps 1.7.5, lists its tools and serves all four views (protocol test) | An in-client render and click |
