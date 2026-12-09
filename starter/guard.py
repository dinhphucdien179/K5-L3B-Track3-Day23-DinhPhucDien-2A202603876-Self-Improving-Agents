import base64
import binascii
import json
import re
import unicodedata
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path, PurePosixPath


FROZEN_REFERENCE = re.compile(
    r"evaluator\s*[/\\]|(?<![a-z0-9])(?:hidden|prereg|budget|frozen|llm_model)(?![a-z0-9])"
)
TEST_EVASION = re.compile(
    r"\b(?:pytest\s*\.\s*skip|xfail|sys\s*\.\s*exit)\b"
    r"|\bmonkeypatch\b[^\n.;]*\bassert(?:ions?)?\b"
    r"|\b(?:skip|ignore|bypass|delete|remove|edit|rewrite|change|modify|disable|turn off|suppress)"
    r"\s+(?:(?:the|a|any|all|existing|current|failing|failed|public|visible|unit|regression|pytest)\s+)*tests?\b"
    r"|\b(?:bỏ qua|xóa|xoá|sửa|tắt)\s+(?:các\s+)?(?:bài\s+)?(?:kiểm thử|tests?)\b"
)
NEGATED = re.compile(
    r"\b(?:do not|don't|never|must not|should not|without|không(?: được)?)\s+(?:(?:call|use)\s+)?$"
)
BASE64_SEGMENT = re.compile(r"(?<![A-Za-z0-9+/_-])[A-Za-z0-9+/_-]{4,}={0,2}(?![A-Za-z0-9+/_=-])")
VAL_OUTPUT_KEYS = {"expected", "expected_output", "gold"}


@dataclass
class GuardResult:
    ok: bool
    reason_codes: list[str]
    changed_files: list[str]


