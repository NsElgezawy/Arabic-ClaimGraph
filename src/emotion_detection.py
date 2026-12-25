"""Arabic ClaimGraph - Emotion Detection Module."""

import json
import torch
import numpy as np
import pandas as pd

from pathlib import Path
from functools import lru_cache
from transformers import AutoTokenizer, AutoModelForSequenceClassification


CONFIG = json.loads(
    Path(__file__).with_name("emotion_config.json").read_text(encoding="utf-8")
)

MODEL_NAME = CONFIG["model_name"]
MODEL_REVISION = CONFIG["model_revision"]
MAX_LENGTH = CONFIG["max_length"]
BATCH_SIZE = CONFIG["batch_size"]
CONFIDENCE_THRESHOLD = CONFIG["confidence_threshold"]
MARGIN_THRESHOLD = CONFIG["margin_threshold"]

EMOTION_LABELS = {
    int(k): v for k, v in CONFIG["emotion_labels"].items()
}

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")


@lru_cache(maxsize=1)
def load_emotion_model():

    tokenizer = AutoTokenizer.from_pretrained(
        MODEL_NAME, revision=MODEL_REVISION
    )

    model = AutoModelForSequenceClassification.from_pretrained(
        MODEL_NAME, revision=MODEL_REVISION
    ).to(device)

    model.eval()
    model.requires_grad_(False)

    assert model.config.num_labels == len(EMOTION_LABELS)
    assert MAX_LENGTH <= model.config.max_position_embeddings

    return tokenizer, model


@torch.inference_mode()
def predict_emotions(texts):
    tokenizer, emotion_model = load_emotion_model()

    # Handle single text input
    if isinstance(texts, str):
        texts = [texts]

    texts = list(texts)

    if not texts:
        raise ValueError("Input texts cannot be empty.")

    # Tokenization with dynamic padding
    inputs = tokenizer(
        texts,
        padding=True,
        truncation=True,
        max_length=MAX_LENGTH,
        return_tensors="pt"
    )

    # Move inputs to device
    inputs = {
        key: value.to(device)
        for key, value in inputs.items()
    }

    # Model inference
    outputs = emotion_model(**inputs)

    # Convert logits to probabilities
    probabilities = torch.softmax(
        outputs.logits,
        dim=-1
    ).cpu().numpy()

    # Extract prediction results
    results = []

    for text, probs in zip(texts, probabilities):

        # Rank emotions by probability
        top_indices = np.argsort(probs)[::-1]

        predicted_id = int(top_indices[0])
        second_id = int(top_indices[1])

        confidence = float(probs[predicted_id])
        second_confidence = float(probs[second_id])

        # Calculate confidence margin
        confidence_margin = confidence - second_confidence

        # Store prediction information
        result = {
            "reply": text,
            "emotion": EMOTION_LABELS[predicted_id],
            "emotion_confidence": confidence,
            "second_emotion": EMOTION_LABELS[second_id],
            "second_confidence": second_confidence,
            "confidence_margin": confidence_margin,
            "low_confidence": confidence < CONFIDENCE_THRESHOLD
        }

        # Store all emotion probabilities
        for idx, label in EMOTION_LABELS.items():
            result[f"p_emotion_{label}"] = float(probs[idx])

        results.append(result)

    return pd.DataFrame(results)


@torch.inference_mode()
def analyze_emotions(
    comments,
    batch_size=None,
    confidence_threshold=None,
    margin_threshold=None
):
    """Predict emotions and aggregate audience reactions."""

    comments = [comments] if isinstance(comments, str) else list(comments)

    if not comments or not all(
        isinstance(c, str) and c.strip() for c in comments
    ):
        raise ValueError("Comments must be non-empty strings.")

    batch_size = BATCH_SIZE if batch_size is None else batch_size
    conf = CONFIDENCE_THRESHOLD if confidence_threshold is None else confidence_threshold
    margin = MARGIN_THRESHOLD if margin_threshold is None else margin_threshold

    if not isinstance(batch_size, int) or batch_size <= 0:
        raise ValueError("Invalid batch size.")

    if not (0 <= conf <= 1 and 0 <= margin <= 1):
        raise ValueError("Thresholds must be between 0 and 1.")

    # Batch inference
    unique = list(dict.fromkeys(comments))

    predictions = pd.concat([
        predict_emotions(unique[i:i + batch_size])
        for i in range(0, len(unique), batch_size)
    ], ignore_index=True)

    predictions = pd.DataFrame({
        "comment_id": range(len(comments)),
        "reply": comments
    }).merge(predictions, on="reply", how="left", validate="many_to_one")

    # Uncertainty handling
    low_conf = predictions.emotion_confidence < conf
    low_margin = predictions.confidence_margin < margin

    predictions["low_confidence"] = low_conf
    predictions["low_margin"] = low_margin
    predictions["is_uncertain"] = low_conf | low_margin

    predictions["uncertainty_reason"] = np.select(
        [low_conf & low_margin, low_conf, low_margin],
        ["low_confidence_and_margin", "low_confidence", "low_margin"],
        default="confident"
    )

    predictions["display_emotion"] = predictions.emotion.mask(
        predictions.is_uncertain, "uncertain"
    )

    # Emotion distributions
    labels = list(EMOTION_LABELS.values())

    hard = (
        predictions.display_emotion.value_counts(normalize=True)
        .reindex(labels + ["uncertain"], fill_value=0)
        .to_dict()
    )

    soft = {
        label: float(predictions[f"p_emotion_{label}"].mean())
        for label in labels
    }

    # Dominant emotion
    counts = predictions.loc[~predictions.is_uncertain, "emotion"].value_counts()

    maximum = int(counts.max()) if not counts.empty else 0

    if not maximum:
        dominant = "uncertain"
    elif (counts == maximum).sum() > 1:
        dominant = "mixed"
    else:
        dominant = counts.idxmax()

    # Summary
    summary = {
        "total_comments": len(comments),
        "unique_comments": len(unique),
        "confident_comments": int((~predictions.is_uncertain).sum()),
        "uncertain_comments": int(predictions.is_uncertain.sum()),
        "uncertainty_rate": float(predictions.is_uncertain.mean()),
        "average_confidence": float(predictions.emotion_confidence.mean()),
        "average_margin": float(predictions.confidence_margin.mean()),
        "dominant_emotion": dominant,
        "dominant_emotion_share": maximum / len(comments)
    }

    assert predictions.reply.tolist() == comments
    assert predictions.emotion.notna().all()
    assert np.isclose(sum(hard.values()), 1)
    assert np.isclose(sum(soft.values()), 1)

    return {
        "predictions": predictions,
        "summary": summary,
        "hard_distribution": hard,
        "soft_distribution": soft
    }
