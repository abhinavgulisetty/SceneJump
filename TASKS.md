# SceneJump project foundation

## Verified by the controller

- R0015.1 — Check the discovery module's source path, callable interface,
  absence of a root package, and separation of tests in `tests/test_layout.py`.
- R0015.2 — Configure pytest imports in `pyproject.toml` and retain all five
  discovery cases in `tests/test_discovery.py`.
- R0020.1 — Check the existing Python ignore rules and trackable project
  files in `tests/test_gitignore.py`.

- R0021.1 — Added the project goal, repository link, discovery behavior,
  and planned capabilities to `README.md`.
- R0021.2 — Declared the pytest dependency group and documented prerequisites
  and test commands. The workflow check in `tests/test_readme.py` passed.

## Awaiting controller verification

- R0020.2 — Reviewed all eight tracked filenames at `dd7b2d8` and all ten
  at `d527b6e`. None indicated prohibited artifacts. In the latter checkout,
  `git ls-files --cached --ignored --exclude-from=.gitignore` exited successfully
  with no output, matching the inventory assertion in `tests/test_gitignore.py`.
  At `c1b927f`, the Git index and commit listed the same ten filenames.
  Only `TASKS.md` changed since `d527b6e`. Both controller runs passed the
  ignore-rule cases but skipped `test_no_ignored_artifacts_are_tracked`.
  A passing result still requires a controller run with `.git` available
  at the repository root.

## Licensing

- R0019.1 — Await confirmation of the copyright holder and year before
  adding the complete MIT license to `LICENSE`.
- R0019.2 — Review found only the MIT requirement in `SPEC.md` and no
  conflicting declarations. Verify the final notice once available.
