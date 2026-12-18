# AREAS

Planned layout (stack pending owner pick A). Each area: one folder, one entry point, own tests.
Folders are created by the first PR in each area. Tests column: test paths only, or `none` (the gate runs them).

| Area | Paths | Entry point | Tests | Hot files |
|---|---|---|---|---|
| pipeline | backend/pipeline/** | backend/pipeline/__init__.py `process()` | backend/tests/pipeline | backend/pipeline/cap.py |
| assess | backend/assess/** | backend/assess/__init__.py `assess()` | backend/tests/assess | none |
| api | backend/api/** | backend/api/main.py (upload page, upload endpoint, review pages) | backend/tests/api | backend/api/db.py |
| shop | backend/shop/** | backend/shop/__init__.py `create_draft()` | backend/tests/shop | none |
| theme | theme/** | theme/layout/theme.liquid | none | theme/config/settings_schema.json |
| deploy | deploy/** | deploy/compose.yaml | none | deploy/** |
| assets | assets/** | assets/paintings.json | none | assets/paintings.json |
| docs | docs/**, *.md | docs/INDEX.md | none | docs/INDEX.md |

Hot files across areas: `backend/pyproject.toml`, lockfiles, `docs/workflow.json`, `AGENTS.md`.
