# Windows Cookie Handling Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let Windows users download Confluence attachments by passing `--cookie`, and warn when the platform cannot auto-load Chrome cookies.

**Architecture:** Add a `--cookie` CLI argument whose value is parsed into a `dict` and passed to `ConfluenceToMarkdown`. When running on Windows without `--cookie` and without `--no-chrome-cookies`, emit a warning that attachment download will likely fail. Update README to explain platform-specific cookie behavior.

**Tech Stack:** Python 3.10+, hatchling, pytest, requests cookie dict interface.

## Global Constraints

- Do not commit code during this task (user requested).
- Maintain ≥80% test coverage.
- Follow existing code style: type annotations, black/ruff line length 100.
- Keep files small and focused; avoid mutating existing objects.
- No hardcoded secrets.

---

### Task 1: Add `--cookie` CLI argument and platform warning

**Files:**
- Modify: `src/kb2md/cli.py`
- Test: `tests/test_cli.py`

**Interfaces:**
- Consumes: none
- Produces: `utils.parse_cookie_string(cookie_str: str) -> dict[str, str]`, CLI arg `--cookie`, Windows warning in `main()`.

- [ ] **Step 1: Write the failing test for cookie parsing**

```python
# tests/test_utils.py
def test_parse_cookie_string_parses_semicolon_pairs():
    assert utils.parse_cookie_string("a=1;b=2") == {"a": "1", "b": "2"}


def test_parse_cookie_string_parses_cookie_header():
    assert utils.parse_cookie_string("session=abc; path=/; domain=.cvte.com") == {
        "session": "abc",
        "path": "/",
        "domain": ".cvte.com",
    }


def test_parse_cookie_string_empty():
    assert utils.parse_cookie_string("") == {}
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_utils.py::test_parse_cookie_string_parses_semicolon_pairs -v`
Expected: FAIL with `AttributeError: module 'kb2md.utils' has no attribute 'parse_cookie_string'`

- [ ] **Step 3: Implement cookie parsing in utils**

```python
# src/kb2md/utils.py
def parse_cookie_string(cookie_str: str) -> dict[str, str]:
    """Parse a 'key=value; key2=value2' cookie string into a dictionary."""
    cookies: dict[str, str] = {}
    if not cookie_str:
        return cookies
    for part in cookie_str.split(";"):
        part = part.strip()
        if not part:
            continue
        if "=" not in part:
            continue
        key, value = part.split("=", 1)
        cookies[key.strip()] = value.strip()
    return cookies
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/test_utils.py -v`
Expected: PASS

- [ ] **Step 5: Add `--cookie` argument to CLI parser**

```python
# src/kb2md/cli.py in build_parser()
parser.add_argument(
    "--cookie",
    help=(
        "Manual cookie string for attachment download "
        "(e.g. 'key1=value1; key2=value2'). Required on Windows."
    ),
)
```

- [ ] **Step 6: Add Windows warning helper and call it in main()**

```python
# src/kb2md/cli.py
import platform

WINDOWS_COOKIE_WARNING = (
    "kb2md can only auto-load Chrome cookies on macOS. "
    "On Windows, attachment downloads require a manual cookie. "
    "Use --cookie 'key1=value1; key2=value2' from your logged-in browser. "
    "You can use the Cookie Tool extension to copy cookies quickly: "
    "https://chromewebstore.google.com/detail/cookie-tool/gfmallmkikahpafdljpnolhgbhgkheja"
)


def _warn_if_windows_without_cookie(args: argparse.Namespace) -> None:
    if platform.system() != "Windows":
        return
    if args.cookie or args.no_chrome_cookies:
        return
    LOGGER.warning(WINDOWS_COOKIE_WARNING)
```

Call `_warn_if_windows_without_cookie(args)` in `main()` before `_run_conversion()`.

- [ ] **Step 7: Pass parsed cookies to converter**

```python
# src/kb2md/cli.py in _run_conversion()
converter = ConfluenceToMarkdown(
    confluence_url=confluence_url,
    token=token,
    use_chrome_cookies=not args.no_chrome_cookies,
    manual_cookies=utils.parse_cookie_string(args.cookie) if args.cookie else None,
)
```

- [ ] **Step 8: Add CLI tests**

