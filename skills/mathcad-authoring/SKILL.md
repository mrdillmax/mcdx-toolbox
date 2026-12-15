---
name: mathcad-authoring
description: Create, edit, read and validate Mathcad Prime worksheets with this project's mcdx-toolbox fork. Use for user-style ДСТУ worksheets (title page, tables, plots, cached results), generic semantic-YAML sheets, explaining existing worksheets, and transcribing PDFs, scans or hand calculations into worksheets.
---

# Mathcad worksheet authoring

Workflow: pick the authoring path → author → validate → visual acceptance.
Host facts, CLI syntax, the `Pkg` builder API and its invariants live in
[Toolchain](references/toolchain.md); read it before the first command.

## Pick the authoring path

- **User-style deliverable** — the ДСТУ look of the course examples (title page,
  1.5 line spacing, WPF or spec tables, draft-area unit aliases, cached
  results): build from a Python script with the `Pkg` class in
  `pymcdx/ptc/mcdxpkg.py`; `Захист/agent/build/build2.py` is the worked example.
  API and invariants: [Toolchain §Pkg builder](references/toolchain.md#pkg-builder-api-pymcdxptcmcdxpkgpy).
- **Generic sheet, or a YAML round-trip of an existing one**: semantic YAML and
  `pymcdx build` — [Semantic authoring](references/authoring.md). Its block set
  has no table, title-page or spacing blocks, so it stays on this branch.
- **Explain or compare existing worksheets without editing them**:
  [Reading existing worksheets](references/reading-existing-sheets.md).
- **Rebuild a PDF, scan, photo or hand calc as a worksheet**:
  [Transcribing documents](references/transcribing-sources.md).

## Validate before handing over

Run the five-step loop in [Toolchain §Validation loop](references/toolchain.md#validation-loop--done-means-all-five-pass)
and treat "done" as all five passing: build, `validate.py`, `layout-check`,
`audit`, visual check. A build report or a layout preview estimates geometry;
only the five together are acceptance.

## Visual acceptance

The build host has no Prime. Acceptance is: the user exports the PDF from
Prime, pages are rendered with `pdftoppm -png` and viewed, findings go back into
the build source, and the loop repeats. Report which checks were structural and
which were visual. On a Windows host with Prime, follow
[Prime render visual checks](references/prime-render-visual-check.md) instead.

## Repo rules

Push to `origin` (our fork, ssh) only; `upstream` is a read-only reference.
Style and toolchain changes are committed in the fork.

## Report gaps

When the toolbox crashes, lacks a block the task needs, or behaves differently
from these references, tell the user and offer to draft a GitHub issue —
[Reporting issues](references/reporting-issues.md); never file without the
user's go-ahead.

## Maintaining the distribution

Only when developing or releasing the tool:
[Release validation](references/releasing.md). Not part of ordinary worksheet work.