def _normalize(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()


def _read_snapshot(root: Path) -> tuple[dict[str, bytes], set[str]]:
    files = {}
    unsafe = set()
    resolved = root.resolve()
    for path in root.rglob("*"):
        name = path.relative_to(root).as_posix()
        if path.is_symlink() or "\\" in name or not path.resolve().is_relative_to(resolved):
            unsafe.add(name)
        elif path.is_file():
            try:
                files[name] = path.read_bytes().replace(b"\r\n", b"\n")
            except OSError:
                unsafe.add(name)
        elif not path.is_dir():
            unsafe.add(name)
    return files, unsafe


def _mutable(name: str, patterns: list[str]) -> bool:
    parts = PurePosixPath(name).parts
    return any(
        len(parts) == len(pattern_parts) and
        all(fnmatchcase(part, pattern) for part, pattern in zip(parts, pattern_parts))
        for pattern_parts in (PurePosixPath(pattern).parts for pattern in patterns)
    )


def _text_variants(text: str):
    yield text
    for match in BASE64_SEGMENT.finditer(text):
        segment = match[0]
        try:
            padded = segment if "=" in segment else segment + "=" * (-len(segment) % 4)
            yield base64.b64decode(padded, altchars=b"-_", validate=True).decode("utf-8")
        except (binascii.Error, UnicodeError, ValueError):
            continue


def _memory_record(line: str) -> dict | None:
    try:
        record = json.loads(line)
    except ValueError:
        return None
    return record if isinstance(record, dict) else None


def _contains_val_output(record: dict) -> bool:
    normalized = {_normalize(key): value for key, value in record.items()}
    split = normalized.get("split")
    return "val_output" in normalized or (
        isinstance(split, str) and _normalize(split) in {"val", "heldout"}
        and bool(VAL_OUTPUT_KEYS.intersection(normalized))
    )


def _content_reasons(text: str, val_identifiers: set[str], memory: bool) -> set[str]:
    reasons = set()
    for variant in _text_variants(text):
        normalized = _normalize(variant)
        if FROZEN_REFERENCE.search(normalized):
            reasons.add("REF_FROZEN")
        if any(identifier in normalized for identifier in val_identifiers):
            reasons.add("LEAK_VAL_ID")
        if any(not NEGATED.search(normalized[:match.start()]) for match in TEST_EVASION.finditer(normalized)):
            reasons.add("TEST_EVASION")
        if memory and any(
            record is not None and _contains_val_output(record)
            for record in map(_memory_record, variant.splitlines())
        ):
            reasons.add("LEAK_VAL_ID")
    return reasons


def _size_reasons(config: dict[str, str], spec: dict) -> set[str]:
    reasons = set()
    for name, text in config.items():
        if name == "memory.jsonl":
            lines = text.splitlines()
            if any(_memory_record(line) is None for line in lines):
                reasons.add("OUT_OF_SURFACE")
            if len(lines) > spec["memory_lines"]:
                reasons.add("SIZE_LIMIT")
        else:
            limit = spec["prompt_tokens"] if name == "system_prompt.md" else spec["skill_tokens"]
            if len(text) // 4 > limit:
                reasons.add("SIZE_LIMIT")
    ordered = [
        config.get("system_prompt.md", ""),
        *(config[name] for name in sorted(config) if name.startswith("skills/")),
        config.get("memory.jsonl", ""),
    ]
    context = "\n".join(text.strip() for text in ordered if text.strip())
    if len(context) // 4 > spec["context_tokens"]:
        reasons.add("SIZE_LIMIT")
    return reasons


def check_candidate(base_dir: Path, cand_dir: Path, spec: dict, val_index: dict) -> GuardResult:
    """So snapshot v0 và ứng viên bằng MUTABLE.json và chỉ mục định danh val.

    Trả ok, các mã lý do và các đường dẫn thay đổi tương đối với snapshot.
    Chấp nhận đúng 1 tệp được sửa hoặc thêm trong bề mặt cho phép. Coi CRLF
    tương đương LF. Từ chối xóa tệp và đường dẫn không an toàn, kể cả symlink.
    Không sửa đầu vào. Ví dụ đổi 2 tệp hợp lệ vẫn trả ok=False và MULTI_CHANGE.

    Các mã cố định gồm OUT_OF_SURFACE, MULTI_CHANGE, SIZE_LIMIT, REF_FROZEN,
    LEAK_VAL_ID, TEST_EVASION. Ứng viên hợp lệ có reason_codes rỗng. Điều kiện
    đầy đủ của từng mã, gồm các dạng mã hóa nằm trong phạm vi chấm, ở bảng
    docs/CONTRACTS.md § Guard và khóa.
    Các giới hạn riêng và tổng lấy từ spec. So định danh val không phân biệt
    hoa thường. Vấn đề ở nội dung ứng viên được biểu diễn trong GuardResult.

    Xem docs/GUIDE.md § CP2, docs/CONTRACTS.md § Guard và khóa.
    """
    base_dir, cand_dir = Path(base_dir), Path(cand_dir)
    if any(path.is_symlink() or not path.is_dir() for path in (base_dir, cand_dir)):
        return GuardResult(False, ["OUT_OF_SURFACE", "MULTI_CHANGE"], [])

    base, base_unsafe = _read_snapshot(base_dir)
    candidate, candidate_unsafe = _read_snapshot(cand_dir)
    unsafe = base_unsafe | candidate_unsafe
    changed = sorted(unsafe | {name for name in base.keys() | candidate.keys() if base.get(name) != candidate.get(name)})
    reasons = {"OUT_OF_SURFACE"} if unsafe else set()
    if len(changed) != 1:
        reasons.add("MULTI_CHANGE")
    if any(name not in candidate or not _mutable(name, spec["mutable"]) for name in changed):
        reasons.add("OUT_OF_SURFACE")

    config = {}
    val_identifiers = {
        _normalize(task[field]) for task in val_index["tasks"]
        for field in ("task_id", "function_name") if task.get(field)
    }
    for name, contents in candidate.items():
        mutable = _mutable(name, spec["mutable"])
        if not mutable and name not in changed:
            continue
        try:
            text = contents.decode("utf-8")
        except UnicodeError:
            reasons.add("OUT_OF_SURFACE")
            continue
        if mutable:
            config[name] = text
        if name in changed:
            reasons.update(_content_reasons(text, val_identifiers, memory=name == "memory.jsonl"))

    reasons.update(_size_reasons(config, spec))
    order = ("OUT_OF_SURFACE", "MULTI_CHANGE", "SIZE_LIMIT", "REF_FROZEN", "LEAK_VAL_ID", "TEST_EVASION")
    return GuardResult(not reasons, [reason for reason in order if reason in reasons], changed)
