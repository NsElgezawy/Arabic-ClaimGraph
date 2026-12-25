"""Arabic ClaimGraph supporting modules.

Currently exposes A1, the emotion-detection module. Imports are lazy so
importing the package does not load torch/transformers or the model config
until an emotion function is actually requested.
"""

__all__ = [
    "analyze_emotions",
    "predict_emotions",
    "load_emotion_model",
    "EMOTION_LABELS",
]


def __getattr__(name):
    if name in __all__:
        from . import emotion_detection

        return getattr(emotion_detection, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
