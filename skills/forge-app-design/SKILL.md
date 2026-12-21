---
name: forge-app-design
description: Design and review a coherent Forge app from an agreed brief. Apply UX principles and audit-derived design rules to connected screens, UI Kit or Custom UI implementation, and the rendered app. Use alongside forge-app-builder once users, tasks, module and rendering approach are understood, or to review the design of an existing Forge app's UI.
license: Apache-2.0
metadata:
  labels: "confluence,jira,atlassian,forge,design,ux,ui-kit,custom-ui"
  maintainer: amoore
  namespace: cloud
---

# Forge app design

Design the whole agreed experience, then implement and inspect it. Read this skill in full. Its companion [design rules](design-rules.md) supplies the concrete standards to apply during planning, implementation and review.

This skill owns the experience: screens, states, wording, visual treatment and the rendered result. `forge-app-builder` owns app creation, modules and manifest, backend, APIs, permissions, storage, validation and release. Hand those operations to `forge-app-builder` and keep its invariants, including explicit authorization and a confirmed target before any deploy or install. Prefix Forge CLI commands you run directly for this skill with `ATL_FORGE_ATTRIBUTION_SKILL_NAME=forge-app-design`; never set it on user-run `forge login` or `forge tunnel`.

## 1. Continue from the agreed brief

Reuse the users, roles, tasks, information, scope, success checks, module and UI approach already agreed, typically while `forge-app-builder` planned, scaffolded or extended the app. When this skill is used on its own, recover them from the conversation and the app (manifest modules, UI Kit or Custom UI, existing screens) before asking. If no module or UI approach has been chosen, settle that through `forge-app-builder` first. Ask a focused follow-up only when missing information changes the experience. Do not restart discovery, invent consequential business rules or silently reduce scope.

For a new app, compose the experience from the tasks; screenshots are helpful references, not prerequisites. For an existing app, inspect its screens and preserve useful conventions. Check the actual host dimensions and navigation. A host-owned conversational module needs a conversation flow and supported interactions rather than invented app-owned screens.

Rendered inspection needs a working development preview: the app deployed and installed on a development site, viewed directly or through `forge tunnel`. Check for one before implementing the first screen. If none exists, set it up through `forge-app-builder`, whose create and release workflows require the user's authorization and a confirmed site; until then, keep rendered checks pending rather than treating a build as evidence.

## 2. Apply UX principles throughout

Apply the relevant principles to structure, grouping, emphasis, controls, wording, states and feedback from the start. They guide judgement; they are not formulas or guarantees of usability.

