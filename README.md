# Machine Learning Lab

## Kaggle data access

KaggleHub 1.0.3 is installed; the Kaggle CLI is not required. The public laptop
dataset used in this lab downloaded successfully without a configured API
token. KaggleHub caches raw downloads outside the repository.

The API token visible in the shared screenshot is exposed. Revoke it in Kaggle
and do not use or commit it. If Kaggle requires authentication for another
dataset, create a fresh token and set `KAGGLE_API_TOKEN` only in the current
PowerShell session:

```powershell
$secureToken = Read-Host "Kaggle API token" -AsSecureString
$env:KAGGLE_API_TOKEN = [System.Net.NetworkCredential]::new("", $secureToken).Password
```

Install or refresh project dependencies with `uv sync`.

## Lesson notebooks

Each numbered lesson folder under `src/` contains a starter notebook. The
workspace is configured to use the project-root `.venv`; select the **Python
(Machine Learning Lab)** kernel in each notebook. Install or refresh the
environment with `uv sync`.

Run [eda_laptop_prices.ipynb](./src/eda_laptop_prices.ipynb) first to explore
the Kaggle laptop-price dataset and create
`src/data/laptop_prices_preprocessed.csv`. The regression and classification
notebooks use this same cleaned dataset.

Run notebook cells from the top (or choose **Run All**) so the first code cell
can enable output capture. Each subsequent code cell automatically saves a
PNG of its output (text, tables, or image output) in `src/outputs/<lesson>/`.
The PNG contains only the output, not the code. Files are named
`output-001.png`, `output-002.png`, and so on for output-producing cells. The
notebook continues to display and save its normal outputs as well.