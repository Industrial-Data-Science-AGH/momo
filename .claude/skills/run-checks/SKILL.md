---
name: run-checks
description: Run the project's lint, format and test checks (the same ones CI runs) and fix what fails. Use before finishing any code change, before committing, or when asked to "run the checks" or "make CI pass".
---

# Run the project checks

CI runs pre-commit on all files and pytest. Run the same checks locally and do not finish with failing checks.

## Steps

1. Make sure the environment matches the lockfile:

   ```bash
   uv sync --locked
   ```

   If this fails because `uv.lock` is out of date, stop and tell the user. Do not run `uv lock` or change dependency versions unless they ask.

2. Run all checks, the same way CI does:

   ```bash
   uv run pre-commit run --all-files
   uv run pytest
   ```

3. If something fails:
   - Some hooks fix files themselves (`ruff check --fix`, `ruff format`, end-of-file, trailing whitespace). Run the checks again to confirm the fixes.
   - For remaining lint errors or failing tests, fix the root cause. Do not silence a rule, skip a test or weaken an assertion to make it pass. If a workaround is unavoidable, explain why in a comment and tell the user.
   - `check-added-large-files` blocks files over 5 MB. Robot data, datasets and model checkpoints do not belong in git: remove them from the change and suggest `.gitignore` or external storage.
   - `detect-private-key` means a secret is about to be committed. Remove it and tell the user.

4. Report the result: which checks passed, what you fixed, and anything still failing with its output.

## Known problem

If ROS 2 is sourced in the shell, `uv run pytest` can fail because ROS sets `PYTHONPATH`. Run the checks in a shell without ROS sourced, for example with `env -u PYTHONPATH uv run pytest`.
