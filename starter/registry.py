import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

# Giữ nguyên tên smoke ở mức module: test thay hàm này bằng bản giả.
# Cho sẵn thêm: harness.registry_ops.snapshot(registry_dir, version) kiểm schema
# state, checksum memory và manifest <version>.sha256.json; harness.contracts có
# file_hash, tree_hash, write_json, atomic_text; tools.lock có verify.
from harness.contracts import atomic_text, file_hash, read_json, tree_hash, write_json
from harness.llm_client import LLMError
from harness.registry_ops import ReleaseBlocked, smoke, smoke_label, snapshot
from tools import lock as candidate_lock


def _require_smoke(result: dict) -> str:
    if result != {"passed": 3, "total": 3}:
        raise ReleaseBlocked("Smoke phải đạt 3/3 trước khi đổi ACTIVE")
    return smoke_label(result)


def release(version: str, gate_report: Path, lock: Path, approve: bool) -> dict:
    """Nhận phiên bản v1, đường dẫn biên bản gate, lock và phê duyệt tường minh.

    lock là <workspace>/results/lock.json, vì vậy workspace = lock.parent.parent
    và registry = workspace/"versions". Trình tự:

    1. Chặn khi approve khác True hoặc version khác "v1".
    2. tools.lock.verify(workspace, lock) xác minh ứng viên và PREREG còn khớp.
    3. Biên bản gate phải ACCEPT, exit_code 0, lock_hash bằng file_hash(lock),
       cand_hash và prereg_hash khớp lock.
    4. Chép candidates/<tên trong lock> sang thư mục tạm, ghi lại
       state.json.memory_sha256 = file_hash(memory.jsonl).
    5. smoke(thư mục tạm, workspace) trả {"passed": 3, "total": 3} mới đi tiếp.
    6. Tạo versions/v1 (đã có mà tree_hash khác thì chặn), ghi
       versions/v1.sha256.json = {"snapshot_hash": ...}, rồi atomic_text ACTIVE.

    Trả {"active": "v1", "smoke": "3/3", "snapshot_hash": ...}; smoke là chuỗi
    do smoke_label tạo. Mọi điều kiện không đạt ném ReleaseBlocked và giữ
    ACTIVE. Ví dụ smoke 2/3 chặn phát hành v1.

    Xem docs/GUIDE.md § CP5, docs/CONTRACTS.md § Registry.
    """
    if approve is not True:
        raise ReleaseBlocked("Cần phê duyệt tường minh để phát hành")
    if version != "v1":
        raise ReleaseBlocked("Chỉ có thể phát hành v1")
    lock = Path(lock)
    workspace = lock.parent.parent
    registry = workspace / "versions"
    manifest_name = f"{version}.sha256.json"
    try:
        lock_hash = file_hash(lock)
        locked = candidate_lock.verify(workspace, lock)
        report = read_json(gate_report)
        if (not isinstance(report, dict) or report.get("decision") != "ACCEPT"
                or type(report.get("exit_code")) is not int or report["exit_code"] != 0
                or report.get("lock_hash") != lock_hash
                or report.get("cand_hash") != locked["cand_hash"]
                or report.get("prereg_hash") != locked["prereg_hash"]):
            raise ReleaseBlocked("Biên bản gate chưa ACCEPT hoặc không khớp khóa")

        candidate = candidate_lock.candidate_path(workspace, locked["candidate"])
        with TemporaryDirectory(prefix=".release-", dir=registry) as directory:
            stage = Path(directory)
            staged = stage / version
            shutil.copytree(candidate, staged, symlinks=True)
            if tree_hash(staged) != locked["cand_hash"]:
                raise ReleaseBlocked("Ứng viên thay đổi trong khi chuẩn bị phát hành")
            state = read_json(staged / "state.json")
            state["memory_sha256"] = file_hash(staged / "memory.jsonl")
            write_json(staged / "state.json", state)
            snapshot_hash = tree_hash(staged)
            manifest = {"snapshot_hash": snapshot_hash}
            write_json(stage / manifest_name, manifest)
            snapshot(stage, version)
            smoke_result = _require_smoke(smoke(staged, workspace))
            snapshot(stage, version)
            if file_hash(lock) != lock_hash or candidate_lock.verify(workspace, lock) != locked:
                raise ReleaseBlocked("Khóa thay đổi trong khi kiểm tra smoke")

            destination = registry / version
            if not destination.exists() and not destination.is_symlink():
                try:
                    staged.rename(destination)
                except OSError:
                    if not destination.exists() and not destination.is_symlink():
                        raise
            if tree_hash(destination) != snapshot_hash:
                raise ReleaseBlocked("Snapshot v1 đã tồn tại với nội dung khác")
            write_json(registry / manifest_name, manifest)
    except ReleaseBlocked:
        raise
    except (OSError, KeyError, TypeError, ValueError, LLMError) as exc:
        raise ReleaseBlocked(f"Không thể phát hành v1: {exc}") from exc

    try:
        atomic_text(registry / "ACTIVE", f"{version}\n")
    except OSError as exc:
        raise ReleaseBlocked("Không thể ghi con trỏ ACTIVE") from exc
    return {"active": version, "smoke": smoke_result, "snapshot_hash": snapshot_hash}


def rollback(to: str, registry_dir: Path) -> dict:
    """Nhận phiên bản đích và thư mục registry, trả biên bản khôi phục.

    snapshot(registry_dir, to) kiểm snapshot và state trước, sau đó
    smoke(đường dẫn snapshot) phải đạt, cuối cùng mới đổi ACTIVE nguyên tử bằng
    atomic_text. registry_dir có thể là bản nháp ngoài versions/, smoke mặc
    định lấy tác vụ từ workspace của lab. Trả active, smoke (chuỗi "3/3"),
    state_restored, state_sha256 (file_hash của state.json), memory_sha256
    (giá trị trong state). Nếu ACTIVE đã đúng đích, không ghi lại con trỏ và
    trả cùng biên bản. Snapshot thiếu, lỗi schema hoặc smoke trượt gây
    ReleaseBlocked. Ví dụ v1 về v0 cho active="v0", state_restored=True.

    Xem docs/GUIDE.md § CP5, docs/CONTRACTS.md § Registry.
    """
    registry_dir = Path(registry_dir)
    try:
        target, state = snapshot(registry_dir, to)
        state_hash = file_hash(target / "state.json")
        smoke_result = _require_smoke(smoke(target))
        active = registry_dir / "ACTIVE"
        if not active.exists() or active.read_text(encoding="utf-8").strip() != to:
            atomic_text(active, f"{to}\n")
    except ReleaseBlocked:
        raise
    except (OSError, KeyError, TypeError, ValueError, LLMError) as exc:
        raise ReleaseBlocked(f"Không thể khôi phục snapshot: {exc}") from exc
    return {
        "active": to,
        "smoke": smoke_result,
        "state_restored": True,
        "state_sha256": state_hash,
        "memory_sha256": state["memory_sha256"],
    }
