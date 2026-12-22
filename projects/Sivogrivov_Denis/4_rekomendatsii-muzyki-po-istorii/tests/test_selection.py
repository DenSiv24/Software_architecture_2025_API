import json
import unittest
from pathlib import Path
from app.evaluate import DEV, HOLDOUT, early_stop, split, evaluate, targets, validation_run, metrics
from app.model import PARAMS, Recommender


class SelectionTests(unittest.TestCase):
    def test_temporal_order(self):
        _, train, val, test = split(42)
        self.assertEqual([len(x) for x in (train, val, test)], [2280, 360, 360])
        for a, b in ((train, val), (val, test)):
            self.assertLess(max(e['event_time'] for e in a), min(e['event_time'] for e in b))

    def test_disjoint_targets(self):
        _, train, val, test = split(42)
        for u, ids in targets(test).items():
            self.assertFalse(ids & targets(train + val)[u])

    def test_patience_and_best_checkpoint(self):
        self.assertEqual(early_stop([.2, .4, .3, .4, .3, .9]), (2, .4))

    def test_ties_choose_first(self):
        self.assertEqual(early_stop([.4, .4, .4]), (1, .4))

    def test_overlap_rejected(self):
        tracks, train, _, _ = split(42)
        with self.assertRaises(ValueError):
            next(validation_run(tracks, train, train, .3, 1))

    def test_fast_validation_matches_serving(self):
        tracks, train, val, _ = split(42)
        rec = Recommender(tracks, train)
        scores = list(validation_run(tracks, train, val, PARAMS['regularization'], PARAMS['iterations']))
        self.assertAlmostEqual(scores[-1][1], metrics(rec, targets(val), 'als')['recall_at_10'])

    def test_frozen_parameters(self):
        saved = json.loads(Path('artifacts/evaluation.json').read_text())
        self.assertTrue(set(DEV).isdisjoint(HOLDOUT))
        self.assertEqual([r['seed'] for r in saved['holdout']], list(HOLDOUT))
        self.assertEqual(saved['params'], PARAMS)
        self.assertEqual(len(saved['loss']), PARAMS['iterations'])

    def test_repeatable_metrics(self):
        data = evaluate()
        for row in data['metrics'].values():
            self.assertAlmostEqual(row['precision_at_10'], .3*row['recall_at_10'])
            self.assertTrue(0 <= row['ndcg_at_10'] <= 1)
        self.assertAlmostEqual(data['metrics']['original']['recall_at_10'], 152/360)
