"""Optional Model Context Protocol (MCP) server exposing QuerySpecs as read-only tools."""

from __future__ import annotations

from typing import Any

from sql_to_api.app import execute_query_spec
from sql_to_api.cache import TTLCache
from sql_to_api.db import DatabaseClient
from sql_to_api.models import QuerySpec


def build_mcp_tool_definitions(
    specs: list[QuerySpec],
    default_limit: int = 100,
    max_limit: int = 1000,
) -> list[dict[str, Any]]:
    """Build JSON Schema MCP tool definitions for a list of validated QuerySpecs.

    Args:
        specs: Validated SQL query specifications.
        default_limit: Default pagination limit.
        max_limit: Maximum allowed pagination limit.

    Returns:
        List of MCP tool definition dictionaries (``name``, ``description``, ``inputSchema``).
    """
    tools: list[dict[str, Any]] = []
    for spec in specs:
        properties: dict[str, Any] = {}
        required: list[str] = []

        for param in spec.params:
            prop: dict[str, Any] = dict(param.type.json_schema_type())
            if param.description:
                prop["description"] = param.description
            if param.default is not None:
                prop["default"] = (
                    param.default.isoformat()
                    if hasattr(param.default, "isoformat")
                    else param.default
                )
            properties[param.name] = prop
            if param.required:
                required.append(param.name)

        properties["limit"] = {
            "type": "integer",
            "default": default_limit,
            "minimum": 1,
            "maximum": max_limit,
            "description": "Maximum rows to return",
        }
        properties["offset"] = {
            "type": "integer",
            "default": 0,
            "minimum": 0,
            "description": "Number of rows to skip",
        }

        tools.append(
            {
                "name": spec.name,
                "description": f"{spec.description} (Read-only SQL query)",
                "inputSchema": {
                    "type": "object",
                    "properties": properties,
                    "required": required,
                },
            }
        )
    return tools


def invoke_mcp_tool(
    tool_name: str,
    arguments: dict[str, Any],
    specs_by_name: dict[str, QuerySpec],
    db: DatabaseClient,
    cache: TTLCache,
    default_limit: int = 100,
    max_limit: int = 1000,
) -> dict[str, Any]:
    """Execute a registered read-only MCP tool using the shared query pipeline.

    Args:
        tool_name: Name of the MCP tool to invoke.
        arguments: Tool input arguments.
        specs_by_name: Mapping of tool name -> ``QuerySpec``.
        db: Active database client.
        cache: Active TTL cache.
        default_limit: Default row limit.
        max_limit: Maximum row limit.

    Returns:
        Serialized ``PaginatedResponse`` dictionary.

    Raises:
        ValueError: If the tool does not exist, required parameters are missing,
            or pagination bounds are invalid.
    """
    spec = specs_by_name.get(tool_name)
    if spec is None:
        raise ValueError(f"Unknown MCP tool: '{tool_name}'")

    args = dict(arguments)
    limit = int(args.pop("limit", default_limit))
    offset = int(args.pop("offset", 0))
    if limit < 1 or limit > max_limit:
        raise ValueError(f"limit must be between 1 and {max_limit}")
    if offset < 0:
        raise ValueError("offset must be >= 0")

    bound_params: dict[str, Any] = {}
    for p in spec.params:
        if p.name in args and args[p.name] is not None:
            bound_params[p.name] = args[p.name]
        elif p.required:
            raise ValueError(f"Missing required parameter: '{p.name}'")
        else:
            bound_params[p.name] = p.default

    payload, _ = execute_query_spec(
        spec=spec,
        db=db,
        cache=cache,
        params=bound_params,
        limit=limit,
        offset=offset,
    )
    return payload.model_dump()
