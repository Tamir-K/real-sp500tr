# AGENTS.md

## README.md is the contract

`README.md` is the single source of truth for this project's behavior, interfaces, and scope.

## Rule: define first, implement second

Every requested change follows two steps, in order:

1. **Define it in `README.md`.** Write the proposed change into `README.md` (behavior, inputs/outputs,
   constraints, examples). Then ask the user to review and approve that definition.
2. **Implement exactly what is defined.** Only after approval, write the code. The implementation must
   match `README.md`; if reality forces a deviation, update `README.md` and get approval again first.

### Notes

- No code changes for a request before its definition is approved.
- Keep `README.md` and the implementation in sync at all times.
- If a request is already fully and unambiguously defined in `README.md`, say so instead of re-asking.
- Pure housekeeping (formatting, typos, dependency bumps) that changes no defined behavior may skip step 1.
