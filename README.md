# Arabic ClaimGraph

[Product requirements v0.5 (DOCX)](docs/Arabic_ClaimGraph_PRD_v0.5.docx) | [Preprocessing notebook](notebooks/claimgraph_v05.ipynb) | [Data report](reports/preprocessing_v05.md)

Arabic ClaimGraph explores how people might respond to an Arabic post and what a discussion can reveal about its source. The [v0.5 product plan](docs/Arabic_ClaimGraph_PRD_v0.5.docx) covers ten hypothetical replies, comparison of two drafts and reconstruction of a plausible post from replies.

**Current status** — The ExaASC pilot includes preprocessing, frozen sentiment inference and dataset preparation for all four models. Training, generation, downstream evaluation and application integration remain planned. The pilot uses existing annotations and automatic scores without manual labeling.

## Planned model behavior

| Path | Model | Input and expected output |
| --- | --- | --- |
| Forward | M1 · Audience sentiment | Estimate positive, neutral and negative reply shares from a post. |
| Forward | M3 · Controlled replies | Generate ten distinct hypothetical replies from the post and M1 shares. |
| Reverse | M2 · Stance | Estimate support, deny and comment probabilities from each reply alone. |
| Reverse | M4 · Reconstruction | Draft a plausible source post using replies and M2 probabilities. Keep the original hidden until scoring. |

The supporting modules will profile emotions (A1), test reconstruction after generation (A2), check evidence and abstain when context is insufficient (A3), and compare drafts under matched sampling settings (A4). Draft comparisons describe model behavior and cannot establish causal effects on readers.

## Current pilot split

The PRD records an earlier split. After cleaning and deduplication, 340 original posts map to 335 distinct texts. Posts connected by shared normalized replies stay together. The current exports use these counts.

| Split | Cleaned posts | Replies | M4 subsets |
| --- | ---: | ---: | ---: |
| Train | 237 | 4,730 | 990 |
| Validation | 49 | 1,014 | 49 |
| Test | 49 | 1,014 | 49 |
| **Total** | **335** | **6,758** | **1,088** |

## Run v0.5 preprocessing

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

## Evaluation plan

Compare M1 with the training mean and M2 with the majority class. For M4, use out-of-fold M2 predictions on training posts and compare reconstruction with and without stance. Compare prompt-only generation with separate LoRA adapters on a shared model. Weight posts equally, select settings on validation and reserve test for final scoring.

## Explore the original Twitter sample

Run [the merged exploration notebook](notebooks/twitter_pipeline_merged.ipynb) for annotation coverage, post and reply counts, and Arabic stance charts. It keeps all 6,826 source rows for annotation analysis and uses 6,811 distinct labeled pairs for charts. The v0.5 model pipeline applies additional cleaning and uses 6,758 pairs. Exploratory files stay in `data/twitter_eda` and include targets for analysis only.

The [original](notebooks/twitter_pipeline.ipynb), [version 2](notebooks/twitter_pipeline_version2.ipynb) and [version 3](notebooks/twitter_pipeline_version3.ipynb) are preserved for reference. Only the merged notebook is needed for exploration.

## Publication scope

The v0.5 update reuses the existing source CSV. New row-level exports, local archives and model weights stay local. Review new paths before extending the allowlist in .gitignore. Dataset and model access remain subject to their respective terms.
