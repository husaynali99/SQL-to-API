"""SQL file discovery, metadata comment parsing, and sqlglot AST read-only validation."""

from __future__ import annotations

import re
from datetime import date, datetime
from pathlib import Path
from typing import Any

import sqlglot
from sqlglot import exp

from sql_to_api.models import ParamSpec, ParamType, QuerySpec

RESERVED_PARAM_NAMES = frozenset({"limit", "offset", "_limit", "_offset"})

ALLOWED_ROOT_EXPRESSIONS: tuple[type[exp.Expression], ...] = (
    exp.Select,
    exp.Union,
    exp.Intersect,
    exp.Except,
)

DISALLOWED_AST_NODES: tuple[type[exp.Expression], ...] = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Merge,
    exp.Create,
    exp.Drop,
    exp.Alter,
    exp.TruncateTable,
    exp.Command,
    exp.Grant,
    exp.Revoke,
    exp.Commit,
    exp.Rollback,
    exp.Transaction,
    exp.Pragma,
    exp.Set,
)

_PARAM_DIRECTIVE_RE = re.compile(
    r"^--[ \t]*param[ \t]+(?P<name>[a-zA-Z_][a-zA-Z0-9_]*)[ \t]*:[ \t]*(?P<rest>.+)$"
)
_DESC_DIRECTIVE_RE = re.compile(r"^--[ \t]*description[ \t]*:[ \t]*(?P<val>.+)$")
_ENDPOINT_DIRECTIVE_RE = re.compile(r"^--[ \t]*endpoint[ \t]*:[ \t]*(?P<val>.+)$")
_CACHE_DIRECTIVE_RE = re.compile(r"^--[ \t]*cache_seconds[ \t]*:[ \t]*(?P<val>.+)$")
_BIND_PARAM_RE = re.compile(r"(?<!:):([a-zA-Z_][a-zA-Z0-9_]*)")


class QueryValidationError(ValueError):
    """Raised when a .sql file fails metadata or read-only AST validation."""


def _coerce_default_value(raw: str, param_type: ParamType) -> Any:
    """Coerce a string default value from metadata comments into its typed Python value."""
    if param_type is ParamType.STR:
        return raw
    if param_type is ParamType.INT:
        return int(raw)
    if param_type is ParamType.FLOAT:
        return float(raw)
    if param_type is ParamType.BOOL:
        lowered = raw.lower()
        if lowered in {"true", "1", "yes"}:
            return True
        if lowered in {"false", "0", "no"}:
            return False
        raise QueryValidationError(f"Invalid boolean default value: '{raw}'")
    if param_type is ParamType.DATE:
        return date.fromisoformat(raw)
    if param_type is ParamType.DATETIME:
        return datetime.fromisoformat(raw)
    return raw


def _parse_param_directive(line: str, source_path: Path) -> ParamSpec:
    """Parse a single ``-- param <name>: <type> [required] [default=<val>]`` directive."""
    match = _PARAM_DIRECTIVE_RE.match(line)
    if not match:
        raise QueryValidationError(f"{source_path}: Invalid -- param directive: '{line}'")

    name = match.group("name")
    if name in RESERVED_PARAM_NAMES:
        raise QueryValidationError(
            f"{source_path}: Parameter name '{name}' is reserved for pagination"
        )

    rest = match.group("rest").strip()
    description: str | None = None
    if " -- " in rest:
        rest, description = rest.split(" -- ", 1)
        description = description.strip()

    tokens = rest.split()
    if not tokens:
        raise QueryValidationError(f"{source_path}: Missing type for parameter '{name}'")

    try:
        param_type = ParamType(tokens[0].lower())
    except ValueError as exc:
        raise QueryValidationError(
            f"{source_path}: Unsupported type '{tokens[0]}' for parameter '{name}'"
        ) from exc

    required = False
    default: Any = None
    has_default = False

    for token in tokens[1:]:
        if token == "required":
            required = True
        elif token.startswith("default="):
            has_default = True
            raw_default = token.split("=", 1)[1]
            try:
                default = _coerce_default_value(raw_default, param_type)
            except (ValueError, QueryValidationError) as exc:
                raise QueryValidationError(
                    f"{source_path}: Invalid default '{raw_default}' for '{name}' ({param_type})"
                ) from exc
        else:
            raise QueryValidationError(
                f"{source_path}: Unknown token '{token}' in -- param directive for '{name}'"
            )

    if required and has_default:
        raise QueryValidationError(
            f"{source_path}: Parameter '{name}' cannot be both 'required' and have a 'default'"
        )

    return ParamSpec(
        name=name,
        type=param_type,
        required=required,
        default=default,
        description=description,
    )


