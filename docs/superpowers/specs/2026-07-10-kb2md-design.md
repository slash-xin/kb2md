# kb2md PyPI 包设计文档

**日期**: 2026-07-10  
**状态**: 待实现  
**作者**: Claude Code (协助用户设计)

---

## 1. 背景与目标

### 1.1 背景

用户已有一个可工作的单文件脚本 `download_kb.py`，用于将 Confluence（KB）页面导出为本地 Markdown，并下载附件/图片。当前脚本功能已验证，但只能通过源码运行，不便于分享给非开发用户。

### 1.2 目标

将 `download_kb.py` 封装为标准 PyPI 包 `kb2md`，安装后用户通过命令行即可使用，并新增子页面批量下载能力。

### 1.3 非目标

- 不修改现有核心转换逻辑（HTML → Markdown、表格处理、附件下载等）
- 不提供 GUI 或 Web 界面
- 不支持除 Confluence 以外的其他知识库

---

## 2. 包结构设计

采用标准 Python 包结构（`src/` layout）：

```
kb2md/
├── pyproject.toml
├── README.md
├── LICENSE
├── .gitignore
├── src/
│   └── kb2md/
│       ├── __init__.py          # 包版本、公共入口
│       ├── __main__.py          # python -m kb2md 入口
│       ├── cli.py               # 参数解析、配置命令、主流程
│       ├── config.py            # 默认 URL 持久化配置
│       ├── converter.py         # ConfluenceToMarkdown 核心转换类
│       ├── subpage.py           # 子页面/递归下载逻辑
│       └── utils.py             # URL 解析、路径处理、常量
└── tests/
    ├── __init__.py
    ├── test_cli.py              # CLI 参数解析测试
    ├── test_config.py           # 配置读写测试
    ├── test_converter.py        # 核心转换逻辑测试（适度 mock）
    ├── test_subpage.py          # 子页面递归逻辑测试
    └── test_utils.py            # URL 解析、路径处理测试
```

### 2.1 设计原则

- **高内聚低耦合**：每个模块职责单一
- **可测试性**：核心逻辑不依赖全局状态，便于 mock
- **向后兼容**：保留原脚本所有已有功能

---

## 3. 命令行接口设计

### 3.1 安装后入口

```bash
pip install kb2md
```

安装后提供全局命令：`kb2md`

### 3.2 支持的命令形式

```bash
# 形式 1：纯 page ID（需已设置默认 URL 或临时指定）
kb2md 514437503

# 形式 2：完整 Confluence URL（自动解析 base URL 和 pageId）
kb2md https://kb.cvte.com/pages/viewpage.action?pageId=514437503

# 形式 3：设置默认 URL
kb2md --set-default-url https://kb.cvte.com

# 形式 4：查看当前默认 URL
kb2md --get-default-url

# 形式 5：下载子页面（仅直接子页面）
kb2md --subpage 514437503

# 形式 6：递归下载所有子页面
kb2md --all-subpage 514437503
```

### 3.3 完整参数列表

| 参数 | 类型 | 说明 |
|------|------|------|
| `page_ref` | str | 位置参数，page ID 或完整 Confluence URL |
| `--url` | str | Confluence base URL，临时覆盖默认值 |
| `--token` | str | Confluence Personal Access Token |
| `--output-dir` | str | 输出目录，默认 `./output` |
| `--subpage` | flag | 同时下载直接子页面 |
| `--all-subpage` | flag | 递归下载所有子页面 |
| `--no-chrome-cookies` | flag | 禁用 Chrome Cookie 下载附件 |
| `--verbose` | flag | 开启 DEBUG 日志 |
| `--set-default-url` | str | 将默认 URL 写入配置文件 |
| `--get-default-url` | flag | 显示当前默认 URL |
| `--version` | flag | 显示版本号 |

### 3.4 参数校验规则

- `--set-default-url` 与 `page_ref` 互斥
- `--get-default-url` 与 `page_ref` 互斥
- `--subpage` 与 `--all-subpage` 互斥
- `page_ref` 为必填，除非使用 `--set-default-url` 或 `--get-default-url`
- 当 `page_ref` 为纯数字时，必须有默认 URL 或 `--url`
- 当 `page_ref` 为 URL 时，若同时提供 `--url`，以 `--url` 为准（临时覆盖）

---

## 4. 默认 URL 配置设计

### 4.1 存储位置

```
~/.kb2md/config.json
```

内容示例：

```json
{
  "default_url": "https://kb.cvte.com/"
}
```

### 4.2 配置加载优先级

