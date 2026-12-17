from __future__ import annotations

from VisionMap.python import score_one as so
from VisionMap.python.feature_builder import FEATURE_COLUMNS
from VisionMap.python.labels import LABEL_NONE, LABEL_REJECT


class _FakeBooster:
    def __init__(self, value):
        self.value = value

    def predict(self, X):
        assert list(X.columns) == FEATURE_COLUMNS
        assert len(X) == 1
        return [self.value]


def test_score_features_binary_contract():
    features = {c: 0 for c in FEATURE_COLUMNS}
    features["session"] = "london"
    meta = {"feature_columns": FEATURE_COLUMNS, "version": 2, "task": "binary_reject_vs_none"}
    out = so.score_features(features, booster=_FakeBooster(0.73), meta=meta)
    assert out["pred"] == LABEL_REJECT
    assert out["p_reject"] == 0.73
    assert out["p_none"] == 0.27
    assert out["p_break"] is None
    assert out["approve"] is True
    assert out["model_version"] == "2"

    out2 = so.score_features(features, booster=_FakeBooster(0.2), meta=meta)
    assert out2["pred"] == LABEL_NONE
    assert out2["approve"] is False
