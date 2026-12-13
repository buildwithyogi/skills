---
name: to-spec
description: Turn the current conversation into a spec and publish it to the project issue tracker — no interview, just synthesis of what you've already discussed.
---

This skill takes the current conversation context and codebase understanding and produces a spec. Do NOT interview the user — just synthesize what you already know.

The issue tracker and triage label vocabulary should be defined in your project's `docs/agents/` (e.g. `docs/agents/issue-tracker.md` and a triage-labels doc). If they are missing, ask the user to point you at them before publishing.

## Process

1. Explore the repo to understand the current state of the codebase, if you haven't already. Use the project's domain glossary vocabulary throughout the spec, and respect any ADRs in the area you're touching.

2. Sketch out the seams at which you're going to test the feature. Existing seams should be preferred to new ones. Use the highest seam possible. If new seams are needed, propose them at the highest point you can. The fewer seams across the codebase, the better - the ideal number is one.

Check with the user that these seams match their expectations.

3. Write the spec using the template below, then publish it to the project issue tracker. Apply the `ready-for-agent` triage label - no need for additional triage.

<spec-template>

## Problem Statement

The problem that the user is facing, from the user's perspective. 2–4 sentences.

## Solution

The solution to the problem, from the user's perspective. 2–4 sentences.

## Flow

Optional. One Mermaid diagram of the system behaviour, only when it has a branch, a state change or more than one actor. Omit it for a linear flow. In a flowchart, quote every node label.

## User Stories

A numbered list of user stories, one line each, in the format:

1. <actor>: <goal> — <why>

<user-story-example>
1. Mobile bank customer: sees the balance of each account — to decide what to spend
</user-story-example>

Cover every distinct actor goal, once each. A story states the goal; the acceptance criteria state the behaviour.

## Implementation Decisions

One bullet per decision, only for decisions that were made. Keep each short; use sub-bullets for the full detail of a contract, schema or interface. Topics can be:

- The modules that will be built/modified
- The interfaces of those modules that will be modified
- Technical clarifications from the developer
- Architectural decisions
- Schema changes
- API contracts
- Specific interactions

Do NOT include specific file paths or code snippets. They may end up being outdated very quickly.

Exception: if a prototype produced a snippet that encodes a decision more precisely than prose can (state machine, reducer, schema, type shape), inline it within the relevant decision and note briefly that it came from a prototype. Trim to the decision-rich parts — not a working demo, just the important bits.

## Testing Decisions

One bullet per testing decision that was made. Include:

- Which modules will be tested
- Prior art for the tests (i.e. similar types of tests in the codebase)

## References & Prior Art

Include only if external research (or another lookup) informed this spec; otherwise omit the section.

- The external sources behind the Implementation Decisions — each a URL with the version or date it applies to, and the decision it supports.
- Prior art from other projects, with the trade-off it shows.

URLs belong here, unlike file paths: they cite evidence rather than describe code that will move.

## Out of Scope

A bullet list of the things that are out of scope for this spec.

## Further Notes

Any further notes about the feature. Omit this section when there are none.

</spec-template>
