from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

# 若 PATH 中找不到 Chrome/Edge，可设为浏览器可执行文件绝对路径（如 Edge 的 msedge.exe）
CHROME_PDF_ENV = "STRATEGIC_REPORT_PDF_BROWSER"


def inject_page_numbers_into_html(html: str) -> str:
    """
    在导出 PDF 前为每个 `<section class="page">` … `</section>` 闭合前插入页码块。
    支持内层嵌套的 `<section class="page-section">` 等，按深度配对最外层 page。
    """
    token = '<section class="page"'
    out: list[str] = []
    pos = 0
    page_n = 1
    while True:
        idx = html.find(token, pos)
        if idx == -1:
            out.append(html[pos:])
            break
        out.append(html[pos:idx])
        gt = html.find(">", idx)
        if gt == -1:
            raise RuntimeError("malformed html: section.page 缺少 >")
        i = gt + 1
        depth = 1
        while depth > 0 and i < len(html):
            o = html.find("<section", i)
            c = html.find("</section>", i)
            if c == -1:
                raise RuntimeError("malformed html: 未闭合的 section")
            if o != -1 and o < c:
                depth += 1
                gt2 = html.find(">", o)
                if gt2 == -1:
                    raise RuntimeError("malformed html: section 缺少 >")
                i = gt2 + 1
            else:
                depth -= 1
                if depth == 0:
                    inner = html[idx:c]
                    close = html[c : c + len("</section>")]
                    out.append(inner + f'<div class="page-no">{page_n}</div>' + close)
                    page_n += 1
                    pos = c + len("</section>")
                    break
                i = c + len("</section>")
        else:
            raise RuntimeError("malformed html: section.page 深度未归零")
    return "".join(out)


def find_chromium_pdf_executable() -> str | None:
    """返回可用于 `--print-to-pdf` 的 Chrome / Edge / Chromium 可执行文件路径。"""
    env = (os.environ.get(CHROME_PDF_ENV) or "").strip().strip('"')
    if env and Path(env).is_file():
        return env
    for name in (
        "chrome",
        "google-chrome",
        "google-chrome-stable",
        "chromium",
        "chromium-browser",
        "msedge",
    ):
        p = shutil.which(name)
        if p and Path(p).is_file():
            return p
    for base in (
        os.environ.get("PROGRAMFILES", r"C:\Program Files"),
        os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"),
    ):
        for rel in (
            r"Google\Chrome\Application\chrome.exe",
            r"Microsoft\Edge\Application\msedge.exe",
        ):
            exe = Path(base) / rel
            if exe.is_file():
                return str(exe)
    return None


def _try_chromium_print_to_pdf(chrome_exe: str, html_file: Path, pdf_out: Path) -> bool:
    """使用无头 Chromium 将本地 HTML 打印为 PDF。成功返回 True。"""
    html_uri = html_file.resolve().as_uri()
    pdf_arg = f"--print-to-pdf={pdf_out.resolve()}"
    last_err: Exception | None = None
    for headless in ("--headless=new", "--headless"):
        try:
            subprocess.run(
                [
                    chrome_exe,
                    headless,
                    "--disable-gpu",
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    # 去掉 Chrome/Edge 默认的日期、标题、URL、页码等打印页眉页脚
                    "--no-pdf-header-footer",
                    pdf_arg,
                    html_uri,
                ],
                check=True,
                capture_output=True,
                timeout=180,
                text=True,
            )
        except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
            last_err = e
            continue
        if pdf_out.is_file() and pdf_out.stat().st_size > 0:
            return True
    if last_err is not None:
        raise RuntimeError(f"Chromium/Edge 打印 PDF 失败: {last_err}") from last_err
    return False


class PdfExportService:
    def export(self, html_path: Path) -> Path:
        html_path = Path(html_path)
        output = html_path.with_suffix(".pdf")
        raw = html_path.read_text(encoding="utf-8")
        # 不在 PDF 中注入版心页码（避免出现「—1—」式页脚）；需要页码时可改回 inject_page_numbers_into_html(raw)
        pdf_html = raw

        weasy_err: str | None = None
        try:
            from weasyprint import HTML  # type: ignore

            base = str(html_path.parent.resolve())
            HTML(string=pdf_html, base_url=base).write_pdf(str(output))
            return output
        except ImportError as e:
            weasy_err = f"WeasyPrint 未安装或无法导入: {e}"
        except Exception as e:
            weasy_err = f"WeasyPrint 导出失败（Windows 上多为缺少 GTK/Pango 运行库）: {e}"

        tmp = html_path.with_name(html_path.stem + "_pdf_print.html")
        tmp.write_text(pdf_html, encoding="utf-8")
        try:
            wkhtml = shutil.which("wkhtmltopdf")
            if wkhtml:
                subprocess.run(
                    [wkhtml, "--print-media-type", str(tmp), str(output)],
                    check=True,
                )
                return output

            chrome = find_chromium_pdf_executable()
            if chrome:
                if output.exists():
                    output.unlink(missing_ok=True)
                if _try_chromium_print_to_pdf(chrome, tmp, output):
                    return output
        finally:
            if tmp.exists():
                tmp.unlink(missing_ok=True)

        lines = [
            "未找到可用的 PDF 导出后端。",
            "",
            "可任选其一：",
            "1) 安装并配置 WeasyPrint 所需系统库（见 https://doc.courtbouillon.org/weasyprint/stable/first_steps.html ）；",
            "2) 安装 wkhtmltopdf 并加入 PATH；",
            "3) 安装 Google Chrome 或 Microsoft Edge；或设置环境变量 "
            + CHROME_PDF_ENV
            + " 为浏览器可执行文件路径。",
        ]
        if weasy_err:
            lines.insert(1, weasy_err)
            lines.insert(2, "")
        raise RuntimeError("\n".join(lines))
