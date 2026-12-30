"""
download_data.py
----------------
Downloads the AI4I 2020 Predictive Maintenance Dataset from the official UCI
repository (https://archive.ics.uci.edu/dataset/601/ai4i) and saves it as a
CSV file in data/raw/.

Run it from the project root:
    python src/download_data.py
or import and call download_dataset() from a notebook.
"""

import io
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

# Fixed ID of this dataset on the UCI repository.
UCI_DATASET_ID = 601
ZIP_URL = ("https://archive.ics.uci.edu/static/public/601/"
           "ai4i+2020+predictive+maintenance+dataset.zip")

# The 14 column names we expect in the final DataFrame.
EXPECTED_COLUMNS = [
    "UDI", "Product ID", "Type",
    "Air temperature [K]", "Process temperature [K]",
    "Rotational speed [rpm]", "Torque [Nm]", "Tool wear [min]",
    "Machine failure", "TWF", "HDF", "PWF", "OSF", "RNF",
]


def _standardise_column_names(df):
    """Make column names match EXPECTED_COLUMNS (UCI sometimes omits the units)."""
    renamed = {}
    for col in df.columns:
        for expected in EXPECTED_COLUMNS:
            # "Air temperature" -> "Air temperature [K]", etc.
            if col.strip() == expected or expected.startswith(col.strip() + " ["):
                renamed[col] = expected
    return df.rename(columns=renamed)


def _fetch_with_ucimlrepo():
    """Method 1: the 'ucimlrepo' package (features and targets come separately)."""
    from ucimlrepo import fetch_ucirepo

    dataset = fetch_ucirepo(id=UCI_DATASET_ID)
    # 'original' is the full table, including the ID columns and the target.
    return dataset.data.original.copy()


def _fetch_with_zip():
    """Method 2 (fallback): download the official zip file directly."""
    with urllib.request.urlopen(ZIP_URL, timeout=60) as response:
        zip_bytes = response.read()
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as archive:
        csv_name = [n for n in archive.namelist() if n.lower().endswith(".csv")][0]
        with archive.open(csv_name) as f:
            return pd.read_csv(f)


def download_dataset(raw_dir="data/raw", filename="ai4i2020.csv", overwrite=False):
    """Download the dataset (if needed), validate it, and return it as a DataFrame."""
    raw_dir = Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    csv_path = raw_dir / filename

    if csv_path.exists() and not overwrite:
        print(f"Dataset already exists at {csv_path} - skipping download.")
        return pd.read_csv(csv_path)

    try:
        df = _fetch_with_ucimlrepo()
        print("Downloaded using the ucimlrepo package.")
    except Exception as error:
        print(f"ucimlrepo failed ({error}). Trying the direct zip download...")
        df = _fetch_with_zip()
        print("Downloaded using the direct zip file.")

    df = _standardise_column_names(df)

    # Safety checks so that we never silently continue with the wrong data.
    assert df.shape == (10000, 14), f"Unexpected shape: {df.shape}"
    assert "Machine failure" in df.columns, "Target column 'Machine failure' is missing!"
    assert list(df.columns) == EXPECTED_COLUMNS, f"Unexpected columns: {list(df.columns)}"

    df.to_csv(csv_path, index=False)
    print(f"Saved dataset to {csv_path}")
    return df


if __name__ == "__main__":
    download_dataset()
