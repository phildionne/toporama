Now implement the project end to end.

Non-negotiable constraints

- Do not stop after a milestone to ask for confirmation when the scope is already clear.
- Treat `plans.md` as authoritative and keep moving until the full Toporama print workflow is implemented, validated, or explicitly blocked by documented upstream constraints.

Execution rules (follow strictly)

- Re-read `prompt.md`, `plans.md`, `implement.md`, and `documentation.md` before resuming after any interruption or compaction.
- Work from `plans.md`, not from memory. If reality differs from the plan, update the plan before or alongside the code.
- Favor scriptable, deterministic workflows over manual browser interaction. If browser automation is required, hide it behind a reproducible script interface.
- After every milestone:
  - run the milestone verification commands
  - fix failures immediately
  - add or update fixtures or tests for the milestone's core behavior
  - update `plans.md` and `documentation.md` to match reality
- When reverse engineering external endpoints:
  - record the discovered request shape, assumptions, and failure cases in `research/`
  - preserve one known-good example that can be replayed locally
- If a bug is discovered:
  - write a failing test or fixture first when practical
  - fix the bug
  - confirm the test or fixture passes
  - record the decision or fix note in `plans.md`

Completion criteria

- All milestones that matter for the deliverable are complete or explicitly descoped with rationale.
- The validation checklist in `plans.md` passes, or any remaining failures are narrow, documented external blockers.
- `documentation.md` is accurate for the current repo state.
- The project can take an SNRC id and produce a printable Toporama-style artifact through a documented local command.
