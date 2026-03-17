#!/usr/bin/env python3
"""
Regression: design alignment + result correctness.
- Design (§2): tool names get_cpp_security_guide_sections, list_guide_sections; param section_ids (number[]);
  list returns { section_id: number, title: string }[]; get returns string with "--- section N ---" + content.
- Verify via direct call and via MCP stdio (schema exposed to client).
"""
import asyncio
import json
import os
import sys

os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Design constants (from plan §2)
EXPECTED_GET_TOOL_NAME = "get_cpp_security_guide_sections"
EXPECTED_LIST_TOOL_NAME = "list_guide_sections"
EXPECTED_PARAM_NAME = "section_ids"


def test_direct_ensure_db():
    from server import _ensure_db, _DB_PATH
    _ensure_db()
    assert os.path.isfile(_DB_PATH), f"DB not created: {_DB_PATH}"


def test_direct_list_shape_and_design():
    from server import list_guide_sections
    catalog = list_guide_sections()
    assert isinstance(catalog, list), "list_guide_sections must return list"
    assert len(catalog) >= 6, "design: catalog from guide (at least 1-6)"
    for item in catalog:
        assert "section_id" in item and "title" in item, "design: { section_id, title }[]"
        assert isinstance(item["section_id"], int), "design: section_id number"
        assert isinstance(item["title"], str), "design: title string"
    ids = [x["section_id"] for x in catalog]
    assert 1 in ids and 2 in ids and 4 in ids, "design: section_id integer (1,2,4)"


def test_direct_get_shape_and_content():
    from server import get_cpp_security_guide_sections
    # Design: section_ids number[], return string, separator "--- section N ---"
    out = get_cpp_security_guide_sections([1, 2, 4])
    assert isinstance(out, str), "design: return string"
    assert "--- section 1 ---" in out and "--- section 2 ---" in out and "--- section 4 ---" in out
    # Correctness: section 1 = Memory, 2 = Integer/Type, 4 = Concurrency (from guide)
    assert "Memory" in out or "memory" in out.lower()
    assert "Integer" in out or "integer" in out.lower()
    assert "Concurrency" in out or "concurrency" in out.lower()
    # Content should be non-trivial (guide body)
    assert "Buffer" in out or "buffer" in out or "malloc" in out or "CWE" in out


def test_direct_get_empty():
    from server import get_cpp_security_guide_sections
    out = get_cpp_security_guide_sections([])
    assert out == ""


def test_direct_get_nonexistent_id():
    from server import get_cpp_security_guide_sections
    # Request only non-existent ID: should not crash; return empty or no extra content
    out = get_cpp_security_guide_sections([999999])
    assert isinstance(out, str)
    # Current impl returns "" when no rows
    assert out == ""


async def test_e2e_mcp_schema_and_calls():
    from mcp.client.stdio import stdio_client, StdioServerParameters
    from mcp import ClientSession
    from server import _ensure_db
    _ensure_db()
    params = StdioServerParameters(
        command=sys.executable,
        args=["server.py"],
        env={**os.environ},
        cwd=os.getcwd(),
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            names = [t.name for t in tools.tools]
            assert EXPECTED_LIST_TOOL_NAME in names, f"design: tool name {EXPECTED_LIST_TOOL_NAME}; got {names}"
            assert EXPECTED_GET_TOOL_NAME in names, f"design: tool name {EXPECTED_GET_TOOL_NAME}; got {names}"
            get_tool = next(t for t in tools.tools if t.name == EXPECTED_GET_TOOL_NAME)
            # MCP schema: inputSchema.properties should have section_ids
            schema = get_tool.inputSchema if hasattr(get_tool, "inputSchema") else {}
            props = schema.get("properties", {}) if isinstance(schema, dict) else {}
            assert EXPECTED_PARAM_NAME in props, f"design: param {EXPECTED_PARAM_NAME}; schema props: {list(props.keys())}"
            # Call list_guide_sections
            out_list = await session.call_tool(EXPECTED_LIST_TOOL_NAME, arguments={})
            assert out_list.content
            raw = out_list.content[0].text if out_list.content else ""
            data = json.loads(raw) if raw.strip().startswith("[") else raw
            if isinstance(data, list) and len(data) > 0:
                assert "section_id" in data[0] and "title" in data[0]
            # Call get_cpp_security_guide_sections(section_ids=[1,2,4])
            out_get = await session.call_tool(EXPECTED_GET_TOOL_NAME, arguments={"section_ids": [1, 2, 4]})
            assert out_get.content
            text = out_get.content[0].text if out_get.content else ""
            assert "--- section 1 ---" in text and "--- section 4 ---" in text
            assert "Memory" in text or "memory" in text.lower()
            assert "Concurrency" in text or "concurrency" in text.lower()


def main():
    test_direct_ensure_db()
    test_direct_list_shape_and_design()
    test_direct_get_shape_and_content()
    test_direct_get_empty()
    test_direct_get_nonexistent_id()
    asyncio.run(test_e2e_mcp_schema_and_calls())
    print("OK: design alignment + result correctness (direct + E2E) passed")


if __name__ == "__main__":
    main()
