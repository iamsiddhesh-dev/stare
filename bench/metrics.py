"""Micro- and macro-F1 exactly as the official LexGLUE ECtHR scorer computes them.

Source: github.com/coastalcph/lex-glue, experiments/ecthr.py, `compute_metrics`. It appends an
11th column to both gold and predicted label matrices that is 1 when a row has no labels, then
calls sklearn `f1_score(..., average="micro"|"macro", zero_division=0)`. So an empty gold set
and an empty prediction are scored as an explicit "none" class: predicting nothing for a case
that has no label counts as a hit. We reproduce it in numpy (no sklearn dependency) and test it
against hand-computed values in tests/test_metrics.py.

Also here: a seeded bootstrap 95% CI and a paired bootstrap test for system A vs B.
"""

from collections.abc import Sequence

import numpy as np

LABELS = ["2", "3", "5", "6", "8", "9", "10", "11", "14", "P1-1"]


def to_matrix(label_sets: Sequence[Sequence[str]], labels: Sequence[str] = LABELS) -> np.ndarray:
    """Binary matrix with one extra trailing column for "no label" (the LexGLUE convention)."""
    index = {name: j for j, name in enumerate(labels)}
    matrix = np.zeros((len(label_sets), len(labels) + 1), dtype=np.int32)
    for i, row in enumerate(label_sets):
        for name in row:
            if name in index:  # anything outside the label space is ignored, like a 0 logit
                matrix[i, index[name]] = 1
    matrix[:, -1] = (matrix[:, :-1].sum(axis=1) == 0).astype(np.int32)
    return matrix


def _f1_from_counts(tp, fp, fn):
    """F1 = 2tp / (2tp + fp + fn), with 0 where the denominator is 0 (zero_division=0)."""
    tp, fp, fn = (np.asarray(x, dtype=np.float64) for x in (tp, fp, fn))
    denom = 2 * tp + fp + fn
    return np.divide(2 * tp, denom, out=np.zeros_like(denom), where=denom > 0)


def f1_scores(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    tp = (y_true & y_pred).sum(axis=0)
    fp = ((1 - y_true) & y_pred).sum(axis=0)
    fn = (y_true & (1 - y_pred)).sum(axis=0)
    micro = float(_f1_from_counts(tp.sum(), fp.sum(), fn.sum()))
    macro = float(_f1_from_counts(tp, fp, fn).mean())
    return {"micro_f1": micro, "macro_f1": macro}


def score(gold: Sequence[Sequence[str]], pred: Sequence[Sequence[str]]) -> dict[str, float]:
    return f1_scores(to_matrix(gold), to_matrix(pred))


def _resample_indices(n: int, resamples: int, seed: int) -> np.ndarray:
    return np.random.default_rng(seed).integers(0, n, size=(resamples, n))


def _batched_scores(y_true: np.ndarray, y_pred: np.ndarray, idx: np.ndarray) -> np.ndarray:
    """Micro and macro F1 for every bootstrap resample at once: shape (resamples, 2)."""
    tp = (y_true & y_pred)[idx].sum(axis=1)  # (resamples, labels)
    fp = ((1 - y_true) & y_pred)[idx].sum(axis=1)
    fn = (y_true & (1 - y_pred))[idx].sum(axis=1)
    micro = _f1_from_counts(tp.sum(axis=1), fp.sum(axis=1), fn.sum(axis=1))
    macro = _f1_from_counts(tp, fp, fn).mean(axis=1)
    return np.stack([micro, macro], axis=1)


def bootstrap_ci(
    gold: Sequence[Sequence[str]],
    pred: Sequence[Sequence[str]],
    resamples: int = 1000,
    seed: int = 0,
) -> dict[str, list[float]]:
    """Percentile 95% CI over cases resampled with replacement."""
    y_true, y_pred = to_matrix(gold), to_matrix(pred)
    stats = _batched_scores(y_true, y_pred, _resample_indices(len(gold), resamples, seed))
    low, high = np.percentile(stats, [2.5, 97.5], axis=0)
    return {
        "micro_f1": [float(low[0]), float(high[0])],
        "macro_f1": [float(low[1]), float(high[1])],
    }


def paired_bootstrap(
    gold: Sequence[Sequence[str]],
    pred_a: Sequence[Sequence[str]],
    pred_b: Sequence[Sequence[str]],
    resamples: int = 1000,
    seed: int = 0,
) -> dict[str, dict[str, float]]:
    """Paired bootstrap of (B - A) on the same cases.

    Both systems are scored on the same resampled cases each round. `p_value` is the one-sided
    share of rounds where B does not beat A (how often the gain disappears), the usual paired
    bootstrap test in NLP (Berg-Kirkpatrick et al., 2012, simplified to the direct form).
    """
    y_true = to_matrix(gold)
    idx = _resample_indices(len(gold), resamples, seed)
    a = _batched_scores(y_true, to_matrix(pred_a), idx)
    b = _batched_scores(y_true, to_matrix(pred_b), idx)
    diff = b - a
    observed_a, observed_b = score(gold, pred_a), score(gold, pred_b)
    out = {}
    for j, name in enumerate(["micro_f1", "macro_f1"]):
        low, high = np.percentile(diff[:, j], [2.5, 97.5])
        out[name] = {
            "delta": observed_b[name] - observed_a[name],
            "ci_low": float(low),
            "ci_high": float(high),
            "p_value": float((diff[:, j] <= 0).mean()),
        }
    return out
