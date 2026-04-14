# 战投月报生成器

<div align="center">

**Strategic Investment Monthly Report** · 固定版式 · 检索 + LLM 润色 · HTML / PDF 一键输出

[![Python](https://img.shields.io/badge/python-≥3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![uv](https://img.shields.io/badge/package%20manager-uv-915CFF)](https://github.com/astral-sh/uv)
[![PySide6](https://img.shields.io/badge/GUI-PySide6-41CD52?logo=qt&logoColor=white)](https://wiki.qt.io/Qt_for_Python)

</div>

---

面向**战略投资 / 战投部门**的桌面工具：按既定栏目自动检索公开信息，经大模型整理与加粗关键表述后，套入 **Jinja2 + CSS** 版心生成月报 HTML，并支持导出 **PDF**（含页码注入与市场监控图表页）。

```mermaid
flowchart LR
  subgraph input [输入]
    A[公司列表与业务推测]
    B[补充需求]
    C[兼容 OpenAI 的 API]
  end
  subgraph pipeline [流水线]
    D[DDGS 检索]
    E[LLM 重排与润色]
    F[Matplotlib 图表]
  end
  subgraph output [输出]
    G[output/*.html]
    H[PDF 多后端导出]
  end
  A --> D
  B --> D
  C --> E
  D --> E
  E --> G
  F --> G
  G --> H
```

---

## 功能一览

| 模块 | 说明 |
|------|------|
| **月报生成** | 国内宏观、农业经营、资管市场、安全应急、省企动态等栏目；条数由 `config/report_schema.json` 约束 |
| **检索策略** | 行业/政策向关键词检索，弱化「公司名 + 板块」通稿；可选 LLM 重排候选 |
| **战投部解读** | 首页导语 + 三分点（版式按正文长度在横排三栏 / 竖向总分间自动选择） |
| **业务上下文** | 设置页维护各公司「近期业务推测」文本；生成时优先采用已保存内容 |
| **市场监控** | 内置图表生成，打印/PDF 中与正文分页 |
| **导出 PDF** | 依次尝试 WeasyPrint → wkhtmltopdf → Chrome / Edge 无头打印；导出前注入版心页码 |
| **记录与附件** | 历史 HTML 记录、业务推测附件路径等本地持久化 |

---

## 环境要求

- **Python 3.11+**（`pyproject.toml` 已声明）
- 推荐使用 **[uv](https://github.com/astral-sh/uv)** 管理依赖与虚拟环境

---

## 快速开始

```powershell
cd strategic_Investment_monthly_report
uv sync
uv run python -m app.main
```

首次运行会在项目下创建：

- `data/settings.json` — API、模型、公司列表、各公司业务推测等  
- `data/records.json` — 生成记录元数据  
- `output/` — 每次生成的 HTML 及复制出的 `styles.css`

在 **设置** 页填写 **API Key**、**Base URL**、**模型名**（兼容 OpenAI Chat Completions 的供应商即可），保存后再到 **月报生成** 页选择公司与补充需求，点击 **一键生成本月月报**。

---

## PDF 导出说明

导出时按顺序尝试：

1. **WeasyPrint**（需系统 GTK/Pango 等库，Linux 较易；Windows 常需额外配置）  
2. **wkhtmltopdf**（需在 `PATH` 中）  
3. **Google Chrome / Microsoft Edge** 无头 `--print-to-pdf`（Windows 常见；已加 `--no-pdf-header-footer` 去掉浏览器默认页眉页脚）

若浏览器不在默认路径，可设置环境变量 **`STRATEGIC_REPORT_PDF_BROWSER`** 为浏览器可执行文件的绝对路径。

当前默认 **不在 HTML 中注入版心底部页码**（避免出现「—1—」式装饰）；若需页码可在 `pdf_export_service` 中改回调用 `inject_page_numbers_into_html`。

---

## 开发与测试

```powershell
uv run pytest
```

测试覆盖新闻流水线、报告构建、PDF 导出（含可选页码注入单测）、设置持久化、图表生成等核心路径。

---

## 目录结构（摘要）

```
strategic_Investment_monthly_report/
├── app/
│   ├── main.py                 # PySide6 主窗口与导航
│   ├── services/               # 检索、LLM、报告构建、PDF、图表等
│   ├── ui/pages/               # 生成页 / 记录页 / 设置页
│   ├── storage/                # settings / records
│   └── threads/                # 后台生成与业务推测
├── config/
│   └── report_schema.json      # 各栏目条数
├── templates/report_v1/      # report.html + styles.css
├── data/                       # 运行时配置与记录（已 .gitignore，克隆后首次运行自动创建）
├── output/                     # 生成物输出目录（已 .gitignore）
├── tests/
├── pyproject.toml
└── README.md
```

---

## 许可证与声明

本项目为内部工具向实现；使用第三方 **DDGS 检索** 与 **大模型 API** 时，请遵守各服务条款与数据合规要求。生成内容仅供研究辅助，**重要结论请以原始权威来源为准**。

---

<div align="center">

*版式与流水线会持续迭代，欢迎通过 Issue / 内部流程反馈版心与文案需求。*

</div>
