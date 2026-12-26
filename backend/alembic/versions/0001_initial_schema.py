"""Initial application schema, retrieval indexes, and Supabase access policies.

Revision ID: 0001_initial_schema
Revises: None
"""

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA extensions")
    op.execute("SET LOCAL search_path TO public, extensions")
    op.execute("REVOKE ALL ON TABLE public.alembic_version FROM anon, authenticated")
    op.create_table(
        "source_documents",
        sa.Column("ticker", sa.String(length=16), nullable=False),
        sa.Column("company_name", sa.Text(), nullable=False),
        sa.Column("form", sa.String(length=20), nullable=False),
        sa.Column("filing_date", sa.Date(), nullable=False),
        sa.Column("accession_number", sa.String(length=32), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("markdown_content", sa.Text(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_source_documents")),
        sa.UniqueConstraint(
            "accession_number", name=op.f("uq_source_documents_accession_number")
        ),
    )
    op.create_index(
        op.f("ix_source_documents_ticker"), "source_documents", ["ticker"], unique=False
    )
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["id"],
            ["auth.users.id"],
            name=op.f("fk_users_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
    )
    op.create_table(
        "chat_threads",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_chat_threads_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_chat_threads")),
    )
    op.create_index(
        op.f("ix_chat_threads_user_id"), "chat_threads", ["user_id"], unique=False
    )
    op.create_table(
        "document_chunks",
        sa.Column("source_document_id", sa.Uuid(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("token_count", sa.Integer(), nullable=True),
        sa.Column("embedding", Vector(1536), nullable=True),
        sa.Column(
            "chunk_metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "search_vector",
            postgresql.TSVECTOR(),
            sa.Computed("to_tsvector('english'::regconfig, text)", persisted=True),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "chunk_index >= 0", name=op.f("ck_document_chunks_nonnegative_chunk_index")
        ),
        sa.CheckConstraint(
            "token_count >= 0", name=op.f("ck_document_chunks_nonnegative_token_count")
        ),
        sa.ForeignKeyConstraint(
            ["source_document_id"],
            ["source_documents.id"],
            name=op.f("fk_document_chunks_source_document_id_source_documents"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_document_chunks")),
        sa.UniqueConstraint(
            "source_document_id",
            "chunk_index",
            name=op.f("uq_document_chunks_source_document_id"),
        ),
    )
    op.create_index(
        op.f("ix_document_chunks_source_document_id"),
        "document_chunks",
        ["source_document_id"],
        unique=False,
    )
    op.create_table(
        "document_tables",
        sa.Column("source_document_id", sa.Uuid(), nullable=False),
        sa.Column("table_index", sa.Integer(), nullable=False),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("units", sa.String(length=255), nullable=True),
        sa.Column("markdown", sa.Text(), nullable=False),
        sa.Column(
            "table_data",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("source_html_hash", sa.String(length=64), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "table_index >= 0", name=op.f("ck_document_tables_nonnegative_table_index")
        ),
        sa.ForeignKeyConstraint(
            ["source_document_id"],
            ["source_documents.id"],
            name=op.f("fk_document_tables_source_document_id_source_documents"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_document_tables")),
        sa.UniqueConstraint(
            "source_document_id",
            "table_index",
            name=op.f("uq_document_tables_source_document_id"),
        ),
    )
    op.create_index(
        op.f("ix_document_tables_source_document_id"),
        "document_tables",
        ["source_document_id"],
        unique=False,
    )
    op.create_table(
        "chat_messages",
        sa.Column("thread_id", sa.Uuid(), nullable=False),
        sa.Column("message_index", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "message_metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "role IN ('user', 'assistant')", name=op.f("ck_chat_messages_valid_role")
        ),
        sa.CheckConstraint(
            "message_index >= 0",
            name=op.f("ck_chat_messages_nonnegative_message_index"),
        ),
        sa.ForeignKeyConstraint(
            ["thread_id"],
            ["chat_threads.id"],
            name=op.f("fk_chat_messages_thread_id_chat_threads"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_chat_messages")),
        sa.UniqueConstraint(
            "thread_id", "message_index", name=op.f("uq_chat_messages_thread_id")
        ),
    )
    op.create_index(
        op.f("ix_chat_messages_thread_id"), "chat_messages", ["thread_id"], unique=False
    )
    op.create_table(
        "message_citations",
        sa.Column("message_id", sa.Uuid(), nullable=False),
        sa.Column("chunk_id", sa.Uuid(), nullable=False),
        sa.Column("citation_index", sa.Integer(), nullable=False),
        sa.Column("excerpt", sa.Text(), nullable=False),
        sa.Column(
            "citation_metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "citation_index >= 1",
            name=op.f("ck_message_citations_positive_citation_index"),
        ),
        sa.ForeignKeyConstraint(
            ["chunk_id"],
            ["document_chunks.id"],
            name=op.f("fk_message_citations_chunk_id_document_chunks"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["message_id"],
            ["chat_messages.id"],
            name=op.f("fk_message_citations_message_id_chat_messages"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_message_citations")),
        sa.UniqueConstraint(
            "message_id", "citation_index", name=op.f("uq_message_citations_message_id")
        ),
    )
    op.create_index(
        op.f("ix_message_citations_chunk_id"),
        "message_citations",
        ["chunk_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_message_citations_message_id"),
        "message_citations",
        ["message_id"],
        unique=False,
    )

    op.execute(
        "CREATE INDEX ix_document_chunks_embedding_hnsw "
        "ON public.document_chunks USING hnsw (embedding vector_cosine_ops)"
    )
    op.execute(
        "CREATE INDEX ix_document_chunks_search_vector_gin "
        "ON public.document_chunks USING gin (search_vector)"
    )
    op.execute(
        "CREATE INDEX ix_document_chunks_chunk_metadata_gin "
        "ON public.document_chunks USING gin (chunk_metadata)"
    )

    # The backend service role writes corpus data and validated assistant answers.
    # Browsers can read the shared corpus and only their own conversations.
    for table in (
        "users",
        "source_documents",
        "document_chunks",
        "document_tables",
        "chat_threads",
        "chat_messages",
        "message_citations",
    ):
        op.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON TABLE public.{table} FROM anon, authenticated")
        op.execute(f"GRANT ALL ON TABLE public.{table} TO service_role")
        op.execute(f"GRANT SELECT ON TABLE public.{table} TO authenticated")

    op.execute("GRANT INSERT, UPDATE, DELETE ON public.chat_threads TO authenticated")
    op.execute(
        "CREATE POLICY users_select_own ON public.users FOR SELECT TO authenticated "
        "USING (id = (SELECT auth.uid()))"
    )
    for table in ("source_documents", "document_chunks", "document_tables"):
        op.execute(
            f"CREATE POLICY {table}_select_authenticated ON public.{table} "
            "FOR SELECT TO authenticated USING (true)"
        )
    op.execute(
        "CREATE POLICY chat_threads_owner ON public.chat_threads "
        "FOR ALL TO authenticated "
        "USING (user_id = (SELECT auth.uid())) "
        "WITH CHECK (user_id = (SELECT auth.uid()))"
    )
    op.execute(
        "CREATE POLICY chat_messages_select_own ON public.chat_messages "
        "FOR SELECT TO authenticated USING (EXISTS ("
        "SELECT 1 FROM public.chat_threads t "
        "WHERE t.id = chat_messages.thread_id AND t.user_id = (SELECT auth.uid())))"
    )
    op.execute(
        "CREATE POLICY message_citations_select_own ON public.message_citations "
        "FOR SELECT TO authenticated USING (EXISTS ("
        "SELECT 1 FROM public.chat_messages m "
        "JOIN public.chat_threads t ON t.id = m.thread_id "
        "WHERE m.id = message_citations.message_id "
        "AND t.user_id = (SELECT auth.uid())))"
    )


def downgrade() -> None:
    # Dropping application tables also drops their policies and indexes.
    # Leave the shared vector extension and Supabase-owned auth schema intact.
    op.drop_table("message_citations")
    op.drop_table("chat_messages")
    op.drop_table("document_tables")
    op.drop_table("document_chunks")
    op.drop_table("chat_threads")
    op.drop_table("users")
    op.drop_table("source_documents")
