"""税务账本数据层：tax_profile / tax_book_run / tax_book_entry / tax_withholding_record

Revision ID: a9b8c7d6e5f4
Revises: ab12cd34ef56
Create Date: 2026-12-08
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a9b8c7d6e5f4"
down_revision: Union[str, Sequence[str], None] = "ab12cd34ef56"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "tax_profile",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("store_key", sa.String(length=64), nullable=False),
        sa.Column("legal_name", sa.String(length=200), nullable=False),
        sa.Column("rif", sa.String(length=50), nullable=False),
        sa.Column("taxpayer_type", sa.String(length=30), nullable=False),
        sa.Column("period_frequency", sa.String(length=20), nullable=True),
        sa.Column("tax_start_date", sa.Date(), nullable=True),
        sa.Column("spe_valid_until", sa.Date(), nullable=True),
        sa.Column(
            "default_aliquot",
            sa.Numeric(8, 4),
            nullable=False,
            server_default="16",
        ),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("store_key", name="uq_tax_profile_store_key"),
    )
    op.create_index("ix_tax_profile_store_key", "tax_profile", ["store_key"])
    op.create_index("ix_tax_profile_taxpayer_type", "tax_profile", ["taxpayer_type"])
    op.create_index("ix_tax_profile_status", "tax_profile", ["status"])

    op.create_table(
        "tax_book_run",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "tax_profile_id",
            sa.Integer(),
            sa.ForeignKey("tax_profile.id"),
            nullable=False,
        ),
        sa.Column("book", sa.String(length=20), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("period_kind", sa.String(length=20), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column(
            "is_empty",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("status_flag", sa.String(length=40), nullable=True),
        sa.Column("base_bs", sa.Numeric(18, 2), nullable=False, server_default="0"),
        sa.Column("exempt_bs", sa.Numeric(18, 2), nullable=False, server_default="0"),
        sa.Column("iva_bs", sa.Numeric(18, 2), nullable=False, server_default="0"),
        sa.Column("igtf_bs", sa.Numeric(18, 2), nullable=False, server_default="0"),
        sa.Column("retencion_bs", sa.Numeric(18, 2), nullable=False, server_default="0"),
        sa.Column("total_bs", sa.Numeric(18, 2), nullable=False, server_default="0"),
        sa.Column("run_hash", sa.String(length=64), nullable=True),
        sa.Column(
            "previous_run_id",
            sa.Integer(),
            sa.ForeignKey("tax_book_run.id"),
            nullable=True,
        ),
        sa.Column("locked_at", sa.DateTime(), nullable=True),
        sa.Column("locked_by", sa.String(length=100), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint(
            "tax_profile_id",
            "book",
            "period_start",
            "period_end",
            "version",
            name="uq_tax_book_run_period_version",
        ),
    )
    op.create_index(
        "ix_tax_book_run_tax_profile_id", "tax_book_run", ["tax_profile_id"]
    )
    op.create_index("ix_tax_book_run_book", "tax_book_run", ["book"])
    op.create_index(
        "ix_tax_book_run_profile_book_period",
        "tax_book_run",
        ["tax_profile_id", "book", "period_start"],
    )
    op.create_index("ix_tax_book_run_status", "tax_book_run", ["status"])
    op.create_index(
        "ix_tax_book_run_period_start", "tax_book_run", ["period_start"]
    )
    op.create_index("ix_tax_book_run_period_end", "tax_book_run", ["period_end"])
    op.create_index(
        "ix_tax_book_run_previous_run_id", "tax_book_run", ["previous_run_id"]
    )

    op.create_table(
        "tax_book_entry",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "run_id",
            sa.Integer(),
            sa.ForeignKey("tax_book_run.id"),
            nullable=False,
        ),
        sa.Column("source_type", sa.String(length=30), nullable=False),
        sa.Column("source_id", sa.Integer(), nullable=False),
        sa.Column(
            "source_order_id",
            sa.Integer(),
            sa.ForeignKey("orders.id"),
            nullable=True,
        ),
        sa.Column("doc_no", sa.String(length=60), nullable=True),
        sa.Column("control_no", sa.String(length=60), nullable=True),
        sa.Column("party_name", sa.String(length=200), nullable=False),
        sa.Column("party_rif", sa.String(length=50), nullable=True),
        sa.Column("party_rif_source", sa.String(length=20), nullable=True),
        sa.Column("base_bs", sa.Numeric(18, 2), nullable=False, server_default="0"),
        sa.Column("exempt_bs", sa.Numeric(18, 2), nullable=False, server_default="0"),
        sa.Column("iva_bs", sa.Numeric(18, 2), nullable=False, server_default="0"),
        sa.Column("igtf_bs", sa.Numeric(18, 2), nullable=False, server_default="0"),
        sa.Column("total_bs", sa.Numeric(18, 2), nullable=False, server_default="0"),
        sa.Column("aliquot", sa.Numeric(8, 4), nullable=False, server_default="0"),
        sa.Column(
            "retencion_pct", sa.Numeric(8, 4), nullable=False, server_default="0"
        ),
        sa.Column(
            "retencion_bs", sa.Numeric(18, 2), nullable=False, server_default="0"
        ),
        sa.Column("retencion_role", sa.String(length=30), nullable=False),
        sa.Column(
            "additional_iva_pct", sa.Numeric(8, 4), nullable=False, server_default="0"
        ),
        sa.Column(
            "additional_iva_bs", sa.Numeric(18, 2), nullable=False, server_default="0"
        ),
        sa.Column(
            "bcv_rate_audit", sa.Numeric(18, 4), nullable=False, server_default="0"
        ),
        sa.Column("row_flags", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint(
            "run_id",
            "source_type",
            "source_id",
            name="uq_tax_book_entry_source",
        ),
    )
    op.create_index("ix_tax_book_entry_run_id", "tax_book_entry", ["run_id"])
    op.create_index("ix_tax_book_entry_run", "tax_book_entry", ["run_id"])
    op.create_index(
        "ix_tax_book_entry_source_type", "tax_book_entry", ["source_type"]
    )
    op.create_index(
        "ix_tax_book_entry_source",
        "tax_book_entry",
        ["source_type", "source_id"],
    )
    op.create_index(
        "ix_tax_book_entry_source_order_id",
        "tax_book_entry",
        ["source_order_id"],
    )

    op.create_table(
        "tax_withholding_record",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("direction", sa.String(length=20), nullable=False),
        sa.Column("source_type", sa.String(length=30), nullable=False),
        sa.Column("source_id", sa.Integer(), nullable=False),
        sa.Column("agent_rif", sa.String(length=50), nullable=False),
        sa.Column("agent_name", sa.String(length=200), nullable=True),
        sa.Column("subject_rif", sa.String(length=50), nullable=False),
        sa.Column("subject_name", sa.String(length=200), nullable=True),
        sa.Column("base_bs", sa.Numeric(18, 2), nullable=False, server_default="0"),
        sa.Column("iva_bs", sa.Numeric(18, 2), nullable=False, server_default="0"),
        sa.Column(
            "retencion_pct", sa.Numeric(8, 4), nullable=False, server_default="0"
        ),
        sa.Column(
            "retencion_bs", sa.Numeric(18, 2), nullable=False, server_default="0"
        ),
        sa.Column("certificate_no", sa.String(length=60), nullable=True),
        sa.Column("certificate_date", sa.Date(), nullable=True),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("source_channel", sa.String(length=20), nullable=False),
        sa.Column("external_id", sa.String(length=120), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("attachment_path", sa.Text(), nullable=True),
        sa.Column("created_by", sa.String(length=100), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint(
            "certificate_no",
            "agent_rif",
            "subject_rif",
            name="uq_tax_withholding_cert",
        ),
    )
    op.create_index(
        "ix_tax_withholding_record_direction", "tax_withholding_record", ["direction"]
    )
    op.create_index(
        "ix_tax_withholding_period",
        "tax_withholding_record",
        ["period_start", "period_end"],
    )
    op.create_index(
        "ix_tax_withholding_record_period_start",
        "tax_withholding_record",
        ["period_start"],
    )
    op.create_index(
        "ix_tax_withholding_record_period_end",
        "tax_withholding_record",
        ["period_end"],
    )
    op.create_index(
        "ix_tax_withholding_record_source_channel",
        "tax_withholding_record",
        ["source_channel"],
    )
    op.create_index(
        "ix_tax_withholding_record_status", "tax_withholding_record", ["status"]
    )

    with op.batch_alter_table("client") as batch:
        batch.add_column(
            sa.Column(
                "tax_agent_type",
                sa.String(length=30),
                nullable=False,
                server_default="NONE",
            )
        )
        batch.add_column(sa.Column("spe_valid_until", sa.Date(), nullable=True))

    with op.batch_alter_table("fiscal_document") as batch:
        batch.add_column(
            sa.Column(
                "client_tax_agent_type",
                sa.String(length=30),
                nullable=False,
                server_default="NONE",
            )
        )
        batch.add_column(
            sa.Column(
                "retencion_pct",
                sa.Numeric(8, 4),
                nullable=False,
                server_default="0",
            )
        )
        batch.add_column(
            sa.Column(
                "retencion_iva_bs",
                sa.Numeric(18, 2),
                nullable=False,
                server_default="0",
            )
        )
        batch.add_column(
            sa.Column("retencion_certificate_no", sa.String(length=60), nullable=True)
        )
        batch.add_column(
            sa.Column(
                "additional_iva_pct",
                sa.Numeric(8, 4),
                nullable=False,
                server_default="0",
            )
        )
        batch.add_column(
            sa.Column(
                "additional_iva_bs",
                sa.Numeric(18, 2),
                nullable=False,
                server_default="0",
            )
        )
        batch.add_column(
            sa.Column(
                "invoice_channel",
                sa.String(length=30),
                nullable=False,
                server_default="FISCAL_MACHINE",
            )
        )

    with op.batch_alter_table("purchase_orders") as batch:
        batch.add_column(
            sa.Column("supplier_name_snapshot", sa.String(length=200), nullable=True)
        )
        batch.add_column(
            sa.Column("supplier_rif_snapshot", sa.String(length=50), nullable=True)
        )
        batch.add_column(
            sa.Column("supplier_rif_source", sa.String(length=20), nullable=True)
        )
        batch.add_column(
            sa.Column(
                "retencion_pct",
                sa.Numeric(8, 4),
                nullable=False,
                server_default="0",
            )
        )
        batch.add_column(
            sa.Column(
                "retencion_iva_bs",
                sa.Numeric(18, 2),
                nullable=False,
                server_default="0",
            )
        )
        batch.add_column(
            sa.Column("retencion_certificate_no", sa.String(length=60), nullable=True)
        )


def downgrade() -> None:
    with op.batch_alter_table("purchase_orders") as batch:
        batch.drop_column("retencion_certificate_no")
        batch.drop_column("retencion_iva_bs")
        batch.drop_column("retencion_pct")
        batch.drop_column("supplier_rif_source")
        batch.drop_column("supplier_rif_snapshot")
        batch.drop_column("supplier_name_snapshot")

    with op.batch_alter_table("fiscal_document") as batch:
        batch.drop_column("invoice_channel")
        batch.drop_column("additional_iva_bs")
        batch.drop_column("additional_iva_pct")
        batch.drop_column("retencion_certificate_no")
        batch.drop_column("retencion_iva_bs")
        batch.drop_column("retencion_pct")
        batch.drop_column("client_tax_agent_type")

    with op.batch_alter_table("client") as batch:
        batch.drop_column("spe_valid_until")
        batch.drop_column("tax_agent_type")

    for index_name in (
        "ix_tax_withholding_record_status",
        "ix_tax_withholding_record_source_channel",
        "ix_tax_withholding_record_period_end",
        "ix_tax_withholding_record_period_start",
        "ix_tax_withholding_period",
        "ix_tax_withholding_record_direction",
    ):
        op.drop_index(index_name, table_name="tax_withholding_record")
    op.drop_table("tax_withholding_record")

    for index_name in (
        "ix_tax_book_entry_source_order_id",
        "ix_tax_book_entry_source",
        "ix_tax_book_entry_source_type",
        "ix_tax_book_entry_run",
        "ix_tax_book_entry_run_id",
    ):
        op.drop_index(index_name, table_name="tax_book_entry")
    op.drop_table("tax_book_entry")

    for index_name in (
        "ix_tax_book_run_previous_run_id",
        "ix_tax_book_run_period_end",
        "ix_tax_book_run_period_start",
        "ix_tax_book_run_status",
        "ix_tax_book_run_profile_book_period",
        "ix_tax_book_run_book",
        "ix_tax_book_run_tax_profile_id",
    ):
        op.drop_index(index_name, table_name="tax_book_run")
    op.drop_table("tax_book_run")

    for index_name in (
        "ix_tax_profile_status",
        "ix_tax_profile_taxpayer_type",
        "ix_tax_profile_store_key",
    ):
        op.drop_index(index_name, table_name="tax_profile")
    op.drop_table("tax_profile")
