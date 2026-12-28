# MibroX1-Lab Agent Guidelines

These rules apply unconditionally to all work in this repository.

## Mandatory Safety & Integrity Guardrails

1. **Keep original firmware and captures immutable**:
   - Store unmodified firmware binaries and raw BLE/hardware captures only in `data/original/`.
   - Never write to, patch, rename, overwrite, or delete files in `data/original/`.
   - Perform all inspection, parsing, extraction, and Ghidra analysis exclusively on copies inside `data/working/`.
   - Record and re-verify `SHA-256` hashes for every artifact referenced in experiments.
2. **Evidence-based claims only**:
   - Always separate findings using explicit tags:
     - `[CONFIRMED]` — directly backed by reproducible local evidence (bytes, hash, frame, measurement) or an authoritative primary source (official datasheet, Bluetooth SIG spec).
     - `[HYPOTHESIS]` — plausible inference requiring further verification.
     - `[OPEN QUESTION]` — unresolved unknown with no verified answer yet.
   - Never fabricate Mibro X1 hardware, MCU, memory map, UUID, opcode, or firmware specifications.
3. **Hardware & firmware safety**:
   - Never perform or recommend destructive hardware operations (desoldering, trace cutting, glitching, unverified pin shorting, applying unverified voltages).
   - Never flash firmware or trigger OTA/DFU updates without explicit user approval and a verified recovery procedure.
4. **BLE protocol safety**:
   - Do not execute undocumented BLE write commands (`Write Request`, `Write Command`, or unverified control-point payloads).
   - Prefer passive captures (e.g., Android `btsnoop_hci.log`) and authorized read-only GATT discovery.
5. **Code & test safety**:
   - Analysis scripts in `scripts/` must open input binaries strictly read-only (`"rb"`), validate bounds/checksums, and write outputs only to separate directories.

## Available Workspace Skills

Skills live in `.agents/skills/` and are activated automatically or by name:

- `firmware-analysis` — Binary identification, structure, extraction, integrity verification.
- `ble-protocol-analysis` — BLE advertising, GATT table, UUID mapping, packet analysis.
- `embedded-systems` — MCU architecture, memory map, bootloader, UART/SPI/SWD fundamentals.
- `reverse-engineering` — Static/dynamic analysis, Ghidra workflow, binary inspection.
- `python-binary-analysis` — Read-only Python binary parsing (`struct`/`memoryview`), hex dumps, validation.
- `hardware-identification` — Non-destructive PCB/IC identification, datasheet verification.
- `code-review` — Python quality, security, error handling, and unit test review.
- `technical-documentation` — Research docs, experiment logs, reports, evidence-based conclusions.
