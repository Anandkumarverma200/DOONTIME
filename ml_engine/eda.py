"""Generate a reproducible exploratory report and charts from the source CSV."""

import argparse
import os
from pathlib import Path
from typing import Iterable, Sequence

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ml_engine.preprocessing import (
    DEFAULT_DATASET_PATH,
    FAILURE_MODE_COLUMNS,
    NUMERIC_FEATURES,
    TARGET_COLUMN,
    load_dataset,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPORT_PATH = PROJECT_ROOT / "docs" / "phase2_eda.md"
DEFAULT_FIGURE_DIR = PROJECT_ROOT / "reports" / "eda"


def _markdown_table(headers: Sequence[str], rows: Iterable[Sequence[object]]) -> str:
    lines = [
        "| " + " | ".join(str(value) for value in headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for row in rows:
        cells = [str(value).replace("|", "\\|").replace("\n", " ") for value in row]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _save_figure(figure: plt.Figure, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(figure)


def _create_charts(frame: pd.DataFrame, figure_dir: Path) -> None:
    target_counts = frame[TARGET_COLUMN].value_counts().reindex([0, 1], fill_value=0)
    figure, axis = plt.subplots(figsize=(7, 4))
    bars = axis.bar(
        ["Healthy (0)", "Failure (1)"],
        target_counts.to_numpy(),
        color=["#39b36b", "#e05252"],
    )
    axis.set_title("Machine failure target distribution")
    axis.set_ylabel("Rows")
    axis.bar_label(bars, fmt="%d", padding=3)
    _save_figure(figure, figure_dir / "target_distribution.png")

    figure, axes = plt.subplots(3, 2, figsize=(11, 10))
    for axis, column in zip(axes.flat, NUMERIC_FEATURES):
        axis.hist(frame[column], bins=30, color="#378add", edgecolor="white")
        axis.set_title(column)
        axis.set_ylabel("Rows")
    axes.flat[-1].set_visible(False)
    figure.suptitle("Sensor and process feature distributions")
    figure.tight_layout()
    _save_figure(figure, figure_dir / "sensor_distributions.png")

    correlation = frame.loc[:, list(NUMERIC_FEATURES)].corr()
    figure, axis = plt.subplots(figsize=(8, 6))
    image = axis.imshow(correlation, cmap="coolwarm", vmin=-1, vmax=1)
    axis.set_xticks(range(len(NUMERIC_FEATURES)), NUMERIC_FEATURES, rotation=45, ha="right")
    axis.set_yticks(range(len(NUMERIC_FEATURES)), NUMERIC_FEATURES)
    for row in range(len(NUMERIC_FEATURES)):
        for column in range(len(NUMERIC_FEATURES)):
            axis.text(
                column,
                row,
                f"{correlation.iloc[row, column]:.2f}",
                ha="center",
                va="center",
                fontsize=8,
            )
    figure.colorbar(image, ax=axis, label="Pearson correlation")
    axis.set_title("Sensor-feature correlation")
    figure.tight_layout()
    _save_figure(figure, figure_dir / "sensor_correlation.png")

    type_summary = frame.groupby("Type", observed=True)[TARGET_COLUMN].agg(["count", "sum"])
    rates = type_summary["sum"] / type_summary["count"] * 100
    figure, axis = plt.subplots(figsize=(7, 4))
    bars = axis.bar(type_summary.index.astype(str), rates, color="#378add")
    axis.set_title("Failure rate by product type")
    axis.set_xlabel("Product type")
    axis.set_ylabel("Failure rate (%)")
    axis.bar_label(bars, labels=[f"{rate:.2f}%" for rate in rates], padding=3)
    _save_figure(figure, figure_dir / "failure_rate_by_type.png")

    mode_counts = frame.loc[:, list(FAILURE_MODE_COLUMNS)].sum()
    figure, axis = plt.subplots(figsize=(7, 4))
    bars = axis.bar(mode_counts.index, mode_counts.to_numpy(), color="#e3a32f")
    axis.set_title("Positive rows by failure-mode flag")
    axis.set_ylabel("Rows (flags may overlap)")
    axis.bar_label(bars, fmt="%d", padding=3)
    _save_figure(figure, figure_dir / "failure_mode_counts.png")


def _build_report(frame: pd.DataFrame, figure_dir: Path, report_path: Path) -> str:
    mode_any = frame.loc[:, list(FAILURE_MODE_COLUMNS)].eq(1).any(axis=1)
    mismatch = frame[TARGET_COLUMN].ne(mode_any)
    counts = frame[TARGET_COLUMN].value_counts().reindex([0, 1], fill_value=0)
    total = len(frame)
    sensor_summary = frame.loc[:, list(NUMERIC_FEATURES)].describe().T
    type_summary = frame.groupby("Type", observed=True)[TARGET_COLUMN].agg(
        rows="count",
        failures="sum",
        failure_rate="mean",
    )
    mode_counts = frame.loc[:, list(FAILURE_MODE_COLUMNS)].sum()
    target_without_mode = int((frame[TARGET_COLUMN].eq(1) & ~mode_any).sum())
    random_flag_only = int((frame["RNF"].eq(1) & frame[TARGET_COLUMN].eq(0)).sum())

    figure_links = []
    for filename, label in (
        ("target_distribution.png", "Machine failure target distribution"),
        ("sensor_distributions.png", "Sensor and process feature distributions"),
        ("sensor_correlation.png", "Sensor-feature correlation"),
        ("failure_rate_by_type.png", "Failure rate by product type"),
        ("failure_mode_counts.png", "Failure-mode flag counts"),
    ):
        figure_path = (figure_dir / filename).resolve()
        relative_path = Path(
            os.path.relpath(figure_path, report_path.parent.resolve())
        ).as_posix()
        figure_links.extend((f"![{label}]({relative_path})", ""))

    missing_rows = [
        (column, int(frame[column].isna().sum())) for column in frame.columns
    ]
    numeric_rows = [
        (
            column,
            f"{sensor_summary.loc[column, 'mean']:.3f}",
            f"{sensor_summary.loc[column, 'std']:.3f}",
            f"{sensor_summary.loc[column, 'min']:.3f}",
            f"{sensor_summary.loc[column, '50%']:.3f}",
            f"{sensor_summary.loc[column, 'max']:.3f}",
        )
        for column in NUMERIC_FEATURES
    ]
    type_rows = [
        (
            str(product_type),
            int(values["rows"]),
            int(values["failures"]),
            f"{values['failure_rate'] * 100:.3f}%",
        )
        for product_type, values in type_summary.iterrows()
    ]
    mode_rows = [(column, int(mode_counts[column])) for column in FAILURE_MODE_COLUMNS]
    target_rows = [
        (label, int(count), f"{count / total * 100:.2f}%")
        for label, count in counts.items()
    ]
    corr = frame.loc[:, list(NUMERIC_FEATURES)].corr()
    strongest_pair = max(
        (
            (left, right, float(corr.loc[left, right]))
            for index, left in enumerate(NUMERIC_FEATURES)
            for right in NUMERIC_FEATURES[index + 1 :]
        ),
        key=lambda values: abs(values[2]),
    )

    sections = [
        "# Phase 2: Exploratory Data Analysis",
        "",
        "Generated from the inspected source CSV by `python -m ml_engine.eda`.",
        "This is descriptive analysis only; no model has been trained and no synthetic records are included.",
        "",
        "## Dataset and data quality",
        "",
        f"- Rows: **{total:,}**",
        f"- Columns: **{frame.shape[1]}**",
        f"- Duplicate full rows: **{int(frame.duplicated().sum())}**",
        f"- Duplicate `UDI` values: **{int(frame['UDI'].duplicated().sum())}**",
        f"- Duplicate `Product ID` values: **{int(frame['Product ID'].duplicated().sum())}**",
        "",
        _markdown_table(("Column", "Missing values"), missing_rows),
        "",
        "No imputation or row removal is applied. Missing values are reported and rejected by the preprocessing validator.",
        "",
        "## Numeric feature summary",
        "",
        _markdown_table(
            ("Feature", "Mean", "Std. dev.", "Min", "Median", "Max"),
            numeric_rows,
        ),
        "",
        "## Primary target balance",
        "",
        _markdown_table(("Machine failure", "Rows", "Share"), target_rows),
        "",
        "The positive class is rare. Accuracy by itself is not a suitable model-selection measure; later evaluation should emphasize failure recall and precision, F1, a confusion matrix, and appropriate ranking/calibration metrics.",
        "",
        "## Failure rate by product type",
        "",
        _markdown_table(("Type", "Rows", "Failures", "Failure rate"), type_rows),
        "",
        "These are descriptive rates for this synthetic dataset, not real-machine risk estimates.",
        "",
        "## Failure-mode flag audit",
        "",
        _markdown_table(("Flag", "Positive rows"), mode_rows),
        "",
        f"- Rows where `Machine failure` disagrees with whether any mode flag is positive: **{int(mismatch.sum())}**.",
        f"- `Machine failure = 1` with no positive mode flag: **{target_without_mode}**.",
        f"- `RNF = 1` while `Machine failure = 0`: **{random_flag_only}**.",
        "- Mode flags are not mutually exclusive. Keep them out of model inputs and do not replace the primary target with their logical OR.",
        "",
        "## Sensor relationships",
        "",
        f"The strongest absolute pairwise Pearson correlation among the five measured features is between `{strongest_pair[0]}` and `{strongest_pair[1]}` (**r = {strongest_pair[2]:.3f}**). Correlation is descriptive and does not establish cause.",
        "",
        "## Charts",
        "",
        *figure_links,
        "## Preprocessing decisions",
        "",
        "- Use `Machine failure` as the primary binary target.",
        "- Select only `Type` and the five measured sensor/process features as model inputs.",
        "- Exclude `UDI`, `Product ID`, and all five failure-mode flags to avoid identifier and target leakage.",
        "- One-hot encode `Type` and scale numeric columns through a scikit-learn transformer fitted only inside a later training pipeline.",
        "- Do not impute or drop rows silently. The current source has no missing values; any future data-quality issue should be surfaced explicitly.",
        "- This dataset has no machine IDs or timestamps. Do not treat `UDI` as time or claim that this evaluation is a live/temporal forecast.",
        "",
        "## Reproducing this report",
        "",
        "Run these commands from the project root in Windows PowerShell:",
        "",
        "```powershell",
        "python -m pip install -r ml_engine/requirements.txt",
        "python -m ml_engine.eda",
        "python -m unittest discover -s ml_engine/tests -v",
        "```",
        "",
    ]
    return "\n".join(sections)


def generate_eda(
    input_path: Path = DEFAULT_DATASET_PATH,
    report_path: Path = DEFAULT_REPORT_PATH,
    figure_dir: Path = DEFAULT_FIGURE_DIR,
) -> Path:
    """Validate the CSV, create plots, and write an EDA report."""
    frame = load_dataset(input_path)
    figure_dir.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    _create_charts(frame, figure_dir)
    report_path.write_text(
        _build_report(frame, figure_dir, report_path),
        encoding="utf-8",
    )
    return report_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_DATASET_PATH)
    parser.add_argument("--output", type=Path, default=DEFAULT_REPORT_PATH)
    parser.add_argument("--figures", type=Path, default=DEFAULT_FIGURE_DIR)
    args = parser.parse_args()
    report_path = generate_eda(args.input, args.output, args.figures)
    print(f"EDA report written to {report_path}")


if __name__ == "__main__":
    main()
