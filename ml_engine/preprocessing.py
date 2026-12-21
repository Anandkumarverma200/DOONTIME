"""Dataset validation and leakage-conscious feature preparation."""

from pathlib import Path
from typing import Optional, Union

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET_PATH = PROJECT_ROOT / "dataset" / "ai4i2020.csv"

TARGET_COLUMN = "Machine failure"
IDENTIFIER_COLUMNS = ("UDI", "Product ID")
FAILURE_MODE_COLUMNS = ("TWF", "HDF", "PWF", "OSF", "RNF")
CATEGORICAL_FEATURES = ("Type",)
NUMERIC_FEATURES = (
    "Air temperature [K]",
    "Process temperature [K]",
    "Rotational speed [rpm]",
    "Torque [Nm]",
    "Tool wear [min]",
)
MODEL_FEATURES = CATEGORICAL_FEATURES + NUMERIC_FEATURES
REQUIRED_COLUMNS = (
    *IDENTIFIER_COLUMNS,
    *MODEL_FEATURES,
    TARGET_COLUMN,
    *FAILURE_MODE_COLUMNS,
)


def validate_dataset(frame: pd.DataFrame) -> pd.DataFrame:
    """Return a validated copy of the source data or raise a useful error."""
    missing_columns = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing_columns:
        raise ValueError(f"Dataset is missing required columns: {missing_columns}")
    if frame.empty:
        raise ValueError("Dataset contains no rows.")

    data = frame.copy()
    numeric_columns = (
        "UDI",
        *NUMERIC_FEATURES,
        TARGET_COLUMN,
        *FAILURE_MODE_COLUMNS,
    )
    for column in numeric_columns:
        try:
            data[column] = pd.to_numeric(data[column], errors="raise")
        except (TypeError, ValueError) as error:
            raise ValueError(f"Column {column!r} must contain numeric values.") from error
        if data[column].isna().any():
            raise ValueError(f"Column {column!r} contains missing values.")
        if not np.isfinite(data[column].to_numpy(dtype=float)).all():
            raise ValueError(f"Column {column!r} contains non-finite values.")

    text_columns = ("Product ID", "Type")
    for column in text_columns:
        if data[column].isna().any() or data[column].astype(str).str.strip().eq("").any():
            raise ValueError(f"Column {column!r} contains missing or empty values.")

    binary_columns = (TARGET_COLUMN, *FAILURE_MODE_COLUMNS)
    for column in binary_columns:
        if not data[column].isin((0, 1)).all():
            raise ValueError(f"Column {column!r} must contain only 0 and 1.")

    return data


def load_dataset(
    path: Optional[Union[str, Path]] = None,
) -> pd.DataFrame:
    """Load and validate the source CSV without silently repairing its values."""
    csv_path = Path(path) if path is not None else DEFAULT_DATASET_PATH
    if not csv_path.is_file():
        raise FileNotFoundError(f"Dataset CSV was not found: {csv_path}")

    return validate_dataset(pd.read_csv(csv_path))


def prepare_features_and_target(
    frame: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.Series]:
    """Select model inputs while excluding identifiers and target-derived flags."""
    data = validate_dataset(frame)
    features = data.loc[:, list(MODEL_FEATURES)].copy()
    target = data[TARGET_COLUMN].astype("int8").copy()
    return features, target


def make_preprocessor() -> ColumnTransformer:
    """Create transforms to fit inside a later train-only model pipeline."""
    return ColumnTransformer(
        transformers=[
            ("numeric", StandardScaler(), list(NUMERIC_FEATURES)),
            (
                "categorical",
                OneHotEncoder(handle_unknown="ignore"),
                list(CATEGORICAL_FEATURES),
            ),
        ],
        remainder="drop",
    )
