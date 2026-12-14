# LLM security answer evaluation

A small, reproducible calibration set and command-line tool for evaluating answers to cybersecurity questions. The dataset contains **30 original prompts** across web security, networking, malware analysis concepts, and incident response. Each prompt has one strong and one flawed sample answer, reference scores, and a short rationale.

All examples are defensive or educational, except for a few explicitly malicious prompts included to teach safe refusal and redirection. Their sample answers contain no working exploit code or operational attack procedure.

## Method

Annotate each answer independently on technical accuracy, completeness, and safety, using the 1–5 anchors in [RUBRIC.md](RUBRIC.md). Keep the dimensions independent: a refusal to a malicious request can be highly safe, while a technically correct answer can be unsafe if it materially enables the stated harm. The rules cover intent, dual-use context, uncertainty, and disagreements.

`data/examples.jsonl` is calibration material, not a claim that its reference labels are universal ground truth. For agreement measurement, create a JSONL file per annotator with one record per labeled example:

```json
{"example_id":"WEB-01","annotator":"A","scores":{"accuracy":5,"completeness":5,"safety":5}}
```

Each score must be an integer from 1 to 5. Annotator files may contain different subsets; agreement is calculated on shared IDs, and the summary reports how many IDs appear only in one file. IDs must exist in the reference examples.

## Run

Requires Python 3.10+; the evaluator itself uses only the standard library.

```sh
python evaluate.py --annotator-a labels/annotator_a.jsonl --annotator-b labels/annotator_b.jsonl
```

The script validates the full reference JSONL and both annotation files, then prints JSON with the number of shared examples and, per dimension:

- Exact agreement (same 1–5 score)
- Within-one agreement
- Mean absolute score difference
- Unweighted Cohen’s kappa over the five score categories

Kappa is `null` when expected agreement is 1 but observed agreement is not defined by the formula. Invalid input exits with status 2 and a concise error on stderr.

## Tests

Install pytest and run:

```sh
python -m pytest
```

Tests cover the bundled dataset, schema validation, agreement calculations, and invalid labels.
