from pathlib import Path

import kagglehub
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

DATASET_HANDLE = "ehtishamsadiq/uncleaned-laptop-price-dataset"
RAW_FILENAME = "laptopData.csv"
PROCESSED_DATA_PATH = Path(__file__).parent / "data" / "laptop_prices_preprocessed.csv"

NUMERIC_FEATURES = ["Inches", "Ram_GB", "Weight_kg"]
CATEGORICAL_FEATURES = [
    "Company",
    "TypeName",
    "ScreenResolution",
    "Cpu",
    "Memory",
    "Gpu",
    "OpSys",
]
FEATURE_COLUMNS = NUMERIC_FEATURES + CATEGORICAL_FEATURES


def download_laptop_dataset() -> Path:
    dataset_dir = Path(kagglehub.dataset_download(DATASET_HANDLE))
    csv_path = dataset_dir / RAW_FILENAME
    if not csv_path.is_file():
        raise FileNotFoundError(f"Expected {RAW_FILENAME} in Kaggle dataset at {dataset_dir}")
    return csv_path


def preprocess_laptop_data(raw_data: pd.DataFrame) -> pd.DataFrame:
    required_columns = {
        "Company",
        "TypeName",
        "Inches",
        "ScreenResolution",
        "Cpu",
        "Ram",
        "Memory",
        "Gpu",
        "OpSys",
        "Weight",
        "Price",
    }
    missing_columns = required_columns.difference(raw_data.columns)
    if missing_columns:
        raise ValueError(f"Dataset is missing required columns: {sorted(missing_columns)}")

    data = raw_data.drop(columns=["Unnamed: 0"], errors="ignore").dropna(how="all").copy()
    text_columns = [
        "Company",
        "TypeName",
        "ScreenResolution",
        "Cpu",
        "Ram",
        "Memory",
        "Gpu",
        "OpSys",
        "Weight",
    ]
    for column in text_columns:
        data[column] = (
            data[column]
            .astype("string")
            .str.strip()
            .replace("", pd.NA)
            .fillna("Unknown")
        )

    data["Inches"] = pd.to_numeric(
        data["Inches"].astype("string").str.extract(r"(\d+(?:\.\d+)?)", expand=False),
        errors="coerce",
    )
    data["Ram_GB"] = pd.to_numeric(
        data["Ram"].str.extract(r"(\d+(?:\.\d+)?)", expand=False),
        errors="coerce",
    )
    data["Weight_kg"] = pd.to_numeric(
        data["Weight"].str.extract(r"(\d+(?:\.\d+)?)", expand=False),
        errors="coerce",
    )
    data["Price"] = pd.to_numeric(data["Price"], errors="coerce")
    data = data.dropna(subset=["Price"]).drop_duplicates().copy()

    for column in NUMERIC_FEATURES:
        median = data[column].median()
        if pd.isna(median):
            raise ValueError(f"Cannot impute {column}: no numeric values are available")
        data[column] = data[column].fillna(median)

    data["PriceCategory"] = pd.qcut(
        data["Price"],
        q=3,
        labels=["budget", "midrange", "premium"],
    )
    return data.loc[:, FEATURE_COLUMNS + ["Price", "PriceCategory"]].reset_index(drop=True)


def save_preprocessed_laptop_data(data: pd.DataFrame) -> Path:
    PROCESSED_DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    data.to_csv(PROCESSED_DATA_PATH, index=False)
    return PROCESSED_DATA_PATH


def load_preprocessed_laptop_data() -> pd.DataFrame:
    if not PROCESSED_DATA_PATH.is_file():
        raise FileNotFoundError(
            "Preprocessed laptop data is missing. Run src/eda_laptop_prices.ipynb first."
        )
    return pd.read_csv(PROCESSED_DATA_PATH)


def make_preprocessor(*, scale_numeric: bool = False) -> ColumnTransformer:
    numeric_steps = [("imputer", SimpleImputer(strategy="median"))]
    if scale_numeric:
        numeric_steps.append(("scaler", StandardScaler()))

    numeric_pipeline = Pipeline(numeric_steps)
    categorical_pipeline = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore")),
        ]
    )
    return ColumnTransformer(
        [
            ("numeric", numeric_pipeline, NUMERIC_FEATURES),
            ("categorical", categorical_pipeline, CATEGORICAL_FEATURES),
        ]
    )
