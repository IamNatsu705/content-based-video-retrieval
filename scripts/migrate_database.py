"""Apply pending PostgreSQL schema migrations without rebuilding the catalog."""

from cbvr.database.postgres_repository import (
    IMPORT_LOCK, apply_migrations, connection, database_summary,
)


def main() -> None:
    with connection() as db:
        db.execute('SELECT pg_advisory_xact_lock(%s)', (IMPORT_LOCK,))
        apply_migrations(db)
    print(database_summary())


if __name__ == '__main__':
    main()
