
"""Optional secondary model: CardiffNLP twitter-roberta-base-sentiment-latest.

It predicts ONE overall sentiment per review (negative / neutral / positive). It is NOT aspect-based,
so it is stored in Review.overall_sentiment and never copied onto individual themes.

The app works without it: it only runs when ENABLE_ROBERTA=1 and torch + transformers are installed
(build with INSTALL_ROBERTA=true). Any failure just disables it.
"""
import logging

from django.conf import settings

log = logging.getLogger(__name__)
MODEL_NAME = "cardiffnlp/twitter-roberta-base-sentiment-latest"
_pipeline = None
_unavailable = False


def _load():
    global _pipeline, _unavailable
    if _pipeline is None and not _unavailable:
        try:
            from transformers import pipeline

            _pipeline = pipeline("sentiment-analysis", model=MODEL_NAME, tokenizer=MODEL_NAME)
        except Exception as e:  # not installed, no internet, out of memory...
            log.warning("RoBERTa sentiment model unavailable, skipping: %s", e)
            _unavailable = True
    return _pipeline


def predict_overall_sentiment(texts):
    """Returns a list of (label, score) or None if the model is disabled/unavailable."""
    if not settings.ENABLE_ROBERTA:
        return None
    model = _load()
    if model is None:
        return None
    outputs = model([t or "." for t in texts], truncation=True, batch_size=16)
    return [(o["label"].lower(), float(o["score"])) for o in outputs]  # labels: negative/neutral/positive
