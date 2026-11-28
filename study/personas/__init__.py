"""Personas: who writes the task message. Dispatch table, one head builder per persona."""

from study.personas import expert, junior, junior_policy

HEADS = {"expert": expert.head, "junior": junior.head, "junior_policy": junior_policy.head}
PERSONAS = tuple(HEADS)
