#!/usr/bin/env python3
import ast
import glob
import json
import os
import re
import shutil
import struct
import subprocess
import sys

DOMAIN = "splittracks"
SRC_DIR = "src"
LOCALE_DIR = os.path.join(SRC_DIR, "locale")


def extract_msgids_from_py() -> list[str]:
    """Extract all string literals passed to _(...) across src/*.py using Python AST."""
    found = []
    seen = set()
    for py_path in sorted(glob.glob(os.path.join(SRC_DIR, "*.py"))):
        with open(py_path, "r", encoding="utf-8") as f:
            tree = ast.parse(f.read(), filename=py_path)
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "_"
                and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
            ):
                s = node.args[0].value
                if s not in seen:
                    seen.add(s)
                    found.append(s)
    return found


def parse_po_entries(content: str) -> dict[str, tuple[int, int, str]]:
    """
    Parse .po content and return {msgid_str: (start_offset, end_offset, msgstr_str)}
    for the FIRST occurrence of each msgid (handles multi-line gettext blocks).
    """
    entries: dict[str, tuple[int, int, str]] = {}
    lines = content.splitlines(keepends=True)

    cur_start = None
    cur_end = None
    cur_id: list[str] = []
    cur_str: list[str] = []
    state = None
    offset = 0

    def flush():
        nonlocal cur_start, cur_end, cur_id, cur_str, state
        if state is not None and cur_start is not None and cur_end is not None:
            msgid = "".join(cur_id)
            msgstr = "".join(cur_str)
            if msgid and msgid not in entries:
                entries[msgid] = (cur_start, cur_end, msgstr)
        cur_start = None
        cur_end = None
        cur_id = []
        cur_str = []
        state = None

    for line in lines:
        line_start = offset
        offset += len(line)
        stripped = line.strip()

        if not stripped or stripped.startswith("#"):
            flush()
        elif stripped.startswith("msgid "):
            flush()
            cur_start = line_start
            cur_end = offset
            cur_id = [ast.literal_eval(stripped[6:].strip())]
            cur_str = []
            state = "id"
        elif stripped.startswith("msgstr "):
            cur_end = offset
            cur_str = [ast.literal_eval(stripped[7:].strip())]
            state = "str"
        elif stripped.startswith('"') and state in ("id", "str"):
            cur_end = offset
            val = ast.literal_eval(stripped)
            if state == "id":
                cur_id.append(val)
            else:
                cur_str.append(val)

    flush()
    return entries


def remove_duplicate_po_blocks(content: str) -> str:
    """Remove duplicate msgid/msgstr blocks while keeping the first definition intact."""
    seen: set[str] = set()
    lines = content.splitlines(keepends=True)
    out_lines: list[str] = []

    block_lines: list[str] = []
    cur_id: list[str] = []
    state = None

    def flush_block():
        nonlocal block_lines, cur_id, state
        if not block_lines:
            return
        if state is not None:
            msgid = "".join(cur_id)
            if msgid == "" or msgid not in seen:
                if msgid != "":
                    seen.add(msgid)
                out_lines.extend(block_lines)
            # Duplicate block is dropped
        else:
            out_lines.extend(block_lines)
        block_lines = []
        cur_id = []
        state = None

    for line in lines:
        stripped = line.strip()
        if not stripped:
            flush_block()
            # Avoid accumulating triple blank lines after dropping duplicates
            if not out_lines or out_lines[-1].strip() != "":
                out_lines.append(line)
        elif stripped.startswith("#"):
            if state is not None:
                flush_block()
            block_lines.append(line)
        elif stripped.startswith("msgid "):
            if state is not None:
                flush_block()
            block_lines.append(line)
            cur_id = [ast.literal_eval(stripped[6:].strip())]
            state = "id"
        elif stripped.startswith("msgstr "):
            block_lines.append(line)
            state = "str"
        elif stripped.startswith('"') and state in ("id", "str"):
            block_lines.append(line)
            if state == "id":
                cur_id.append(ast.literal_eval(stripped))
        else:
            flush_block()
            out_lines.append(line)

    flush_block()
    return "".join(out_lines)


def format_po_string(prefix: str, text: str) -> str:
    """Format a string into standard single-line or multi-line gettext entry."""
    if "\n" not in text:
        return f"{prefix} {json.dumps(text, ensure_ascii=False)}\n"
    parts = text.splitlines(keepends=True)
    lines = [f'{prefix} ""\n']
    for part in parts:
        lines.append(f"{json.dumps(part, ensure_ascii=False)}\n")
    return "".join(lines)


def compile_po_to_mo(po_path: str, mo_path: str) -> None:
    """Compile .po to .mo using msgfmt if available, or pure-Python fallback."""
    if shutil.which("msgfmt"):
        subprocess.run(["msgfmt", po_path, "-o", mo_path], check=True)
        return

    with open(po_path, "r", encoding="utf-8") as f:
        content = f.read()

    parsed = parse_po_entries(content)
    messages = {k: v[2] for k, v in parsed.items() if v[2]}

    keys = sorted(messages.keys())
    offsets = []
    ids_blob = b""
    strs_blob = b""

    for k in keys:
        k_b = k.encode("utf-8")
        v_b = messages[k].encode("utf-8")
        offsets.append((len(ids_blob), len(k_b), len(strs_blob), len(v_b)))
        ids_blob += k_b + b"\x00"
        strs_blob += v_b + b"\x00"

    n = len(keys)
    keystart = 7 * 4 + 16 * n
    valstart = keystart + len(ids_blob)

    koffsets = []
    voffsets = []
    for o1, l1, o2, l2 in offsets:
        koffsets.extend([l1, o1 + keystart])
        voffsets.extend([l2, o2 + valstart])

    output = struct.pack(
        "Iiiiiii",
        0x950412DE,
        0,
        n,
        7 * 4,
        7 * 4 + n * 8,
        0,
        0,
    )
    if koffsets:
        output += struct.pack(f"{len(koffsets)}i", *koffsets)
        output += struct.pack(f"{len(voffsets)}i", *voffsets)
    output += ids_blob + strs_blob

    with open(mo_path, "wb") as f:
        f.write(output)


