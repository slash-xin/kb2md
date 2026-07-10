# KB Confluence 页面转 Markdown 工具

将 Confluence（KB）页面导出为本地 Markdown 文件，并自动下载附件与图片，方便离线阅读、归档和二次编辑。

## 1. 功能说明

- 按页面 ID 导出为 `.md`
- 自动下载页面附件到同级目录
- 处理常见 Confluence 内容：
  - drawio 宏
  - 图片宏和 URL 图片
  - 用户标签、时间标签、任务列表
  - 复杂表格（含 `rowspan/colspan`）
- 下载失败时自动生成占位符，避免导出中断

## 2. 运行环境

- macOS / Linux / Windows
- Python 3.10 及以上
- 可访问 Confluence 的网络环境
- 一个可用的 Confluence Token（推荐 Personal Access Token）

## 3. 安装步骤（一步步）

### 第一步：进入项目目录

```bash
cd /Users/xinyan/Work/MCPServer/download-kb
```

### 第二步：创建虚拟环境

```bash
python3 -m venv .venv
```

### 第三步：激活虚拟环境

macOS / Linux:

```bash
source .venv/bin/activate
```

Windows (PowerShell):

```powershell
.\.venv\Scripts\Activate.ps1
```

### 第四步：安装依赖

```bash
pip install -r requirements.txt
```

### 第五步：配置环境变量

macOS / Linux:

```bash
export CONFLUENCE_URL="https://kb.cvte.com/"
export CONFLUENCE_TOKEN="你的Token"
```

Windows (PowerShell):

```powershell
$env:CONFLUENCE_URL="https://kb.cvte.com/"
$env:CONFLUENCE_TOKEN="你的Token"
```

## 4. 使用方法

### 基础用法

```bash
python3 download_kb.py 140241056
```

说明：
- `140241056` 是页面 ID
- 默认输出目录为 `./output`

### 指定输出目录

```bash
python3 download_kb.py 140241056 --output-dir ./kb_export
```

### 不使用 Chrome Cookies

```bash
python3 download_kb.py 140241056 --no-chrome-cookies
```

### 开启详细日志

```bash
python3 download_kb.py 140241056 --verbose
```

### 不用环境变量，直接命令行传参

```bash
python3 download_kb.py 140241056 \
  --url "https://kb.cvte.com/" \
  --token "你的Token"
```

## 5. 输出结构

执行后会在输出目录生成类似结构：

```text
output/
  页面标题[140241056].md
  140241056_attach/
    image1.png
    diagram.drawio
    diagram.png
    ...
```

## 6. 常见问题

### 1) 提示缺少 URL 或 Token

请确认已设置以下环境变量，或在命令行用 `--url`、`--token` 显式传入：

- `CONFLUENCE_URL`
- `CONFLUENCE_TOKEN`

### 2) 附件下载失败

可能原因：
- Token 权限不足
- 页面/附件权限受限
- 本地未登录可用的 Chrome 会话

可尝试：
- 确认账号有页面和附件访问权限
- 使用 `--no-chrome-cookies` 切换下载策略
- 检查网络代理和内网访问

### 3) 导出的表格样式和 Confluence 不完全一致

Markdown 对复杂表格表达能力有限。工具会尽量展开合并单元格；嵌套表格会保留为简化 HTML。

## 7. 安全建议

- 不要把 Token 写死在代码里
- 不要把包含 Token 的命令历史提交到代码仓库
- 推荐通过环境变量注入凭据

## 8. 团队分享建议

建议团队统一以下规范：

1. 每个人本地通过环境变量配置 Token
2. 所有导出文件放在各自目录（如 `./output/<用户名>/`）
3. 不提交导出产物和敏感配置到仓库（可新增 `.gitignore`）
