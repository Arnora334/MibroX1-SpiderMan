---
name: code-review
description: >-
  Guides Python code quality reviews, security auditing, error handling
  evaluation, and unit testing verification for MibroX1-Lab. Use this skill
  when reviewing analysis scripts, parsers, utilities, or pull requests to
  ensure correctness, safety, maintainability, and test coverage.
---

# Code Review

Use this skill to review Python scripts and tooling in MibroX1-Lab for code quality, security, robust error handling, project safety compliance, and unit test coverage.

## Safety & Review Guardrails

- **Enforce firmware immutability**: Flag as a critical defect any code path that opens original firmware files in write/append mode (`"wb"`, `"r+b"`, `"ab"`) or modifies inputs in place.
- **Enforce hardware & BLE safety**: Flag any code that automates firmware flashing, destructive hardware operations, or undocumented BLE write commands without explicit confirmation guards and documented recovery procedures.
- **No fabricated assumptions in code**: Flag hardcoded Mibro X1 offsets, magic values, or UUIDs that lack a source citation or `[HYPOTHESIS]` marker.
- **Evidence-based review**: Distinguish `[CONFIRMED]` defects (reproducible bug, failing test, or proven vulnerability) from `[HYPOTHESIS]` concerns (potential edge case or style suggestion).

## Practical Workflow

### 1. Python Code Quality Review
1. Check clarity, modularity, and single-responsibility design (small, testable functions for parsing, validation, and output formatting).
2. Verify type annotations, clear docstrings, explicit endianness in `struct` calls, and use of `pathlib.Path` over fragile string concatenation.
3. Confirm deterministic behavior (sorted keys/outputs, explicit encodings like `utf-8`, no hidden global state).

### 2. Security Review
1. **File & path safety**: Check for path traversal (especially when extracting resources with names from untrusted binaries), symlink issues, and accidental overwrites.
2. **Command & deserialization safety**: Flag `subprocess(..., shell=True)`, `eval`/`exec`, unsafe `pickle`/`yaml.load`, or unsanitized inputs passed to external tools.
3. **Resource limits**: Check for decompression bombs, unbounded memory allocations from untrusted length fields, or infinite loops on malformed binary headers.
4. **Project safety compliance**: Confirm read-only access to firmware inputs and absence of unguarded BLE write/flash operations.

### 3. Error Handling Review
1. Verify all external inputs (files, binary offsets, CLI args, packet captures) are validated upfront with clear, actionable error messages.
2. Flag bare `except:` or overly broad `except Exception:` blocks that silently swallow parsing or integrity failures.
3. Ensure exit codes and structured logs accurately reflect failures vs partial results.

### 4. Unit Testing Review
1. Verify unit tests exist (e.g., `pytest` or `unittest`) and run cleanly.
2. Check test coverage of:
   - Valid minimal binary/packet fixtures
   - Boundary conditions (empty file, truncated header, zero-length section, max offset)
   - Integrity failure cases (bad magic, CRC mismatch)
   - Immutability check (verifying input fixture hash is unchanged after execution)
3. Ensure tests do not depend on live hardware, external network access, or proprietary firmware files.

## Review Output Format

Group findings by severity (`Critical`, `High`, `Medium`, `Low / Suggestion`), citing exact file path, line range, status (`[CONFIRMED]` vs `[HYPOTHESIS]`), impact, and concrete fix.

## Verification Checklist

- [ ] No code path mutates original firmware files.
- [ ] No unguarded firmware flashing, destructive hardware ops, or undocumented BLE writes exist.
- [ ] Path traversal, unsafe deserialization, shell injection, and bounds-check risks were audited.
- [ ] Error handling fails loudly and clearly without swallowing integrity errors.
- [ ] Unit tests cover happy paths, malformed inputs, and edge cases, and pass locally.
