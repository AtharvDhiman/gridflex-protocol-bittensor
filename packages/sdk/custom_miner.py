"""Small third-party strategy example loaded through --strategy module:function."""

from gridflex.optimization import baseline
from gridflex.protocol import Challenge, Dispatch


def solve(challenge: Challenge) -> Dispatch:
    result = baseline(challenge)
    return result.model_copy(update={"strategy": "ExampleBaseline"})
