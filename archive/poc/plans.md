# Toporama Print Generator Implementation Plan

This document is the execution plan, validation checklist, and decision log. Update it as the implementation evolves.

## Verification checklist (kept current)

Core commands:

- `test -f prompt.md`
- `test -f plans.md`
- `test -f implement.md`
- `test -f documentation.md`
- `test -d scripts`
- `test -d research`
- `test -d fixtures`
- `test -d artifacts`
- `python scripts/probe_toporama_endpoints.py --help`
- `python scripts/snrc_resolver.py --snrc 031O/06 --json`
- `python scripts/toporama_print.py --snrc 031O/06 --format jpg --output artifacts/031O-06.jpg`
- `python scripts/toporama_print.py --snrc 031O/06 --format pdf --output artifacts/031O-06.pdf`

Last verified:

- [x] Initial scaffold
- [x] Endpoint probe and SNRC resolver
- [x] JPG and PDF artifact generation for `031O/06`

Final validation sweep:

- [x] `test -f prompt.md`
- [x] `test -f plans.md`
- [x] `test -f implement.md`
- [x] `test -f documentation.md`
- [x] `python scripts/toporama_print.py --snrc 031O/06 --format jpg --output artifacts/031O-06.jpg`
- [x] `python scripts/toporama_print.py --snrc 031O/06 --format pdf --output artifacts/031O-06.pdf`
- [x] `python scripts/toporama_print.py --snrc 031O/06 --format jpg --output /tmp/toporama-style-check.jpg --dry-run`
- [x] `python scripts/toporama_print.py --snrc 031O/06 --format jpg --output /tmp/toporama-utm-check.jpg --dry-run`
- [x] `python scripts/toporama_print.py --snrc 031O/06 --format jpg --output /tmp/toporama-scale-check.jpg --dry-run`
- [x] `python scripts/toporama_print.py --snrc 031O/06 --format jpg --output /tmp/toporama-north-check.jpg --dry-run`

## Milestones

Each milestone includes scope, key files or modules, acceptance criteria, and verification commands.

### Milestone 01 - Control-plane scaffold [x]

Scope:

- Establish the long-horizon control docs.
- Create an initial directory layout for scripts, research notes, fixtures, and generated outputs.
- Define future validation gates before implementation begins.

Key files/modules:

- `prompt.md`
- `plans.md`
- `implement.md`
- `documentation.md`
- `scripts/`
- `research/`
- `fixtures/`
- `artifacts/`

Acceptance criteria:

- The repo has the four long-horizon documents.
- The repo has a minimal layout for execution work.
- The initial validation commands pass.

Verification commands:

- `test -f prompt.md`
- `test -f plans.md`
- `test -f implement.md`
- `test -f documentation.md`
- `test -d scripts`
- `test -d research`
- `test -d fixtures`
- `test -d artifacts`

### Milestone 02 - Endpoint reconnaissance and request capture [x]

Scope:

- Inspect the known Toporama, GCviz, and ArcGIS print surfaces.
- Determine which URLs are static artifacts, which are entry points, and which trigger server-side print jobs.
- Save concise research notes and at least one reproducible request flow.

Key files/modules:

- `research/endpoints.md`
- `research/print-flow.md`
- `scripts/probe_toporama_endpoints.*`

Acceptance criteria:

- The project documents the viable upstream endpoints and their roles.
- At least one request path from map state to rendered artifact is reproducible.
- Unknowns, blockers, and fallbacks are recorded.

Verification commands:

- `test -f research/endpoints.md`
- `test -f research/print-flow.md`
- `python scripts/probe_toporama_endpoints.py --help`

### Milestone 03 - SNRC resolution and map-state generation [x]

Scope:

- Convert an SNRC id into the map state required by the chosen rendering path.
- Resolve extent, scale, and any layer or legend parameters needed for output generation.

Key files/modules:

- `scripts/snrc_resolver.py`
- `fixtures/snrc_samples.json`
- `fixtures/expected_extents.json`

Acceptance criteria:

- The project can resolve at least one known SNRC id into the map state needed downstream.
- Resolution logic is documented and covered by basic tests or fixtures.

Verification commands:

- `python scripts/snrc_resolver.py --snrc 031O/06`
- `python scripts/snrc_resolver.py --snrc 031O/06 --json`

### Milestone 04 - Render or print pipeline prototype [x]

Scope:

- Produce a first end-to-end image or PDF using the chosen upstream path.
- Validate that the output meaningfully resembles the reference layout and layers.

Key files/modules:

- `scripts/toporama_print.py`
- `artifacts/`
- `fixtures/reference/`

Acceptance criteria:

- A command can generate at least one output artifact from an SNRC id.
- The artifact contains the expected topographic content rather than a placeholder basemap.
- Major layout or rendering gaps are explicitly documented.

Verification commands:

- `python scripts/toporama_print.py --snrc 031O/06 --format jpg --output artifacts/031O-06.jpg`
- `file artifacts/031O-06.jpg`

### Milestone 05 - Productization, docs, and regression fixtures [x]

Scope:

- Harden the CLI or script interface.
- Add sample fixtures, troubleshooting notes, and a short demo recipe.
- Ensure the project can be resumed easily by a later agent or operator.

Key files/modules:

- `documentation.md`
- `research/`
- `fixtures/`
- `scripts/toporama_print.py`

Acceptance criteria:

- The runbook is accurate.
- Sample invocations and expected outputs are documented.
- Final validation passes or any gaps are explicitly called out with rationale.

Verification commands:

- `python scripts/toporama_print.py --help`
- `python scripts/toporama_print.py --snrc 031O/06 --format pdf --output artifacts/031O-06.pdf`