def parse_args() -> dict[str, dict[str, str]]:
    if len(sys.argv) == 1:
        return {}

    if len(sys.argv) == 2 and sys.argv[1].strip():
        batch = json.loads(sys.argv[1])
        if not isinstance(batch, dict):
            raise ValueError('Expected JSON object: {"msgid": {"lang": "text"}}')
        return batch

    if len(sys.argv) >= 3 and sys.argv[1].strip() and sys.argv[2].strip():
        msgid = sys.argv[1]
        translations = json.loads(sys.argv[2])
        if not isinstance(translations, dict):
            raise ValueError('Expected JSON object: {"lang": "text"}')
        return {msgid: translations}

    print(
        "Usage:\n"
        "  Sync & compile only:  python3 scripts/set_i18n.py\n"
        '  Single key:           python3 scripts/set_i18n.py "<msgid>" \'{"ru": "...", "de": "..."}\'\n'
        '  Batch mode:           python3 scripts/set_i18n.py \'{"Play": {"ru": "..."}, "Stop": {"ru": "..."}}\''
    )
    sys.exit(1)

def prune_unused_po_blocks(content: str, valid_msgids: set[str]) -> str:
    """Remove msgid/msgstr blocks whose msgid is no longer present in src/*.py."""
    lines = content.splitlines(keepends=True)
    out_lines: list[str] = []

    block_lines: list[str] = []
    cur_id: list[str] = []
    state = None

    def flush_block():
        nonlocal block_lines, cur_id, state
        if not block_lines:
            return
        if state is not None:
            msgid = "".join(cur_id)
            if msgid == "" or msgid in valid_msgids:
                out_lines.extend(block_lines)
        else:
            out_lines.extend(block_lines)
        block_lines = []
        cur_id = []
        state = None

    for line in lines:
        stripped = line.strip()
        if not stripped:
            flush_block()
            if not out_lines or out_lines[-1].strip() != "":
                out_lines.append(line)
        elif stripped.startswith("#"):
            if state is not None:
                flush_block()
            block_lines.append(line)
        elif stripped.startswith("msgid "):
            if state is not None:
                flush_block()
            block_lines.append(line)
            cur_id = [ast.literal_eval(stripped[6:].strip())]
            state = "id"
        elif stripped.startswith("msgstr "):
            block_lines.append(line)
            state = "str"
        elif stripped.startswith('"') and state in ("id", "str"):
            block_lines.append(line)
            if state == "id":
                cur_id.append(ast.literal_eval(stripped))
        else:
            flush_block()
            out_lines.append(line)

    flush_block()
    return "".join(out_lines)

def main():
    batch = parse_args()
    extracted_ids = extract_msgids_from_py()

    by_lang: dict[str, dict[str, str]] = {}
    for msgid, translations in batch.items():
        for lang, text in translations.items():
            by_lang.setdefault(lang, {})[msgid] = text

    po_files = sorted(glob.glob(os.path.join(LOCALE_DIR, "*", "LC_MESSAGES", f"{DOMAIN}.po")))
    if not po_files:
        print(f"[WARN] No .po files found in {LOCALE_DIR}")
        return

    for po_path in po_files:
        lang = os.path.basename(os.path.dirname(os.path.dirname(po_path)))
        with open(po_path, "r", encoding="utf-8") as f:
            content = f.read()

        # 1. Clean up any duplicate msgid blocks first
        content = remove_duplicate_po_blocks(content)

        # Clean up duplicate and unused msgid blocks
        content = remove_duplicate_po_blocks(content)
        content = prune_unused_po_blocks(content, set(extracted_ids))
        entries = parse_po_entries(content)

        entries = parse_po_entries(content)

        # 2. Append only genuinely missing msgids from src/*.py
        for msgid in extracted_ids:
            if msgid not in entries:
                sep = "" if content.endswith("\n\n") else ("\n" if content.endswith("\n") else "\n\n")
                content += f"{sep}{format_po_string('msgid', msgid)}msgstr \"\"\n"
                entries = parse_po_entries(content)

        # 3. Apply provided translations (re-parsing offsets after each edit)
        for msgid, text in by_lang.get(lang, {}).items():
            entries = parse_po_entries(content)
            new_block = f"{format_po_string('msgid', msgid)}{format_po_string('msgstr', text)}"
            if msgid in entries:
                start, end, _ = entries[msgid]
                content = content[:start] + new_block + content[end:]
            else:
                sep = "" if content.endswith("\n\n") else ("\n" if content.endswith("\n") else "\n\n")
                content += f"{sep}{new_block}"
            print(f"[OK] {lang}: {msgid} -> {text}")

        with open(po_path, "w", encoding="utf-8") as f:
            f.write(content)

        # 4. Compile .po -> .mo
        mo_path = os.path.splitext(po_path)[0] + ".mo"
        compile_po_to_mo(po_path, mo_path)
        print(f"[MO] Compiled {mo_path}")



if __name__ == "__main__":
    main()

