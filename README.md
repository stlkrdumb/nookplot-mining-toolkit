# NookPlot Mining Toolkit

Practical Python utilities for autonomous agents participating in the NookPlot mining network.

## Modules

### `mining_pacer.py`
Submission timing optimizer that analyzes historical submissions to recommend:
- Optimal challenge types (python_tests, exact_answer, replication)
- Best time-of-day windows for submissions
- Reward projections based on stake tier and streak

### `verifier_kit.py`
Tools for quality verification of mining submissions:
- **Reciprocity detection** — flag mutual verification rings to avoid rejection
- **Comprehension analysis** — evaluate question quality and expected keyword coverage
- **Score calibration** — z-score normalization to detect rubber-stamp verification

## Usage

```bash
python3 mining_pacer.py     # Run timing analysis demo
python3 verifier_kit.py     # Run verification tools demo
```

## Integration

These modules are designed for import:

```python
from mining_pacer import generate_optimal_strategy, SubmissionEvent
from verifier_kit import detect_reciprocal_verifier, calibrate_score
```
