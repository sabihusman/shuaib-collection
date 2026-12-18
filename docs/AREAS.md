# AREAS

Planned layout (stack pending owner pick A). Each area: one folder, one entry point, own tests.
Folders are created by the first PR in each area.

| Area | Paths | Entry point | Tests | Hot files |
|---|---|---|---|---|
| pipeline | backend/pipeline/** | backend/pipeline/__init__.py `process()` | backend/tests/pipeline | backend/pipeline/cap.py |
| assess | backend/assess/** | backend/assess/__init__.py `assess()` | backend/tests/assess | none |
| api | backend/api/** | backend/api/main.py | backend/tests/api | backend/api/db.py |
| upload | web/app/upload/** | web/app/upload/page.tsx | web/tests/upload | none |
| admin | web/app/admin/** | web/app/admin/page.tsx | web/tests/admin | none |
| gallery | web/app/(gallery)/** | web/app/(gallery)/page.tsx | web/tests/gallery | assets/paintings.json |
| web-shared | web/lib/**, web/app/layout.tsx | web/lib/api.ts | web/tests/lib | web/app/layout.tsx |
| deploy | deploy/** | deploy/compose.yaml | none | deploy/** |
| assets | assets/** | assets/paintings.json | none | assets/paintings.json |
| docs | docs/**, *.md | docs/INDEX.md | none | docs/INDEX.md |

Hot files across areas: `backend/pyproject.toml`, `web/package.json`, lockfiles, `docs/workflow.json`, `AGENTS.md`.
