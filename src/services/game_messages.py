import json
from typing import Any

from pydantic import ValidationError

from infrastructure.connection_manager import Connection, ConnectionManager
from schemas.game import FlashlightTurnOnOff, MoveMessage
from services.movement import MovementService


class GameMessageHandler:
    def __init__(self, movement: MovementService, connections: ConnectionManager):
        self.movement = movement
        self.connections = connections

    def handle(self, connection: Connection, raw: str) -> None:
        try:
            message: Any = json.loads(raw)
        except json.JSONDecodeError:
            self.send_error(connection, "Некорректный JSON")
            return
        if not isinstance(message, dict) or not isinstance(message.get("type"), str):
            self.send_error(connection, "Сообщение должно быть объектом с полем type")
            return
        
        if message["type"] == "move":
            try:
                move = MoveMessage.model_validate(message)
            except ValidationError:
                self.send_error(connection, "Некорректное движение")
                return
            self.movement.move(connection, move)
            return
        elif message["type"] == "flashlight":
            try:
                flashlight = FlashlightTurnOnOff.model_validate(message)
            except ValidationError:
                self.send_error(connection, "Ошибка выключения фонаря")
                return
            connection.flashlight = flashlight.turn
            
            self.connections.broadcast(
                {"type": "player_light_changed", "id": connection.player.id, "enabled": connection.flashlight},
                exclude=connection.user_id,
            )

            return

        self.send_error(connection, "Неизвестный тип сообщения")

    @staticmethod
    def send_error(connection: Connection, detail: str) -> None:
        connection.push({"type": "error", "detail": detail})
