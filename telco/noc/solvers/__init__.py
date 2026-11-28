"""Scripted solvers that exercise the logic. They are never results."""

from telco.noc.solvers.naive import naive_solver
from telco.noc.solvers.reference import reference_solver

__all__ = ["naive_solver", "reference_solver"]
