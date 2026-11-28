"""ENG-11 telecom scenario: order fallout resolution (synthetic data, seeded truth)."""

from telco.fallout.answer import ANSWER_SCHEMA, Answer, parse_answer
from telco.fallout.cases import NOVEL, RECURRING
from telco.fallout.consistency import consistency_check
from telco.fallout.generate import generate, generate_batch
from telco.fallout.scenario import Scenario
from telco.fallout.score import Score, score
from telco.fallout.skills import procedure_text, write_skills
from telco.fallout.solvers import naive_solver, reference_solver
from telco.fallout.truth import ExpectedAction, Truth
from telco.fallout.verify import verify_answer

__all__ = [
    "ANSWER_SCHEMA",
    "NOVEL",
    "RECURRING",
    "Answer",
    "ExpectedAction",
    "Scenario",
    "Score",
    "Truth",
    "consistency_check",
    "generate",
    "generate_batch",
    "naive_solver",
    "parse_answer",
    "procedure_text",
    "reference_solver",
    "score",
    "verify_answer",
    "write_skills",
]
