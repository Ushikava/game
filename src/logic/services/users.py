from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from network.infrastructure.connection_manager import ConnectionManager
from network.schemas.game import CloseCode
from storage.db.models import User
from storage.repositories.refresh_tokens import RefreshTokenRepository
from storage.repositories.users import UserRepository
from system.core.exceptions import ConflictError, ForbiddenError
from system.core.rate_limit import AuthLimits, reserve
from system.core.security import hash_password, verify_password


class UserService:
    def __init__(self, session: AsyncSession, connections: ConnectionManager, limits: AuthLimits):
        self.session = session
        self.connections = connections
        self.limits = limits
        self.users = UserRepository(session)
        self.refresh_tokens = RefreshTokenRepository(session)

    async def change_username(self, user: User, new_username: str, password: str) -> User:
        await self._ensure_password(user, password)
        user.username = new_username
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise ConflictError("Имя пользователя уже занято") from exc
        return user

    async def change_password(self, user: User, current_password: str, new_password: str) -> None:
        await self._ensure_password(user, current_password)
        user.hashed_password = await hash_password(new_password)
        user.token_version += 1
        await self.refresh_tokens.delete_all_for_user(user.id)
        await self.session.commit()
        await self.connections.kick(user.id, CloseCode.SESSION_REVOKED, "Пароль изменён")

    async def delete_account(self, user: User, password: str) -> None:
        await self._ensure_password(user, password)
        user_id = user.id
        await self.users.delete(user)
        await self.session.commit()
        await self.connections.kick(user_id, CloseCode.SESSION_REVOKED, "Аккаунт удалён")

    async def _ensure_password(self, user: User, password: str) -> None:
        attempt = reserve((self.limits.password_confirm_per_user, str(user.id)))
        try:
            is_valid, _ = await verify_password(password, user.hashed_password)
        except BaseException:
            attempt.release()
            raise
        if not is_valid:
            raise ForbiddenError("Неверный пароль")
        attempt.release()
