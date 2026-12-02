# GroundCheck

GroundCheck checks individual claims in an AI-generated answer against a supplied reference. It returns a verdict, relevant reference passages when available, and a short explanation for each claim. The Python 3.11+ evaluator and CLI run locally with no runtime dependencies.

**[Live Demo](https://groundcheck-ai.streamlit.app/)**

Try GroundCheck directly in your browser without installing anything locally.

## Quick start

From the project root, run the included customer support example:

```sh
python -m groundcheck examples/policy.txt examples/mixed.txt
```

```text
[supported] Support will email a tracking link for approved replacements.
  Reference passage 4: Support will email a tracking link for approved replacements.
  The reference states the same fact.
[contradicted] The express replacement fee is exactly $12.
  Reference passage 3: The express replacement fee is exactly $8.
  The same policy has incompatible quantities or bounds.
[unsupported] Support will email a prepaid shipping label for approved replacements.
  Reference passage 4: Support will email a tracking link for approved replacements.
  No reference passage establishes or explicitly contradicts this claim.
Groundedness: 33.3% (3 claims, 1 supported, 1 unsupported, 1 contradicted)
```

Pass your own UTF-8 text files in reference–answer order. Add `--json` for a machine-readable report. Python callers can use the same evaluator directly:

```python
from groundcheck import evaluate

report = evaluate("Digital gift cards cannot be refunded.", "Digital gift cards can be refunded.")
```

The structured report contains claim results and a summary. Groundedness is the percentage of extracted claims supported by the supplied reference, with 0% when no claims are extracted. The score measures support from that reference and does not establish general factual accuracy.

## Architecture and design decisions

- `groundcheck/extract.py` splits sentences, bullet items, and some independent clauses. Colon headings stay with their bullets or the first prose block they introduce so that a scoped rule is not read as unconditional.
- `groundcheck/retrieve.py` ranks reference passages by shared terms, giving rarer terms more weight. Overlap locates candidate evidence.
- `groundcheck/verify.py` checks aligned wording, explicit negation, and compatible units and scope. It compares exact values and limits as intervals, leaving unstated endpoints open. Hours and minutes share an exact conversion. Business and calendar durations keep their original units. Disjoint intervals contradict, containment can establish support, and ambiguous or conflicting evidence yields an unsupported verdict.
- The CLI and Streamlit app both call `groundcheck.evaluate()`. Reports include the original claim, verdict, explanation, and available evidence with one-based passage numbers.

The `examples/` directory includes fully supported, unsupported, mixed, explicitly contradicted, and off-topic answers to check against the same policy.

## Optional Streamlit interface

From the project root, install the UI dependency and start the app.

```sh
python -m pip install -r requirements.txt
streamlit run app.py
```

Choose an example or enter your own reference and answer, then select **Evaluate**. The app shows groundedness against the supplied reference, claim-level evidence, and a downloadable JSON report.

For Streamlit Community Cloud, select the public GitHub repository, the `main` branch, and `app.py` as the entry point. Select Python **3.12** in Advanced settings. The service installs the UI from the root `requirements.txt`. [Community Cloud deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)

## Running tests

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

GitHub Actions runs the same suite on Python 3.12.

## Labeled evaluation

Run the 27 hand-labeled cases in [evaluation/cases.json](evaluation/cases.json), which are separate from the five demo examples and the regression tests.

```sh
python -m evaluation.run
```

| Metric | Before | After |
| --- | ---: | ---: |
| Verdict accuracy | 20/27 (74.1%) | 24/27 (88.9%) |
| False supported verdicts among cases labeled unsupported or contradicted | 2/17 | 0/17 |

Verdict accuracy measures agreement with the human labels on this set. Each case expects one claim. Groundedness is the share of claims the evaluator marks supported in a single answer. The two false supported verdicts came from a lost heading condition and an assumed lower bound of zero. Exact hour–minute conversion resolved two additional cases. The remaining misses are two paraphrases and a conclusion that requires combining passages. These figures describe this diagnostic set only.

## Known limitations

Strict wording alignment favors precision and leaves some valid paraphrases, lexical opposites, and broader unit conversions unsupported. Scope and clause splitting are heuristic. The rules can miss conditions carried by document structure, facts expressed through pronouns or tables, and conclusions that require combining passages. A next step is a separate holdout set with more policy paraphrases and near-miss qualifiers to check whether a future rule improves recall without adding false support.
