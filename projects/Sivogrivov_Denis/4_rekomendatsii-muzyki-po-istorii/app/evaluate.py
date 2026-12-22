"""Offline selection and evaluation. No test targets enter select()."""
import argparse
import json
from collections import defaultdict, Counter
from pathlib import Path
import numpy as np
from app.data import make_data
from app.model import Recommender, checkpoints, PARAMS

DEV = range(42, 47)
HOLDOUT = range(100, 110)
ORIGINAL = dict(iterations=12, regularization=0.3)


def split(seed):
    tracks, events = make_data(seed)
    duration = {t['track_id']: t['duration_sec'] for t in tracks}
    groups = defaultdict(list)
    for e in events:
        groups[e['user_id']].append(dict(e, duration_sec=duration[e['track_id']]))
    train, val, test = [], [], []
    for rows in groups.values():
        rows.sort(key=lambda e: e['event_time'])
        if len(rows) != 25 or len({e['track_id'] for e in rows}) != 25:
            raise ValueError("This benchmark requires 25 distinct tracks per user")
        train.extend(rows[:19])
        val.extend(rows[19:22])
        test.extend(rows[22:])
    return tracks, train, val, test


def targets(events):
    result = defaultdict(set)
    for row in events:
        result[row['user_id']].add(row['track_id'])
    return result


def validation_run(tracks, train, validation, reg, limit):
    rec = Recommender(tracks, train, strategy='popularity')
    truth = targets(validation)
    mask = np.zeros_like(rec.matrix, dtype=bool)
    for u, ids in rec.seen.items():
        mask[rec.users[u], list(ids)] = True
    correct = np.zeros_like(mask)
    for u, ids in truth.items():
        correct[rec.users[u], [rec.items[i] for i in ids]] = True
    if (mask & correct).any():
        raise ValueError("Training and validation overlap")
    for x, y, loss in checkpoints(rec.matrix, iterations=limit, regularization=reg):
        scores = x @ y.T
        scores[mask] = -np.inf
        top = np.argsort(-scores, axis=1, kind='stable')[:, :10]
        recall = np.take_along_axis(correct, top, axis=1).sum() / correct.sum()
        yield float(loss), float(recall)


def early_stop(values, patience=3):
    best, step = -1, 0
    for i, value in enumerate(values, 1):
        if value > best:
            best, step = value, i
        if i - step >= patience:
            break
    if not step:
        raise ValueError("No validation scores")
    return step, best


def select(datasets, grid=(0.1, 0.3, 1.0, 3.0), limit=24, patience=3):
    curves, candidates = {}, []
    for reg in grid:
        runs = [validation_run(*data, reg, limit) for data in datasets]
        rows = curves[str(reg)] = []

        def values():
            for batch in zip(*runs):
                loss, score = np.mean(batch, axis=0)
                rows.append(dict(loss=float(loss), recall=float(score)))
                yield float(score)

        step, score = early_stop(values(), patience)
        candidates.append((-score, step, reg))
    _, step, reg = min(candidates)
    return dict(iterations=step, regularization=reg), curves


def metrics(rec, truth, method):
    scores, coverage = [], set()
    discounts = 1 / np.log2(np.arange(2, 12))
    for user, relevant in truth.items():
        if method == 'genre':
            counts = Counter(rec.tracks[i]['genre'] for i in rec.seen[user])
            items = [t for i, t in enumerate(rec.tracks) if i not in rec.seen[user]]
            items.sort(key=lambda t: (-counts[t['genre']], t['track_id']))
            ranked = [t['track_id'] for t in items[:10]]
        else:
            ranked = [t['track_id'] for t in rec.recommend(user, 10, method)]
        hits = np.array([i in relevant for i in ranked])
        scores.append((hits.sum()/10, hits.sum()/len(relevant),
                       hits @ discounts / discounts[:len(relevant)].sum()))
        coverage.update(ranked)
    p, r, ndcg = np.mean(scores, axis=0)
    return dict(precision_at_10=float(p), recall_at_10=float(r),
                ndcg_at_10=float(ndcg), coverage=len(coverage)/len(rec.tracks))


def evaluate(seed=42, params=None):
    tracks, train, val, test = split(seed)
    history = train + val
    rec = Recommender(tracks, history, params=params)
    old = Recommender(tracks, history, params=ORIGINAL)
    truth = targets(test)
    result = {a: metrics(rec, truth, a) for a in ('popularity', 'genre', 'als')}
    result['original'] = metrics(old, truth, 'als')
    return dict(seed=seed, users=len(truth), tracks=len(tracks), events=len(history)+len(test),
                train=len(history), test=len(test), metrics=result, loss=rec.model.losses,
                backend='numpy', params=rec.model.params)


def experiment():
    dev = [split(seed)[:3] for seed in DEV]
    selected, curves = select(dev)
    # Independent diagnostic run, never used to update selected parameters.
    diagnostic = np.mean([list(validation_run(*data, .3, 24)) for data in dev], axis=0)
    runs = [evaluate(seed, selected) for seed in HOLDOUT]
    means = {}
    for method, row in runs[0]['metrics'].items():
        means[method] = {k: float(np.mean([r['metrics'][method][k] for r in runs])) for k in row}
    result = evaluate(42, selected)
    result.update(validation_seeds=list(DEV), curves=curves, diagnostic=diagnostic.tolist(),
                  holdout=runs, mean_metrics=means)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true', help='Save selected settings for next service start')
    args = parser.parse_args()
    report = experiment()
    if args.apply:
        Path(__file__).with_name('als_params.json').write_text(json.dumps(report['params'], indent=2)+'\n')
    elif report['params'] != PARAMS:
        raise SystemExit("Selected settings differ. Inspect the data and run with --apply to update.")
    path = Path('artifacts/evaluation.json')
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ('params','metrics','mean_metrics')}, indent=2))
