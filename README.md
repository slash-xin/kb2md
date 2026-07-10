# kb2md

将 Confluence 页面导出为本地 Markdown 文件，并自动下载附件与图片，支持子页面批量导出。

## 安装

```bash
pip install kb2md
```

## 快速开始

### 1. 配置默认 URL（可选，推荐）

```bash
kb2md --set-default-url https://kb.cvte.com
```

### 2. 导出单个页面

```bash
# 使用 page ID
kb2md 514437503 --token "你的Token"

# 或使用完整 URL
kb2md https://kb.cvte.com/pages/viewpage.action?pageId=514437503 --token "你的Token"
```

### 3. 导出子页面

```bash
# 只导出直接子页面
kb2md --subpage 514437503 --token "你的Token"

# 递归导出所有子页面
kb2md --all-subpage 514437503 --token "你的Token"
```

## 命令行参数

| 参数 | 说明 |
|------|------|
| `page_ref` | 页面 ID 或 Confluence URL |
| `--url` | Confluence base URL（临时覆盖默认值） |
| `--token` | Confluence Personal Access Token |
| `--output-dir` | 输出目录，默认 `./output` |
| `--subpage` | 下载直接子页面 |
| `--all-subpage` | 递归下载所有子页面 |
| `--no-chrome-cookies` | 禁用 Chrome Cookie 下载附件 |
| `--set-default-url` | 设置默认 Confluence URL |
| `--get-default-url` | 查看当前默认 URL |
| `--verbose` | 开启详细日志 |
| `--version` | 显示版本 |

## 输出结构

```text
output/
├── 页面标题[514437503].md
└── 514437503_page/
    ├── 子页面标题[childId].md
    ├── childId_attach/
    │   └── ...
    └── childId_page/
        └── ...
```

## 环境变量

- `CONFLUENCE_URL`: 默认 Confluence URL
- `CONFLUENCE_TOKEN`: 默认 Token

## 开发

```bash
pip install -e ".[dev]"
pytest --cov=kb2md --cov-report=term-missing
```

## 安全提示

- 不要把 Token 写死在代码或命令历史中
- 推荐通过环境变量注入 Token
- 配置文件 `~/.kb2md/config.json` 仅保存 URL，不保存 Token
