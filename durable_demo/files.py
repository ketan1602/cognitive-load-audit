"""Everything a run keeps on disk, under `<root>/<run_id>/`: the spec, the payloads and
checkpoints (DirectoryPayloads), and the demo's own logs. The engine journal never sees them."""

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from harness_core.kernel.fsutil import atomic_write
from harness_core.kernel.loop import FileCheckpointStore

from .jsonl import JsonlLog


@dataclass(frozen=True)
class RunSpec:
    seed: int
    difficulty: str
    mode: str
    approval_timeout_s: float


class RunFiles:
    def __init__(self, root: Path, run_id: str) -> None:
        self.run_id, self.dir = run_id, Path(root) / run_id
        self.timeline = JsonlLog(self.dir / "timeline.jsonl")  # process-level events
        self.executed = JsonlLog(self.dir / "executed.jsonl")  # every tool execution
        self.model = JsonlLog(self.dir / "model.jsonl")  # every model call and gate verdict

    def save_spec(self, spec: RunSpec) -> None:
        atomic_write(self.dir / "spec.json", json.dumps(asdict(spec)))

    def load_spec(self) -> RunSpec:
        return RunSpec(**json.loads((self.dir / "spec.json").read_text()))

    def checkpoints(self) -> FileCheckpointStore:
        """The same store DirectoryPayloads(self.dir, ...) hands to the workers."""
        return FileCheckpointStore(self.dir / "checkpoints")

    def write_json(self, name: str, body: dict) -> None:
        atomic_write(self.dir / name, json.dumps(body, indent=2, sort_keys=True, default=str))

    def read_json(self, name: str) -> dict:
        return json.loads((self.dir / name).read_text())
