"""Reporting dates and source provenance for retrieval filters."""

import sqlalchemy as sa
from alembic import op

revision = "0002_filing_provenance"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "source_documents", sa.Column("report_date", sa.Date(), nullable=True)
    )
    op.add_column(
        "source_documents", sa.Column("fiscal_year", sa.Integer(), nullable=True)
    )
    op.add_column(
        "source_documents", sa.Column("source_sha256", sa.String(64), nullable=True)
    )
    op.create_index(
        "ix_source_documents_fiscal_year", "source_documents", ["fiscal_year"]
    )


def downgrade():
    op.drop_index("ix_source_documents_fiscal_year", table_name="source_documents")
    for column in ("source_sha256", "fiscal_year", "report_date"):
        op.drop_column("source_documents", column)
