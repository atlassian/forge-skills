# Forge App Design Skill

Designs and reviews a coherent Atlassian Forge app experience from an agreed brief. It applies UX principles and audit-derived design rules to connected screens, UI Kit or Custom UI implementation, and the rendered app.

Use this skill once the users, tasks, module and rendering approach are understood, typically alongside `forge-app-builder`. It plans the whole experience first, then implements and inspects it screen by screen at the actual module location.

## What This Skill Provides

- **Whole-app planning**: Maps each task to its entry point, screen, information, actions and outcome, including first use, loading, failure, recovery and permission states.
- **UX principles with rationale**: Applies relevant [Laws of UX](https://lawsofux.com/) to grouping, hierarchy, control placement, density, feedback and recovery, and explains significant decisions to the builder.
- **Visual direction**: Uses [ADS DESIGN.md](https://atlassian.design/DESIGN.md), ADS foundations and component docs for Atlassian-styled apps, or an agreed brand system for Custom UI.
- **Design rules** (`design-rules.md`): Concrete standards for structure and navigation, layout, actions and controls, language, forms, states and feedback, data visualisation, and motion.
- **UI Kit and Custom UI guidance**: A decision map for supported `@forge/react` components and compositions, plus Custom UI component-system guidance.
- **Rendered inspection**: Reviews the running app at meaningful milestones rather than treating a plan, mockup or successful build as evidence.

## Example Prompts

- `Design the screens for this Forge issue panel before we build it.`
- `Review my Forge app's UI against the design rules.`
- `Plan the empty, loading and error states for this Confluence macro.`
- `Make this UI Kit table look like a modern ADS table.`
- `Should these six actions all be visible in this panel?`

## Further Reading

- [Forge UI Kit](https://developer.atlassian.com/platform/forge/ui-kit/)
- [Extend UI with custom options](https://developer.atlassian.com/platform/forge/extend-ui-with-custom-options/)
- [Atlassian Design System foundations](https://atlassian.design/foundations/)
- [Laws of UX](https://lawsofux.com/)
