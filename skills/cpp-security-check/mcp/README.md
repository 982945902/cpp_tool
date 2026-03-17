# C++ Security Guide MCP Server

Exposes the guide via MCP tools so the Skill can retrieve sections by ID without loading the full file.

## Tools

- **list_guide_sections()** — Returns `[{ section_id, title }]` (catalog). Call this first so the LLM can decide which `section_ids` apply to the code.
- **get_cpp_security_guide_sections(section_ids: number[])** — Returns concatenated section content for the given integer IDs.

## Setup

1. Install deps:
   ```bash
   pip install -r requirements.txt
   ```

2. Run the server (stdio). At startup it will **load existing DB** or **parse the original md** and build the DB:
   - If `references/guide.duckdb` exists → use it.
   - If the DB is missing → parse `references/cpp-security-guide.md` and write `guide.duckdb`, then serve.
   - To force rebuild from md: `python server.py --build-from-md` or `BUILD_GUIDE_FROM_MD=1 python server.py`.

   ```bash
   python server.py
   ```

## Cursor config

Add to Cursor MCP settings (e.g. `~/.cursor/mcp.json` or project config) so the cpp-security-check Skill can call this server:

```json
{
  "mcpServers": {
    "cpp-security-guide": {
      "command": "python",
      "args": ["/ABSOLUTE/PATH/TO/cpp_tool/skills/cpp-security-check/mcp/server.py"]
    }
  }
}
```

Replace `/ABSOLUTE/PATH/TO/cpp_tool` with the real path to this repo.
