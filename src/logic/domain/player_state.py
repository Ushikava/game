import time
from dataclasses import dataclass, field
from typing import Any

from network.schemas.game import PlayerInfo


@dataclass
class PlayerState:
    player: PlayerInfo
    position: tuple[float, float]
    health: int
    max_health: int
    flashlight: bool = True
    moved_at: float = field(default_factory=time.monotonic)
    move_budget: float = 0.0

    def snapshot(self) -> dict[str, Any]:
        x, y = self.position
        return {
            **self.player.model_dump(),
            "position": {"x": x, "y": y},
            "health": self.health,
            "max_health": self.max_health,
            "flashlight": self.flashlight,
        }