```python
# tests/test_cli.py
def test_parser_accepts_cookie():
    parser = build_parser()
    args = parser.parse_args(["123", "--cookie", "a=1;b=2"])
    assert args.cookie == "a=1;b=2"


def test_main_warns_on_windows_without_cookie(mock_converter, tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr("kb2md.cli.platform.system", lambda: "Windows")

    mock_converter_instance = mock_converter.return_value
    mock_converter_instance.confluence_to_markdown.return_value = tmp_path / "page[123].md"

    output_dir = tmp_path / "out"
    with caplog.at_level("WARNING", logger="kb2md.cli"):
        assert main(["123", "--url", "https://kb.cvte.com", "--token", "tok", "--output-dir", str(output_dir)]) == 0

    assert "kb2md can only auto-load Chrome cookies on macOS" in caplog.text
    mock_converter.assert_called_once_with(
        confluence_url="https://kb.cvte.com",
        token="tok",
        use_chrome_cookies=True,
        manual_cookies=None,
    )


def test_main_no_warning_on_mac_without_cookie(mock_converter, tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr("kb2md.cli.platform.system", lambda: "Darwin")

    mock_converter_instance = mock_converter.return_value
    mock_converter_instance.confluence_to_markdown.return_value = tmp_path / "page[123].md"

    output_dir = tmp_path / "out"
    with caplog.at_level("WARNING", logger="kb2md.cli"):
        assert main(["123", "--url", "https://kb.cvte.com", "--token", "tok", "--output-dir", str(output_dir)]) == 0

    assert "kb2md can only auto-load Chrome cookies on macOS" not in caplog.text


def test_main_passes_manual_cookies(mock_converter, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    mock_converter_instance = mock_converter.return_value
    mock_converter_instance.confluence_to_markdown.return_value = tmp_path / "page[123].md"

    output_dir = tmp_path / "out"
    assert main(["123", "--url", "https://kb.cvte.com", "--token", "tok", "--cookie", "a=1;b=2", "--output-dir", str(output_dir)]) == 0

    mock_converter.assert_called_once_with(
        confluence_url="https://kb.cvte.com",
        token="tok",
        use_chrome_cookies=True,
        manual_cookies={"a": "1", "b": "2"},
    )
```

- [ ] **Step 9: Run CLI tests**

Run: `pytest tests/test_cli.py -v`
Expected: PASS

- [ ] **Step 10: Commit (skip per user request)**

---

### Task 2: Use manual cookies in attachment and URL image downloads

**Files:**
- Modify: `src/kb2md/converter.py`
- Test: `tests/test_converter.py`

**Interfaces:**
- Consumes: `manual_cookies: dict[str, str] | None` from CLI
- Produces: `self.chrome_cookies` may be set from `manual_cookies`; downloads use `self.chrome_cookies` unchanged.

- [ ] **Step 1: Write the failing test for manual cookie initialization**

```python
# tests/test_converter.py
@patch("kb2md.converter.Confluence")
def test_converter_accepts_manual_cookies(mock_confluence):
    converter = ConfluenceToMarkdown(
        "https://kb.cvte.com", "token123", use_chrome_cookies=False, manual_cookies={"a": "1"}
    )
    assert converter.chrome_cookies == {"a": "1"}
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_converter.py::test_converter_accepts_manual_cookies -v`
Expected: FAIL with `TypeError: ConfluenceToMarkdown.__init__() got an unexpected keyword argument 'manual_cookies'`

- [ ] **Step 3: Accept manual cookies in converter**

```python
# src/kb2md/converter.py
def __init__(
    self,
    confluence_url: str,
    token: str,
    use_chrome_cookies: bool = True,
    manual_cookies: dict[str, str] | None = None,
):
    ...
    self.use_chrome_cookies = use_chrome_cookies
    self.manual_cookies = manual_cookies or {}
    ...

    if manual_cookies:
        self.chrome_cookies = manual_cookies
    elif use_chrome_cookies:
        try:
            self.chrome_cookies = chrome_cookies(confluence_url)
            LOGGER.info("Successfully loaded Chrome cookies")
        except Exception as e:
            LOGGER.warning("Could not load Chrome cookies: %s", e)
            self.chrome_cookies = None
    else:
        self.chrome_cookies = None
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/test_converter.py::test_converter_accepts_manual_cookies -v`
Expected: PASS

- [ ] **Step 5: Add test that manual cookies are preferred over Chrome cookies**

```python
# tests/test_converter.py
@patch("kb2md.converter.Confluence")
def test_converter_manual_cookies_preferred_over_chrome(mock_confluence):
    with patch("kb2md.converter.chrome_cookies", return_value={"session": "auto"}):
        converter = ConfluenceToMarkdown(
            "https://kb.cvte.com", "token123", manual_cookies={"session": "manual"}
        )
    assert converter.chrome_cookies == {"session": "manual"}
```

- [ ] **Step 6: Run the test to verify it passes**

Run: `pytest tests/test_converter.py::test_converter_manual_cookies_preferred_over_chrome -v`
Expected: PASS

- [ ] **Step 7: Commit (skip per user request)**

---

### Task 3: Update README with platform-specific cookie instructions

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Insert a new section after the command line arguments table**

