# Forge app design rules

Apply these standards while planning, implementing and reviewing the app. All screens need appropriate states and feedback. Apply other categories wherever their features occur. Follow the selected framework's supported capabilities; raise a genuine limitation rather than silently omitting a requirement.

Contents: [Structure](#1-structure-and-navigation) · [Visual system](#2-layout-and-visual-system) · [Controls](#3-actions-and-controls) · [Language](#4-language-and-guidance) · [Forms](#5-forms-and-multi-step-tasks) · [States](#6-states-and-feedback) · [Data](#7-data-visualisation) · [Motion](#8-motion-and-micro-interactions).

Accessibility applies throughout: meaningful structure, readable contrast, keyboard operation, visible focus and perceivable feedback. Preserve the chosen component system's accessible behaviour when composing or styling it.

## 1. Structure and navigation

**Give each task a clear home.** Other surfaces may link to it or provide a useful summary. Two modules on the same host page should have distinct jobs; avoid repeating the same workspace, action set, metrics or notices. Name and link external data sources where this helps users understand ownership.

**Respect the host.** Do not rebuild navigation or headings already supplied by the product. Compact panels and macros need a focused view. Full pages may need app navigation, organised around meaningful user destinations. Keep settings together; make the most-used task easy to reach. Do not assign a page to every action or invent destinations to fill a sidebar.

**Use the right separation.** Filters distinguish subsets of the same records; tabs separate related content not needed together; a segmented control switches views of the same content. Avoid nested tab systems or navigation repeated in both tabs and a sidebar. Keep shared controls above the content they affect.

**Preserve context.** Use quick detail beside its parent when useful, and a full detail page for substantial content. Provide a clear return path, preserve the user's list position and filters, and keep view/edit sections recognisably related. App-owned history should complement supported host activity surfaces rather than duplicate them; editable records are not merely history.

**Disclose secondary detail.** Keep the main task, required instructions and urgent issues visible. Put occasional actions in a menu, optional detail in a clearly labelled disclosure, and technical detail behind an explicit request. Expand only real content; do not add empty chevrons. Hide irrelevant controls, but explain temporary restrictions when that helps someone proceed. Preserve meaningful zero values and distinctions such as unknown, unavailable and not yet assessed.

## 2. Layout and visual system

**Use one system.** Keep equivalent controls, typography, spacing, radius and elevation consistent across screens, roles and states. Use semantic tokens for Atlassian styling and the agreed theme system for branded Custom UI. Preserve supplied component styling and states. A shared-component change applies wherever it is used.

**Compose before decorating.** Give the main task a clear emphasis. Use smaller gaps within related groups and larger gaps between sections. Align headings with their content's leading edge; group headings in a checklist align with the leading controls. Use a consistent vertical alignment for row controls and text, and align multiline controls to the first line.

**Choose surfaces deliberately.** Dashboards and card collections may need contrasting page and section surfaces; forms often need only spacing and headings. Box peer sections when boundaries help recognition. Avoid boxes inside boxes, oversized empty containers and decorative outlines. Use subtle borders and consistent radius; reserve elevation for floating content. Keep generous padding around bordered content, without shrinking narrow surfaces unnecessarily.

**Keep type purposeful.** Establish heading, body and supporting-text roles with a logical heading hierarchy. Use headings for sections, not merely larger text. Keep group headings consistent, secondary text readable and paragraphs comfortably constrained. Use semantic links and themed code treatments. Match the visual scale of inline text, chips and controls without overriding supported component typography.

### Modern tables and structured lists

Use the modern treatment below for tables and structured lists. Selecting a standard table component does not, by itself, satisfy this requirement. Tables serve column comparison; simpler lists serve sequential work. Choose by the task and required behaviour, not a fixed row-count cutoff.

- **One rounded outer container:** use `radius.xlarge` for Atlassian styling through supported APIs, with one restrained border and no nested frames. Separately branded Custom UI uses the corresponding radius from its agreed system.
- **A subtly differentiated header:** use a light, sunken header surface in light mode and the corresponding semantic surface in dark mode. Keep headings aligned with their columns and sorting indicators quiet.
- **Soft row dividers and comfortable spacing:** keep row heights and cell padding consistent, vertically centre single-line content and leave generous separation between values and controls. For Atlassian styling, use `space.200` between column content where the surface permits; reflow or scroll appropriately rather than crush the content.
- **Shared column alignment:** align headers, rows and expanded detail. Right-align comparable numbers with consistent precision and units. Give dates and metadata labelled positions; size action columns for their controls. Independent spacing in each row must not produce ragged columns.
- **Quiet, consistent row actions:** use neutral or subtle controls with consistent size and placement. Keep labels readable and untruncated; give occasional actions a menu. Do not add an action to a read-only row merely to fill the column.

Verify token names and styling support for the installed framework. Preserve table semantics, keyboard access, focus, sorting and pagination where required. Use the implementation guidance in [SKILL.md](SKILL.md#ui-kit) to resolve a component gap. Do not silently deliver an unstyled default table or treat a rounded wrapper as completion while the header, rows and controls retain the old treatment.

### Responsive layout and consistency

**Fit the actual surface.** Let short independent fields share a row when useful; keep dependent or long inputs together vertically. Constrain wide forms. Narrow panels stack and preserve essential information instead of squeezing a full-page layout into them. Keep repeated rows compact where practical; truncate secondary text first, provide full text access, and allow reflow or detail access when essential content would otherwise be lost. Never truncate action labels. Use appropriate scrolling for genuine wide data.

**Make peers consistent.** Cards share content order, padding and visual treatment. Give clickable content clear targets; avoid nested competing click areas. Show only information needed to recognise or act on the item. Use avatars when they aid recognition, not as decoration. In card strips, make overflow discoverable and provide accessible navigation and a way to see the full collection.

**Keep meaning stable.** Use one consistent colour treatment for each status or series across the app. Distinguish statuses with labels and other cues, not colour alone. Reserve semantic colours for their meaning and categorical colours for distinctions between peers. Use status lozenges for states and tags for metadata; keep them concise and avoid clusters competing with item names. Differences in tint or outline should signify selection, attention or another real distinction.

**Verify themes and stability.** Check text, icons, chart marks and illustrations against their backgrounds in every supported theme. Keep comparable layouts stable across loading, populated and edited states. Do not hard-code a light palette or add layout shifts as feedback.

## 3. Actions and controls

**Make priority clear.** Give each task area an identifiable primary action when one exists. Keep frequent supporting actions visible and occasional actions in a consistent menu. Equivalent controls may have equal weight; avoid arbitrary button quotas. Place actions near what they affect. Use consistent quiet controls for repeated rows, without inventing an action for an otherwise read-only row.

**Use familiar controls.** Use a value selector for choosing a value, an action menu for commands, a toggle for an on/off setting, and appropriately labelled choices for modes. Known people or records should be selectable from actual options rather than requiring memorised names. Long option lists need search when it aids selection. Keep option grouping and ordering meaningful.

**Keep component states intact.** Use the selected component's hover, pressed, selected, disabled and focus treatments. Keep sizes consistent within an area; compact controls suit dense toolbars, not unreadable labels. Icon-only controls remain comfortably operable and do not stretch like text buttons. A menu trigger stays visibly active while its menu is open.

**Give overlays predictable behaviour.** Menus float without moving underlying content, support keyboard navigation and Escape, and return focus appropriately. Avoid competing open menus. Dialogs and task panels have a title and clear dismissal. Protect unsaved work on dismissal or navigation; do not apply automatic outside-click dismissal that silently discards input. Position task actions consistently, with a clear separation from the body; focused dialog actions normally sit at the trailing edge.

**Use icons for recognition.** Use a consistent supported icon family and verify actual icon names. Prefer a text label when meaning is not obvious. Icon-only controls need an accessible name and an explanatory tooltip where useful. Decorative icons beside labels should not be announced twice. No emoji controls, invented product marks or check marks used as decoration. A logo does not replace an empty-state illustration.

**Keep filtering coherent.** Put frequent filters near their content and group additional filters in a popover or other suitable surface. Show that filters are active and make resetting them easy. Shortcuts into a filtered list use the same filter state and controls. Test selectors inside popovers for clipping and dismissal. Avoid a redundant Apply step when results already update immediately.

**Make list work direct.** For simple item-by-item entry, keep a persistent add control where new items appear. It opens the input or picker directly; Enter adds and retains focus for another item, while Escape safely exits. Adding a whole section is a distinct action above the sections. Preserve user-defined ordering and provide a keyboard alternative to drag reordering. Use consistent pagination and truthful range/count labels when paging is needed.

**Match controls to the task.** Open an item through a clear link or action; expand only when actual supporting detail exists. Make status editable only when the workflow and permission allow it. For timers or similar live controls, keep frequent paired actions beside the changing value; confirm save/stop behaviour from the brief rather than assuming it.

**Protect consequential actions.** Name the action and affected object before irreversible or bulk changes. Use danger styling for the final destructive confirmation. A reversible single-item change may use immediate action plus a working undo. Do not present inert controls as available features.

## 4. Language and guidance

**Use the user's vocabulary.** Name destinations, records and actions by what people understand and accomplish. Keep one term per concept across screens, charts and notifications. Use the host product's current terminology without changing stored data merely to rename a display label.

**Make labels specific.** Use sentence case, concise action verbs and descriptive links. Name the outcome of the final action, such as “Import” or “Save”; intermediate steps must not imply an earlier commitment. A title appears once, with a short purpose line only where it adds useful context.

**Put instructions beside the task.** For technical input, uploads or queries, explain what is needed, where to obtain it and provide an example or template when useful. Explain how setup answers will be used. Placeholders and tooltips never carry the only label or required instruction. Keep essential consequences visible; disclose supplementary detail.

**Keep copy concise and human.** Use active voice, familiar words and consistent locale conventions. Use past tense for completed actions, avoid unnecessary abbreviations and decorative punctuation, and format numbers and dates consistently. Counts and labels must agree wherever they describe the same data.

**Separate product content from implementation.** Keep raw IDs, JSON, debug output and build details out of ordinary tasks. Provide technical details for support when useful. Clearly identify sample data when needed to avoid misleading the user, without filling the interface with developer notes. Describe suggestions and prefilled values with their source and evidence; do not imply unsupported certainty.

## 5. Forms and multi-step tasks

**Ask only for needed information.** Reuse known context and sensible defaults while preserving control over consequential values. Order parent choices before their dependent fields. Mark required and optional inputs consistently; do not repeat a required notice beside every field. Labels remain visible, except a clearly contextual single-field inline entry still needs an accessible name.

**Match fields to answers.** Use selectors for known values, separate labelled start/end fields for ranges and appropriately sized text inputs. Present related read-only details as text rather than disabled fields. In assessments, keep each question's heading, explanation and options together, align option descriptions with their labels and show evidence fields only when needed. Show required repeated inputs together when that helps people understand the full task.

**Validate helpfully.** Do not show errors on untouched fields. Validate at a useful point, such as blur or submission, and explain the correction beside the field. Let a single-page form explain missing input on submission rather than silently disabling its action. A gated Next step must explain what remains. Preserve input through recoverable failures and back navigation.

**Make editing coherent.** Creation, viewing and editing use recognisably related sections. Support inline editing when it serves the task, make saved/saving/failed state clear, and protect unsaved work. Keep one focus treatment per field. Supplementary writing controls must not obscure input. Where answers produce a result, update a truthful preview without implying it has already been committed.

**Make uploads complete.** Provide file selection, accepted formats and any required template. Handle idle, upload progress, success and failure; add drag-over behaviour when drag-and-drop is supported. An uploaded file becomes a recognisable item with its name, relevant size and supported replace/remove actions, not a permanently empty drop zone.

**Use steps for real dependencies.** A wizard suits dependent stages or a repeated review task. Choose a full page for substantial content and an adequately sized panel or dialog for a focused flow. Keep the title, progress and way out visible. Group a long process into meaningful phases; progress must reflect actual branching and work remaining rather than an invented fixed total.

**Keep movement and commitment clear.** Provide Back after the first step and name the final commit action. Do not perform consequential work early unless clearly explained. Preserve answers; offer resumable progress where supported. Optional steps have a clear Skip. For repeated review, start at the selected item, identify the next one and move focus appropriately. Show the review summary where it helps the decision rather than repeating it on every step.

**Support informed decisions.** For suggested judgements, show useful evidence, let the user accept or change the answer, and request reasons only when required by the agreed workflow. Keep decision labels short and explain consequences nearby. Setup-specific and completion feedback follow category 6.

## 6. States and feedback

Design states alongside the populated screen. Each state should explain what is happening and provide the next useful action. Distinguish missing content from loading, filtering, configuration, permissions and failure.

### 6.1 Choose the state by its cause

| Situation | Required treatment |
|---|---|
| First use, no content yet | Illustration, clear title, short explanation and a primary action that starts the task. |
| Setup required, user can configure | Illustration, what setup enables and a primary setup action. |
| Setup required, user cannot configure | Explain who can complete setup. Provide a request or contact action only if it actually works. |
| No search or filter results | Explain that nothing matches. Keep the search/filter controls available and offer a relevant way to adjust or clear them. |
| Nothing left to do | Calm confirmation that the work is complete. No warning styling or unnecessary action. |
| First load | A loading treatment appropriate to the expected content and available surface. |
| Refreshing existing content | Keep the content visible and show progress near the affected area. |
| Partial failure | Keep successful content visible. Identify the failed portion and provide recovery. |
| Missing permission | Explain the restriction and how to obtain access, where possible. |
| Failed load or action | Explain the failure and provide a useful recovery route. Never present it as an empty state. |

Do not display a first-use state until loading has confirmed that the relevant content is absent.

### 6.2 Make first-use empty states feel complete

A first-use empty state contains:

- **An illustration** related to the app’s subject.
- **A sentence-case title** that names what is missing or what the user can start.
- **One or two short sentences** explaining the value and next step.
- **One primary action** with a specific verb, such as “Add a project” or “Connect a calendar.”

The action must start the relevant task directly. Avoid an intermediate welcome screen or a competing duplicate primary action in the page header.

Replace an otherwise empty table with this state rather than leaving a large grid of headers and “No data.” Keep surrounding navigation and controls that remain useful.

Use a consistent composition across the app, sized to the actual module. A narrow sidebar needs a compact treatment; a full page can give the illustration and message more space.

### 6.3 Create and display the illustration

Create an original, simple illustration during implementation. **A supplied SVG is not required, and “no asset yet” is not a reason to omit it.**

For Atlassian-styled apps, follow ADS illustration guidance: a clear subject, restrained detail, simple shapes and a coherent palette. For separately branded Custom UI, follow the agreed visual direction.

The illustration must:

- Relate to the empty content or the task the user is about to begin.
- Support the message without containing essential instructions or text.
- Remain secondary to the title and action.
- Look intentional in every supported theme and at the available size.
- Render through a mechanism supported by the chosen framework.

Use an available illustration-generation tool or create a suitable vector asset. Save the finished asset with the app and verify that it loads in the actual Forge surface. A placeholder, broken image, emoji or product logo does not fulfil this requirement.

Reuse an illustration within the app when its meaning still fits. Create a different one when the subject changes materially; there is no arbitrary one-illustration-per-app limit.

Do not require illustrations for search results, routine errors or every empty subsection. These states should remain quick to understand.

When the heading already conveys the illustration’s meaning, treat the image as decorative for assistive technology. Otherwise provide a concise text alternative.

### 6.4 Show loading without disrupting the task

For a substantial first load, use a skeleton resembling the expected layout where supported. Reserve space so the page does not jump when content arrives.

Use one loading treatment per operation. Do not show a skeleton and spinner for the same request. Independent operations may indicate progress in their own locations.

For an action such as submitting a dialog, show progress on or beside its initiating control and prevent accidental duplicate submission. Preserve entered information.

Use determinate progress only when progress can genuinely be measured. Never invent percentages or delay available content to finish an animation.

Apply the motion category to loading transitions and reduced-motion behaviour.

### 6.5 Make errors recoverable and feedback meaningful

Explain what happened, why when known, and what the user can do next. Do not invent a cause or blame the user.

- Place field errors beside their inputs; preserve the entered values.
- Place section failures beside the affected content.
- Keep urgent messages visible without requiring expansion.
- Keep critical failures available until resolved or deliberately dismissed.
- Provide retry, correction, access guidance or another realistic next step.

Confirm successful actions where the user’s attention already is. Use a brief inline confirmation or supported notification when the changed content alone does not make the outcome clear.

Do not show success notifications simply because a page loaded. Use success icons and colours to communicate an actual result, not decorate headings.

Match message prominence to impact. Ordinary counts and summaries should not look like warnings. Keep essential instructions visible; disclose supplementary detail when needed.

### 6.6 Keep setup contextual and temporary

Show setup within the app’s surface where practical. Explain why each required input is needed, distinguish optional steps and allow optional work to be skipped.

For multi-step setup, show real progress and preserve completed work. Returning users and other administrators should see the current configuration state.

Once setup is complete, remove setup prompts and reveal the useful app. Keep ongoing configuration in settings. Do not interrupt tasks with unrelated promotion, repeated welcome messages or unnecessary completion pages.

### 6.7 Verify the rendered states

In the working app, check that:

- First use displays the actual illustration, title, explanation and working primary action.
- Loading does not briefly show an incorrect empty state.
- Search, setup, permission and failure states remain distinguishable.
- Failed operations preserve useful content and offer working recovery.
- Feedback is perceivable without relying only on colour, and status changes are accessible to assistive technology.
- Relevant themes, narrow surfaces and reduced-motion settings work.

A successful build does not prove these checks passed.

## 7. Data visualisation

**Answer a specific question.** Use bars for category comparison, lines for change over time, stacked bars for composition and pies or donuts for a small set of parts of a meaningful whole. Use a labelled number for a single measure. Prefer horizontal bars for long labels. Do not add charts or change chart types merely to fill space.

**Make numbers interpretable.** Name what is counted, its unit, period and relevant denominator. Keep terminology, precision and category order consistent with the rest of the app. Bar lengths normally start at zero; do not distort scales or smooth a line into a trend the data does not support. Distinguish zero, missing and failed data. A measured zero can be meaningful; absence of observations needs an empty state.

**Build a readable dashboard.** Put the most useful measures first, then explanatory charts and relevant detail. Avoid repeated totals and a wall of equally prominent metrics. Chart groups share alignment and appropriate dimensions; round charts of the same kind share scale. A chart inside a section does not need another enclosing card.

**Use colour consistently.** Default to one series colour; introduce distinct categorical colours only when needed. Use neutral marks to support a highlighted comparison. Keep series colours and legend order stable across charts. Separate adjacent marks clearly, check contrast against tracks and backgrounds, and provide labels plus a textual or tabular route to the data.

**Keep labels and marks coherent.** Prefer direct labels where readable. Otherwise use a compact legend with a swatch, label and associated values, consistently positioned. Keep comparable bars and progress tracks aligned and consistently shaped; rounded ends must not obscure differences. A remaining track must represent a real denominator, not invented missing data.

**Make interaction honest.** Only interactive marks suggest clickability. Tooltips add detail rather than hiding essential information; provide keyboard access or an equivalent route. Click-through opens the corresponding records or detail and preserves context. Timelines need readable dates, a meaningful scale and a clear treatment for undated items; provide a useful supported alternative when needed.

**Handle states and transitions.** Apply category 6 to each chart and category 8 to entrances and data updates. Progress indicators must show real work, with a count or scale when known. Keep useful chart content available during refresh and identify partial failures.

## 8. Motion and micro-interactions

**Consider motion throughout.** Use restrained motion to orient, acknowledge input, explain change and add polish to positive completion moments. Frequent interactions stay quiet and quick; an occasional expressive moment must not interrupt the task. Avoid competing animations and continuous decorative movement.

**Use the chosen motion system.** For Atlassian styling, consult current [ADS motion guidance](https://atlassian.design/foundations/motion/) for supported tokens and component behaviour. For branded Custom UI, use a coherent motion system appropriate to the brand. UI Kit uses exposed component capabilities; do not assume arbitrary CSS or web motion packages work natively. Check limitations early through the skill's implementation guidance rather than silently omitting required motion.

**Give changes a clear origin.** Menus open from their triggers; panels enter and leave consistently; expansion relates to its parent. Keep exits brisk. A control's hover, press, selection and completion feedback should feel immediate and belong to that control. Do not animate a component twice when it already supplies a transition.

**Animate charts on first appearance.** Bars grow from their baseline, arcs sweep and lines draw or fade in where supported. Keep axes, labels and values readable. Play the entrance once; hover, resize and ordinary rerenders must not restart it. Meaningful data changes transition to new values instead of replaying the entrance. With reduced motion, show the final state immediately. If the selected implementation cannot provide this, resolve the limitation with the builder before calling the requirement complete.

**Keep animation fast and usable.** Choose duration and easing from the agreed system according to size and frequency, not arbitrary effects per component. Prefer efficient transform and opacity transitions. Avoid layout jumps and broad motion that distracts from reading. Never delay an available result, necessary focus, error or announcement until an animation finishes.

**Respect reduced motion.** Remove non-essential movement when requested and keep every task usable with motion off. Verify actual entrances, updates, dismissal and completion in the running app; static screenshots do not establish motion behaviour.

Sources for implementation: [ADS components](https://atlassian.design/components/), [illustrations](https://atlassian.design/foundations/illustrations/), and [UI Kit components](https://developer.atlassian.com/platform/forge/ui-kit/components/). Check current APIs rather than inferring support from a visual example.
