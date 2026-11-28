"""Personas: who writes the task message. Dispatch table, one head builder per persona."""

from study.personas import expert, junior

HEADS = {"expert": expert.head, "junior": junior.head}
PERSONAS = tuple(HEADS)
