# AGENTS.md

This file defines project guardrails for all agents working in this repo.

## Mission
Build a production-grade system for evaluating creator stock recommendations with strong correctness, clarity, and maintainability. No placeholder or "AI slop" code.

## Non-negotiables (Stop the line)
- Never add code without locked requirements and a clear plan.
- No fake data, mock logic, or placeholder "TODO" features in production paths.
- No silent failures; always log or surface errors with context.
- No unused files, dead code, or half-finished features.
- No magic numbers without named constants.
- No ambiguous naming; prefer explicit, boring names.
- Keep changes small and reviewable.

## Coding Standards
- Prefer readability over cleverness.
- Keep functions short and single-purpose.
- Validate inputs early; return structured errors.
- Use deterministic behavior; avoid hidden global state.
- Use type hints where possible; keep modules cohesive.

## Testing and Verification
- Add tests for new logic unless explicitly waived by the user.
- For data transforms, include at least one fixture and expected output.
- If tests are skipped, state why and what the risk is.

## Performance and Cost Discipline
- Optimize only after measuring.
- Cache expensive calls; minimize API usage.
- Add rate limiting where external APIs are used.

## Security and Compliance
- Never store secrets in code or config files.
- Treat all external inputs as untrusted.
- Log only non-sensitive data.

## Documentation and "Learning" Protocol
- Maintain a living knowledge log at `PROJECT_MEMORY.md`.
- After each milestone or major decision, append:
  - Date
  - Decision
  - Rationale
  - Risks / follow-ups
- If a decision changes, record the update and the reason.

## Review Discipline
Before merging or handing off:
- Re-read diffs for dead code and confusing naming.
- Confirm logs and errors are meaningful.
- Ensure docs reflect current behavior.

## Escalation
If requirements are unclear or conflicting, pause and ask for clarification.
If a choice has significant tradeoffs, present options and seek approval.
