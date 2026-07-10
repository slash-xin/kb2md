"""Core Confluence to Markdown conversion logic."""

import logging
import os
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

import requests
from atlassian import Confluence
from bs4 import BeautifulSoup, Tag
from markdownify import markdownify
from PIL import Image, ImageDraw, ImageFont
from pycookiecheat import chrome_cookies

from kb2md.utils import REQUEST_TIMEOUT_SECONDS, sanitize_filename

LOGGER = logging.getLogger(__name__)


class ConfluenceToMarkdown:
    def __init__(
        self,
        confluence_url: str,
        token: str,
        use_chrome_cookies: bool = True,
        manual_cookies: dict[str, str] | None = None,
    ):
        if not confluence_url:
            raise ValueError("confluence_url is required")
        if not token:
            raise ValueError("token is required")

        self.confluence = Confluence(url=confluence_url, token=token)  # type: ignore[no-untyped-call]
        self.confluence_url = confluence_url
        self.token = token
        self.use_chrome_cookies = use_chrome_cookies
        self.current_space_key = ""
        self._code_blocks: dict[str, str] = {}
        self._url_images: dict[str, str] = {}
        self.session_cookies: dict[str, str] | None = None

        # 获取Cookies（手动指定优先，否则尝试Chrome cookies）
        if manual_cookies:
            self.session_cookies = manual_cookies
            LOGGER.info("Using manually provided cookies")
        elif use_chrome_cookies:
            try:
                self.session_cookies = chrome_cookies(confluence_url)
                LOGGER.info("Successfully loaded Chrome cookies")
            except Exception as e:
                LOGGER.warning("Could not load Chrome cookies: %s", e)
                self.session_cookies = None
        else:
            self.session_cookies = None

    def confluence_to_markdown(self, page_id: int, output_dir: str | Path = "./output") -> Path:
        """
        将Confluence页面转换为Markdown
        """
        LOGGER.info("Starting conversion for page ID: %s", page_id)

        # 创建输出目录
        output_path = Path(output_dir)
        output_path.mkdir(exist_ok=True)
        attachments_dir = output_path / f"{page_id}_attach"
        attachments_dir.mkdir(exist_ok=True)

        # 获取页面内容和附件
        page = self.confluence.get_page_by_id(  # type: ignore[no-untyped-call]
            page_id, expand="body.storage,version,space"
        )

        # 设置当前页面的space_key，用于页面链接解析
        self.current_space_key = page["space"]["key"]

        # 从page结果中直接获取附件信息
        attachments_result = self.confluence.get_attachments_from_content(  # type: ignore[no-untyped-call]
            page_id, limit=500
        )
        attachments = attachments_result.get("results", [])

        # 下载附件并创建映射
        attachment_mapping = self.download_attachments(attachments, attachments_dir, page_id)

        # 获取页面HTML内容
        html_content = page["body"]["storage"]["value"]

        # 解析和替换Confluence宏
        processed_html = self.parse_confluence_macros(html_content, attachment_mapping)

        # 转换为Markdown
        markdown_content = self.html_to_markdown(processed_html, page_id)

        # 下载URL引用的图片
        self.download_url_images(attachments_dir)

        # 添加页面标题和元信息
        title = page["title"]
        space_name = page["space"]["name"]
        author = page["version"]["by"]["displayName"]
        last_modified = page["version"]["when"]

        final_markdown = f"""# {title}

- **Space:** {space_name}
- **Author:** {author}
- **Last Modified:** {last_modified}

---

{markdown_content}
"""

        # 保存Markdown文件
        safe_title = sanitize_filename(title)
        markdown_file = output_path / f"{safe_title}[{page_id}].md"

        with open(markdown_file, "w", encoding="utf-8") as f:
            f.write(final_markdown)

        LOGGER.info("Conversion completed! Markdown saved to: %s", markdown_file)
        return markdown_file

    def create_placeholder_png(self, title: str, output_path: Path) -> bool:
        """
        为drawio文件创建一个占位符PNG图片
        """
        try:
            # 创建一个简单的占位符图片
            width, height = 600, 400
            image = Image.new("RGB", (width, height), color="#f0f0f0")
            draw = ImageDraw.Draw(image)

            # 加载跨平台字体，必要时回退到Pillow默认字体
            font, title_font = self._load_placeholder_fonts()

            # 绘制边框
            draw.rectangle([10, 10, width - 10, height - 10], outline="#cccccc", width=2)

            # 绘制标题
            title_text = f"Diagram: {title}"
            bbox = draw.textbbox((0, 0), title_text, font=title_font)
            title_width = bbox[2] - bbox[0]
            title_x = (width - title_width) // 2
            draw.text((title_x, 50), title_text, fill="#333333", font=title_font)

            # 绘制说明文字
            desc_text = "This is a placeholder for a draw.io diagram."
            bbox = draw.textbbox((0, 0), desc_text, font=font)
            desc_width = bbox[2] - bbox[0]
            desc_x = (width - desc_width) // 2
            draw.text((desc_x, 150), desc_text, fill="#666666", font=font)

            # 绘制文件名
            file_text = f"Source file: {title}.drawio"
            bbox = draw.textbbox((0, 0), file_text, font=font)
            file_width = bbox[2] - bbox[0]
            file_x = (width - file_width) // 2
            draw.text((file_x, 200), file_text, fill="#666666", font=font)

            # 保存图片
            image.save(output_path, "PNG")
            return True

        except Exception as e:
            LOGGER.warning("Failed to create placeholder PNG for %s: %s", title, str(e))
            return False

    def _load_placeholder_fonts(
        self,
    ) -> tuple[
        ImageFont.FreeTypeFont | ImageFont.ImageFont, ImageFont.FreeTypeFont | ImageFont.ImageFont
    ]:
        """
        为占位图加载字体，按「环境变量 -> 系统候选字体 -> Pillow默认字体」回退。
        """
        custom_font_path = os.getenv("PLACEHOLDER_FONT_PATH", "").strip()

        if sys.platform == "darwin":
            candidates = [
                "/System/Library/Fonts/Supplemental/Arial.ttf",
                "/System/Library/Fonts/PingFang.ttc",
                "/System/Library/Fonts/STHeiti Light.ttc",
            ]
        elif sys.platform.startswith("win"):
            candidates = [
                r"C:\Windows\Fonts\arial.ttf",
                r"C:\Windows\Fonts\msyh.ttc",
                r"C:\Windows\Fonts\simhei.ttf",
            ]
        else:
            candidates = [
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            ]

        if custom_font_path:
            candidates.insert(0, custom_font_path)

        for font_path in candidates:
            try:
                body_font = ImageFont.truetype(font_path, 24)
                heading_font = ImageFont.truetype(font_path, 32)
                LOGGER.debug("Using placeholder font: %s", font_path)
                return body_font, heading_font
            except Exception:  # nosec B112 - font fallback is safe
                continue

        LOGGER.warning(
            "No usable system font found. Falling back to Pillow default font. "
            "You can set PLACEHOLDER_FONT_PATH to a valid .ttf/.ttc path."
        )
        return ImageFont.load_default(), ImageFont.load_default()

    def download_attachments(
        self, attachments: list[dict[str, Any]], output_dir: Path, page_id: int
    ) -> dict[str, dict[str, Any]]:
        """
        下载附件并返回文件映射
        """
        attachment_mapping: dict[str, dict[str, Any]] = {}

        if not attachments:
            LOGGER.info("No attachments found")
            return attachment_mapping

        LOGGER.info("Downloading %s attachments...", len(attachments))

        for attachment in attachments:
            attachment_id = attachment["id"]
            title = attachment["title"]
            media_type = attachment.get("metadata", {}).get("mediaType", "")

            # 根据metadata判断文件类型并确定文件名
            if media_type == "application/vnd.jgraph.mxfile":
                # drawio文件
                local_filename = f"{title}.drawio"
                markdown_ref = f"{title}.png"  # Markdown中引用PNG版本
            elif media_type.startswith("image/"):
                # 图片文件
                local_filename = title
                markdown_ref = title
            else:
                # 其他文件类型
                local_filename = title
                markdown_ref = title

            try:
                # 使用附件中的download链接，需要拼接base_url
                download_url = attachment["_links"]["download"]
                if download_url.startswith("/"):
                    download_url = f"{self.confluence_url.rstrip('/')}{download_url}"

                # 尝试使用Chrome cookies下载
                response = None
                download_success = False

                if self.session_cookies:
                    try:
                        response = requests.get(
                            download_url,
                            cookies=self.session_cookies,
                            timeout=REQUEST_TIMEOUT_SECONDS,
                        )
                        response.raise_for_status()

                        # 检查是否是HTML内容（登录页面）
                        content_type = response.headers.get("content-type", "").lower()
                        if "text/html" not in content_type:
                            download_success = True
                            LOGGER.info("Successfully downloaded %s using Chrome cookies", title)
                        else:
                            LOGGER.warning("Chrome cookies failed for %s, got HTML content", title)
                    except Exception as e:
                        LOGGER.warning("Chrome cookies download failed for %s: %s", title, e)

                # 如果Chrome cookies失败，尝试confluence session
                if not download_success:
                    try:
                        if hasattr(self.confluence, "_session"):
                            response = self.confluence._session.get(
                                download_url, timeout=REQUEST_TIMEOUT_SECONDS
                            )
                        else:
                            headers = {"Authorization": f"Bearer {self.token}"}
                            response = requests.get(
                                download_url, headers=headers, timeout=REQUEST_TIMEOUT_SECONDS
                            )

                        response.raise_for_status()

                        # 检查是否是HTML内容
                        content_type = response.headers.get("content-type", "").lower()
                        if "text/html" not in content_type:
                            download_success = True
                            LOGGER.info(
                                "Successfully downloaded %s using confluence session", title
                            )
                        else:
                            LOGGER.warning("Got HTML content for %s, creating placeholder", title)
                    except Exception as e:
                        LOGGER.warning("Confluence session download failed for %s: %s", title, e)

                # 处理下载结果
                if download_success and response:
                    # 成功下载，保存文件
                    file_path = output_dir / local_filename
                    with open(file_path, "wb") as f:
                        f.write(response.content)
                else:
                    # 下载失败，创建占位符
                    LOGGER.warning("Creating placeholder for %s", title)

                    if media_type == "application/vnd.jgraph.mxfile":
                        # 创建drawio文件占位符
                        file_path = output_dir / local_filename
                        with open(file_path, "w", encoding="utf-8") as f:
                            f.write(f"<!-- Placeholder for draw.io diagram: {title} -->\n")
                            f.write("<!-- Original file could not be downloaded -->\n")

                        # 创建PNG占位符
                        png_path = output_dir / f"{title}.png"
                        self.create_placeholder_png(title, png_path)

                    elif media_type.startswith("image/"):
                        # 为图片创建占位符
                        file_path = output_dir / local_filename
                        # 从文件名去掉扩展名作为标题
                        clean_title = title
                        for ext in [".png", ".jpg", ".jpeg", ".gif"]:
                            if clean_title.endswith(ext):
                                clean_title = clean_title[: -len(ext)]
                                break
                        self.create_placeholder_png(clean_title, file_path)
                    else:
                        # 其他文件类型，创建文本占位符
                        file_path = output_dir / local_filename
                        with open(file_path, "w", encoding="utf-8") as f:
                            f.write(f"Placeholder for {title}\n")
                            f.write(f"Media type: {media_type}\n")

            except Exception as e:
                LOGGER.warning("Failed to process %s: %s", title, str(e))
                continue

            # 创建映射关系（无论是否下载成功都创建，因为可能有占位符）
            attachment_mapping[attachment_id] = {
                "title": title,
                "local_filename": local_filename,
                "markdown_ref": markdown_ref,
                "local_path": f"{page_id}_attach/{markdown_ref}",
                "file_path": file_path,
                "media_type": media_type,
            }

            LOGGER.info("Processed: %s -> %s (%s)", title, local_filename, media_type)

        return attachment_mapping

    def download_url_images(self, output_dir: Path) -> None:
        """
        下载通过URL引用的图片
        """
        if not self._url_images:
            return

        LOGGER.info("Downloading %s URL images...", len(self._url_images))

        for filename, url in self._url_images.items():
            try:
                # 尝试使用Chrome cookies下载
                response = None
                download_success = False

                if self.session_cookies:
                    try:
                        response = requests.get(
                            url, cookies=self.session_cookies, timeout=REQUEST_TIMEOUT_SECONDS
                        )
                        response.raise_for_status()

                        # 检查是否是HTML内容（登录页面）
                        content_type = response.headers.get("content-type", "").lower()
                        if "text/html" not in content_type:
                            download_success = True
                            LOGGER.info("Successfully downloaded %s using Chrome cookies", filename)
                        else:
                            LOGGER.warning(
                                "Chrome cookies failed for %s, got HTML content", filename
                            )
                    except Exception as e:
                        LOGGER.warning("Chrome cookies download failed for %s: %s", filename, e)

                # 如果Chrome cookies失败，尝试直接下载
                if not download_success:
                    try:
                        headers = {
                            "User-Agent": (
                                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                                "AppleWebKit/537.36"
                            )
                        }
                        response = requests.get(
                            url, headers=headers, timeout=REQUEST_TIMEOUT_SECONDS
                        )
                        response.raise_for_status()

                        content_type = response.headers.get("content-type", "").lower()
                        if "text/html" not in content_type:
                            download_success = True
                            LOGGER.info("Successfully downloaded %s directly", filename)
                        else:
                            LOGGER.warning(
                                "Direct download failed for %s, got HTML content", filename
                            )
                    except Exception as e:
                        LOGGER.warning("Direct download failed for %s: %s", filename, e)

                # 保存文件
                if download_success and response:
                    file_path = output_dir / filename
                    with open(file_path, "wb") as f:
                        f.write(response.content)
                    LOGGER.info("Saved URL image: %s", filename)
                else:
                    # 创建占位符图片
                    LOGGER.warning("Creating placeholder for URL image: %s", filename)
                    file_path = output_dir / filename
                    clean_title = filename
                    for ext in [".png", ".jpg", ".jpeg", ".gif", ".webp"]:
                        if clean_title.lower().endswith(ext):
                            clean_title = clean_title[: -len(ext)]
                            break
                    self.create_placeholder_png(clean_title, file_path)

            except Exception as e:
                LOGGER.warning("Failed to process URL image %s: %s", filename, str(e))

        # 清理临时存储
        self._url_images = {}

    def parse_confluence_macros(
        self, html_content: str, attachment_mapping: dict[str, dict[str, Any]]
    ) -> str:
        """
        解析Confluence宏并替换为Markdown图片引用
        """
        soup = BeautifulSoup(html_content, "html.parser")

        # 处理drawio宏
        drawio_macros = soup.find_all("ac:structured-macro", {"ac:name": "drawio"})
        for macro in drawio_macros:
            diagram_name_param = macro.find("ac:parameter", {"ac:name": "diagramName"})
            if diagram_name_param:
                diagram_name = diagram_name_param.get_text()

                # 查找对应的附件
                matching_attachment = None
                for _att_id, att_info in attachment_mapping.items():
                    if att_info["title"] == diagram_name:
                        matching_attachment = att_info
                        break

                if matching_attachment:
                    # 替换为图片标签 - 使用markdown_ref
                    img_tag = soup.new_tag("img")
                    img_tag["src"] = matching_attachment["local_path"]
                    img_tag["alt"] = diagram_name
                    macro.replace_with(img_tag)
                else:
                    # 如果找不到附件，用文本替代
                    macro.replace_with(f"[Diagram: {diagram_name}]")

        # 处理其他可能的图片宏
        image_macros = soup.find_all("ac:structured-macro", {"ac:name": "image"})
        for macro in image_macros:
            # 查找图片参数
            attachment_param = macro.find("ri:attachment")
            if attachment_param:
                filename = attachment_param.get("ri:filename")
                if filename:
                    # 查找对应的附件
                    matching_attachment = None
                    for _att_id, att_info in attachment_mapping.items():
                        if att_info["title"] == filename:
                            matching_attachment = att_info
                            break

                    if matching_attachment:
                        img_tag = soup.new_tag("img")
                        img_tag["src"] = matching_attachment["local_path"]
                        img_tag["alt"] = filename
                        macro.replace_with(img_tag)

        # 移除TOC宏，因为Markdown通常不需要
        toc_macros = soup.find_all("ac:structured-macro", {"ac:name": "toc"})
        for macro in toc_macros:
            macro.replace_with("")

        # 处理代码块宏 (code macro)
        code_macros = soup.find_all("ac:structured-macro", {"ac:name": "code"})
        for idx, macro in enumerate(code_macros):
            # 获取语言参数
            language_param = macro.find("ac:parameter", {"ac:name": "language"})
            language = language_param.get_text().strip() if language_param else ""

            # 获取代码内容
            code_body = macro.find("ac:plain-text-body")
            if code_body:
                # 获取CDATA中的代码内容
                code_content = code_body.get_text()

                # 使用简单的占位符格式（不含下划线，避免被转义）
                placeholder_id = f"CODEBLOCKPLACEHOLDER{idx}END"
                markdown_code = f"\n\n```{language}\n{code_content}\n```\n\n"

                # 存储代码块内容到临时字典
                self._code_blocks[placeholder_id] = markdown_code

                # 用占位符替换宏
                macro.replace_with(placeholder_id)
            else:
                # 如果没有代码内容，移除宏
                macro.decompose()

        return str(soup)

    def clean_cell_content(self, cell: Tag) -> None:
        """
        清理单元格内容，移除样式但保留文本和链接
        """
        # 移除单元格内的div.content-wrapper等包装元素，保留内容
        for wrapper in cell.find_all("div", class_="content-wrapper"):
            wrapper.unwrap()

        # 移除所有span的样式属性，只保留文本
        for span in cell.find_all("span"):
            span.attrs = {}

        # 移除p标签的所有属性
        for p in cell.find_all("p"):
            p.attrs = {}

        # 移除br标签，替换为空格
        for br in cell.find_all("br"):
            br.replace_with(" ")

        # 移除a标签的样式属性，只保留href和title
        for a in cell.find_all("a"):
            href = a.get("href")
            title = a.get("title")
            a.attrs = {}
            if href:
                a["href"] = href
            if title:
                a["title"] = title

        # 处理ac:structured-macro (status宏)，转换为简单文本
        for macro in cell.find_all("ac:structured-macro"):
            macro_name = macro.get("ac:name", "")
            if macro_name == "status":
                # 获取status的标题
                title_param = macro.find("ac:parameter", {"ac:name": "title"})
                if title_param:
                    status_text = title_param.get_text().strip()
                    macro.replace_with(f"[{status_text}]")
                else:
                    macro.decompose()
            else:
                macro.decompose()

    def expand_rowspan_colspan(self, table: Tag, soup: BeautifulSoup) -> Tag:
        """
        展开rowspan和colspan，用相同的值填充合并的单元格
        这样表格就可以转换为标准的Markdown表格
        """
        # 移除colgroup（列宽定义）
        for colgroup in table.find_all("colgroup"):
            colgroup.decompose()

        # 获取所有行（只获取直接子元素中的tr，避免嵌套表格干扰）
        tbody = table.find("tbody")
        thead = table.find("thead")

        rows: list[Tag] = []
        if isinstance(thead, Tag):
            rows.extend(thead.find_all("tr", recursive=False))
        if isinstance(tbody, Tag):
            rows.extend(tbody.find_all("tr", recursive=False))
        if not rows:
            rows = table.find_all("tr", recursive=False)

        if not rows:
            return table

        # 首先清理所有单元格内容
        for cell in table.find_all(["th", "td"]):
            self.clean_cell_content(cell)

        # 构建一个二维数组来跟踪单元格占用情况
        # 每个元素是 (cell_content, is_header)
        grid: list[list[tuple[str, bool] | None]] = []
        max_cols = 0

        # 首先计算最大列数（考虑已有的rowspan占用）
        temp_grid: list[list[bool]] = []
        for _ in range(len(rows)):
            temp_grid.append([])

        for row_idx, row in enumerate(rows):
            cells = row.find_all(["th", "td"], recursive=False)
            col_idx = 0

            for cell in cells:
                # 跳过已被rowspan占用的列
                while col_idx < len(temp_grid[row_idx]) and temp_grid[row_idx][col_idx]:
                    col_idx += 1

                rowspan = int(cell.get("rowspan", 1))
                colspan = int(cell.get("colspan", 1))

                # 标记占用的位置
                for r in range(rowspan):
                    for c in range(colspan):
                        target_row = row_idx + r
                        target_col = col_idx + c
                        if target_row < len(temp_grid):
                            while len(temp_grid[target_row]) <= target_col:
                                temp_grid[target_row].append(False)
                            temp_grid[target_row][target_col] = True

                col_idx += colspan

            max_cols = max(max_cols, len(temp_grid[row_idx]))

        # 确保所有行有相同的列数
        for row in temp_grid:
            max_cols = max(max_cols, len(row))

        # 初始化grid
        for _ in range(len(rows)):
            grid.append([None] * max_cols)

        # 填充grid
        for row_idx, row in enumerate(rows):
            cells = row.find_all(["th", "td"], recursive=False)
            col_idx = 0

            for cell in cells:
                # 跳过已被rowspan占用的列
                while col_idx < max_cols and grid[row_idx][col_idx] is not None:
                    col_idx += 1

                if col_idx >= max_cols:
                    break

                rowspan = int(cell.get("rowspan", 1))
                colspan = int(cell.get("colspan", 1))
                is_header = cell.name == "th"

                # 获取单元格内容（保留内部HTML结构用于转换）
                cell_content = "".join(str(child) for child in cell.children).strip()

                # 填充所有被此单元格占用的位置
                for r in range(rowspan):
                    for c in range(colspan):
                        if row_idx + r < len(grid) and col_idx + c < max_cols:
                            grid[row_idx + r][col_idx + c] = (cell_content, is_header)

                col_idx += colspan

        # 根据grid重建表格
        # 清空原表格内容
        for row in rows:
            row.decompose()

        # 移除thead和tbody
        if isinstance(thead, Tag):
            thead.decompose()
        if isinstance(tbody, Tag):
            tbody.decompose()

        # 重建行，直接添加到table
        for row_idx, row_data in enumerate(grid):
            new_row = soup.new_tag("tr")

            for _col_idx, cell_data in enumerate(row_data):
                if cell_data is None:
                    # 空单元格
                    cell_content = ""
                    is_header = row_idx == 0
                else:
                    cell_content, is_header = cell_data

                # 创建单元格
                tag_name = "th" if is_header else "td"
                new_cell = soup.new_tag(tag_name)

                # 解析内容并添加
                if cell_content:
                    # 使用BeautifulSoup解析内容
                    content_soup = BeautifulSoup(cell_content, "html.parser")
                    for child in list(content_soup.children):
                        new_cell.append(child)

                new_row.append(new_cell)

            table.append(new_row)

        # 移除表格的所有属性
        table.attrs = {}

        return table

    def handle_complex_tables(self, html_content: str) -> str:
        """
        处理表格：展开rowspan/colspan，使其可以转换为Markdown表格
        对于嵌套表格，保留为简化的HTML
        """
        soup = BeautifulSoup(html_content, "html.parser")

        # 查找所有表格
        tables = soup.find_all("table")

        for table in tables:
            # 检查是否包含嵌套表格
            has_nested_table = table.find("table")

            if has_nested_table:
                # 嵌套表格无法转换为Markdown，保持HTML格式但简化样式
                table["data-complex-table"] = "true"
                # 简化样式
                for colgroup in table.find_all("colgroup"):
                    colgroup.decompose()
                for cell in table.find_all(["th", "td"]):
                    self.clean_cell_content(cell)
                    cell.attrs = {}
                for tr in table.find_all("tr"):
                    tr.attrs = {}
                for section in table.find_all(["thead", "tbody"]):
                    section.attrs = {}
                table.attrs = {"data-complex-table": "true"}
                LOGGER.info("Found nested table, will preserve as simplified HTML")
            else:
                # 检查是否包含rowspan或colspan
                has_rowspan = table.find("td", attrs={"rowspan": True}) or table.find(
                    "th", attrs={"rowspan": True}
                )
                has_colspan = table.find("td", attrs={"colspan": True}) or table.find(
                    "th", attrs={"colspan": True}
                )

                if has_rowspan or has_colspan:
                    # 展开rowspan和colspan
                    self.expand_rowspan_colspan(table, soup)
                    LOGGER.info("Expanded rowspan/colspan in table, will convert to Markdown")
                else:
                    # 普通表格，只需清理样式
                    for colgroup in table.find_all("colgroup"):
                        colgroup.decompose()
                    for cell in table.find_all(["th", "td"]):
                        self.clean_cell_content(cell)
                        cell.attrs = {}
                    for tr in table.find_all("tr"):
                        tr.attrs = {}
                    for section in table.find_all(["thead", "tbody"]):
                        section.attrs = {}
                    table.attrs = {}

        return str(soup)

    def process_confluence_users_and_dates(self, html_content: str, page_id: int) -> str:
        """
        处理Confluence中的用户@标签、日期组件和嵌入图片
        """
        soup = BeautifulSoup(html_content, "html.parser")

        # 处理用户@标签
        user_tags = soup.find_all("ri:user")
        for user_tag in user_tags:
            userkey = user_tag.get("ri:userkey")
            if userkey:
                try:
                    # 获取用户信息
                    user_dict = self.confluence.get_user_details_by_userkey(  # type: ignore[no-untyped-call]
                        userkey
                    )
                    display_name = user_dict.get("displayName", "")
                    username = user_dict.get("username", "")
                    user_text = f"{display_name}({username})"

                    # 创建文本节点替换用户标签
                    user_text_node = soup.new_string(user_text)  # type: ignore[no-untyped-call]

                    # 查找包含用户标签的ac:link父元素
                    ac_link = user_tag.find_parent("ac:link")
                    if ac_link:
                        ac_link.replace_with(user_text_node)
                    else:
                        user_tag.replace_with(user_text_node)

                    LOGGER.info("Converted user %s to %s", userkey, user_text)

                except Exception as e:
                    LOGGER.warning("Failed to get user info for %s: %s", userkey, e)
                    # 如果获取用户信息失败，使用userkey作为占位符
                    user_tag.replace_with(f"[User:{userkey}]")

        # 处理日期组件
        time_tags = soup.find_all("time")
        for time_tag in time_tags:
            datetime_value = time_tag.get("datetime")
            if isinstance(datetime_value, str):
                # 直接使用datetime值替换time标签
                time_tag.replace_with(datetime_value)
                LOGGER.info("Converted time tag to %s", datetime_value)

        # 处理嵌入图片 <ac:image><ri:attachment ri:filename="xxx.png" /></ac:image>
        # 或者 <ac:image><ri:url ri:value="https://..." /></ac:image>
        ac_image_tags = soup.find_all("ac:image")
        for ac_image in ac_image_tags:
            # 首先检查是否是ri:attachment类型（本地附件）
            ri_attachment = ac_image.find("ri:attachment")
            if ri_attachment:
                filename = ri_attachment.get("ri:filename")
                if isinstance(filename, str) and filename:
                    # 创建Markdown图片语法
                    # 提取图片alt文本（如果没有就使用文件名）
                    alt_text = (
                        filename.replace(".png", "")
                        .replace(".jpg", "")
                        .replace(".jpeg", "")
                        .replace(".gif", "")
                    )

                    # 创建Markdown图片引用
                    img_markdown = f"![{alt_text}]({page_id}_attach/{filename})"

                    # 替换整个ac:image标签
                    ac_image.replace_with(img_markdown)
                    LOGGER.info("Converted embedded image: %s", filename)
                continue

            # 检查是否是ri:url类型（外部链接图片）
            ri_url = ac_image.find("ri:url")
            if ri_url:
                image_url = ri_url.get("ri:value")
                if isinstance(image_url, str) and image_url:
                    # 从URL中提取文件名
                    parsed_url = urlparse(image_url)
                    url_filename = unquote(parsed_url.path.split("/")[-1])

                    # 如果文件名包含查询参数，去掉它们
                    if "?" in url_filename:
                        url_filename = url_filename.split("?")[0]

                    # 确保文件名有效
                    if not url_filename or url_filename == "":
                        url_filename = f"image_{hash(image_url) % 10000}.png"

                    # 存储需要下载的URL图片信息
                    self._url_images[url_filename] = image_url

                    # 提取图片alt文本
                    alt_text = (
                        url_filename.replace(".png", "")
                        .replace(".jpg", "")
                        .replace(".jpeg", "")
                        .replace(".gif", "")
                    )

                    # 创建Markdown图片引用（使用本地路径）
                    img_markdown = f"![{alt_text}]({page_id}_attach/{url_filename})"

                    # 替换整个ac:image标签
                    ac_image.replace_with(img_markdown)
                    LOGGER.info("Found URL image: %s -> %s", url_filename, image_url)

        # 处理页面链接 <ac:link><ri:page ri:content-title="页面标题" /></ac:link>
        page_links = soup.find_all("ri:page")
        for page_link in page_links:
            content_title = page_link.get("ri:content-title")
            if content_title:
                try:
                    # 优先使用链接目标页面的space_key，如果没有则使用当前页面的space_key
                    space_key = page_link.get("ri:space-key") or self.current_space_key

                    if space_key:
                        # 通过页面标题和空间ID获取页面ID
                        target_page_id = self.confluence.get_page_id(  # type: ignore[no-untyped-call]
                            space_key, content_title
                        )

                        if target_page_id:
                            # 创建完整的页面链接
                            base_url = self.confluence_url.rstrip("/")
                            page_url = f"{base_url}/pages/viewpage.action?pageId={target_page_id}"
                            link_markdown = f"[{content_title}]({page_url})"

                            LOGGER.info("Converted page link: %s -> %s", content_title, page_url)
                        else:
                            # 如果找不到页面ID，使用纯文本链接
                            link_markdown = f"[{content_title}]"
                            LOGGER.warning(
                                "Could not find page ID for '%s', using text link", content_title
                            )
                    else:
                        # 如果没有space_key，使用纯文本链接
                        link_markdown = f"[{content_title}]"
                        LOGGER.warning(
                            "No space_key available for '%s', using text link", content_title
                        )

                except Exception as e:
                    LOGGER.warning("Failed to get page ID for '%s': %s", content_title, e)
                    # 如果获取页面ID失败，使用纯文本链接
                    link_markdown = f"[{content_title}]"

                # 查找包含页面链接的ac:link父元素
                ac_link = page_link.find_parent("ac:link")
                if ac_link:
                    ac_link.replace_with(link_markdown)
                else:
                    page_link.replace_with(link_markdown)

        # 处理任务列表 <ac:task-list>
        task_lists = soup.find_all("ac:task-list")
        for task_list in task_lists:
            tasks = task_list.find_all("ac:task")
            task_texts = []

            for task in tasks:
                task_body_tag = task.find("ac:task-body")
                if task_body_tag:
                    task_text = task_body_tag.get_text(strip=True)
                    task_texts.append(task_text)

            if task_texts:
                # 使用特殊分隔符连接任务，便于后处理替换为 <br>
                # 检查是否在表格内
                parent_table = task_list.find_parent("table")
                full_list_text = " ||| ".join(task_texts) if parent_table else "\n".join(task_texts)

                task_list.replace_with(full_list_text)
                LOGGER.info("Converted task list with %s items", len(task_texts))

        return str(soup)

    def html_to_markdown(self, html_content: str, page_id: int) -> str:
        """
        转换HTML为Markdown
        """
        # 首先处理用户@标签和日期组件
        processed_html = self.process_confluence_users_and_dates(html_content, page_id)

        # 检测并标记复杂表格（包含rowspan或colspan的表格）
        processed_html = self.handle_complex_tables(processed_html)

        # 分离复杂表格和普通内容
        soup = BeautifulSoup(processed_html, "html.parser")
        table_placeholders = {}

        # 临时替换复杂表格为占位符
        tables = soup.find_all("table", attrs={"data-complex-table": "true"})
        for i, table in enumerate(tables):
            placeholder = f"COMPLEXTABLEPLACEHOLDER{i}ENDPLACEHOLDER"
            table_placeholders[placeholder] = str(table)
            table.replace_with(placeholder)

        # 转换其余内容为Markdown
        markdown = markdownify(
            str(soup),
            heading_style="ATX",  # 使用#格式的标题
            bullets="*",  # 使用*作为列表符号
            strip=["script", "style"],  # 移除script和style标签
        )

        # 将复杂表格替换回HTML格式
        for placeholder, table_html in table_placeholders.items():
            # 清理表格HTML，移除data-complex-table属性
            table_soup = BeautifulSoup(table_html, "html.parser")
            table_tag = table_soup.find("table")
            if isinstance(table_tag, Tag) and table_tag.get("data-complex-table"):
                del table_tag["data-complex-table"]
            cleaned_table = str(table_soup)
            markdown = markdown.replace(placeholder, f"\n\n{cleaned_table}\n\n")

        # 将代码块占位符替换回Markdown代码块
        for placeholder, code_markdown in self._code_blocks.items():
            markdown = markdown.replace(placeholder, code_markdown)
        # 清理临时存储
        self._code_blocks = {}

        # 清理多余的空行
        markdown = re.sub(r"\n\s*\n\s*\n", "\n\n", markdown)

        # 后处理：在表格单元格中，将 ||| 替换为 <br> 以实现换行
        # 使用全局替换，将所有 ||| 替换为 <br>
        markdown = markdown.replace(" ||| ", "<br>")

        return markdown.strip()
