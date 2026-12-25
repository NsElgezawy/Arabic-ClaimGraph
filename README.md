# Arabic ClaimGraph

[Product requirements v0.5 (DOCX)](docs/Arabic_ClaimGraph_PRD_v0.5.docx) | [Preprocessing notebook](notebooks/preprocessing.ipynb) | [Data report](reports/preprocessing_v05.md) | [Emotion detection notebook](notebooks/emotion%20detection.ipynb)

Arabic ClaimGraph explores how people might respond to an Arabic post and what a discussion can reveal about its source. The [v0.5 product plan](docs/Arabic_ClaimGraph_PRD_v0.5.docx) covers ten hypothetical replies, comparison of two drafts and reconstruction of a plausible post from replies.

**Current status** — The ExaASC pilot includes preprocessing, frozen sentiment inference and dataset preparation for all four models, and M1 (audience sentiment prediction) is trained and evaluated — see below. M2–M4 training, generation, downstream evaluation and application integration remain planned. The pilot uses existing annotations and automatic scores without manual labeling.

## Planned model behavior

| Path | Model | Input and expected output |
| --- | --- | --- |
| Forward | M1 · Audience sentiment | Estimate positive, neutral and negative reply shares from a post. |
| Forward | M3 · Controlled replies | Generate ten distinct hypothetical replies from the post and M1 shares. |
| Reverse | M2 · Stance | Estimate support, deny and comment probabilities from each reply alone. |
| Reverse | M4 · Reconstruction | Draft a plausible source post using replies and M2 probabilities. Keep the original hidden until scoring. |

The supporting modules profile emotions (A1, implemented — see below), test reconstruction after generation (A2), check evidence and abstain when context is insufficient (A3), and compare drafts under matched sampling settings (A4). Draft comparisons describe model behavior and cannot establish causal effects on readers.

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

3. Open [preprocessing.ipynb](notebooks/preprocessing.ipynb) in VS Code with the Jupyter extension. Select the virtual environment and run all cells in order. The first inference downloads about 437 MB of [CAMeLBERT-DA](https://huggingface.co/CAMeL-Lab/bert-base-arabic-camelbert-da-sentiment) files in addition to Python packages. Weights and scores are cached under `~/.cache/claimgraph`.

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

## Emotion detection (A1)

The [emotion detection notebook](notebooks/emotion%20detection.ipynb) profiles the emotions expressed in audience replies with frozen inference from [hatemnoaman/bert-base-arabic-finetuned-emotion](https://huggingface.co/hatemnoaman/bert-base-arabic-finetuned-emotion) (revision `3142c31eb08c6dab2b16521265365b95866c2ae1`). It scores the 6,577 unique replies in `data/prepared_v05/pairs.csv` once and maps the scores back to all 6,758 pairs across 335 posts. The eight labels are none, anger, joy, sadness, love, sympathy, surprise and fear. A prediction is shown as `uncertain` when its confidence is below 0.55 or the margin over the second label is below 0.10; thresholds and the pinned revision live in [src/emotion_config.json](src/emotion_config.json).

Results on the current pilot ([emotion_summary.json](data/emotion_detection/emotion_summary.json)): 5,444 of 6,758 replies are confident and 1,314 (19.44%) are uncertain, with mean confidence 0.747 and mean margin 0.587. Raw top-label counts are anger 2,080, joy 1,928, surprise 940, sympathy 785, love 591, sadness 377, fear 56 and none 1; after the uncertainty rule the displayed counts are anger 1,866, joy 1,479, uncertain 1,314, surprise 730, sympathy 688, love 392, sadness 248, fear 40 and none 1. At post level the dominant emotion is anger for 158 of 335 posts, then joy (86), mixed (37), sympathy (23), surprise (14), love (12), uncertain (3) and sadness (2). These are model estimates without manually labeled emotion data, so they describe the classifier's view of the replies rather than measured accuracy.

![Emotion detection overview dashboard](reports/figures/emotion_detection/emotion_detection_overview.png)

For application integration, import the standalone module instead of running the notebook:

```python
from src.emotion_detection import analyze_emotions, predict_emotions

results = analyze_emotions(["أنا سعيد جدا بالخبر ده", "ربنا يصبر أهله"])
results["summary"]            # totals, uncertainty rate, dominant emotion
results["hard_distribution"]  # displayed-label shares, including uncertain
results["soft_distribution"]  # mean emotion probabilities
results["predictions"]        # per-reply labels, probabilities and flags
```

`predict_emotions(texts)` returns the per-reply DataFrame only. The model loads lazily on first use and runs on CUDA when available, otherwise CPU. Row-level exports (`reply_emotions.csv`, `emotion_predictions.csv`, `post_emotion_profiles.csv`) stay local under `data/emotion_detection` and are gitignored; only the aggregate summary and dashboard are published.

## M1 · Audience sentiment prediction

M1 estimates the positive, neutral and negative reply shares for a post.
The published model (`models/M1/ridge_model.joblib`, config in
`models/M1/config.json`) is a Ridge regression (alpha = 100) over mean-pooled
embeddings from `asafaya/bert-base-arabic`, with clip-and-normalize output.
The full training and evaluation run is in
`notebooks/audience_sentiment_prediction.ipynb`; tables and figures are in
`reports/M1/`.

On the validation split, Arabic BERT + Ridge was the best of the compared
encoders (MAE 0.1394, vs MARBERT 0.1409 and TF-IDF 0.1709). Final test
results, with the model selected on validation only:

| Model | MAE | RMSE | JS divergence | Improvement over training mean |
| --- | ---: | ---: | ---: | ---: |
| Training Mean | 0.1999 | 0.2516 | 0.1086 | — |
| Arabic BERT + Ridge | 0.1495 | 0.1998 | 0.0752 | 25.2% |

![M1 model comparison](reports/M1/figures/model_comparison.png)

## Evaluation plan

M1 is compared with the training mean (done — see above); compare M2 with the majority class. For M4, use out-of-fold M2 predictions on training posts and compare reconstruction with and without stance. Compare prompt-only generation with separate LoRA adapters on a shared model. Weight posts equally, select settings on validation and reserve test for final scoring.

## Explore the original Twitter sample

Run [the merged exploration notebook](notebooks/twitter%20pipeline.ipynb) for annotation coverage, post and reply counts, and Arabic stance charts. It keeps all 6,826 source rows for annotation analysis and uses 6,811 distinct labeled pairs for charts. The v0.5 model pipeline applies additional cleaning and uses 6,758 pairs. Exploratory files stay in `data/twitter_eda` and include targets for analysis only.

## Publication scope

The v0.5 update reuses the existing source CSV. New row-level exports, local archives and model weights stay local. Review new paths before extending the allowlist in .gitignore. Dataset and model access remain subject to their respective terms.
