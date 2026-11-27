# Machine Learning Lab

## Download a Kaggle dataset

This project uses KaggleHub to download datasets and pandas to read CSV files.
The downloaded files are kept in KaggleHub's cache and are not added to this
repository.

1. In Kaggle, open **Settings → API Tokens** and generate a token. The token
   shown in the shared screenshot is exposed; expire it before using a new one.
2. In a PowerShell terminal, set the new token for the current terminal session:

   ```powershell
   $secureToken = Read-Host "Kaggle API token" -AsSecureString
   $env:KAGGLE_API_TOKEN = [System.Net.NetworkCredential]::new("", $secureToken).Password
   ```

   Do not paste the token into source code or commit it. The environment
   variable is available to commands started from this terminal.
3. Install the project dependencies:

   ```powershell
   uv sync
   ```

4. Download a dataset and load one of its CSV files:

   ```python
   from pathlib import Path

   import kagglehub
   import pandas as pd

   dataset_dir = Path(kagglehub.dataset_download("owner/dataset-slug"))
   csv_path = dataset_dir / "filename.csv"  # Replace with a CSV in this dataset.
   data = pd.read_csv(csv_path)

   print(data.head())
   ```

Replace `owner/dataset-slug` with the dataset handle from its Kaggle page and
`filename.csv` with the actual file name. From the same terminal where you set
`KAGGLE_API_TOKEN`, run scripts with `uv run python your_script.py`.

## Lesson notebooks

Each numbered lesson folder under `src/` contains a starter notebook. The
workspace is configured to use the project-root `.venv`; select the **Python
(Machine Learning Lab)** kernel in each notebook. Install or refresh the
environment with `uv sync`.

Jupyter saves executed cell outputs in the notebook. Save screenshots under
`src/outputs/<lesson>/`, for example `src/outputs/01_numpy/cell-01.png`.