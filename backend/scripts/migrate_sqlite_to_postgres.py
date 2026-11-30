"""Migrate an existing PCBGuard SQLite database into an empty PostgreSQL database."""

from __future__ import annotations

import argparse
from pathlib import Path

from sqlalchemy import create_engine, func, inspect, select, text
from sqlalchemy.engine import Engine

from app.database.session import Base
from app.entity import models as _models  # noqa: F401 - register all mapped tables


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--source",
        default="pcbguard.db",
        help="SQLite database path, relative to the backend directory by default",
    )
    parser.add_argument(
        "--target",
        required=True,
        help="SQLAlchemy PostgreSQL connection URL",
    )
    return parser.parse_args()


def resolve_source(value: str) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = Path(__file__).resolve().parents[1] / path
    return path.resolve()


def assert_target_empty(engine: Engine, tables) -> None:
    with engine.connect() as connection:
        occupied = []
        for table in tables:
            count = connection.execute(select(func.count()).select_from(table)).scalar_one()
            if count:
                occupied.append(f"{table.name} ({count} rows)")
        if occupied:
            raise RuntimeError(
                "目标 PostgreSQL 不是空库，迁移已停止：" + ", ".join(occupied)
            )


def reset_sequence(connection, table) -> None:
    primary_keys = list(table.primary_key.columns)
    if len(primary_keys) != 1:
        return
    primary_key = primary_keys[0]
    sequence = connection.execute(
        text("SELECT pg_get_serial_sequence(:table_name, :column_name)"),
        {"table_name": table.name, "column_name": primary_key.name},
    ).scalar_one_or_none()
    if not sequence:
        return
    maximum = connection.execute(select(func.max(primary_key)).select_from(table)).scalar_one()
    if maximum is not None:
        connection.execute(
            text("SELECT setval(:sequence_name, :value, true)"),
            {"sequence_name": sequence, "value": maximum},
        )


def migrate(source: Path, target_url: str) -> None:
    if not source.is_file():
        raise FileNotFoundError(f"SQLite 数据库不存在：{source}")

    source_engine = create_engine(f"sqlite:///{source.as_posix()}")
    target_engine = create_engine(target_url, pool_pre_ping=True)
    source_tables = set(inspect(source_engine).get_table_names())

    Base.metadata.create_all(target_engine)
    tables = [table for table in Base.metadata.sorted_tables if table.name in source_tables]
    assert_target_empty(target_engine, tables)

    with source_engine.connect() as source_connection, target_engine.begin() as target_connection:
        for table in tables:
            rows = source_connection.execute(select(table)).mappings().all()
            if rows:
                target_connection.execute(table.insert(), [dict(row) for row in rows])
        for table in tables:
            reset_sequence(target_connection, table)

    print(f"迁移完成：{source} -> PostgreSQL，共处理 {len(tables)} 张表")


if __name__ == "__main__":
    arguments = parse_args()
    migrate(resolve_source(arguments.source), arguments.target)
