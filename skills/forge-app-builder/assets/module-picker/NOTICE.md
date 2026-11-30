# Module picker package

This folder holds the Forge module picker, version 1.0.0 (reviewed 2026-11-27): a module catalog, approved wireframes, and click-to-select views for several agent hosts.

| Path | What it is | Origin |
| --- | --- | --- |
| `catalog.json` | Products, 14 starter modules, docs links | Picker 1.0.0, with asset paths relative to this folder and per-host file fields removed. Adds the CDN location and `cliModuleType` where `forge module add` names a module differently. |
| `light/`, `dark/` | 28 wireframe SVGs | Picker 1.0.0, byte-for-byte |
| `ui/codex/` | Inline fragments for Codex desktop (`window.openai.sendFollowUpMessage`) | Built from the picker 1.0.0 source. The click message now asks, in one plain sentence, to add the module. |
| `ui/mcp/`, `server/mcp-server.cjs` | MCP Apps views and the stdio server for Cursor, VS Code / GitHub Copilot, and other MCP Apps hosts | Rebuilt from the picker 1.0.0 source with patched runtime dependencies: MCP SDK 1.32.2, ext-apps 1.7.5, zod 4.6.7 (2026-11-30). The server moved from `scripts/` to `server/`. |
| `ui/claude/` | Inline fragments for Claude's widget surface (`sendPrompt`) | Added in this skill. Built from `src/claude.mjs`. |
| `ui/claude-loader.html` | Small loader that fetches a `ui/claude/` view from jsDelivr and mounts it only if its SHA-256 matches | Added in this skill. Hand-written; `scripts/module_picker.py widget` fills it in. |
| `src/` | Build source, pinned lockfile, and JS tests | Picker 1.0.0, plus the Claude bridge and tests, with upgraded runtime dependencies |

The SVGs are approved artwork. Change them only as a deliberate design-maintenance update, and bump the catalog `version` when you do. Everything under `ui/` and `server/` except `ui/claude-loader.html` is generated: edit `src/` and the catalog, then rebuild with Node.js 20+ from `src/`:

```bash
npm ci --ignore-scripts
npm run build
npm test
```

CI rebuilds and fails if the committed `ui/` or `server/` files differ from the build output. Builders using the skill never run these commands.

## Atlassian product glyphs

The Jira and Confluence glyph paths in the wireframes are from `@atlaskit/logo` 23.3.3. The glyph geometry is unchanged, and the colours are adapted to the neutral wireframe palette.

- https://unpkg.com/@atlaskit/logo@23.3.3/dist/esm/artifacts/logo-components/jira/icon.js
- https://unpkg.com/@atlaskit/logo@23.3.3/dist/esm/artifacts/logo-components/confluence/icon.js
- https://atlassian.design/components/logo/

Original package notice:

```text
Copyright 2019 Atlassian Pty Ltd

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
```

The full Apache 2.0 text is in the repository [LICENSE](../../../../LICENSE). Notices for the code bundled into the MCP server and views are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