```markdown
## 附件下载与 Cookie

Confluence 的附件下载接口无法通过 PAT/Token 直接下载，需要借助浏览器中已登录会话的 Cookie。

- **macOS**：`kb2md` 通过 `pycookiecheat` 自动读取 Chrome 中的 Cookie（每次运行会弹出系统授权对话框；可选择“始终允许”避免重复提示）。
  - `pycookiecheat` 项目地址：https://github.com/n8henrie/pycookiecheat
- **Windows**：`pycookiecheat` 不支持 Windows，因此必须手动提供 Cookie：
  1. 在浏览器中登录 Confluence。
  2. 复制当前站点的 Cookie（可通过浏览器开发者工具，或安装 [Cookie Tool](https://chromewebstore.google.com/detail/cookie-tool/gfmallmkikahpafdljpnolhgbhgkheja) 扩展快速复制）。
  3. 执行命令时通过 `--cookie` 传入：
     ```bash
     kb2md 514437503 --cookie "key1=value1; key2=value2"
     ```
  4. 如果未提供 `--cookie`，命令会输出警告，附件将无法下载。
```

- [ ] **Step 2: Update the command line arguments table to include `--cookie`**

Add row:

```markdown
| `--cookie` | 手动指定浏览器 Cookie，用于下载附件（Windows 必需） |
```

- [ ] **Step 3: Verify README renders correctly**

Run: `python -m markdown README.md > /dev/null` or visually inspect.

- [ ] **Step 4: Commit (skip per user request)**

---

### Task 4: Add tests for cookie and platform handling

**Files:**
- Modify: `tests/test_utils.py`
- Modify: `tests/test_cli.py`
- Modify: `tests/test_converter.py`

- [ ] **Step 1: Ensure cookie parsing tests cover edge cases**

```python
# tests/test_utils.py
def test_parse_cookie_string_ignores_invalid_parts():
    assert utils.parse_cookie_string("a=1;invalid;b=2") == {"a": "1", "b": "2"}


def test_parse_cookie_string_strips_whitespace():
    assert utils.parse_cookie_string(" a = 1 ; b = 2 ") == {"a": "1", "b": "2"}
```

- [ ] **Step 2: Ensure converter uses manual cookies in downloads**

```python
# tests/test_converter.py
@patch("kb2md.converter.requests.get")
def test_download_attachments_uses_manual_cookies(mock_get, tmp_path):
    mock_response = MagicMock()
    mock_response.headers = {"content-type": "image/png"}
    mock_response.content = b"pngdata"
    mock_get.return_value = mock_response

    with patch("kb2md.converter.Confluence") as mock_confluence_class:
        converter = ConfluenceToMarkdown(
            "https://kb.cvte.com", "token123", use_chrome_cookies=False, manual_cookies={"session": "abc"}
        )
        converter.confluence._session = None
        attachments = [
            {
                "id": "att1",
                "title": "pic.png",
                "metadata": {"mediaType": "image/png"},
                "_links": {"download": "/download/att1"},
            }
        ]
        converter.download_attachments(attachments, tmp_path, 123)

    call_kwargs = mock_get.call_args.kwargs
    assert call_kwargs["cookies"] == {"session": "abc"}
```

- [ ] **Step 3: Run all new tests**

Run: `pytest tests/test_utils.py tests/test_cli.py tests/test_converter.py -v`
Expected: PASS

- [ ] **Step 4: Run full test suite and coverage**

Run: `pytest --cov=kb2md --cov-report=term-missing`
Expected: ≥80% coverage, all tests pass

- [ ] **Step 5: Commit (skip per user request)**

---

### Task 5: Research install-time Windows message feasibility

**Files:**
- Modify: `pyproject.toml` (only if a clean option exists)

- [ ] **Step 1: Research hatchling/post-install hooks**

Determine whether hatchling supports a post-install hook that prints a message only on Windows.

Findings:
- PEP 517 build backends are not intended to run code at install time.
- Hatchling does not provide a documented post-install hook for user messages.
- Workarounds (e.g., `.pth` files that print on import) are hacky, can break in editable installs, and are discouraged.

- [ ] **Step 2: Decision**

Do not add install-time messaging. Rely on the runtime warning added in Task 1 and the README documentation added in Task 3. This is the clean, packaging-standard-compliant approach.

- [ ] **Step 3: Commit (skip per user request)**

---

## Self-Review

1. **Spec coverage:**
   - `--cookie` parameter: Task 1, Task 2
   - Windows warning at runtime: Task 1
   - README explanation: Task 3
   - Install-time message research: Task 5
2. **Placeholder scan:** no placeholders, all steps include code/commands.
3. **Type consistency:** `manual_cookies: dict[str, str] | None` is consistent across CLI and converter.
