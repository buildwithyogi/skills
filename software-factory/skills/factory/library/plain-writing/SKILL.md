---
name: plain-writing
description: STE-style writing (after ASD-STE100) and Mermaid diagram rules for factory text that a human reviews. Apply only to the files your prompt names.
---

Write for a human reviewer who reads fast. Apply these rules only to the text your agent file
names. Files that only agents read keep their current format.

## Sentences (STE-style)
- One topic per sentence. One instruction per sentence.
- Target ≤ 20 words for a procedure step, ≤ 25 words for a description.
- Use the active voice: "The API returns 404", not "404 is returned".
- Use simple, common words. Use one term for one thing. Use the `CONTEXT.md` vocabulary.
- Use numbers, not vague words: "in 2 s", not "quickly".
- **Precision beats the word limit.** Never drop a precondition, a value or a repro to fit it.

## No fluff
- No preamble, no restating the task, no praise, no hedging.
- Bullets, not paragraphs. Do not repeat a fact in two sections.
- Exception: an acceptance criterion stands alone. It keeps its values and conditions, also when
  another section states them.
- Short is not the goal. Never drop a decision, a constraint or a scope limit that a builder needs.
- Omit an optional section that has no content. Write "none" in a required one.
- Do not use: robust, seamless, comprehensive, leverage, utilize, various, in order to.

## Do not change
- A required first line (`VERDICT: …`, `APPROVE`, `ESCALATE`, `<!-- factory:… -->`). Put nothing before it.
- Machine tokens: `[blocker]`, `[nit]`, `[suspect]`, `AC<n>`, `D<n>`, `T<n>`, `UI:`, `Screens:`, headings the template requires.
- Format lines the template defines, code, paths, commands, anything in backticks, quoted UI copy.

## Diagrams (Mermaid)
- Add one only when there is a branch, a state change, or more than one actor. A linear flow stays a numbered list.
- Use `flowchart`, `sequenceDiagram` or `stateDiagram-v2`. Use 15 nodes or fewer.
- In a `flowchart`, quote every node label: `A["User clicks Save"]`. In other types, do not add
  quotes; they show as text. Use ASCII ids. Never use `end` as an id. No styles.
- A diagram shows only what the text states. It never replaces an acceptance criterion. When
  they differ, the text wins.

## Example
Before: "This comprehensive change seamlessly ensures that users are able to reset their
passwords in a robust way, leveraging the existing email service."

After:
- A user can reset the password from the login page.
- The app sends the reset link with the existing email service.
