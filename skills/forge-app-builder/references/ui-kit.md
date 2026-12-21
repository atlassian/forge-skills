# UI Kit

Read this reference only for a module implemented with UI Kit or UI Kit `Frame`.

Confirm current module support and choose UI Kit when its native components and supported bridge capabilities meet the requirement. Use Custom UI when the experience materially depends on browser DOM behavior, an existing web app, or unsupported UI capabilities.

Use current component, hook, bridge, manifest, internationalization, and accessibility documentation as needed. Use `@forge/react` for UI Kit; do not treat Atlaskit packages as UI Kit components.

Validate that the manifest and implementation agree and that the changed behavior works in the relevant states.

For new screens or flows, or a substantial change to layout, states, or visual treatment, use `forge-app-design` for the experience design, design rules, and rendered inspection. Keep manifest, backend, validation, and release work in this skill.

Official entries:

- UI overview: <https://developer.atlassian.com/platform/forge/ui-kit/overview/>
- UI Kit components: <https://developer.atlassian.com/platform/forge/ui-kit/components/>
- Bridge APIs: <https://developer.atlassian.com/platform/forge/apis-reference/ui-api-bridge/bridge/>
- Translations: <https://developer.atlassian.com/platform/forge/manifest-reference/translations/>
