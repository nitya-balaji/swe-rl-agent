import pytest

from evaluate import summarize_task, wilson_interval


def test_wilson_interval_half():
    low, high = wilson_interval(10, 20)
    assert low == pytest.approx(0.299, abs=1e-3)
    assert high == pytest.approx(0.701, abs=1e-3)


def test_wilson_interval_none_solved():
    # 0/20 doesn't prove the true rate is 0: it could still be up to ~16%
    low, high = wilson_interval(0, 20)
    assert low == pytest.approx(0.0, abs=1e-9)
    assert high == pytest.approx(0.161, abs=1e-3)


def test_wilson_interval_all_solved():
    low, high = wilson_interval(20, 20)
    assert high == pytest.approx(1.0, abs=1e-9)
    assert low == pytest.approx(0.839, abs=1e-3)


def test_summarize_task():
    def score(binary, fraction, leaky):
        return {
            "reward_binary": binary, "reward_fraction": fraction, "reward_leaky": leaky,
            "f2p_passed": 2 if binary else 0, "p2p_passed": 5, "timed_out": False, "output": "",
        }

    scores = [score(1.0, 1.0, 1.0), score(0.0, 0.0, 0.0), score(1.0, 1.0, 1.0), score(0.0, 0.71, 1.0)]
    summary = summarize_task(scores, patches=["p1", "", "p3", "p4"])
    assert summary["solved"] == 2
    assert summary["n"] == 4
    assert summary["solve_rate"] == 0.5
    assert summary["mean_leaky"] == 0.75
    assert len(summary["rollouts"]) == 4
    assert summary["rollouts"][1]["patch"] == ""