1. 命令行 `--url`（最高优先级）
2. 环境变量 `CONFLUENCE_URL`
3. `~/.kb2md/config.json` 中的 `default_url`
4. 无默认值（报错提示用户设置）

### 4.3 配置命令实现

- `kb2md --set-default-url https://kb.cvte.com`：创建/更新 `~/.kb2md/config.json`
- `kb2md --get-default-url`：读取并打印默认 URL，未设置时提示

---

## 5. 输入解析设计

### 5.1 `page_ref` 解析规则

```python
def parse_page_ref(page_ref: str) -> tuple[str, str]:
    """
    输入 page_ref，返回 (base_url, page_id)。
    - 纯数字：base_url 由外部提供（配置或 --url）
    - URL：解析出 base_url 和 pageId
    """
```

### 5.2 URL 解析示例

| 输入 | base_url | page_id |
|------|----------|---------|
| `514437503` | 来自配置 | `514437503` |
| `https://kb.cvte.com/pages/viewpage.action?pageId=514437503` | `https://kb.cvte.com/` | `514437503` |
| `https://kb.cvte.com/display/SPACE/pageId/514437503` | `https://kb.cvte.com/` | `514437503` |

### 5.3 URL 规范化

- 去除末尾 `/`
- 保留协议部分
- page_id 仅保留数字字符串

---

## 6. 子页面下载设计

### 6.1 API 选择

使用 `atlassian-python-api` 提供的子页面获取能力：

```python
confluence.get_page_child_by_type(page_id, type='page', start=0, limit=500)
```

### 6.2 `--subpage` 行为

- 下载当前页面到输出根目录
- 获取当前页面的直接子页面
- 每个子页面下载到 `{parent_id}_page/` 目录下
- 子页面自身的附件放在 `{parent_id}_page/{child_id}_attach/` 下

### 6.3 `--all-subpage` 行为

- 下载当前页面到输出根目录
- 递归获取所有后代页面
- 目录结构保持层级：

```
output/
├── 父页面标题[514437503].md
└── 514437503_page/
    ├── 子页面A标题[childId_1].md
    ├── childId_1_attach/
    │   └── ...
    └── childId_1_page/
        ├── 孙页面标题[grandChildId].md
        └── grandChildId_attach/
            └── ...
```

### 6.4 递归终止条件

- 页面没有子页面时停止
- 遇到循环引用时通过 `visited` 集合去重
- API 返回空结果时停止

### 6.5 错误处理

- 单个页面下载失败时记录 warning，继续处理其他页面
- 子页面获取失败时记录 error，但保留已下载内容
- 递归深度不做硬限制，依赖 API 返回和去重集合

---

## 7. 附件处理设计

### 7.1 保持现有逻辑

- 每个页面的附件独立存放于 `{page_id}_attach/` 目录
- Markdown 中对附件的相对路径保持 `{page_id}_attach/filename`
- drawio、图片、URL 图片的占位符逻辑不变

### 7.2 子页面附件

- 子页面在 `{parent_id}_page/` 下，其附件目录为 `{parent_id}_page/{child_id}_attach/`
- Markdown 中的相对路径为 `{child_id}_attach/filename`

---

## 8. 核心类与函数设计

### 8.1 `converter.py`

```python
class ConfluenceToMarkdown:
    def __init__(self, confluence_url: str, token: str, use_chrome_cookies: bool = True): ...
    def confluence_to_markdown(self, page_id: int, output_dir: str | Path) -> Path: ...
```

主要职责：保留现有单页面转换逻辑，对 `output_dir` 参数做适配。

### 8.2 `subpage.py`

```python
class SubpageDownloader:
    def __init__(self, converter: ConfluenceToMarkdown): ...
    def download_subpages(self, page_id: int, output_dir: Path, recursive: bool = False) -> None: ...
    def _get_child_pages(self, page_id: int) -> list[dict]: ...
    def _download_page_tree(self, page_id: int, output_dir: Path, visited: set[str]) -> None: ...
```

### 8.3 `cli.py`

```python
def build_parser() -> argparse.ArgumentParser: ...
def main() -> int: ...
```

### 8.4 `config.py`

```python
CONFIG_DIR = Path.home() / ".kb2md"
CONFIG_FILE = CONFIG_DIR / "config.json"

def get_default_url() -> str | None: ...
def set_default_url(url: str) -> None: ...
def resolve_url(cli_url: str | None, env_url: str | None) -> str: ...
```

### 8.5 `utils.py`

