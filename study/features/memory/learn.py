"""CLI: the LEARN phase of the memory experiment. Live model only; never run it from a test.

  python -m study.features.memory.learn --scenario noc --train 10 --seed-start 100 \\
      --persona junior --dir local/memory/noc-a

`--train N` counts like `study.run --seeds N` (seeds for noc, orders in the batch for fallout)
and `--difficulty` and `--mode` like `study.run`; use the same mode for the test phase. The
directory must be new or empty. Afterwards run the held-out seeds with the memory arm (the
generic arm name `memory`, condition from the environment; `memory_learned` once the arm table
registers EXTRA_ARMS):

  STUDY_MEMORY_COND=learned STUDY_MEMORY_DIR=local/memory/noc-a python -m study.run \\
      --scenario noc --seeds 10 --seed-start 500 --persona junior --arms memory \\
      --out measurements/noc_mem_learned.jsonl

The arm refuses any scenario whose seed was a train seed. Pass `--test-seed-start` and
`--test-seeds` here to fail early on an overlap. Prints what LEARN cost."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from study.families import family_names, get_family
from study.features.memory.config import MAX_CHARS, MemoryConfigError
from study.features.memory.learn_run import LearnCost, learn
from study.features.memory.store import overlap
from study.personas import PERSONAS


def _csv(text: str) -> tuple[str, ...]:
    return tuple(part.strip() for part in text.split(",") if part.strip())


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="study.features.memory.learn", description=__doc__)
    p.add_argument("--scenario", required=True, choices=family_names())
    p.add_argument("--train", type=int, required=True, help="seeds (noc) or orders (fallout)")
    p.add_argument("--seed-start", type=int, required=True)
    p.add_argument("--persona", default="junior", choices=PERSONAS)
    p.add_argument("--dir", type=Path, required=True, dest="directory")
    p.add_argument("--difficulty", default=None, type=_csv)
    p.add_argument("--mode", default=None)
    p.add_argument("--max-chars", type=int, default=MAX_CHARS)
    p.add_argument("--no-history", action="store_true", help="do not keep a searchable history")
    p.add_argument("--test-seed-start", type=int, default=None)
    p.add_argument("--test-seeds", type=int, default=None)
    return p


def _scenarios(args, family, start: int, count: int) -> list:
    mode = args.mode or family.default_mode
    difficulties = tuple(args.difficulty or family.default_difficulties)
    return family.scenarios(start, count, difficulties, mode, False)


def _check_held_out(args, family, train: list) -> None:
    if (args.test_seed_start is None) != (args.test_seeds is None):
        raise MemoryConfigError("--test-seed-start and --test-seeds go together")
    if args.test_seed_start is None:
        return
    test = _scenarios(args, family, args.test_seed_start, args.test_seeds)
    if shared := overlap({s.seed for s in train}, {s.seed for s in test}):
        raise MemoryConfigError(f"test seeds overlap train seeds: {shared[:5]}")


def _report(cost: LearnCost, directory: Path) -> str:
    return (
        f"learn: {cost.runs} runs ({cost.failed} failed), steps {cost.steps}, tool calls "
        f"{cost.tool_calls}, tokens in {cost.tokens_in}, tokens out {cost.tokens_out}\n"
        f"memory: MEMORY.md {cost.memory_chars} chars, USER.md {cost.user_chars} chars, "
        f"history messages {cost.history_messages}; written to {directory}"
    )


def main(argv: list[str] | None = None, provider=None) -> int:
    args = build_parser().parse_args(argv)
    family = get_family(args.scenario)
    if args.train < 1 or args.max_chars < 1:
        raise SystemExit("--train and --max-chars must be positive")
    train = _scenarios(args, family, args.seed_start, args.train)
    _check_held_out(args, family, train)
    if provider is None:
        provider = _live_provider()
    cost = learn(
        family, train, provider, args.directory,
        persona=args.persona, max_chars=args.max_chars, history=not args.no_history,
    )  # fmt: skip
    print(_report(cost, args.directory), file=sys.stdout)
    return 0


def _live_provider():
    from harness_core.kernel.provider import OpenAICompatProvider

    from common import live

    live.load_env()  # the CLI is the only place the environment is loaded
    live.require()
    return OpenAICompatProvider.from_env(max_tokens=8192)


if __name__ == "__main__":
    raise SystemExit(main())
