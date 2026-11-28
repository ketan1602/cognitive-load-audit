"""What the sandbox arm records: integers and one bool, never code, output or file content."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Counters:
    runs: int = 0  # analysis calls that reached the container
    errors: int = 0  # runs whose program exited non-zero (timeouts are counted separately)
    timeouts: int = 0  # runs stopped by the wall-clock limit
    infra_errors: int = 0  # the sandbox itself failed (daemon, create, seed); not the model's code
    output_chars: int = 0  # characters returned to the model, after the caps
    elapsed: float = 0.0  # wall seconds spent inside the sandbox calls

    def as_controls(self, containers: int) -> dict:
        return {
            "sandbox_runs": self.runs,
            "sandbox_seconds": round(self.elapsed),
            "sandbox_ms": int(self.elapsed * 1000),
            "sandbox_errors": self.errors,
            "sandbox_timeouts": self.timeouts,
            "sandbox_infra_errors": self.infra_errors,
            "analysis_output_chars": self.output_chars,
            "sandbox_containers": containers,
            "sandbox_reused": self.runs > containers > 0,
        }
