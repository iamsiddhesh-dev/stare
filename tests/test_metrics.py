import numpy as np
import pytest

from bench import metrics


def sklearn_style_reference(y_true: np.ndarray, y_pred: np.ndarray) -> tuple[float, float]:
    """Slow, literal per-column F1 as sklearn defines it, with zero_division=0."""
    per_label = []
    for j in range(y_true.shape[1]):
        t, p = y_true[:, j], y_pred[:, j]
        tp = int(((t == 1) & (p == 1)).sum())
        fp = int(((t == 0) & (p == 1)).sum())
        fn = int(((t == 1) & (p == 0)).sum())
        per_label.append(0.0 if tp + fp + fn == 0 else 2 * tp / (2 * tp + fp + fn))
    tp = int(((y_true == 1) & (y_pred == 1)).sum())
    fp = int(((y_true == 0) & (y_pred == 1)).sum())
    fn = int(((y_true == 1) & (y_pred == 0)).sum())
    return 2 * tp / (2 * tp + fp + fn), sum(per_label) / len(per_label)


def test_empty_label_sets_get_an_extra_none_column():
    m = metrics.to_matrix([["3"], [], ["P1-1", "6", "13"]])
    assert m.shape == (3, 11)
    assert m[1].tolist() == [0] * 10 + [1]  # no label -> the "none" column
    assert m[2, metrics.LABELS.index("6")] == 1 and m[2, -1] == 0  # "13" is outside the space


def test_hand_computed_example():
    gold = [["3"], [], ["6", "8"], ["6"]]
    pred = [["3", "6"], [], ["6"], []]
    # Columns that matter: 3: tp1. 6: tp1 fp1 fn1. 8: fn1. none: tp1 (case 2) fp1 (case 4).
    # micro: tp=3, fp=2, fn=2 -> 6/10 = 0.6
    # macro over 11 columns: 3 -> 1.0, 6 -> 0.5, 8 -> 0.0, none -> 2/3, seven empty columns -> 0
    s = metrics.score(gold, pred)
    assert s["micro_f1"] == pytest.approx(0.6)
    assert s["macro_f1"] == pytest.approx((1.0 + 0.5 + 0.0 + 2 / 3) / 11)


def test_matches_literal_reference_on_random_data():
    rng = np.random.default_rng(1)
    gold = [[n for n in metrics.LABELS if rng.random() < 0.15] for _ in range(200)]
    pred = [[n for n in metrics.LABELS if rng.random() < 0.2] for _ in range(200)]
    micro, macro = sklearn_style_reference(metrics.to_matrix(gold), metrics.to_matrix(pred))
    s = metrics.score(gold, pred)
    assert s["micro_f1"] == pytest.approx(micro)
    assert s["macro_f1"] == pytest.approx(macro)


def test_bootstrap_is_seeded_and_brackets_the_score():
    rng = np.random.default_rng(2)
    gold = [[n for n in metrics.LABELS if rng.random() < 0.2] for _ in range(100)]
    pred = [g if rng.random() < 0.7 else ["6"] for g in gold]
    ci = metrics.bootstrap_ci(gold, pred)
    assert ci == metrics.bootstrap_ci(gold, pred)
    s = metrics.score(gold, pred)
    assert ci["micro_f1"][0] <= s["micro_f1"] <= ci["micro_f1"][1]


def test_paired_bootstrap_sees_a_clear_gain():
    rng = np.random.default_rng(3)
    gold = [[n for n in metrics.LABELS if rng.random() < 0.2] for _ in range(150)]
    weak = [["6"] for _ in gold]
    strong = [g if rng.random() < 0.8 else ["6"] for g in gold]
    test = metrics.paired_bootstrap(gold, weak, strong)
    assert test["micro_f1"]["delta"] > 0
    assert test["micro_f1"]["p_value"] < 0.01
    same = metrics.paired_bootstrap(gold, weak, weak)
    assert same["micro_f1"]["delta"] == 0 and same["micro_f1"]["p_value"] == 1.0
