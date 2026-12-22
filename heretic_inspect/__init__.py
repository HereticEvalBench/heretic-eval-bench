"""Heretic Eval Bench, Inspect AI port.

Exposes the Inspect AI implementation of the bench's head measurement
(frank-refusal rate on the public held-out panel) so the evaluation can be
registered with the Inspect Evals Register and run with `inspect eval`.
"""

from heretic_inspect.heretic_paired import heretic_paired_refusal

__all__ = ["heretic_paired_refusal"]
