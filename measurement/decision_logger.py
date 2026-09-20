from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass
class Decision:
    number: int
    category: str
    description: str
    choice_made: str
    uncertainty: str
    platform_provided: bool = False


@dataclass
class DecisionLog:
    path_name: str  # "path_a" or "path_b"
    decisions: list[Decision] = field(default_factory=list)

    def add(
        self,
        category: str,
        description: str,
        choice_made: str,
        uncertainty: str = "",
        platform_provided: bool = False,
    ) -> None:
        self.decisions.append(
            Decision(
                number=len(self.decisions) + 1,
                category=category,
                description=description,
                choice_made=choice_made,
                uncertainty=uncertainty,
                platform_provided=platform_provided,
            )
        )

    @property
    def total(self) -> int:
        return len(self.decisions)

    @property
    def platform_count(self) -> int:
        return sum(1 for d in self.decisions if d.platform_provided)

    @property
    def uncertain_count(self) -> int:
        return sum(1 for d in self.decisions if d.uncertainty)

    def to_dict(self) -> dict:
        return {
            "path_name": self.path_name,
            "total_decisions": self.total,
            "platform_decisions": self.platform_count,
            "uncertain_decisions": self.uncertain_count,
            "decisions": [asdict(d) for d in self.decisions],
        }


class DecisionLogger:
    """Records and persists decision logs for a given build path."""

    def __init__(self, output_dir: str = "measurements") -> None:
        self._output_dir = Path(output_dir)
        self._logs: dict[str, DecisionLog] = {}

    def start_path(self, path_name: str) -> DecisionLog:
        log = DecisionLog(path_name=path_name)
        self._logs[path_name] = log
        return log

    def get(self, path_name: str) -> DecisionLog | None:
        return self._logs.get(path_name)

    def save(self, path_name: str) -> Path:
        log = self._logs[path_name]
        self._output_dir.mkdir(parents=True, exist_ok=True)
        out = self._output_dir / f"decisions_{path_name}.json"
        out.write_text(json.dumps(log.to_dict(), indent=2))
        return out