| Decision | Principles | Application |
| --- | --- | --- |
| Grouping and composition | [Proximity](https://lawsofux.com/law-of-proximity/), [Common Region](https://lawsofux.com/law-of-common-region/), [Similarity](https://lawsofux.com/law-of-similarity/), [Prägnanz](https://lawsofux.com/law-of-pr%C3%A4gnanz/) | Show relationships through spacing, alignment and consistent treatment; use containers when they clarify groups. |
| Hierarchy and choices | [Hick's Law](https://lawsofux.com/hicks-law/), [Von Restorff Effect](https://lawsofux.com/von-restorff-effect/), [Selective Attention](https://lawsofux.com/selective-attention/) | Make important choices easy to identify without hiding needed actions. |
| Control placement | [Fitts's Law](https://lawsofux.com/fittss-law/) | Keep frequent controls close to their context and targets comfortably operable. |
| Familiar behaviour | [Jakob's Law](https://lawsofux.com/jakobs-law/), [Mental Models](https://lawsofux.com/mental-model/) | Use controls, language and conventions these users recognise. |
| Information density | [Chunking](https://lawsofux.com/chunking/), [Cognitive Load](https://lawsofux.com/cognitive-load/), [Working Memory](https://lawsofux.com/working-memory/) | Group information meaningfully and favour recognition over recall. |
| Complexity and defaults | [Tesler's Law](https://lawsofux.com/teslers-law/), [Occam's Razor](https://lawsofux.com/occams-razor/) | Remove avoidable effort while preserving control over consequential choices. |
| Frequency and visibility | [Pareto Principle](https://lawsofux.com/pareto-principle/), [Flow](https://lawsofux.com/flow/) | Keep frequent work accessible and disclose secondary detail without interrupting it. |
| Feedback and waiting | [Doherty Threshold](https://lawsofux.com/doherty-threshold/) | Acknowledge actions promptly and explain ongoing work; a loader does not make slow work fast. |
| Progress and resumption | [Goal-Gradient Effect](https://lawsofux.com/goal-gradient-effect/), [Zeigarnik Effect](https://lawsofux.com/zeigarnik-effect/) | Show truthful progress, preserve unfinished work and make resuming clear. |
| Completion and recovery | [Peak-End Rule](https://lawsofux.com/peak-end-rule/), [Postel's Law](https://lawsofux.com/postels-law/) | Make outcomes clear, accept reasonable input variations and provide useful recovery. |
| Visual quality | [Aesthetic-Usability Effect](https://lawsofux.com/aesthetic-usability-effect/) | Use coherent typography, spacing and colour while checking actual usability separately. |

Do not turn Miller's Law into a seven-item navigation limit, Hick's Law into a two-button maximum, or Pareto into an assumed usage statistic. User needs and accessibility take precedence over simplistic interpretations.

Explain significant decisions to the builder briefly: the choice, its benefit and the most relevant principle, linked directly to its Laws of UX page above. For example: “Keep the timer controls beside the elapsed time so they are easy to reach; [Fitts's Law](https://lawsofux.com/fittss-law/) relates target acquisition to size and distance.” Routine decisions still follow the principles; they do not need individual essays or a separate register. Use the specific principle's link rather than only the [Laws of UX homepage](https://lawsofux.com/).

## 3. Plan connected screens and states

Map each agreed task to its entry point, screen or conversation, necessary information, actions and outcome. Include supporting work such as finding, inspecting, editing, correcting and resuming when in scope. Establish how screens connect before implementing the first one.

Choose structure from the task:

- Comparing records suggests aligned columns; working through an ordered checklist suggests a list that preserves that order.
- Inspecting one record suggests a detail view; completing a short edit suggests an inline form or dialog.
- Dependent stages suggest a wizard; unrelated fields do not need separate steps.
- Understanding trends suggests charts selected for the question; choosing recognisable peers may suit cards.

These are starting arrangements, not fixed templates. Use the actual volume, frequency, relationships and available space. Do not infer usage frequency from the module or choose a table solely from a row-count threshold.

For each screen, identify its main action, information hierarchy, supporting controls and relevant states. Plan first use, loading, populated content, failure and recovery together. Include permissions, no-results, saving and partial completion where applicable.

Present the connected experience, important assumptions, visual direction and meaningful UX rationales in chat. Confirm scope and direction once unless already approved. A separate project `DESIGN.md` is optional, not required. For continuity, keep a compact summary in the existing project record rather than duplicating the conversation across new files.

## 4. Establish the visual direction

For UI Kit and Atlassian-styled Custom UI, consult [ADS DESIGN.md](https://atlassian.design/DESIGN.md) before composing the interface. Use it as visual guidance alongside current [ADS foundations](https://atlassian.design/foundations/) and [component documentation](https://atlassian.design/components/). Do not copy its light-theme colour values as a universal palette or treat it as a component API.

For Custom UI, reuse or confirm the direction: Atlassian styling, the user's brand or a recommendation. Custom UI does not require Atlaskit or an Atlassian appearance. Apply the agreed visual system with the same UX and accessibility obligations.

Choose a coherent type hierarchy, spacing scale, density, surface treatment and colour meanings. Explain how the main task will stand out and related content will be grouped. Reuse these decisions across roles, screens and states. The detailed standards live in the rules file, not a second visual checklist here.

## 5. Apply the design rules and supported components

Before implementing, read [design-rules.md](design-rules.md): categories 1–4, 6 and 8 for visual apps; category 5 when forms or multi-step tasks occur; category 7 when numbers, charts or dashboards occur. Read each applicable category in full, including linked categories needed for its interactions. When scope introduces a new feature, read its category before adding it. For host-owned conversations, apply relevant language, action, state and accessibility requirements without assuming control over host layout.

Use the rules while designing and coding, not only at the end. They are the package's design standards, including audit-derived decisions; not every requirement is an official ADS rule. Resolve conflicts with the agreed brief, accessibility and supported platform capabilities explicitly. A recorded omission is not a completed requirement.

### UI Kit

Use supported `@forge/react` components, primitives and styling APIs. Verify exports, props and tokens against the installed version and current [UI Kit documentation](https://developer.atlassian.com/platform/forge/ui-kit/). Native UI Kit cannot directly substitute arbitrary `@atlaskit` web components.

Prefer an appropriate supported component. Where composition is needed, preserve its interaction and accessibility requirements:

| Need | Implementation guidance |
| --- | --- |
| Table or modern list | Follow the [modern table requirements](design-rules.md#modern-tables-and-structured-lists). Use a supported table when table behaviour is needed, or supported primitives such as Box, Stack and Inline for a simpler structured list. Verify supported styling/composition achieves the required appearance and preserves semantics, sorting and keyboard operation where applicable. Default DynamicTable rendering is not evidence of visual compliance. If it cannot meet the treatment, verify a supported alternative or explain the limitation; do not silently accept the old appearance or switch frameworks. |
| Action menu or value selector | Use the appropriate supported control. A composed popup menu needs keyboard navigation, focus, dismissal, selection and an active trigger. Test nested selectors for clipping and dismissal. |
| Header, card or summary | Compose headings, text, actions and layout primitives. Keep one header, consistent peer containers and a labelled metric with its unit and period. |
| Segmented view control | Prefer a supported control or button group with an exposed selected state and appropriate keyboard behaviour. Do not introduce a competing tab system. |
| Expandable content | Use a supported disclosure or accessible trigger/content composition. Preserve parent/child relationships, expanded state and column alignment. |
| Illustrated first use | Use a supported image and empty-state composition; verify the generated asset, title, explanation and action actually render. |
| Loading and messages | Use supported indicators and messages. A composed skeleton must fit the intended layout; a notification alternative must remain perceivable and appropriately scoped. |
| Upload, chart or motion gap | Verify current capabilities first. Use a documented composition or propose a contained [Frame/Custom UI approach](https://developer.atlassian.com/platform/forge/extend-ui-with-custom-options/) where supported. Resolve consequential changes with the builder. |

This is a decision map, not a fixed list of missing components. A custom composition is not automatically an officially supplied ADS component. Verify a real limitation before attributing a defect to UI Kit; do not silently drop the required behaviour or switch frameworks.

### Custom UI

Use the agreed component system and visual direction. For Atlassian styling, prefer maintained ADS components and semantic tokens. For a different brand, use or build a coherent accessible component set; Atlaskit is optional. Avoid mixing unrelated conventions.

Verify component APIs, theme integration, Forge bridge use, resource paths and platform security requirements. Implement motion through supported frontend techniques and the chosen motion system. Do not change the selected approach or add permissions solely to bypass a styling problem without resolving the actual cause.

## 6. Inspect and refine the rendered app

Before implementing an iteration, assess its effect on the agreed tasks, design rules and UX principles. When a requested change creates a meaningful usability tradeoff, explain the specific effect, name and link the most relevant principle from section 2, and recommend a concrete alternative that preserves the user's goal. Usually one linked principle is enough; use another only when it explains a distinct issue. Do not merely say “this is cluttered,” invent a law or URL, or present a contextual principle as an absolute prohibition. Distinguish a visual preference or platform constraint from a UX principle. If the user chooses the tradeoff after understanding it, respect that choice and minimise the downside; do not repeatedly challenge the same decision.

Example: “Adding all six actions here would give users more competing choices in this narrow panel. [Hick's Law](https://lawsofux.com/hicks-law/) explains how more complex choices can increase decision time. I recommend keeping the frequent actions visible and putting occasional actions in a ‘More’ menu.” Use the principle that fits the actual problem: shrinking targets calls for Fitts's Law; disconnected grouping calls for Proximity or Common Region.

Implement the first coherent screen and its first-use state within the agreed whole-app plan. Use the existing Forge preview setup, then inspect the result at the actual module location before extending the design. A written plan, generated mockup or successful compilation is not evidence of the rendered app.

Use `forge-app-builder` for builds, validation, deployment and installation, following its validation and release guidance. For fast frontend iteration, ask the user to run `forge tunnel` in their own terminal and confirm it is serving before you inspect. Not every source change requires a new deployment; use the configured development workflow, and redeploy through `forge-app-builder`, with authorization, when manifest or configuration changes require it. Official reference: [Forge tunneling](https://developer.atlassian.com/platform/forge/tunneling/).

Review at meaningful milestones: the first coherent screen and states, completed task flows, and the whole agreed experience. Use the applicable rules and success checks to inspect appearance and exercise interactions, including recovery, keyboard/focus behaviour, relevant themes and narrow layouts. For an empty state, see the actual illustration and use its action. For motion, observe the transition; a static screenshot is insufficient.

For tables and structured lists, inspect the rendered container, header, dividers, spacing, alignment and row actions against the modern table requirements. Confirm relevant sorting, focus, menus and responsive behaviour still work. A rounded wrapper alone does not satisfy the full treatment.

Fix observed failures and apply shared-component corrections consistently. Explain significant refinements with their user benefit and relevant UX principle. Distinguish visual inspection, behaviour checks and code checks; none proves the others. When inspection is unavailable, request specific user verification and keep those checks pending.

Report observed outcomes and unresolved requirements accurately. Before declaring the journey complete, stop the tunnel and verify the deployed app: with authorization, deploy to the confirmed development environment through `forge-app-builder`, then inspect the installed app at its module location.
