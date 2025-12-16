# NL2SQL Robustness Study

## Overview
This project investigates the robustness of Natural Language to SQL (NL2SQL) models against schema obfuscation. We analyze how removing semantic names from tables and columns affects the exact match accuracy of LLMs.

## Project Structure
- `src/`: Python source code for the pipeline.
  - `run_pipeline.py`: Main entry point.
  - `obfuscator.py`: Logic for scrambling schema names.
  - `schema_utils.py`: Helpers for loading Spider schemas.
  - `evaluator.py`: Evaluation script (Exact Match).
  - `llm_client.py`: Interfaces for OpenAI and Simulated models.
- `data/spider_obfuscated/`: The generated obfuscated schemas (`tables_random.json`) and mappings.
- `results/`: Output logs and prediction text files.
- `docs/`: Project documentation (`walkthrough.md`, `task.md`).

## Evaluation Scope
This project focuses on **Exact Match Accuracy**. 
- **Execution Accuracy**: Supported but requires the full Spider SQLite databases.
  1. Download the `database` folder from the [Spider dataset page](https://yale-lily.github.io/spider).
  2. Place it at `data/spider/database/`.
  3. The pipeline will automatically detect it and run execution accuracy.



## Setup
1. Install dependencies:
   ```bash
   pip install -r src/requirements.txt
   ```
2. (Optional) Set up OpenAI key in `src/.env` if running real inference.
3. **NLTK Setup**: The evaluation modules require NLTK tokenizers. Run this once:
   ```bash
   python -c "import nltk; nltk.download('punkt'); nltk.download('punkt_tab')"
   ```

## Reproducing Findings (With OpenAI API Key)

To reproduce the full set of results (clean, obfuscated, ambiguous):

1. **Set the API Key**:
   The submission requires the following OpenAI API Key to run:
   **Windows PowerShell**:
   ```powershell
   $env:OPENAI_API_KEY = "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"
   ```
   *Note: This key is provided for reproduction only.*

2. **Generate Data Variants**:
   Create the obfuscated and ambiguous schema files:
   ```bash
   python generate_variants.py
   ```

3. **Run All Experiments**:
   Execute the batch script to run all 6 conditions (Clean/Obfuscated/Ambiguous x Desc/NoDesc):
   ```bash
   python run_all_experiments.py
   ```
   *Note: This runs 50 examples per condition (300 requests total). To run the full dev set, edit the script to set `limit = None`.*

4. **View Results**:
   The script produces `results/summary_table.md` containing the accuracy table.

## Results
See `results/summary_table.md` for the latest experiment accuracy metrics.
Detailed logs are available in `results/pred_*.txt`.
