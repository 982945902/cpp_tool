#!/usr/bin/env python3
"""
MCP server for C++ security guide.
Tools: list_guide_sections(), get_cpp_security_guide_sections(section_ids).
Uses DuckDB at references/guide.duckdb. At startup: load existing DB, or parse
references/cpp-security-guide.md and build DB (when DB missing or --build-from-md).
Run: python server.py [--build-from-md]  (stdio transport)
Env: BUILD_GUIDE_FROM_MD=1 to force build from md at startup.
"""

import os
import re
import sys

from mcp.server.fastmcp import FastMCP

# Paths: guide.duckdb and cpp-security-guide.md live under references/
_MCP_DIR = os.path.dirname(os.path.abspath(__file__))
_REF_DIR = os.path.join(os.path.dirname(_MCP_DIR), "references")
_DB_PATH = os.path.join(_REF_DIR, "guide.duckdb")
_GUIDE_MD = os.path.join(_REF_DIR, "cpp-security-guide.md")

SECTION_HEADING = re.compile(r"^## (\d+)\.\s*(.*)$")

mcp = FastMCP(
    "cpp-security-guide",
    json_response=True,
)


def _parse_guide(path: str) -> list[tuple[int, str, str]]:
    """Return list of (section_id, title, content) for each ## N. section."""
    with open(path, "r", encoding="utf-8") as f:
        lines = f.readlines()
    sections = []
    i = 0
    while i < len(lines):
        m = SECTION_HEADING.match(lines[i])
        if not m:
            i += 1
            continue
        section_id = int(m.group(1))
        title = m.group(2).strip()
        start = i
        i += 1
        while i < len(lines) and not SECTION_HEADING.match(lines[i]):
            i += 1
        end = i
        content = "".join(lines[start:end]).strip()
        sections.append((section_id, title, content))
    return sections


def build_db_from_md(guide_md: str = _GUIDE_MD, db_path: str = _DB_PATH) -> int:
    """
    Parse guide .md and write guide_sections to DuckDB. Creates dir if needed.
    Returns number of sections written. Idempotent (replaces table contents).
    """
    import duckdb
    if not os.path.isfile(guide_md):
        raise FileNotFoundError(f"Guide not found: {guide_md}")
    sections = _parse_guide(guide_md)
    if not sections:
        raise ValueError("No ## N. sections found in guide.")
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = duckdb.connect(db_path)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS guide_sections (
            section_id  INTEGER PRIMARY KEY,
            title       TEXT NOT NULL,
            content     TEXT NOT NULL
        )
    """)
    conn.execute("DELETE FROM guide_sections")
    for section_id, title, content in sections:
        conn.execute(
            "INSERT INTO guide_sections (section_id, title, content) VALUES (?, ?, ?)",
            [section_id, title, content],
        )
    conn.close()
    # Invalidate catalog cache so next list_guide_sections() reloads from DB
    global _catalog_cache
    _catalog_cache = None
    return len(sections)


def _db_has_sections() -> bool:
    """True if DB exists and has at least one row."""
    if not os.path.isfile(_DB_PATH):
        return False
    import duckdb
    conn = duckdb.connect(_DB_PATH, read_only=True)
    try:
        n = conn.execute("SELECT COUNT(*) FROM guide_sections").fetchone()[0]
        return n > 0
    except Exception:
        return False
    finally:
        conn.close()


def _ensure_db() -> None:
    """At startup: load existing DB or build from original md."""
    build_requested = (
        "--build-from-md" in sys.argv
        or os.environ.get("BUILD_GUIDE_FROM_MD", "").strip().lower() in ("1", "true", "yes")
    )
    if build_requested or not _db_has_sections():
        n = build_db_from_md()
        if sys.stderr.isatty():
            print(f"Built {n} sections from md -> {_DB_PATH}", file=sys.stderr)


def _get_conn():
    import duckdb
    if not os.path.isfile(_DB_PATH):
        raise FileNotFoundError(
            f"Guide DB not found: {_DB_PATH}. Start server with --build-from-md or set BUILD_GUIDE_FROM_MD=1."
        )
    return duckdb.connect(_DB_PATH, read_only=True)


# Catalog cache: loaded once on first list_guide_sections() call to avoid repeated full table scan.
_catalog_cache: list[dict] | None = None


def _load_catalog_cache() -> list[dict]:
    global _catalog_cache
    if _catalog_cache is not None:
        return _catalog_cache
    conn = _get_conn()
    try:
        rows = conn.execute(
            "SELECT section_id, title FROM guide_sections ORDER BY section_id"
        ).fetchall()
        _catalog_cache = [{"section_id": int(r[0]), "title": r[1]} for r in rows]
    finally:
        conn.close()
    return _catalog_cache


@mcp.tool()
def list_guide_sections() -> list[dict]:
    """
    Return the guide section catalog: section_id and title for each section.
    Use this to let the LLM know which sections exist and what they cover, then decide section_ids from code.
    Cached after first call (no repeated table scan).
    """
    catalog = _load_catalog_cache()
    return list(catalog)  # return copy so caller cannot mutate cache


@mcp.tool()
def get_cpp_security_guide_sections(section_ids: list[int]) -> str:
    """
    Fetch full content for the given guide section IDs. Returns concatenated section text.
    section_ids: integer array, e.g. [1, 2, 4] for Memory, Integer/Type, Concurrency.
    """
    if not section_ids:
        return ""
    conn = _get_conn()
    try:
        # DuckDB: use UNNEST(?) for IN list parameter
        rows = conn.execute(
            "SELECT section_id, title, content FROM guide_sections WHERE section_id IN (SELECT UNNEST(?)) ORDER BY section_id",
            [section_ids],
        ).fetchall()
        parts = []
        for section_id, title, content in rows:
            parts.append(f"--- section {section_id} ---\n{content}")
        return "\n\n".join(parts)
    finally:
        conn.close()


if __name__ == "__main__":
    _ensure_db()
    mcp.run()
