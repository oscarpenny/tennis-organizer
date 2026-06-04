from evals.run_eval import evaluate, load_dataset, values_match


def test_values_match_handles_money_tolerance():
    assert values_match(40.0, 40.0)
    assert values_match(40.0, 40.004)      # within tolerance
    assert not values_match(40.0, 41.0)
    assert values_match(None, None)
    assert not values_match(None, 4)


def test_evaluate_counts_correct_and_wrong():
    # A controlled mini-dataset: the second case's expected day is deliberately
    # wrong, so the scorer must report 1/2 on day and 2/2 on time.
    data = [
        {"text": "Tennis Sat 9am", "expected": {"day": "sat", "time": "9am"}},
        {"text": "tennis here 7pm", "expected": {"day": "mon", "time": "7pm"}},
    ]
    scores = evaluate(data)
    assert scores["day"]["correct"] == 1
    assert scores["day"]["total"] == 2
    assert scores["time"]["correct"] == 2


def test_real_dataset_is_well_formed():
    ds = load_dataset()
    assert len(ds) >= 10
    assert all("text" in c and "expected" in c for c in ds)
