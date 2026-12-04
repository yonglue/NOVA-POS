"""Shared table scopes for data reset and demo-data generation."""

from collections import defaultdict
from collections.abc import Iterable

from sqlalchemy import select, text
from sqlmodel import Session, SQLModel

import app.models  # noqa: F401
import app.plugins.fmcg.models  # noqa: F401
import app.fiscal.models  # noqa: F401

CONFIG_TABLES = {
    "adminuser",
    "staffuser",
    "system_settings",
    "categories",
    "units",
}

FISCAL_TABLES = {
    "fiscal_document",
    "fiscal_document_line",
    "fiscal_event",
    "fiscal_terminal",
    "fiscal_z_report",
}

MODEL_TABLES = sorted(SQLModel.metadata.tables.keys())
CLEARABLE_TABLES = [name for name in MODEL_TABLES if name not in FISCAL_TABLES]
BUSINESS_TABLES = [name for name in CLEARABLE_TABLES if name not in CONFIG_TABLES]


def fiscal_retention_rows(session: Session) -> dict[str, set[object]]:
    """Return all model rows FK-connected to a fiscal record."""
    metadata = SQLModel.metadata
    primary_keys = {}
    parents_by_child = defaultdict(list)
    children_by_parent = defaultdict(list)

    for name, table in metadata.tables.items():
        columns = list(table.primary_key.columns)
        if len(columns) != 1:
            raise RuntimeError(
                f"Cannot safely retain fiscal-linked rows in {name}: "
                "expected a single-column primary key."
            )
        primary_keys[name] = columns[0]
        for column in table.columns:
            for foreign_key in column.foreign_keys:
                parent_name = foreign_key.column.table.name
                if parent_name not in metadata.tables:
                    continue
                parents_by_child[name].append((column, parent_name))
                children_by_parent[parent_name].append((name, column))

    retained: dict[str, set[object]] = defaultdict(set)
    pending: dict[str, set[object]] = defaultdict(set)

    def add_rows(table_name: str, values: Iterable[object]) -> None:
        for value in values:
            if value is not None and value not in retained[table_name]:
                retained[table_name].add(value)
                pending[table_name].add(value)

    for table_name in sorted(FISCAL_TABLES):
        primary_key = primary_keys[table_name]
        add_rows(
            table_name,
            session.execute(select(primary_key)).scalars().all(),
        )

    while pending:
        current = pending
        pending = defaultdict(set)
        for table_name, row_ids in current.items():
            primary_key = primary_keys[table_name]
            row_id_list = list(row_ids)
            for start in range(0, len(row_id_list), 500):
                row_id_batch = row_id_list[start : start + 500]

                for foreign_key_column, parent_name in parents_by_child[table_name]:
                    parent_ids = session.execute(
                        select(foreign_key_column)
                        .where(
                            primary_key.in_(row_id_batch),
                            foreign_key_column.is_not(None),
                        )
                        .distinct()
                    ).scalars().all()
                    add_rows(parent_name, parent_ids)

                for child_name, foreign_key_column in children_by_parent[table_name]:
                    child_ids = session.execute(
                        select(primary_keys[child_name]).where(
                            foreign_key_column.in_(row_id_batch)
                        )
                    ).scalars().all()
                    add_rows(child_name, child_ids)

    return dict(retained)


def retained_business_rows(
    retained_rows: dict[str, set[object]],
) -> dict[str, set[object]]:
    return {
        table_name: retained_rows[table_name]
        for table_name in BUSINESS_TABLES
        if retained_rows.get(table_name)
    }


def assert_seed_safe(retained_rows: dict[str, set[object]]) -> None:
    linked_rows = retained_business_rows(retained_rows)
    if linked_rows:
        details = ", ".join(
            f"{table_name}={len(row_ids)}"
            for table_name, row_ids in sorted(linked_rows.items())
        )
        raise RuntimeError(
            "Seed refused because fiscal records are linked to business rows "
            f"that must be retained: {details}."
        )


def clear_model_rows(
    session: Session,
    table_names: list[str],
    retained_rows: dict[str, set[object]],
) -> dict[str, int]:
    """Delete unlinked rows in FK-safe order and keep sequences above retained IDs."""
    metadata = SQLModel.metadata
    table_names_set = set(table_names)
    retained_counts = {
        name: len(retained_rows[name])
        for name in table_names
        if retained_rows.get(name)
    }
    key_table = "_db_data_fiscal_retained_keys"
    session.execute(
        text(
            f'CREATE TEMPORARY TABLE "{key_table}" '
            "(table_name TEXT NOT NULL, row_id TEXT NOT NULL, "
            "PRIMARY KEY (table_name, row_id))"
        )
    )

    insert_keys = text(
        f'INSERT INTO "{key_table}" (table_name, row_id) '
        "VALUES (:table_name, :row_id)"
    )
    keys = [
        {"table_name": table_name, "row_id": str(row_id)}
        for table_name, row_ids in retained_rows.items()
        for row_id in row_ids
    ]
    for start in range(0, len(keys), 500):
        session.execute(insert_keys, keys[start : start + 500])

    ordered_tables = [
        table.name
        for table in reversed(metadata.sorted_tables)
        if table.name in table_names_set
    ]
    for table_name in ordered_tables:
        table = metadata.tables[table_name]
        primary_key = next(iter(table.primary_key.columns))
        session.execute(
            text(
                f'DELETE FROM "{table_name}" '
                f'WHERE NOT EXISTS (SELECT 1 FROM "{key_table}" AS retained '
                "WHERE retained.table_name = :table_name "
                f'AND retained.row_id = CAST("{table_name}"."{primary_key.name}" AS TEXT))'
            ),
            {"table_name": table_name},
        )

    if session.get_bind().dialect.name == "postgresql":
        for table_name in ordered_tables:
            table = metadata.tables[table_name]
            primary_key = next(iter(table.primary_key.columns))
            sequence_name = session.execute(
                text("SELECT pg_get_serial_sequence(:table_name, :column_name)"),
                {"table_name": table_name, "column_name": primary_key.name},
            ).scalar_one_or_none()
            if sequence_name:
                session.execute(
                    text(
                        "SELECT setval(CAST(:sequence_name AS regclass), "
                        f'COALESCE((SELECT MAX("{primary_key.name}") '
                        f'FROM "{table_name}"), 0) + 1, false)'
                    ),
                    {"sequence_name": sequence_name},
                )

    session.execute(text(f'DROP TABLE "{key_table}"'))
    return retained_counts
