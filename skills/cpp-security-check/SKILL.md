---
name: cpp-security-check
description: C/C++ security audit and vulnerability checking. Use when the user wants to audit or review C/C++ code for security issues; when they specify what to check (e.g. a commit, directory, module, or feature); or when you need to derive a scoped file list and then check files one by one. Use the MCP cpp-security-guide server to load only the guide sections that apply (do not load the full guide file; do not limit checks to the guide).
---

# C++ Security Check

## Overview

This skill supports security auditing of C/C++ code: parse the user's scope (commit, path, module), derive a **narrow, strongly relevant** file list, then check each file in order. The C++ security guide is available **via MCP** as a supplementary reference—use only the sections that apply to the code (see "How to use the guide" below); do **not** load the full guide file; do **not** restrict findings to the guide. Combine the guide with code context and general C++ security knowledge.

## Workflow

1. **Parse user input** to determine scope: commit/PR/diff, path(s), module/feature, or topic (e.g. "memory safety").
2. **Apply the file-scoping rules** below to produce a **list of files to check**. Output this list with a brief reason per file before running any checks.
3. **Get the guide section catalog and decide which sections apply**: Call the MCP tool **list_guide_sections** to get the list of sections (section_id and title). Using that catalog and the code in scope, **you** decide which section IDs are relevant (e.g. memory → 1, integer/type → 2, string/format → 3, concurrency → 4, resource/handle → 5). Output the list of **section_ids** as an integer array (e.g. `[1, 2, 4]`). Do not embed or maintain a copy of the catalog in the Skill—always get it from MCP.
4. **Retrieve guide content for those sections**: Call the MCP tool **get_cpp_security_guide_sections** with argument **section_ids** (type **number[]**, e.g. `[1, 2, 4]`). Use the returned text as the reference guide for this run.
5. **Check files in order** (e.g. implementation files then headers, or by dependency). For each file, apply the check categories below using the retrieved guide content and code context.

## File-scoping (converge range)

- **Path/directory** mentioned → restrict to C/C++ sources under that path: `*.cpp`, `*.cc`, `*.cxx`, `*.h`, `*.hpp`.
- **Commit / PR / diff** → only modified or added C/C++ files.
- **Module/feature** → search the codebase to locate the relevant directories or files, then restrict to those.
- **Exclude**: `vendor/`, `third_party/`, `external/`, or project-specific dependency dirs; generated code; test scaffolding (unless the user asks to include tests).
- **Output**: Before checking, list "Files in scope" with a one-line reason per file so the user can confirm.

## Per-file check categories

Use the retrieved guide content and code context; do not limit to the guide.

- **Memory**: Buffer overflows, use-after-free, double-free, leaks; raw pointers, manual new/delete, malloc/free.
- **Integer/type**: Overflow, truncation, signed/unsigned mix, narrowing.
- **String & format**: `printf`-family, `strcpy`/`sprintf` and other unsafe APIs; format-string issues.
- **Concurrency**: Data races, shared state without synchronization, incorrect locking.
- **Resource/handles**: File handles, sockets, or other resources not closed/released.
- **Other**: Input validation, sensitive data handling, crypto/random usage (see guide and context).

## How to use the guide

- **Do not** read or load the full `references/cpp-security-guide.md` file.
- **Catalog**: Call MCP tool **list_guide_sections** to get the section catalog (section_id + title). The Skill does not maintain this list—get it from MCP.
- **Decide sections**: Based on the code in scope, decide which section IDs apply (integers, e.g. 1 = Memory, 2 = Integer/Type, 3 = String & Format, 4 = Concurrency, 5 = Resource/Handle, etc.). Produce **section_ids** as a **number[]** (e.g. `[1, 2, 4]`).
- **Retrieve**: Call MCP tool **get_cpp_security_guide_sections** with parameter **section_ids** (type **number[]**). Use the returned string as the reference guide for the rest of the run.
- During checks: Use the retrieved guide content as a supplementary reference; combine with code and general C++ security knowledge. Do not restrict findings to the guide’s examples.
