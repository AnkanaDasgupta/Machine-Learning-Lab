# Machine Learning Lab

A collection of Jupyter notebooks for practicing Python data tools and
introductory machine-learning workflows. Each lesson is meant to be opened and
run independently.

## Get started

The project requires Python 3.14 or newer and uses `uv` to manage its
environment and dependencies:

```bash
uv sync
```

In VS Code, open a notebook under `src/`, select the project `.venv` Python
environment as its kernel, then choose **Run All**. Run cells from top to
bottom: the first code cell installs that notebook's screenshot capture hook.

## Lessons

| Folder | Topics and data |
| --- | --- |
| `src/01_numpy/` | NumPy arrays, matrix operations, summaries, image pixels, and sales |
| `src/02_pandas/` | Kaggle AI job-requirements data, pandas EDA, and five feature-scaling methods |
| `src/03_linear_regression/` | Simple linear regression on scikit-learn's Diabetes dataset |
| `src/04_multilinear_regression/` | Multiple regression on seeded synthetic home-price data |
| `src/05_polynomial_regression/` | Linear vs. quadratic regression on seeded synthetic data |
| `src/06_knn/` | k-nearest neighbors on scikit-learn's Iris dataset |
| `src/07_svm/` | Support vector classification on scikit-learn's Breast Cancer dataset |
| `src/08_multilinear_regression/` | Multiple regression on laptop features and prices |

Every model lesson contains its own EDA before training. Lessons 03, 06, and 07
use datasets included with scikit-learn; lessons 04 and 05 create their sample
data in the notebook. Lesson 08 reads the tracked
[`src/data/laptop_prices_preprocessed.csv`](./src/data/laptop_prices_preprocessed.csv)
and performs its own EDA. These lessons do not depend on running another
notebook first.

Lesson 02 downloads the public [AI Skills in Job Requirements
dataset](https://www.kaggle.com/datasets/datamatastudios/ai-requirements-index)
through KaggleHub. It uses `seniority`, `pct`, and `required_count` for the
assignment. Dataset credit: Datamata Studios, CC BY 4.0. KaggleHub needs
network access on the first download and caches the raw dataset outside the
repository. Do not put API tokens or other secrets in notebooks or source
control.

## Optional laptop-price exploration

[`src/eda_laptop_prices.ipynb`](./src/eda_laptop_prices.ipynb) explores the
raw Kaggle laptop-price dataset, cleans its fields, and can regenerate the
tracked preprocessed CSV used by lesson 08. This is optional: lesson 08 can run
from the CSV without running the EDA notebook first.

[`src/laptop_data.py`](./src/laptop_data.py) contains the download,
preprocessing, and saving helpers used by that optional EDA notebook. Keep it
if you want to run or modify the laptop-price preparation workflow.

[`src/prepare_lesson_datasets.py`](./src/prepare_lesson_datasets.py) can export
local CSV copies of the datasets for lessons 03–07. The notebooks now load or
generate their data directly, so running this utility is not required.

## Output screenshots

[`src/output_screenshots.py`](./src/output_screenshots.py) captures each
output-producing cell as a PNG in `src/outputs/<lesson>/`. The screenshots show
cell output only; normal notebook outputs remain visible in VS Code too.
Rerunning a notebook replaces that lesson's numbered screenshots. Text and
tables are rendered for readability, and Matplotlib figures use a higher DPI.

## Main project files

```text
pyproject.toml                 Dependencies and Python requirement
uv.lock                        Locked dependency versions
src/
  01_numpy/ ... 08_*/           Lesson notebooks
  data/                         Tracked lesson and laptop-price CSVs
  outputs/                      Generated output screenshots by lesson
  eda_laptop_prices.ipynb       Optional laptop dataset exploration
  laptop_data.py                Laptop dataset preparation helpers
  output_screenshots.py         Notebook output-to-PNG capture helper
  prepare_lesson_datasets.py    Optional CSV export utility
```
