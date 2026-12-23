"""Bayesian Knowledge Tracing: the probability a learner knows a concept, updated per answer.

P(correct | knows) = 1 - slip;  P(correct | does not know) = guess.
After the evidence update the learner may also learn the concept with probability `learn`.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class BktParameters:
    prior: float = 0.2
    learn: float = 0.25
    slip: float = 0.1
    guess: float = 0.25  # four-option multiple choice


class MasteryModel:
    def __init__(self, parameters: BktParameters | None = None) -> None:
        self.parameters = parameters or BktParameters()

    @property
    def prior(self) -> float:
        return self.parameters.prior

    def update(self, probability: float, is_correct: bool) -> float:
        slip, guess, learn = self.parameters.slip, self.parameters.guess, self.parameters.learn
        if is_correct:
            evidence = probability * (1 - slip) / (probability * (1 - slip) + (1 - probability) * guess)
        else:
            evidence = probability * slip / (probability * slip + (1 - probability) * (1 - guess))
        return evidence + (1 - evidence) * learn