```python
REQUEST_TIMEOUT_SECONDS = 30
DEFAULT_OUTPUT_DIR = "./output"

def parse_page_ref(page_ref: str) -> tuple[str | None, str]: ...
def normalize_url(url: str) -> str: ...
def sanitize_filename(title: str) -> str: ...
```

---

## 9. 依赖管理

### 9.1 运行时依赖

全部保留自 `requirements.txt`：

```toml
dependencies = [
    "atlassian-python-api>=3.41.0",
    "beautifulsoup4>=4.12.0",
    "markdownify>=0.13.0",
    "Pillow>=10.0.0",
    "pycookiecheat>=0.8.0",
    "requests>=2.31.0",
]
```

`pycookiecheat` 保留为必需依赖，因为附件下载必须依赖用户登录态。

### 9.2 开发依赖

```toml
[project.optional-dependencies]
dev = [
    "pytest>=8.0.0",
    "pytest-cov>=5.0.0",
    "black>=24.0.0",
    "ruff>=0.5.0",
    "mypy>=1.10.0",
    "bandit>=1.7.0",
]
```

---

## 10. 测试策略

目标覆盖率：**≥ 80%**

### 10.1 测试重点

| 模块 | 测试内容 |
|------|----------|
| `test_utils.py` | URL 解析、page_ref 数字/URL 两种形式、URL 规范化 |
| `test_config.py` | 配置读写、加载优先级、环境变量覆盖 |
| `test_cli.py` | 参数解析、互斥校验、入口调用 |
| `test_subpage.py` | 子页面树遍历、目录结构生成、递归去重 |
| `test_converter.py` | 对 `confluence_to_markdown` 做轻量 mock 测试，覆盖主要分支 |

### 10.2 测试策略

- Confluence API 调用使用 `unittest.mock` 或 `pytest-mock` 打桩
- 文件系统操作使用 `tmp_path` fixture
- 不测试真实网络请求

---

## 11. 打包与发布

### 11.1 构建工具

使用 `build` + `twine`：

```bash
python -m build
python -m twine upload dist/*
```

### 11.2 pyproject.toml 关键配置

- `name = "kb2md"`
- `version` 使用静态字符串或 `hatchling` 动态读取
- `requires-python = ">=3.10"`
- `[project.scripts]` 注册 `kb2md = "kb2md.cli:main"`

### 11.3 README 与 LICENSE

- README 更新为 PyPI 安装和 CLI 用法
- LICENSE 建议 MIT 或 Apache-2.0

---

## 12. 错误处理与用户提示

### 12.1 常见错误

| 场景 | 处理方式 |
|------|----------|
| 缺少 URL 和 Token | 清晰报错，提示 `--set-default-url` 或 `--url` / `--token` |
| Token 无效 | 依赖 Confluence API 抛出异常，记录错误 |
| 附件下载失败 | 生成占位符，不中断流程 |
| pycookiecheat 读取 Cookie 失败 | warning 日志，降级为 Token 方式尝试 |
| 子页面 API 失败 | 记录 error，已下载内容保留 |

### 12.2 日志

- 默认 INFO 级别
- `--verbose` 开启 DEBUG
- 使用标准 `logging` 模块

---

## 13. 安全与隐私

- Token 仅通过命令行或环境变量传入，不写入配置文件
- 配置文件 `~/.kb2md/config.json` 仅存储默认 URL
- 不上传任何包含 Token 的测试或日志

---

## 14. 风险与待确认事项

1. **包名可用性**：`kb2md` 需检查 PyPI 是否已被占用。
2. **Python 版本**：代码已使用 `tuple[...]`、`dict[str, Any]` 等新语法，最低支持 Python 3.9+，建议 3.10+。
3. **子页面 API 限制**：`atlassian-python-api` 的子页面接口在大量子页面时需分页处理。
4. **跨平台字体**：占位图字体回退逻辑已存在，需保持。

---

## 15. 验收标准

- [ ] `pip install -e .` 后 `kb2md --version` 正常输出
- [ ] `kb2md 514437503 --url https://kb.cvte.com --token xxx` 可下载单页面
- [ ] `kb2md https://kb.cvte.com/pages/viewpage.action?pageId=514437503 --token xxx` 可下载单页面
- [ ] `kb2md --set-default-url https://kb.cvte.com` 后，`kb2md 514437503 --token xxx` 可直接使用
- [ ] `kb2md --subpage 514437503` 下载直接子页面到 `514437503_page/`
- [ ] `kb2md --all-subpage 514437503` 递归下载并保持层级
- [ ] 测试覆盖率 ≥ 80%
- [ ] 静态检查（black / ruff / mypy / bandit）无错误
