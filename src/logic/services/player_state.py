from network.infrastructure.connection_manager import Connection, ConnectionManager
from network.schemas.game import SetFlashlightMessage


class PlayerStateService:
    def __init__(self, connections: ConnectionManager):
        self.connections = connections

    def set_flashlight(self, connection: Connection, message: SetFlashlightMessage) -> None:
        state = connection.state
        if state.flashlight == message.enabled:
            return
        state.flashlight = message.enabled
        self.connections.broadcast(
            {"type": "player_flashlight_changed", "id": state.player.id, "enabled": state.flashlight},
            exclude=connection.user_id,
        )
