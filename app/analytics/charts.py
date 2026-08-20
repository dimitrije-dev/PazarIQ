from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from app.analytics.comparison import has_valid_price, retailer_index_series


INK = "#17201C"
MUTED = "#66736D"
GREEN = "#58A97C"
MINT = "#78C6A3"
RED = "#E56B6F"
BORDER = "#E4EAE7"


def _style(ax) -> None:
    ax.set_facecolor("white")
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(axis="both", colors=MUTED, labelsize=9)
    ax.grid(axis="x", color=BORDER, linewidth=.8)
    ax.set_axisbelow(True)


def _save(fig, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150, bbox_inches="tight", facecolor="white", pad_inches=.25)
    plt.close(fig)
    return path


def retailer_index_chart(rows: list[dict], path: Path) -> Path:
    ordered = sorted((row for row in rows if row.get("price_index") is not None), key=lambda row: row["price_index"])
    labels = [str(row["retailer"])[:30] for row in ordered][::-1]
    values = [float(row["price_index"]) for row in ordered][::-1]
    fig, ax = plt.subplots(figsize=(8.4, max(2.6, .48 * len(labels) + 1.2)))
    bars = ax.barh(labels, values, color=MINT, height=.58)
    ax.axvline(100, color=MUTED, linewidth=1, linestyle="--")
    _style(ax)
    ax.set_title("Retailer comparison", loc="left", fontsize=15, fontweight="bold", color=INK, pad=16)
    ax.set_xlabel("Price index — 100 is the cheapest comparable basket", color=MUTED, labelpad=10)
    ax.set_xlim(98, max(values + [102]) + 4)
    for bar, value in zip(bars, values):
        ax.text(value + .35, bar.get_y() + bar.get_height() / 2, f"{value:.1f}", va="center", color=INK, fontsize=9, fontweight="bold")
    return _save(fig, path)


def price_opportunities(current: list[dict]) -> list[dict]:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for row in current:
        if has_valid_price(row):
            grouped[str(row.get("ean") or row.get("product_id") or row.get("product_name"))].append(row)
    opportunities = []
    for rows in grouped.values():
        if len({row["retailer"] for row in rows}) < 2:
            continue
        ordered = sorted(rows, key=lambda row: float(row["effective_price"]))
        cheapest, highest = ordered[0], ordered[-1]
        spread = float(highest["effective_price"]) - float(cheapest["effective_price"])
        if spread > 0:
            opportunities.append({"product": cheapest["product_name"], "minimum": float(cheapest["effective_price"]), "maximum": float(highest["effective_price"]), "spread": spread})
    return sorted(opportunities, key=lambda row: row["spread"], reverse=True)


def savings_chart(current: list[dict], path: Path) -> Path:
    selected = price_opportunities(current)[:8][::-1]
    labels = [str(row["product"])[:36] for row in selected]
    minimums = [row["minimum"] for row in selected]
    maximums = [row["maximum"] for row in selected]
    positions = list(range(len(selected)))
    fig, ax = plt.subplots(figsize=(8.4, max(3, .58 * len(selected) + 1.3)))
    ax.barh([value - .17 for value in positions], minimums, height=.3, color=GREEN, label="Cheapest")
    ax.barh([value + .17 for value in positions], maximums, height=.3, color="#D9E1DD", label="Highest")
    ax.set_yticks(positions, labels)
    _style(ax)
    ax.set_title("Where comparing retailers saves the most", loc="left", fontsize=15, fontweight="bold", color=INK, pad=16)
    ax.set_xlabel("Price (RSD)", color=MUTED, labelpad=10)
    ax.legend(frameon=False, ncol=2, loc="upper center", bbox_to_anchor=(.5, -.2))
    for position, row in zip(positions, selected):
        ax.text(row["maximum"] + max(maximums) * .015, position, f"save {row['spread']:.0f}", va="center", color=INK, fontsize=8, fontweight="bold")
    return _save(fig, path)


def price_changes_chart(rows: list[dict], path: Path) -> Path:
    selected = sorted((row for row in rows if row.get("percentage_change") is not None and abs(float(row["percentage_change"])) >= .05), key=lambda row: abs(float(row["percentage_change"])), reverse=True)[:10]
    selected.reverse()
    labels = [f"{str(row['product_name'])[:27]} · {str(row['retailer'])[:16]}" for row in selected]
    values = [float(row["percentage_change"]) for row in selected]
    colors = [GREEN if value < 0 else RED for value in values]
    fig, ax = plt.subplots(figsize=(8.4, max(3, .5 * len(selected) + 1.3)))
    bars = ax.barh(labels, values, color=colors, height=.56)
    ax.axvline(0, color=MUTED, linewidth=.9)
    _style(ax)
    ax.set_title("Largest recent price changes", loc="left", fontsize=15, fontweight="bold", color=INK, pad=16)
    ax.set_xlabel("Change (%)", color=MUTED, labelpad=10)
    minimum, maximum = min(values + [0]), max(values + [0])
    padding = max(1.5, (maximum - minimum) * .16)
    ax.set_xlim(minimum - padding, maximum + padding)
    for bar, value in zip(bars, values):
        offset = .25 if value >= 0 else -.25
        ax.text(value + offset, bar.get_y() + bar.get_height() / 2, f"{value:+.1f}%", va="center", ha="left" if value >= 0 else "right", fontsize=9, color=INK, fontweight="bold")
    return _save(fig, path)


def price_trend_chart(history: list[dict], path: Path) -> Path:
    """How each retailer's price index moved over time, on common products only."""
    series = retailer_index_series(history)
    ordered = sorted(series.items(), key=lambda item: item[1][-1][1])[:6]
    fig, ax = plt.subplots(figsize=(8.4, 4.2))
    palette = [GREEN, "#3F8FCB", "#C9A227", RED, "#7A6FD0", "#4FB0A5"]
    for (retailer, points), color in zip(ordered, palette):
        days = [point[0] for point in points]
        values = [point[1] for point in points]
        ax.plot(days, values, marker="o", markersize=4, linewidth=1.9, color=color, label=str(retailer)[:28])
    ax.axhline(100, color=MUTED, linewidth=1, linestyle="--")
    _style(ax)
    ax.grid(axis="y", color=BORDER, linewidth=.8)
    ax.set_title("Price index over time", loc="left", fontsize=15, fontweight="bold", color=INK, pad=16)
    ax.set_ylabel("Index — 100 is the cheapest offer", color=MUTED, labelpad=10)
    ax.legend(frameon=False, ncol=min(3, len(ordered)), loc="upper center", bbox_to_anchor=(.5, -.12))
    fig.autofmt_xdate(rotation=0, ha="center")
    return _save(fig, path)


def generate_charts(current: list[dict], changes: list[dict], retailers: list[dict], output_dir: Path, history: list[dict] | None = None) -> dict[str, Path]:
    charts: dict[str, Path] = {}
    if len(retailers) >= 2 and any(abs(float(row.get("price_index") or 100) - 100) >= .05 for row in retailers):
        charts["retailer_comparison"] = retailer_index_chart(retailers, output_dir / "retailer_comparison.png")
    if price_opportunities(current):
        charts["best_savings"] = savings_chart(current, output_dir / "best_savings.png")
    if any(abs(float(row.get("percentage_change") or 0)) >= .05 for row in changes):
        charts["price_changes"] = price_changes_chart(changes, output_dir / "price_changes.png")
    if history and len(retailer_index_series(history)) >= 1:
        charts["price_trend"] = price_trend_chart(history, output_dir / "price_trend.png")
    return charts
