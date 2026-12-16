# Fork toolchain: host, CLI, style builder, validation loop

This fork (`mrdillmax/mcdx-toolbox`) adds `pymcdx/ptc/mcdxpkg.py` — the user's
ДСТУ-style worksheet builder — on top of upstream `pymcdx`. Read this file
before running any command or writing a build script.

## Host and invocation

- Build host is Linux **without Mathcad**. Prime 12.0.1.0 runs on the user's
  Windows machine (Z:\ drive); visual acceptance happens through their PDF
  export (see [Visual acceptance](#visual-acceptance)).
- Python deps live in `Захист/agent/.venv-mcdx` (`lxml pydantic pyyaml pillow
  pypdfium2`). No MCP server, no network at runtime.
- Run the CLI from `Захист/agent/` with the venv interpreter and the fork on
  `PYTHONPATH`:

  ```bash
  PYTHONPATH=mcdx-toolbox .venv-mcdx/bin/python mcdx-toolbox/pymcdx/worksheet_cli.py CMD FILE
  ```

- Git: push to `origin` (our fork, ssh) only; `upstream` (`scodge-24`) is a
  read-only reference. Commit style changes in the fork, never upstream.

## CLI commands

| command | purpose | on this host |
|---|---|---|
| `inspect FILE --outline/--formatting/--full` | semantic outline / stored boxes of an existing sheet | works |
| `extract FILE` | dump specific regions' XML | works |
| `audit FILE` | XSD census; `ml:percent`/`ml:polar` report NOT-IN-SCHEMA but are valid in 19/14 corpus files — ignore those two | works |
| `layout-check FILE [--json] [--strict]` | overlaps, overflow, page geometry; `out-of-bounds`/`horizontal-overflow` on draft-area regions are expected — every other finding is a real bug | works |
| `layout-preview FILE --preview s.svg` | geometry estimate, not a render | works |
| `generate SRC.py FILE` | Python-subset source → .mcdx | works |
| `build IN.yaml FILE --report r.json --preview s.svg` | semantic YAML → .mcdx | works |
| `import-yaml FILE -o out.yaml` | sheet → editable YAML (lossy for exotic regions) | works |
| `figure` | prepare/inspect an image for placement | works |
| `render`, `render-diff` | real Prime render + diff | **needs Windows + Prime; unavailable here** |

## Authoring path — pick one

- **User-style deliverable** (ДСТУ look: title page, 1.5 spacing, WPF or
  spec-tables, draft-area unit aliases, cached results): build with the
  `pymcdx.ptc.mcdxpkg` `Pkg` class from a Python script. `Захист/agent/build/build2.py`
  is the worked example. The YAML path has no table, title-page or
  spacing blocks — it cannot produce this look.
- **Generic sheet or YAML round-trip**: semantic YAML + `pymcdx build`
  ([authoring](authoring.md)).
- **Explaining or comparing existing sheets**: [reading](reading-existing-sheets.md).
- **Rebuilding a PDF/scan/hand calc**: [transcribing](transcribing-sources.md).

## Pkg builder API (`pymcdx/ptc/mcdxpkg.py`)

Module helpers (return `ml:` markup strings): `vid`, `uid`, `real`, `scale`,
`mult`, `plus`, `minus`, `div`, `neg`, `pow`, `parens`, `absval`, `fn`,
`unitexpr`, `matrix`, `real_matrix`; constants `SECTION_ATTRS`, `SUPERSPACE`,
`RESULT_FORMAT`, `RESULT_FORMAT_GENERAL`, `MATRIX_FORMAT`; `para(align, size,
bold, text, indent, sup, margin, ti)`; `xaml_document(paras)`;
`auto_h(math_xml)` = 44u + 16u per `<ml:div>` + 24u per inline matrix.

`Pkg` methods (each advances the cursor; each is page-guarded):

| method | emits |
|---|---|
| `add_text(paras, width=680, height=None, left=0, indent=None)` | flowing text region (XAML paragraphs) |
| `add_formula_line(math_xml, width=600, height=44, left=0)` | one display formula on its own line |
| `add_formula_row(math_list, ncol=3, height=44)` | side-by-side definition grid (input data) |
| `add_caret_block(paras, items, height=None, width=680)` | multi-paragraph text with caret-anchored formulas |
| `page_break(offset=18.9, page_h=971.5)` | advance to next page top (relative to current) |
| `add_flow(paras)` | mixed prose + tab-separated TABLE rows → WPF tables (`add_wptable`) |
| `add_wptable(rows, col_widths=None, align='Center', row_h=None, ...)` | Word-like bordered table in one text region |
| `add_matrix(rows, cols, cells, name=None, ...)` | standalone matrix/vector region |
| `add_spectable(columns, ...)` | bordered `<spec-table>` (labs/SAM form), columns = `(header, values, unit)` |
| `add_image(png_path, width=560)` | picture region |
| `worksheet(root_prefix)`, `rels_xml()`, `result_xml(prefix, first_ref)` | package parts; `result_xml` gives eval refs NO entry (invariant 5) — `first_ref` skips the refs covered by `prefix` |

`Pkg(flow=True)` is the default: prose and `add_formula_line` /
`add_formula_row` buffer into page-packed flowing regions, with nested math
anchored at `flow_token_starts()` coordinates (reference rule: stream starts
at 1; each Run = `len(text)+2`; each Paragraph adds 2; formula replaces a
single-space plain Run). `Pkg(flow=False)` keeps standalone regions as a
fallback/probe (visually rejected: boxes everywhere, content breaks pages).

Invariants the builder already enforces — do not reimplement them:
`_guard(h)` pushes any block whose `[top, top+h]` crosses a page bottom to the
next page top; `auto_h` sizes formula boxes; `para` emits the REM_KP-exact bare
`<Paragraph>` shape with `TextIndent=44` on Left/Justify and the superscript
1.5-spacing run on prose (never on empty spacers or bold headings).

Result cache (NOTES.md invariant 5, resolved by the T2 probe): `result_xml()`
omits entries for eval refs — a missing entry makes Prime recompute on load —
and keeps empty `Synchronized` entries for defines. Build scripts also set
`cache-worksheet="false"` in `settings/calculation.xml`. Plot traces still
need computed points (`ml:Trace2dResult`, NOTES.md §19).

Draft-area unit aliases (Ом, кВ, МВА, кВАр, в.о., …): copied verbatim from
`agent/build/skeleton/` (unpacked `Tample/Шаблон.mctx`, region ids 0..43) plus
`кВА`; keep them all — the user decided nothing is deleted (NOTES.md §15).

## Validation loop — done means all five pass

1. Build script runs and writes the `.mcdx`.
2. `python3 Захист/agent/build/validate.py FILE` exits 0 (schema invariants,
   NOTES.md §8).
3. `layout-check FILE`: zero findings except draft-area out-of-bounds.
4. `audit FILE`: clean apart from `ml:percent`/`ml:polar`.
5. Visual: user exports the PDF from Prime → `pdftoppm -png -r 100` → view the
   pages → fix the build source, repeat. Never claim a visual fact not seen.

Steps 2–4 (plus §6 predict→check against an exported PDF) run as one entry
point: `agent/build/pipeline.py gates FILE` / `check FILE --pdf PDF` /
`all FILE --pdf PDF` (non-zero exit on any body finding or missed anchor).

## Known gaps

- YAML path lacks table / title-page / line-spacing blocks (see authoring path).
- Upstream result-cache handling is open; the loop above is the workaround.
- `render`/`render-diff` need Windows + Prime.
- Bundled XSDs lag reality (`ml:percent`, `ml:polar`).