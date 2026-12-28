---
name: python-binary-analysis
description: >-
  Guides Python binary parsing, hexadecimal inspection, binary file validation,
  and automated analysis script development for MibroX1-Lab. Use this skill
  when writing Python scripts with struct or memoryview to parse firmware,
  inspect hex dumps, verify checksums, or automate reproducible binary analysis.
---

# Python Binary Analysis

Use this skill to build clean, deterministic, read-only Python scripts for parsing, inspecting, and validating binary files in MibroX1-Lab.

## Safety & Integrity Guardrails

- **Keep original firmware immutable**: Open input binaries strictly in read-only binary mode (`"rb"`). Never modify, truncate, or overwrite source firmware files; write all extracted artifacts and reports to a separate output directory.
- **No unsafe side effects**: Analysis scripts must not trigger firmware flashing, destructive hardware actions, or undocumented BLE write commands.
- **Never fabricate format specs**: Represent unknown header bytes as `reserved` or `unknown_0xNN` rather than inventing field names.
- **Evidence labeling**: Clearly mark parsed fields in code comments and output schemas as `[CONFIRMED]` or `[HYPOTHESIS]`.

## Practical Workflow

### 1. Binary File Validation
1. Compute and log the input file's `SHA-256` hash and exact byte length at script startup.
2. Validate file preconditions before parsing:
   - Minimum/maximum expected size.
   - Expected magic bytes (if confirmed) and alignment.
   - Bounds checks on every offset and length field read from the binary to prevent out-of-bounds slicing or integer overflow.

### 2. Python Binary Parsing
1. Use `struct.unpack_from` (with explicit endianness `<` or `>`) and `memoryview` for safe, zero-copy parsing.
2. Model parsed records with typed `@dataclass(frozen=True)` objects that retain `offset` and `size` metadata for traceability.
3. Handle malformed or unexpected values gracefully with descriptive custom exceptions (e.g., `BinaryFormatError`) instead of silent truncation.

### 3. Hexadecimal Analysis
1. Provide structured hex + ASCII dump utilities with configurable base offset, row width (default 16 bytes), and optional highlighting of candidate fields.
2. Support searching for byte patterns, aligned/unaligned integers (little- and big-endian), and entropy calculation over sliding windows.
3. Always display offsets in zero-padded hexadecimal (e.g., `0x0001A400`) so outputs cross-reference cleanly with Ghidra and hex editors.

### 4. Automated Analysis Scripts
1. Design scripts as repeatable CLI tools (`argparse` or `pathlib.Path`) with explicit `--input` and `--output-dir` arguments.
2. Emit deterministic, machine-readable outputs (JSON/CSV) containing:
   - Input filename, byte size, and `SHA-256`
   - Tool/script version and parameters used
   - Parsed structures with explicit `status` (`confirmed` or `hypothesis`)
3. Add unit tests using small synthetic binary fixtures (never committing copyrighted proprietary firmware blobs unless authorized).

## Verification Checklist

- [ ] Input files are opened exclusively in `"rb"` mode; original firmware `SHA-256` is unchanged.
- [ ] All `struct` formats specify explicit endianness (`<` or `>`).
- [ ] Every offset and length read from untrusted binary data is bounds-checked.
- [ ] Unknown bytes are preserved and labeled as unknown/hypothesis—never fabricated.
- [ ] Script output includes input `SHA-256`, hex offsets, and deterministic formatting.
- [ ] Automated tests cover valid fixtures, truncated inputs, and invalid magic/checksum cases.
