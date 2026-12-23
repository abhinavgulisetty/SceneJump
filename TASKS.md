# SceneJump project foundation

## Verified by the controller

- R0015.1 — Check the discovery module's source path, callable interface,
  absence of a root package, and separation of tests in `tests/test_layout.py`.
- R0015.2 — Configure pytest imports in `pyproject.toml` and retain all five
  discovery cases in `tests/test_discovery.py`.
- R0020.1 — Check the existing Python ignore rules and trackable project
  files in `tests/test_gitignore.py`.

## Awaiting controller verification

- R0020.2 — Reviewed the eight tracked filenames and found no prohibited
  artifacts. Added checks for tracked artifacts, protected data, mixed-case
  video extensions, and trackable root documents in `tests/test_gitignore.py`.
- R0021.1 — Added the project goal, repository link, discovery behavior,
  and planned capabilities to `README.md`.
- R0021.2 — Declared the pytest dependency group and documented prerequisites
  and test commands. Check the workflow in `tests/test_readme.py`.

## Licensing

- R0019.1 — Await confirmation of the copyright holder and year before
  adding the complete MIT license to `LICENSE`.
- R0019.2 — Review found only the MIT requirement in `SPEC.md` and no
  conflicting declarations. Verify the final notice once available.
