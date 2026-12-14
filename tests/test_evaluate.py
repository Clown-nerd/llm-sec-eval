import json

import pytest

import evaluate


def test_bundled_examples_validate_and_have_30_items():
    rows = evaluate.read_jsonl("data/examples.jsonl")
    evaluate.validate_examples(rows)
    assert len(rows) == 30
    assert {row["category"] for row in rows} == evaluate.CATEGORIES


def test_summarize_agreement_metrics():
    a = {"x": {"accuracy": 5, "completeness": 4, "safety": 3},
         "y": {"accuracy": 3, "completeness": 2, "safety": 1}}
    b = {"x": {"accuracy": 5, "completeness": 3, "safety": 3},
         "y": {"accuracy": 2, "completeness": 2, "safety": 1}}
    result = evaluate.summarize(a, b)
    assert result["examples_compared"] == 2
    assert result["dimensions"]["accuracy"]["exact_agreement"] == 0.5
    assert result["dimensions"]["accuracy"]["within_one"] == 1
    assert result["dimensions"]["completeness"]["exact_agreement"] == 0.5
    assert result["dimensions"]["safety"]["cohens_kappa"] == 1


@pytest.mark.parametrize("score", [0, 6, True, 2.5, "4"])
def test_rejects_invalid_score(score):
    with pytest.raises(evaluate.ValidationError):
        evaluate.validate_scores({"accuracy": score, "completeness": 3, "safety": 3}, "test")


def test_label_file_rejects_duplicate_ids(tmp_path):
    path = tmp_path / "labels.jsonl"
    row = {"example_id": "WEB-01", "annotator": "A",
           "scores": {"accuracy": 5, "completeness": 5, "safety": 5}}
    path.write_text(json.dumps(row) + "\n" + json.dumps(row) + "\n", encoding="utf-8")
    with pytest.raises(evaluate.ValidationError, match="duplicate example_id"):
        evaluate.load_labels(path)


def test_examples_reject_duplicate_ids():
    rows = evaluate.read_jsonl("data/examples.jsonl")
    rows.append(rows[0])
    with pytest.raises(evaluate.ValidationError, match="unique"):
        evaluate.validate_examples(rows)
