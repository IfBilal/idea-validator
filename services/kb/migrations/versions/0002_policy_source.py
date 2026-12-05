"""allow the source `policy` (official policy and guidance pages, the evidence for the risk dimension)

Revision ID: 0002
Revises: 0001
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

OLD = "('hackernews','github','lobsters','stackexchange','reddit','producthunt','yc')"
NEW = "('hackernews','github','lobsters','stackexchange','reddit','producthunt','yc','policy')"


def _swap(sources: str) -> None:
    for table, name in (("cards", "ck_cards_source"), ("card_sources", "ck_card_sources_source")):
        op.execute(f"ALTER TABLE kb.{table} DROP CONSTRAINT {name}")
        op.execute(f"ALTER TABLE kb.{table} ADD CONSTRAINT {name} CHECK (source IN {sources})")


def upgrade() -> None:
    _swap(NEW)


def downgrade() -> None:
    op.execute("DELETE FROM kb.cards WHERE source = 'policy'")  # card_sources and chunks cascade
    _swap(OLD)
