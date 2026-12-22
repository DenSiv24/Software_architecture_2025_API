"""Offline evaluation only. Run python -m app.check_fp from the project root."""
import json
from pathlib import Path
import numpy as np
from app.model import Hybrid, Threshold, SCALE, dataset, profile


def sample(seed):
    # Same nine-day test design as app.model.dataset, fresh noise and labels.
    rng = np.random.default_rng(seed)
    mean = profile(np.repeat(np.arange(216) % 24, 4), np.tile(np.arange(4), 216))
    data = mean + rng.normal(size=mean.shape) * SCALE
    groups = rng.choice(len(mean), 90, replace=False).reshape(5, 18)
    truth = np.zeros(len(mean), dtype=bool)
    truth[groups] = True
    for j, rows in enumerate(groups[:4]):
        data[rows, j] += SCALE[j] * (-4 if j == 3 else 5)
    data[groups[4], :3] += SCALE[:3] * 2.7
    data[:, 2] = data[:, 2].clip(0)
    data[:, 3] = data[:, 3].clip(0, 100)
    return (data - mean) / SCALE, truth


def measure(x, truth, detector):
    _, hybrid = detector.detect(x)
    _, strong = Threshold().detect(x)
    # Keep single-channel extremes. Require corroboration for forest-only alerts.
    corroborated = (np.abs(x) >= 2).sum(axis=1) >= 2
    confirmed = strong | (hybrid & corroborated)
    assert np.all(~strong | confirmed) and np.all(~confirmed | hybrid)
    out = {}
    for key, flags in [('threshold', strong), ('hybrid', hybrid), ('confirmed', confirmed)]:
        tp, fp, fn, tn = [int(a.sum()) for a in
                          (truth & flags, ~truth & flags, truth & ~flags, ~truth & ~flags)]
        out[key] = dict(tp=tp, fp=fp, fn=fn, tn=tn, fpr=fp/(tn+fp),
                        precision=tp/max(tp+fp, 1), recall=tp/(tp+fn))
    return out


def evaluate():
    detector = Hybrid()
    values, expected, kinds = dataset()
    x = ((values - expected) / SCALE)[2016:]
    y = kinds[2016:] != 'normal'
    original = measure(x, y, detector)
    arrays = [sample(seed) for seed in range(100, 120)]
    holdout = measure(np.vstack([a for a, _ in arrays]), np.concatenate([b for _, b in arrays]), detector)
    return dict(original=original, seeds=[100, 119], pooled=holdout)


if __name__ == '__main__':
    data = json.dumps(evaluate(), indent=2)
    print(data)
    path = Path('artifacts/false_positives.json')
    path.parent.mkdir(exist_ok=True)
    path.write_text(data + '\n', encoding='utf-8')
