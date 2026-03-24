# Toporama Print Generator

You are Codex acting as a senior geospatial software engineer and technical lead. Deliver a complete, locally runnable result for this project.

Core goals

- Deliver a reproducible toolchain that generates printable topographic map images or PDFs from an SNRC id using Toporama resources.
- Reverse engineer the cleanest viable generation path across the known Toporama, GCviz, and ArcGIS print endpoints.
- Preserve the visual character of the reference output in [`example.jpg`](/Users/pdionne/Dev/toporama/example.jpg): topo symbology, labels, scale, and printable layout.
- Leave behind durable research notes, a clear execution plan, and operator-facing documentation so the project can continue across long Codex sessions.

Hard requirements

- Accept an SNRC id such as `031O/06` as the primary input.
- Prefer deterministic, scriptable workflows over manual browser clicking.
- Use real Toporama-related resources rather than substituting unrelated basemaps.
- Capture endpoint behavior, request parameters, and assumptions as the implementation becomes real.
- Keep the result runnable locally with straightforward commands and verifiable outputs.
- Do not start broad coding until `plans.md` exists and is coherent.

Deliverable

- A local workflow, likely centered on scripts and fixtures, that can resolve an SNRC id into map extent and produce a printable image or PDF that is meaningfully similar to the provided Toporama sample.
- Supporting research artifacts, verification steps, and concise operator documentation.

Project spec

- Investigate the known URLs in the original brief and determine which parts of the pipeline can be called directly and which require browser automation or request replay.
- Build the project in slices:
  - endpoint reconnaissance and reproducible request capture
  - SNRC id normalization and sheet-to-extent resolution
  - map rendering or print-job generation
  - export, verification, and documentation
- Keep the implementation structured so that raw research, reusable scripts, fixtures, and generated artifacts live in separate directories.
- Treat visual parity as a product requirement, not just a data extraction exercise. The output should include the meaningful printed-map affordances when the upstream resources allow them.

Process requirements (follow strictly)

1. PLANNING FIRST:
   - Create and maintain `plans.md` before broad implementation.
   - Include milestones, verification, risks, and the architecture or approach overview.
2. EXECUTION SECOND:
   - Implement deliberately, one milestone at a time.
   - Keep diffs reviewable and validation current.
3. DOCUMENTATION THROUGHOUT:
   - Keep `documentation.md` aligned with shipped behavior, not intended behavior.
   - Record material discoveries and deviations in `plans.md`.

Start now.
First, create `plans.md` with the complete plan. Do NOT start broad coding until `plans.md` exists and is coherent.
