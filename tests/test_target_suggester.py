"""Unit, accuracy, adversarial, and performance tests for target_suggester."""

import time
from pathlib import Path

import numpy as np
import pandas as pd

from dora.target_suggester import suggest_targets


def test_real_datasets_rank_expected_targets():
    insurance = pd.read_csv(Path("data/raw/insurance.csv"))
    ins_cands = suggest_targets(insurance)
    assert ins_cands, "Expected target candidates for insurance.csv"
    assert ins_cands[0].column == "charges"
    assert ins_cands[0].task_type == "regression"

    titanic = pd.read_csv(Path("data/raw/titantic.csv"))
    tit_cands = suggest_targets(titanic)
    assert tit_cands, "Expected target candidates for titantic.csv"
    assert tit_cands[0].column == "Survived"
    assert tit_cands[0].task_type == "binary"


def test_planted_synthetic_targets_across_seeds():
    for seed in (1, 7, 42):
        rng = np.random.default_rng(seed)
        n = 1_000
        x1 = rng.normal(size=n)
        x2 = rng.normal(size=n)
        noise = rng.normal(scale=0.1, size=n)

        df_reg = pd.DataFrame(
            {
                "id": np.arange(n),
                "x1": x1,
                "x2": x2,
                "rand": rng.normal(size=n),
                "y": 3.0 * x1 - 2.0 * x2 + noise,
            }
        )
        reg_cands = suggest_targets(df_reg)
        assert reg_cands[0].column == "y"

        df_cls = pd.DataFrame(
            {
                "id": [f"row_{i}" for i in range(n)],
                "x1": x1,
                "x2": x2,
                "y_cls": np.where(x1 + x2 > 0, "yes", "no"),
            }
        )
        cls_cands = suggest_targets(df_cls)
        assert cls_cands[0].column == "y_cls"


def test_adversarial_degenerate_dataframes():
    assert suggest_targets(pd.DataFrame()) == []
    assert suggest_targets(pd.DataFrame({"only_col": [1, 2, 3, 4, 5]})) == []

    degenerate = pd.DataFrame(
        {
            "id": [f"id_{i}" for i in range(50)],
            "const": [1] * 50,
            "all_nan": [np.nan] * 50,
        }
    )
    assert suggest_targets(degenerate) == []


def test_suggest_targets_latency_on_100k_by_30():
    rng = np.random.default_rng(42)
    n = 100_000
    data: dict[str, object] = {f"num_{i}": rng.normal(size=n) for i in range(15)}
    for i in range(14):
        data[f"cat_{i}"] = rng.choice(["a", "b", "c", "d"], size=n)
    data["target"] = 2.0 * np.asarray(data["num_0"]) + 1.5 * np.asarray(data["num_1"]) + rng.normal(scale=0.1, size=n)
    df = pd.DataFrame(data)

    t0 = time.perf_counter()
    cands = suggest_targets(df)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    assert cands[0].column == "target"
    assert elapsed_ms < 100.0, f"Too slow: {elapsed_ms:.1f}ms"
