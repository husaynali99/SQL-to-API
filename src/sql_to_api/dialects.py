"""SQL dialect detection and pagination wrapping (including T-SQL ORDER BY extraction)."""

from __future__ import annotations

import sqlglot
from sqlglot import exp

SUPPORTED_DIALECTS = frozenset({"sqlite", "duckdb", "postgres", "tsql"})


def detect_dialect(database_url: str, override: str | None = None) -> str:
    """Detect the internal SQL dialect from a SQLAlchemy DATABASE_URL.

    Args:
        database_url: SQLAlchemy connection string.
        override: Optional explicit dialect override.

    Returns:
        Normalized dialect name: ``sqlite``, ``duckdb``, ``postgres``, or ``tsql``.

    Raises:
        ValueError: If the dialect is unsupported.
    """
    if override:
        normalized = override.strip().lower()
        if normalized == "postgresql":
            normalized = "postgres"
        if normalized not in SUPPORTED_DIALECTS:
            raise ValueError(
                f"Unsupported dialect '{override}'. Supported: {sorted(SUPPORTED_DIALECTS)}"
            )
        return normalized

    scheme = database_url.split("://", 1)[0].split("+", 1)[0].strip().lower()
    if scheme == "sqlite":
        return "sqlite"
    if scheme == "duckdb":
        return "duckdb"
    if scheme in {"postgresql", "postgres"}:
        return "postgres"
    if scheme == "mssql":
        return "tsql"
    raise ValueError(
        f"Cannot auto-detect dialect from URL scheme '{scheme}'. "
        f"Pass --dialect with one of: {sorted(SUPPORTED_DIALECTS)}"
    )


def _strip_trailing_semicolon(sql: str) -> str:
    """Remove trailing whitespace and semicolons from a SQL string."""
    return sql.strip().rstrip(";").strip()


def wrap_tsql_pagination(sql: str) -> str:
    """Wrap a validated T-SQL query with OFFSET/FETCH pagination.

    In SQL Server, ``ORDER BY`` is forbidden inside derived tables unless ``TOP``
    is present, and ``OFFSET ... FETCH`` requires an outer ``ORDER BY``. This
    function extracts the outermost ``ORDER BY`` (when no ``TOP`` is present) and
    moves it to the outer pagination wrapper, falling back to ``ORDER BY (SELECT NULL)``.

    Args:
        sql: Validated single-statement T-SQL query.

    Returns:
        Paginated T-SQL query using ``:_offset`` and ``:_limit`` bind parameters.
    """
    clean_sql = _strip_trailing_semicolon(sql)
    ast = sqlglot.parse_one(clean_sql, read="tsql")

    outer_order_sql = "(SELECT NULL)"
    has_top = isinstance(ast, exp.Select) and ast.args.get("limit") is not None
    order_clause = ast.args.get("order")

    if order_clause is not None and not has_top:
        # Clone and strip table qualifiers from columns in the extracted ORDER BY
        # so they resolve cleanly against the derived table _sql_to_api_subq.
        extracted_order = order_clause.copy()
        for col in extracted_order.find_all(exp.Column):
            if col.table:
                col.set("table", None)
        outer_order_sql = extracted_order.sql(dialect="tsql").removeprefix("ORDER BY ").strip()
        ast.set("order", None)

    inner_sql = ast.sql(dialect="tsql")
    return (
        f"SELECT * FROM (\n{inner_sql}\n) AS _sql_to_api_subq\n"
        f"ORDER BY {outer_order_sql}\n"
        f"OFFSET :_offset ROWS FETCH NEXT :_limit ROWS ONLY"
    )


def wrap_pagination(sql: str, dialect: str) -> str:
    """Wrap a validated read-only SQL query with dialect-appropriate pagination.

    Args:
        sql: Validated single-statement SQL query.
        dialect: Internal dialect name (``sqlite``, ``duckdb``, ``postgres``, ``tsql``).

    Returns:
        SQL query wrapped with bound pagination parameters ``:_limit`` and ``:_offset``.
    """
    if dialect == "tsql":
        return wrap_tsql_pagination(sql)

    clean_sql = _strip_trailing_semicolon(sql)
    return f"SELECT * FROM (\n{clean_sql}\n) AS _sql_to_api_subq\nLIMIT :_limit OFFSET :_offset"
