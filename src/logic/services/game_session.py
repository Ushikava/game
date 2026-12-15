import asyncio
from dataclasses import dataclass
from datetime import datetime

from fastapi import WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from logic.domain.player_state import PlayerState
from logic.services.auth import AuthService
from logic.services.autosave import save_final_position
from logic.services.characters import CharacterService, max_health
from logic.services.game_messages import GameMessageHandler
from network.infrastructure.connection_gate import ConnectionGate
from network.infrastructure.connection_manager import ConnectionManager
from network.infrastructure.ws_io import MessageTooBigError, receive_text
from network.schemas.game import AuthMessage, CloseCode, PlayerInfo
from storage.db.session import SessionFactory
from system.core.exceptions import NotFoundError, UnauthorizedError
from system.core.rate_limit import AuthLimits, TokenBucket

AUTH_TIMEOUT_SECONDS = 5
MAX_MESSAGE_LENGTH = 16 * 1024


@dataclass(frozen=True)
class WorldEntry:
    user_id: int
    state: PlayerState


@dataclass(frozen=True)
class InboundLimit:
    messages_per_second: float
    burst: int


class GameSession:
    def __init__(
        self,
        connections: ConnectionManager,
        gate: ConnectionGate,
        limits: AuthLimits,
        inbound_limit: InboundLimit,
        messages: GameMessageHandler,
    ):
        self.connections = connections
        self.gate = gate
        self.limits = limits
        self.inbound_limit = inbound_limit
        self.messages = messages

    async def run(self, websocket: WebSocket, ip: str) -> None:
        ticket = self.gate.enter(ip)
        await websocket.accept()
        if ticket is None:
            await websocket.close(CloseCode.TRY_AGAIN_LATER, "Сервер перегружен, попробуйте позже")
            return
        try:
            entry = await self._handshake(websocket)
            if entry is None:
                return
            self.gate.authenticated(ticket)
            await self._play(websocket, entry)
        finally:
            self.gate.leave(ticket)

    async def _handshake(self, websocket: WebSocket) -> WorldEntry | None:
        try:
            raw = await asyncio.wait_for(receive_text(websocket, MAX_MESSAGE_LENGTH), AUTH_TIMEOUT_SECONDS)
        except TimeoutError:
            await websocket.close(CloseCode.AUTH_TIMEOUT, "Нет сообщения auth")
            return None
        except MessageTooBigError:
            await websocket.close(CloseCode.MESSAGE_TOO_BIG, "Сообщение слишком большое")
            return None
        except WebSocketDisconnect:
            return None

        try:
            message = AuthMessage.model_validate_json(raw or "")
        except ValidationError:
            await websocket.close(CloseCode.UNAUTHORIZED, "Ожидалось сообщение auth")
            return None

        try:
            return await self._load_entry(message)
        except UnauthorizedError as exc:
            await websocket.close(CloseCode.UNAUTHORIZED, exc.detail)
        except NotFoundError:
            await websocket.close(CloseCode.CHARACTER_NOT_FOUND, "Персонаж не найден")
        return None

    async def _load_entry(self, message: AuthMessage) -> WorldEntry:
        async with SessionFactory() as session:
            user = await AuthService(session, self.limits).authenticate(message.token)
            character = await CharacterService(session, self.connections).get_owned(
                character_id=message.character_id, user_id=user.id
            )
        if character is None:
            raise NotFoundError("Персонаж")
        state = PlayerState(
            player=PlayerInfo(id=character.id, name=character.name),
            position=(character.x, character.y),
            health=character.health,
            max_health=max_health(character),
        )
        return WorldEntry(user.id, state)

    async def _play(self, websocket: WebSocket, entry: WorldEntry) -> None:
        connection, replaced = await self.connections.connect(entry.user_id, entry.state, websocket)
        state = connection.state
        inbound = TokenBucket(self.inbound_limit.messages_per_second, self.inbound_limit.burst)
        try:
            if connection.closed:
                return
            now = datetime.now()
            midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
            connection.push(
                {
                    "type": "welcome",
                    "server_time": (now - midnight).total_seconds(),
                    "you": state.snapshot(),
                    "online": self.connections.online(),
                }
            )
            if not replaced:
                self.connections.broadcast({"type": "player_joined", "player": state.snapshot()}, exclude=entry.user_id)
            while True:
                raw = await receive_text(websocket, MAX_MESSAGE_LENGTH)
                if connection.closed:
                    return
                if not inbound.take():
                    await connection.close(CloseCode.POLICY_VIOLATION, "Слишком много сообщений")
                    return
                if raw is None:
                    self.messages.send_error(connection, "Ожидалось текстовое сообщение")
                else:
                    self.messages.handle(connection, raw)
        except MessageTooBigError:
            await connection.close(CloseCode.MESSAGE_TOO_BIG, "Сообщение слишком большое")
        except WebSocketDisconnect:
            pass
        finally:
            final_position = None if connection.handed_over else (state.player.id, *state.position)
            await self.connections.disconnect(connection)
            if final_position is not None:
                await save_final_position(self.connections, final_position)
