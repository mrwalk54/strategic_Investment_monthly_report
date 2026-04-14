from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


class MarketChartService:
    def __init__(self, output_root: Path) -> None:
        self.output_root = Path(output_root)

    def generate(self) -> list[dict]:
        charts_dir = self.output_root / "assets" / "charts"
        charts_dir.mkdir(parents=True, exist_ok=True)

        titles = [
            "全国能繁母猪存栏（万头）",
            "猪肉平均批发价（元/公斤）",
            "全国仔猪市场价（元/公斤）",
            "牦牛平均批发价（元/公斤）",
            "桶装菜籽油零售价（元/升）",
            "主要农产品价格跟踪（元/吨）",
            "全国一级市场投融资情况",
            "2025年全国GDP前十省/市",
        ]
        rng = np.random.default_rng(42)
        x = np.arange(12)

        result: list[dict] = []
        for idx, title in enumerate(titles, start=1):
            y = np.cumsum(rng.normal(0, 1, size=12)) + rng.uniform(20, 60)
            fig, ax = plt.subplots(figsize=(5.1, 2.7), dpi=120)
            ax.plot(x, y, color="#b9001f", linewidth=2)
            ax.grid(alpha=0.2)
            ax.set_title(title, fontsize=11, fontweight="bold")
            ax.tick_params(labelsize=8)
            chart_path = charts_dir / f"chart_{idx}.png"
            fig.tight_layout()
            fig.savefig(chart_path)
            plt.close(fig)

            result.append({"title": title, "path": str(chart_path)})
        return result
