"""add items logic

Revision ID: e546a7c75112
Revises: a7cdf7392c21
Create Date: 2026-11-15 16:49:31.935909
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e546a7c75112"
down_revision: str | Sequence[str] | None = "a7cdf7392c21"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    item_category = op.create_table(
        "item_category",
        sa.Column("code", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=32), nullable=False),
        sa.PrimaryKeyConstraint("code", name=op.f("pk_item_category")),
    )
    op.bulk_insert(
        item_category,
        [
            {"code": "armor", "name": "Armor"},
            {"code": "weapon", "name": "Weapon"},
            {"code": "consumable", "name": "Consumable"},
        ],
    )
    op.create_table(
        "item_templates",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("category", sa.String(length=16), nullable=False),
        sa.Column("slot", sa.String(length=16), nullable=True),
        sa.CheckConstraint(
            "(category = 'consumable' AND slot IS NULL) OR (category = 'weapon' AND slot = 'weapon') OR (category = 'armor' AND slot IN ('head', 'chest', 'arms', 'legs', 'feet'))",
            name=op.f("ck_item_templates_category_slot"),
        ),
        sa.ForeignKeyConstraint(
            ["category"], ["item_category.code"], name=op.f("fk_item_templates_category_item_category")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_item_templates")),
        sa.UniqueConstraint("code", name=op.f("uq_item_templates_code")),
        sa.UniqueConstraint("id", "slot", name="uq_item_templates_id_slot"),
    )
    op.create_table(
        "item_instances",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("template_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=True),
        sa.Column("character_id", sa.Integer(), nullable=False),
        sa.Column("bag_slot", sa.SmallInteger(), nullable=True),
        sa.Column("equip_slot", sa.String(length=16), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("(bag_slot IS NULL) <> (equip_slot IS NULL)", name=op.f("ck_item_instances_one_place")),
        sa.CheckConstraint("bag_slot BETWEEN 0 AND 31", name=op.f("ck_item_instances_bag_slot_range")),
        sa.ForeignKeyConstraint(
            ["character_id"],
            ["characters.id"],
            name=op.f("fk_item_instances_character_id_characters"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["template_id", "equip_slot"],
            ["item_templates.id", "item_templates.slot"],
            name="fk_item_instances_template_id_equip_slot_item_templates",
        ),
        sa.ForeignKeyConstraint(
            ["template_id"],
            ["item_templates.id"],
            name=op.f("fk_item_instances_template_id_item_templates"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_item_instances")),
        sa.UniqueConstraint(
            "character_id",
            "bag_slot",
            deferrable=True,
            initially="IMMEDIATE",
            name="uq_item_instances_character_id_bag_slot",
        ),
        sa.UniqueConstraint(
            "character_id",
            "equip_slot",
            deferrable=True,
            initially="IMMEDIATE",
            name="uq_item_instances_character_id_equip_slot",
        ),
    )
    op.create_index(op.f("ix_item_instances_template_id"), "item_instances", ["template_id"], unique=False)
    op.create_table(
        "item_template_stats",
        sa.Column("template_id", sa.Integer(), nullable=False),
        sa.Column("stat", sa.String(length=16), nullable=False),
        sa.Column("value", sa.Integer(), nullable=False),
        sa.CheckConstraint("stat IN ('health')", name=op.f("ck_item_template_stats_stat_known")),
        sa.CheckConstraint("value <> 0", name=op.f("ck_item_template_stats_value_non_zero")),
        sa.ForeignKeyConstraint(
            ["template_id"],
            ["item_templates.id"],
            name=op.f("fk_item_template_stats_template_id_item_templates"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("template_id", "stat", name=op.f("pk_item_template_stats")),
    )
    op.create_table(
        "item_instances_stats",
        sa.Column("instance_id", sa.BigInteger(), nullable=False),
        sa.Column("stat", sa.String(length=16), nullable=False),
        sa.Column("value", sa.Integer(), nullable=False),
        sa.CheckConstraint("stat IN ('health')", name=op.f("ck_item_instances_stats_stat_known")),
        sa.CheckConstraint("value <> 0", name=op.f("ck_item_instances_stats_value_non_zero")),
        sa.ForeignKeyConstraint(
            ["instance_id"],
            ["item_instances.id"],
            name=op.f("fk_item_instances_stats_instance_id_item_instances"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("instance_id", "stat", name=op.f("pk_item_instances_stats")),
    )


def downgrade() -> None:
    op.drop_table("item_instances_stats")
    op.drop_table("item_template_stats")
    op.drop_index(op.f("ix_item_instances_template_id"), table_name="item_instances")
    op.drop_table("item_instances")
    op.drop_table("item_templates")
    op.drop_table("item_category")
