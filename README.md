# Arabic ClaimGraph

Arabic Twitter preprocessing for the ExaASC pilot. The pipeline prepares 6,758 replies across 335 cleaned posts. It runs frozen sentiment inference locally without training.

## Run the v0.5 pilot

1. Use the existing `x_dataset.csv` at the repository root. A local `data/x_dataset.csv` takes priority if present. Keep the original row order and columns `id`, `main`, `reply` and `majority`. This version targets the 6,826-row sample identified by the checksum in the [report](reports/preprocessing_v05.md).
2. Use Python 3.11. Run these commands in PowerShell from the project root.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

3. Open [the notebook](notebooks/claimgraph_v05.ipynb) in VS Code with the Jupyter extension. Select the virtual environment and run all cells in order. The first inference downloads about 437 MB of [CAMeLBERT-DA](https://huggingface.co/CAMeL-Lab/bert-base-arabic-camelbert-da-sentiment) files in addition to Python packages. Weights and scores are cached under `~/.cache/claimgraph`.

## Outputs

The notebook writes files under `data/prepared_v05` and refreshes the aggregate report.

| File per split | Use |
| --- | --- |
| M1.csv | Post and mean reply sentiment probabilities |
| M2.csv | Reply and stance toward the designated entity |
| M3.csv | Post and reply pairs with sentiment labels only for training |
| M4.jsonl | Reply subsets for post reconstruction |
| M4_references.jsonl | Hidden source posts and evaluation weights |

[Split configuration](config/split_v05.json) stores zero-based positions in sorted connected components. Remaining components go to training. The notebook verifies the manifest checksum and checks for shared posts and replies. Use the generated out-of-fold roles for future stance predictions. Keep references and identifiers out of model inputs.

Sentiment is a proxy. Stance does not necessarily indicate agreement with the post. See the [report](reports/preprocessing_v05.md) for limitations.

## Publication scope

The v0.5 update reuses the existing source CSV. New row-level exports, local archives and model weights stay local. Review new paths before extending the allowlist in .gitignore. Dataset and model access remain subject to their respective terms.
