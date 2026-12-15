import math
import time

from network.infrastructure.connection_manager import Connection, ConnectionManager
from network.schemas.game import MoveMessage

MAX_SPEED_CELLS_PER_SECOND = 4.42

MOVE_BUDGET_MAX_CELLS = MAX_SPEED_CELLS_PER_SECOND * 0.5 + 1.0


class MovementService:
    def __init__(self, connections: ConnectionManager):
        self.connections = connections

    def move(self, connection: Connection, move: MoveMessage) -> None:
        state = connection.state
        new_position = (move.x, move.y)
        current_time = time.monotonic()
        passed_time = current_time - state.moved_at
        if passed_time < 0.05:
            return
        budget = min(state.move_budget + MAX_SPEED_CELLS_PER_SECOND * passed_time, MOVE_BUDGET_MAX_CELLS)
        distance = math.dist(state.position, new_position)
        if distance > budget:
            x, y = state.position
            connection.push({"type": "position_corrected", "x": x, "y": y})
            return
        budget -= distance

        state.position = new_position
        state.moved_at = current_time
        state.move_budget = budget
        self.connections.broadcast(
            {"type": "player_moved", "id": state.player.id, "x": move.x, "y": move.y},
            exclude=connection.user_id,
        )
