from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Double,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from storage.db.base import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(32), unique=True)
    hashed_password: Mapped[str] = mapped_column(Text)
    token_version: Mapped[int] = mapped_column(Integer, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Character(Base):
    __tablename__ = "characters"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    slot: Mapped[int] = mapped_column(SmallInteger)
    name: Mapped[str] = mapped_column(String(16))
    x: Mapped[float] = mapped_column(Double)
    y: Mapped[float] = mapped_column(Double)
    health: Mapped[int] = mapped_column(Integer, server_default="1000")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint("user_id", "slot", name="uq_characters_user_id_slot"),
        CheckConstraint("slot >= 0 AND slot < 5", name="slot_range"),
        CheckConstraint("health >= 0", name="health_non_negative"),
    )


class ItemCategory(Base):
    __tablename__ = "item_category"

    code: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(32))


class ItemTemplates(Base):
    __tablename__ = "item_templates"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(64), unique=True)  # это код для рисунка
    name: Mapped[str] = mapped_column(String(64))
    category: Mapped[str] = mapped_column(String(16), ForeignKey("item_category.code"))
    slot: Mapped[str] = mapped_column(String(16), nullable=True)

    __table_args__ = (
        UniqueConstraint("id", "slot", name="uq_item_templates_id_slot"),
        CheckConstraint(
            "(category = 'consumable' AND slot IS NULL)"
            " OR (category = 'weapon' AND slot = 'weapon')"
            " OR (category = 'armor' AND slot IN ('head', 'chest', 'arms', 'legs', 'feet'))",
            name="category_slot",
        ),
    )


class ItemTemplateStats(Base):
    __tablename__ = "item_template_stats"

    template_id: Mapped[int] = mapped_column(ForeignKey("item_templates.id", ondelete="CASCADE"), primary_key=True)
    stat: Mapped[str] = mapped_column(String(16), primary_key=True)
    value: Mapped[int] = mapped_column(Integer)

    __table_args__ = (
        CheckConstraint("stat IN ('health')", name="stat_known"),
        CheckConstraint("value <> 0", name="value_non_zero"),
    )


class ItemInstances(Base):
    __tablename__ = "item_instances"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    template_id: Mapped[int] = mapped_column(Integer, ForeignKey("item_templates.id", ondelete="RESTRICT"), index=True)
    name: Mapped[str] = mapped_column(String(64), nullable=True)
    character_id: Mapped[int] = mapped_column(Integer, ForeignKey("characters.id", ondelete="CASCADE"))
    bag_slot: Mapped[int] = mapped_column(SmallInteger, nullable=True)
    equip_slot: Mapped[str] = mapped_column(String(16), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint("bag_slot BETWEEN 0 AND 31", name="bag_slot_range"),
        CheckConstraint("(bag_slot IS NULL) <> (equip_slot IS NULL)", name="one_place"),
        UniqueConstraint(
            "character_id",
            "bag_slot",
            name="uq_item_instances_character_id_bag_slot",
            deferrable=True,
            initially="IMMEDIATE",
        ),
        UniqueConstraint(
            "character_id",
            "equip_slot",
            name="uq_item_instances_character_id_equip_slot",
            deferrable=True,
            initially="IMMEDIATE",
        ),
        ForeignKeyConstraint(
            ["template_id", "equip_slot"],
            ["item_templates.id", "item_templates.slot"],
            name="fk_item_instances_template_id_equip_slot_item_templates",
        ),
    )


class ItemInstancesStats(Base):
    __tablename__ = "item_instances_stats"

    instance_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("item_instances.id", ondelete="CASCADE"), primary_key=True
    )
    stat: Mapped[str] = mapped_column(String(16), primary_key=True)
    value: Mapped[int] = mapped_column(Integer)

    __table_args__ = (
        CheckConstraint("stat IN ('health')", name="stat_known"),
        CheckConstraint("value <> 0", name="value_non_zero"),
    )


Index("uq_characters_name_lower", func.lower(Character.name), unique=True)