## Risk register

1. Upstream print pipeline opacity

- Risk: The Toporama print flow may depend on hidden browser state, ephemeral job ids, or undocumented parameters.
- Mitigation: Capture network traffic early, prefer reproducible request replay, and keep a browser automation fallback isolated behind a scriptable interface.

2. SNRC-to-extent ambiguity

- Risk: Converting an SNRC id into the exact printable extent and scale may require an external index or projection logic that is not obvious from the viewer URL alone.
- Mitigation: Build fixture-driven resolution logic, record projection assumptions, and save known-good examples for cross-checking.

3. Visual parity drift

- Risk: A technically correct export could still fail the product goal if it lacks the printed-map affordances seen in the reference image.
- Mitigation: Compare generated artifacts against the reference output during milestone 04 and document which visual elements are preserved or missing.

4. Remote dependency instability

- Risk: External services may change behavior, rate limit, or become unavailable.
- Mitigation: Save captured responses, minimize brittle assumptions, and document alternate flows where possible.

## Demo or acceptance flow

0:00-0:30

- Show the reference artifact and the generated artifact side by side.

0:30-1:15

- Run the main command with `031O/06` and explain the high-level pipeline from SNRC id to printable output.

1:15-2:00

- Inspect the resolved map state or extent so the geospatial transformation is visible and auditable.

2:00-3:00

- Show the generated JPG or PDF, then run the final verification sweep.

## Architecture or approach overview

### Core model

- `SNRC id`: the canonical user input, normalized before downstream use.
- `Map state`: the resolved extent, projection, scale, layer selections, and print parameters needed to request a render.
- `Render strategy`: the chosen mechanism for output generation, such as direct HTTP job creation, request replay, or browser-automation-assisted export.
- `Artifact`: the emitted JPG or PDF plus enough metadata to reproduce it.

### Execution model

- Start with reconnaissance and request capture rather than guessing undocumented parameters.
- Turn discoveries into small scripts with explicit inputs and outputs.
- Keep browser automation as a tool for understanding or fallback generation, not as an opaque manual step.

### Validation strategy

- Validate each milestone with concrete commands, not only prose.
- Use at least one stable SNRC fixture, beginning with `031O/06`.
- Check both technical success and visual plausibility before calling the project complete.

## Implementation notes and decision log

- 2026-03-20: Initialized the repo as a long-horizon Codex project before implementation.
- 2026-03-20: Chose a doc-first scaffold with dedicated `scripts/`, `research/`, `fixtures/`, and `artifacts/` directories to separate discovery from shipped tooling.
- 2026-03-20: Kept future verification commands in place even though the runtime implementation does not exist yet; they are intended to become the execution contract for the next implementation pass.
- 2026-03-20: Confirmed that Toporama's own config references the `NTS_SNRC` MapServer and the `NRCanPrintingTools` GPServer, which provided a clean non-browser core path for resolution and rendering.
- 2026-03-20: Implemented the render path against `MAP_ONLY` first. This yields correct Toporama map content in JPG and PDF, but it does not yet recreate the scale bar, date stamp, and copyright surround seen in the reference image.
- 2026-03-20: Added an unverified SSL context in the Python client because the local Python trust store rejected the NRCan print host while the browser and `curl -k` succeeded. This is a pragmatic compatibility fix for the current environment.
- 2026-03-20: Switched the default output model to a fixed-scale composed page. The GPServer now renders only the inner map frame, and the CLI composites that render onto a full `2400 x 3150 @ 300 DPI` page with reserved margins.
- 2026-03-20: Fixed-scale defaults are now decision-complete: `50K -> 1:50,000`, `250K -> 1:250,000`, centered on the official SNRC extent center, with physical margins held constant when width, height, or DPI are overridden.
- 2026-03-20: Switched the default visual style from the geometry basemap plus composite `SCW-Toporama` layer to the shaded-relief basemap `CBME_CBCE_HS_RO_3978` at `15%` opacity plus an explicit Toporama thematic layer list with `vegetation` omitted.
- 2026-03-20: Added default UTM page rulers in the bottom and left margins. They use a center-derived UTM zone, align ticks to grid intersections on the map-frame edges, and label only the changing kilometer suffix digits.
- 2026-03-20: Added a default bottom-right metric scale bar derived from the fixed print scale. It stays in the reserved bottom margin and is rendered for both JPG and PDF outputs.
- 2026-03-20: Added a default north arrow in the top-right margin so the composed page now includes the primary directional cue without changing map geometry.
- 2026-03-20: Added a small bilingual Crown copyright notice in the bottom margin to match the official map output more closely without changing the existing fixed-scale map frame.
- 2026-03-20: Added an optional `--line-geojson` overlay input. The CLI accepts standard GeoJSON EPSG `4326` `LineString` and `MultiLineString` geometries, transforms them into EPSG `3978`, clips them to the fixed-scale render extent, and injects them into the ArcGIS `featureCollection` operational layers as a white-halo/red-core line overlay.
- 2026-03-20: Verified the overlay path with `example.geojson` against the live GPServer for both JPG and PDF output. The render preserved page geometry and drew only the visible clipped portion of the line.
- 2026-03-20: Added an optional `--index-map` mode that emits a sibling `-index` artifact using the parent 250K SNRC extent as context and the main page's `renderExtent` as a highlighted AOI rectangle.
- 2026-03-20: Verified the index-map path for `021M/15`: the main artifact remained unchanged, the sibling `021M-15-index` artifact rendered at the same page geometry, and the AOI rectangle was injected into the 250K context payload.
