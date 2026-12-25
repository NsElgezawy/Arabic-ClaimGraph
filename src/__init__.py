"""Arabic ClaimGraph supporting modules.

Currently exposes A1, the emotion-detection module, and M2, the
stance-classification module. Imports are lazy so importing the package
does not load torch/transformers or the model config until a function
is actually requested.
"""

__all__ = [
    "analyze_emotions",
    "predict_emotions",
    "load_emotion_model",
    "EMOTION_LABELS",
    "predict_stance",
    "load_stance_model",
]

_EMOTION_EXPORTS = {
    "analyze_emotions",
    "predict_emotions",
    "load_emotion_model",
    "EMOTION_LABELS",
}

_STANCE_EXPORTS = {
    "predict_stance": "predict_stance",
    "load_stance_model": "load_model",
}


def __getattr__(name):
    if name in _EMOTION_EXPORTS:
        from . import emotion_detection

        return getattr(emotion_detection, name)
    if name in _STANCE_EXPORTS:
        from . import stance_classifier

        return getattr(stance_classifier, _STANCE_EXPORTS[name])
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