def _normalize_endpoint(raw_endpoint: str | None, relative_path: Path) -> str:
    """Normalize an endpoint path to always start with ``/api/`` without double-prefixing."""
    if raw_endpoint:
        cleaned = "/" + raw_endpoint.strip().lstrip("/")
        if cleaned == "/api" or cleaned.startswith("/api/"):
            return cleaned
        return f"/api{cleaned}"

    rel_no_ext = relative_path.with_suffix("").as_posix().lstrip("/")
    return f"/api/{rel_no_ext}"


def _extract_sql_bind_params(ast: exp.Expression) -> list[str]:
    """Extract ordered, unique ``:param`` names from a parsed SQL AST."""
    found: list[str] = []
    seen: set[str] = set()

    for node in ast.walk():
        name: str | None = None
        if isinstance(node, exp.Placeholder) and node.name:
            name = node.name
        elif isinstance(node, exp.Parameter):
            inner = node.this
            if isinstance(inner, (exp.Identifier, exp.Var)):
                name = inner.name

        if name and name not in seen:
            seen.add(name)
            found.append(name)

    return found


def validate_read_only_ast(sql_body: str, dialect: str, source_path: Path) -> exp.Expression:
    """Validate that a SQL string is a single, strictly read-only SELECT/set-op statement.

    Args:
        sql_body: Raw SQL query text.
        dialect: sqlglot dialect name.
        source_path: File path for error reporting.

    Returns:
        The validated root sqlglot AST expression.

    Raises:
        QueryValidationError: If parsing fails, multiple statements exist, or any
            write/DDL/command node is present.
    """
    try:
        parsed = sqlglot.parse(sql_body, read=dialect)
    except Exception as exc:
        raise QueryValidationError(f"{source_path}: SQL syntax error: {exc}") from exc

    statements = [stmt for stmt in parsed if stmt is not None]
    if len(statements) == 0:
        raise QueryValidationError(f"{source_path}: Empty SQL file")
    if len(statements) != 1:
        raise QueryValidationError(
            f"{source_path}: Only a single SQL statement is allowed (found {len(statements)})"
        )

    stmt = statements[0]
    if not isinstance(stmt, ALLOWED_ROOT_EXPRESSIONS):
        raise QueryValidationError(
            f"{source_path}: Disallowed statement type '{type(stmt).__name__}'. "
            "Only read-only SELECT/UNION/INTERSECT/EXCEPT queries are permitted."
        )

    for node in stmt.walk():
        if isinstance(node, DISALLOWED_AST_NODES):
            raise QueryValidationError(
                f"{source_path}: Disallowed write or command node '{type(node).__name__}' detected"
            )
        if isinstance(node, exp.Select) and node.args.get("into") is not None:
            raise QueryValidationError(
                f"{source_path}: 'SELECT ... INTO' is disallowed in read-only mode"
            )

    return stmt


