# kb2md `update` Command and Background Version Check Design

## Goal

Add an `update` command to `kb2md` that upgrades the installed package, and enable a background version check so that any `kb2md` invocation can notify the user after the command finishes when a newer version is available on PyPI.

## Assumptions

- The package is distributed on PyPI as `kb2md`.
- The primary install path is `pip install kb2md` (or an editable/venv equivalent).
- The CLI is built with `argparse` and the entry point is `kb2md.cli:main`.
- Version information lives in `src/kb2md/__init__.py` as `__version__`.
- User configuration is stored in `~/.kb2md/config.json`.

## Architecture

### New module: `src/kb2md/updater.py`

Responsible for all update/version-check logic. It keeps the CLI entry point thin and makes the logic testable.

Components:

- `get_latest_version(timeout: float = 3.0) -> str | None`
  - Query `https://pypi.org/pypi/kb2md/json`.
  - Parse `info.version` from the JSON response.
  - Return `None` on network failure, timeout, or unexpected payload.
- `is_update_available(current: str, latest: str) -> bool`
  - Compare semantic versions using `packaging.version.parse`.
  - Return `True` only when `latest > current`.
- `run_upgrade() -> int`
  - Execute `sys.executable -m pip install --upgrade kb2md`.
  - Stream stdout/stderr to the user.
  - Return the subprocess exit code.
- `UpdateChecker`
  - Encapsulates background check state and caching.
  - Reads/writes `last_version_check` and `latest_version` in the config file.
  - Exposes `should_check() -> bool` based on a 24-hour cooldown.
  - Exposes `check_in_background() -> None` to start a daemon thread.
  - Exposes `get_available_update() -> str | None` to retrieve a cached newer version.

### CLI changes: `src/kb2md/cli.py`

- The existing `page_ref` positional argument is overloaded to accept the literal value `update` as a pseudo-subcommand. This preserves backward compatibility with `kb2md <page_id>` usage.
  - `kb2md update` runs the upgrade and exits with the subprocess return code.
  - `kb2md update --check` only prints whether an update is available and exits 0.
  - `--check` is rejected when used without `update`.
- For non-update commands, after the main work finishes, call `UpdateChecker.get_available_update()`.
  - If a newer version is cached, print a one-line notice to `stderr`:
    ```
    A new version of kb2md is available: 0.3.0 (current 0.2.0). Run `kb2md update` to upgrade.
    ```
- Start the background check early in `main()` when `should_check()` is true and the command is not `update` or a config-only command.
  - The check runs in a daemon thread so it never blocks command completion.
  - Network failures/timeouts are swallowed silently.

### Configuration changes: `src/kb2md/config.py`

- Add helper functions to read/write version-check metadata:
  - `get_last_version_check() -> float | None`
  - `set_last_version_check(timestamp: float) -> None`
  - `get_cached_latest_version() -> str | None`
  - `set_cached_latest_version(version: str | None) -> None`
  - `set_version_check_result(version: str | None, timestamp: float) -> None` (atomic batch write)
- These reuse the existing `_load_config` / `_save_config` machinery and 0o600 file permissions.

## Data Flow

```text
kb2md <command>
  |
  v
main()
  |
  +--> UpdateChecker.should_check()?
  |      |
  |      +-- yes --> start daemon thread
  |                    |
  |                    v
  |              PyPI JSON API
  |                    |
  |                    v
  |              cache latest_version + timestamp
  |
  +--> run original command logic
  |
  +--> UpdateChecker.get_available_update()
         |
         +-- newer version exists --> print notice to stderr
         +-- no newer version --> silent
```

```text
kb2md update
  |
  v
main() routes 'update' page_ref to update handler
  |
  v
updater.run_upgrade()  (or check_now() when --check)
  |
  v
sys.executable -m pip install --upgrade kb2md
  |
  v
stream output, return subprocess exit code
```

## Error Handling

- Network errors during background check are logged at `DEBUG` and swallowed.
- PyPI response parse errors are logged at `DEBUG` and swallowed.
- `kb2md update` failures surface the subprocess exit code and stderr.
- The background check never raises into the main command path.

## Testing

- Unit tests for `updater.py`:
  - Mock PyPI response and assert `get_latest_version()` returns the expected version.
  - Assert `is_update_available()` handles equal, older, and newer versions correctly.
  - Assert `run_upgrade()` invokes the expected subprocess command.
  - Assert `UpdateChecker.should_check()` respects the 24-hour cooldown.
- CLI tests in `test_cli.py`:
  - `kb2md update --check` prints the correct message and exit code.
  - `kb2md update` invokes `run_upgrade()`.
  - Background check notification is printed after a normal command when a newer version is cached.
- Maintain coverage >= 80%.
