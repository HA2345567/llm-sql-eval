<!-- markdownlint-disable MD013 -->
# LLM SQL Evaluation

[![Python](https://img.shields.io/badge/python-3.14+-blue.svg)](https://www.python.org/)

**LLM SQL Evaluation** benchmarks NVIDIA-hosted language models on text-to-SQL tasks using a SQLite database of IPL cricket data from the 2021-2024 seasons.

The evaluator gives each model a natural-language question and the full database schema, then:

1. Generates a SQL query.
2. Executes it against a read-only SQLite database.
3. Compares the returned rows with a golden result.
4. Saves per-question output and prints a final scoreboard.

The project includes 20 questions grouped into easy, medium, hard, and brutal tiers. It covers result counts, rankings, aggregate statistics, tie-breakers, wicket rules, cricket-specific ball counting, strike rates, maidens, innings totals, and window functions.

## Table of Contents

- [How It Works](#how-it-works)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Configuration](#configuration)
- [Prepare the Data](#prepare-the-data)
- [Run the Evaluation](#run-the-evaluation)
- [Generated Results](#generated-results)
- [Result Comparison Rules](#result-comparison-rules)
- [Add or Update Models](#add-or-update-models)
- [Tests](#tests)
- [Project Structure](#project-structure)

## How It Works

```text
natural-language question
        |
        v
NVIDIA-hosted LLM + SQLite schema
        |
        v
cleaned SQLite SELECT/WITH query
        |
        v
read-only ipl_2021_2024.db
        |
        v
DataFrame result comparison
        |
        v
terminal scoreboard + eval_results.csv
```

SQL responses are cleaned before execution. Markdown fences, `<think>...</think>` blocks, leading `SQL` labels, trailing semicolons, and text before `SELECT` or `WITH` are removed. Only read-only execution is allowed: the database connection is opened in read-only mode and `PRAGMA query_only = ON` is enabled.

## Prerequisites

- Python 3.14 or newer
- [`uv`](https://docs.astral.sh/uv/) for environment and dependency management
- An NVIDIA API key for NVIDIA NIM
- Internet access for model inference

An NVIDIA API key can be created in the [NVIDIA API Catalog](https://build.nvidia.com/).

## Installation

Clone the repository and enter it:

```powershell
git clone <repository-url>
cd llm-sql-eval
```

Install the project dependencies with `uv`:

```powershell
uv sync
uv pip install -r requirements.txt
```

Activate the environment if you want to run Python commands directly:

**PowerShell**

```powershell
.venv\Scripts\Activate.ps1
```

**Command Prompt**

```bat
.venv\Scripts\activate.bat
```

The project dependencies are:

- `langchain-core`
- `langchain-nvidia-ai-endpoints`
- `python-dotenv`
- `pandas`

## Configuration

Create a `.env` file in the repository root:

```dotenv
NVIDIA_API_KEY=nvapi-your-key-here
```

Never commit `.env` or an API key. It is excluded by `.gitignore`.

The evaluator reads `NVIDIA_API_KEY` through `python-dotenv`. Evaluation stops before model calls if the key is missing.

## Prepare the Data

The repository includes source CSV data in `data/`, but these steps can reproduce the SQLite database and golden dataset.

### 1. Build the database

Run:

```powershell
python db\db.py
```

This reads `data/matches.csv` and `data/deliveries.csv`, filters both datasets to seasons 2021-2024, and writes `ipl_2021_2024.db`. It also adds match and delivery indexes and reports row counts and orphaned deliveries.

### 2. Validate the 20 golden SQL queries

```powershell
python golden_dataset_generator.py --db ipl_2021_2024.db
```

This command validates every query, prints a result preview for each question, and exits with status 1 if any query fails.

### 3. Generate `golden_dataset.csv`

```powershell
python golden_dataset_generator.py --db ipl_2021_2024.db --csv golden_dataset.csv
```

Each CSV row contains the question, gold SQL, serialized gold DataFrame, row count, difficulty, and order-sensitive flag.

The repository already includes a generated `golden_dataset.csv`, so this step is normally only needed after changing queries or rebuilding the database.

## Run the Evaluation

Make sure the API key, database, and golden CSV are present, then run:

```powershell
python main.py
```

Models are defined in `model_nvdia_slug.py`. The evaluator processes every question for every model and prints:

- model name and NVIDIA model ID
- per-question result status
- execution accuracy for each model
- a final scoreboard
- the detailed results CSV path

Model-load and SQL-generation failures are handled per model or question without stopping the rest of the benchmark.

## Generated Results

### `eval_results.csv`

Each successful evaluation writes `eval_results.csv` with this schema:

| Column | Description |
| --- | --- |
| `model` | Human-readable model name |
| `id` | Golden dataset question ID |
| `difficulty` | `easy`, `medium`, `hard`, or `brutal` |
| `correct` | Boolean match result |
| `reason` | `match`, `mismatch`, `sql_error`, `gen_error`, or a comparison error |
| `sql` | Cleaned SQL returned by the model |

The file is replaced after every complete run.

### Terminal Scoreboard

The final section reports execution accuracy:

```text
FINAL SCOREBOARD (execution accuracy)
  Nemotron 3 Ultra         12/20 = 60.0%
```

For a model-load failure, its entry is marked `MODEL LOAD FAILED`.

## Result Comparison Rules

The evaluator in `evaluator.py` compares pandas DataFrames rather than SQL text.

- Column names do not need to match.
- For equal-width results, all row values must match.
- Numeric values are canonicalized before comparison.
- Missing values are represented consistently.
- Floating-point values are rounded to four decimal places for comparison.
- `order_sensitive=False` compares rows independently of order.
- `order_sensitive=True` requires the exact row sequence.
- For a gold answer with two columns, a generated one-column name-only answer is accepted when the names match.
- A value-only answer is not accepted when the gold result contains names.

For example, a gold result such as `team + wins` accepts either of these result shapes:

```text
team + wins
team
```

It rejects a generated `wins`-only result.

## Add or Update Models

Edit `model_nvdia_slug.py` and add a tuple in this format:

```python
("Display Name", "nvidia/model-id")
```

For example:

```python
MODELS = [
    ("Nemotron 3.5 Super", "nvidia/nemotron-3.5-super-vl-120b-a12b"),
]
```

The display name appears in the terminal output and `eval_results.csv`.

## Tests

Discover and run all tests:

```powershell
python -m unittest discover -s tests -p "test_*.py"
```

The tests cover:

- matching result sets
- name-only answer tolerance
- rejection of value-only answers
- order-sensitive and order-insensitive comparison

## Project Structure

```text
.
├── data/
│   ├── matches.csv                 # Source match data
│   └── deliveries.csv              # Source ball-by-ball data
├── db/
│   ├── db.py                       # Builds the SQLite database
│   └── schema.sql                  # Database schema sent to models
├── tests/
│   └── test_evaluator.py           # DataFrame comparison tests
├── evaluator.py                    # Result and execution comparison
├── golden_dataset_generator.py     # Validates and exports golden queries
├── main.py                         # End-to-end evaluation runner
├── model_nvdia_slug.py             # Models under test
├── ipl_2021_2024.db                # SQLite evaluation database
├── golden_dataset.csv              # Questions and expected results
├── eval_results.csv                # Latest detailed evaluation output
├── pyproject.toml                  # Package and dependency metadata
└── uv.lock                         # Locked dependency versions
```

## Notes

- `main.py` opens the SQLite database in read-only mode.
- Golden SQL is generated only to build and validate expected results; models never receive its contents.
- Different SQL aliases are acceptable when the returned values and shape satisfy the evaluator rules.
- Model IDs and NVIDIA model availability can change; update `model_nvdia_slug.py` if an unavailable model is listed.