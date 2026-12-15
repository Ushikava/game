import json
from typing import Any

from pydantic import ValidationError

from logic.services.movement import MovementService
from logic.services.player_state import PlayerStateService
from network.infrastructure.connection_manager import Connection
from network.schemas.game import MoveMessage, SetFlashlightMessage


class GameMessageHandler:
    def __init__(self, movement: MovementService, player_state: PlayerStateService):
        self.movement = movement
        self.player_state = player_state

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
        if message["type"] == "set_flashlight":
            try:
                flashlight = SetFlashlightMessage.model_validate(message)
            except ValidationError:
                self.send_error(connection, "Некорректное состояние фонарика")
                return
            self.player_state.set_flashlight(connection, flashlight)
            return

        self.send_error(connection, "Неизвестный тип сообщения")

    @staticmethod
    def send_error(connection: Connection, detail: str) -> None:
        connection.push({"type": "error", "detail": detail})