def parse_sql_file(file_path: Path, root_dir: Path, dialect: str = "sqlite") -> QuerySpec:
    """Parse a single ``.sql`` file, extracting metadata and validating its AST.

    Args:
        file_path: Absolute or relative path to the ``.sql`` file.
        root_dir: Root queries directory used to compute default endpoint paths.
        dialect: SQL dialect for ``sqlglot`` parsing.

    Returns:
        A validated ``QuerySpec``.
    """
    raw_text = file_path.read_text(encoding="utf-8")
    lines = raw_text.splitlines()

    description: str | None = None
    raw_endpoint: str | None = None
    cache_seconds = 0
    declared_params: dict[str, ParamSpec] = {}

    body_start_idx = 0
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            body_start_idx = idx + 1
            continue
        if stripped.startswith("--"):
            body_start_idx = idx + 1
            if m := _DESC_DIRECTIVE_RE.match(stripped):
                description = m.group("val").strip()
            elif m := _ENDPOINT_DIRECTIVE_RE.match(stripped):
                raw_endpoint = m.group("val").strip()
            elif m := _CACHE_DIRECTIVE_RE.match(stripped):
                raw_cache = m.group("val").strip()
                try:
                    cache_seconds = int(raw_cache)
                except ValueError as exc:
                    raise QueryValidationError(
                        f"{file_path}: Invalid -- cache_seconds value '{raw_cache}'"
                    ) from exc
                if cache_seconds < 0:
                    raise QueryValidationError(
                        f"{file_path}: -- cache_seconds must be non-negative"
                    )
            elif stripped.lower().startswith("-- param ") or stripped.lower().startswith(
                "--param "
            ):
                spec = _parse_param_directive(stripped, file_path)
                declared_params[spec.name] = spec
            continue
        break

    sql_body = "\n".join(lines[body_start_idx:]).strip()
    ast = validate_read_only_ast(sql_body, dialect=dialect, source_path=file_path)

    # Extract bind params from AST (fallback regex scan only on non-literal tokens if needed)
    sql_params = _extract_sql_bind_params(ast)
    sql_param_set = set(sql_params)

    for pname in sql_params:
        if pname in RESERVED_PARAM_NAMES:
            raise QueryValidationError(
                f"{file_path}: SQL references reserved pagination parameter ':{pname}'"
            )

    for declared_name in declared_params:
        if declared_name not in sql_param_set:
            raise QueryValidationError(
                f"{file_path}: Declared parameter '{declared_name}' is not used in the SQL body"
            )

    final_params: list[ParamSpec] = []
    for pname in sql_params:
        if pname in declared_params:
            final_params.append(declared_params[pname])
        else:
            final_params.append(ParamSpec(name=pname, type=ParamType.STR, required=False))

    relative_path = file_path.relative_to(root_dir)
    endpoint = _normalize_endpoint(raw_endpoint, relative_path)
    tool_name = re.sub(r"[^a-zA-Z0-9_]", "_", endpoint.removeprefix("/api/")).strip("_")

    return QuerySpec(
        name=tool_name or file_path.stem,
        endpoint=endpoint,
        description=description or f"Execute {file_path.name}",
        sql=sql_body.rstrip(";").strip(),
        source_path=file_path,
        params=final_params,
        cache_seconds=cache_seconds,
    )


def load_queries(queries_dir: Path, dialect: str = "sqlite") -> list[QuerySpec]:
    """Recursively discover, parse, and validate all ``.sql`` files in a directory.

    Args:
        queries_dir: Directory containing ``.sql`` files.
        dialect: SQL dialect for ``sqlglot`` validation.

    Returns:
        Sorted list of validated ``QuerySpec`` instances.

    Raises:
        QueryValidationError: If the directory is invalid, any file fails validation,
            or duplicate endpoints are detected.
    """
    if not queries_dir.exists() or not queries_dir.is_dir():
        raise QueryValidationError(f"Queries directory does not exist: {queries_dir}")

    sql_files = sorted(queries_dir.rglob("*.sql"))
    specs: list[QuerySpec] = []
    seen_endpoints: dict[str, Path] = {}

    for sql_file in sql_files:
        spec = parse_sql_file(sql_file, root_dir=queries_dir, dialect=dialect)
        if spec.endpoint in seen_endpoints:
            raise QueryValidationError(
                f"Duplicate endpoint '{spec.endpoint}' defined in "
                f"{seen_endpoints[spec.endpoint]} and {sql_file}"
            )
        seen_endpoints[spec.endpoint] = sql_file
        specs.append(spec)

    return specs
