import shutil
from dataclasses import asdict
from pathlib import Path

from harness.contracts import atomic_text, canonical, tree_hash

# Cho sẵn trong harness/proposals.py: schema Proposal, bộ đọc JSON nghiêm ngặt và
# hàm ghi diff cùng metadata. Nên đọc trước khi viết hai hàm bên dưới.
from harness.proposals import Proposal, parse_proposal, write_candidate_record


def build_reflection_prompt(clusters: list[dict], config_dir: Path, max_cards: int = 3) -> list[dict]:
    """Nhận các cụm dev và snapshot v0, trả messages chứa role và content.

    Message cuối có content là chuỗi JSON với 3 khóa split ("dev"), cards và
    config. Card lấy từ các cụm đầu danh sách theo đúng thứ tự nhận vào, tối
    đa min(3, max_cards) và không âm. Mỗi card có key, count (len task_ids) và
    events tóm tắt từ dev (chỉ giữ suite, passed, attempt, failed_tags).
    config ánh xạ đường dẫn tương đối (system_prompt.md, skills/*.md,
    memory.jsonl) sang nội dung của snapshot. Không gửi nội dung test hoặc
    metadata riêng của evaluator. Từ chối cụm ngoài dev
    bằng ValueError. Ví dụ 5 cụm dev với max_cards=9 cho tối đa 3 card.

    Xem docs/GUIDE.md § CP3, docs/CONTRACTS.md § Proposer.
    """
    if any(cluster.get("split") != "dev" for cluster in clusters):
        raise ValueError("Chỉ được dùng cụm lỗi dev")
    config_dir = Path(config_dir)
    tree_hash(config_dir)
    paths = [
        config_dir / "system_prompt.md",
        *sorted((config_dir / "skills").glob("*.md")),
        config_dir / "memory.jsonl",
    ]
    config = {
        path.relative_to(config_dir).as_posix(): path.read_text(encoding="utf-8")
        for path in paths if path.is_file()
    }

    cards = []
    event_fields = ("suite", "passed", "attempt", "failed_tags")
    for cluster in clusters[:max(0, min(3, max_cards))]:
        events = []
        for item in cluster["evidence"]:
            if item.get("split") != "dev":
                raise ValueError("Bằng chứng của cụm phải đến từ dev")
            event = item["event"]
            events.append({key: event[key] for key in event_fields if key in event})
        cards.append({"key": cluster["key"], "count": len(cluster["task_ids"]), "events": events})

    instructions = (
        "Use only the dev cards and configuration to propose one change to one file. "
        "Choose edit_prompt (system_prompt.md), add_skill (a new skills/*.md file), "
        "or add_memory (append 1–5 JSON objects, one per line, to memory.jsonl). "
        "Return a JSON object with exactly change_type, target_file, content, target_cluster, "
        "hypothesis, predicted_delta_pp, and predicted_token_change_pct. Give finite numbers "
        "for both predictions and strings for the other fields."
    )
    return [
        {"role": "system", "content": instructions},
        {"role": "user", "content": canonical({"split": "dev", "cards": cards, "config": config})},
    ]


def make_candidate(proposal: Proposal, base_dir: Path, out_dir: Path) -> Path:
    """Áp Proposal lên bản sao snapshot base_dir và trả đường dẫn out_dir.

    Tạo đúng 1 thay đổi cấu hình, rồi gọi write_candidate_record(out_dir,
    proposal, before, after) với nội dung trước và sau của target_file để ghi
    diff cạnh out_dir và results/candidate.json. edit_prompt và add_skill thay
    hoặc tạo cả tệp, add_memory nối vào cuối memory.jsonl. Không sửa
    state.json: checksum memory do bước release tính lại, sửa ở đây sẽ thành
    tệp đổi thứ hai và bị guard từ chối. Giữ nguyên các tệp khác. Từ chối ghi đè thư mục
    ứng viên, skill trùng và thay đổi rỗng bằng ValueError. Lỗi đọc hoặc ghi
    có thể gây OSError. Ví dụ nối 3 dòng memory chỉ đổi 1 tệp và sinh 1 diff.

    Xem docs/GUIDE.md § CP3, docs/CONTRACTS.md § Proposer.
    """
    base_dir, out_dir = Path(base_dir), Path(out_dir)
    if out_dir.exists() or out_dir.is_symlink():
        raise ValueError("Thư mục ứng viên đã tồn tại")
    if out_dir.resolve().is_relative_to(base_dir.resolve()):
        raise ValueError("Thư mục ứng viên phải nằm ngoài snapshot gốc")
    proposal = parse_proposal(canonical(asdict(proposal)))
    tree_hash(base_dir)

    source = base_dir / proposal.target_file
    if proposal.change_type == "add_skill":
        if source.exists():
            raise ValueError("Tệp kỹ năng đã tồn tại")
        before = ""
    else:
        before = source.read_text(encoding="utf-8")
    content = proposal.content.replace("\r\n", "\n")
    after = content
    if proposal.change_type == "add_memory":
        separator = "\n" if before and not before.endswith("\n") else ""
        after = before + separator + content.strip() + "\n"
    if before == after:
        raise ValueError("Đề xuất không tạo thay đổi")

    diff_path = out_dir.with_suffix(".diff")
    if diff_path.is_symlink():
        raise ValueError("Đường dẫn diff là liên kết")
    previous_diff = diff_path.read_text(encoding="utf-8") if diff_path.exists() else None
    try:
        out_dir.mkdir(parents=True)
    except FileExistsError as exc:
        raise ValueError("Thư mục ứng viên đã tồn tại") from exc
    try:
        shutil.copytree(base_dir, out_dir, dirs_exist_ok=True)
        atomic_text(out_dir / proposal.target_file, after)
        try:
            write_candidate_record(out_dir, proposal, before, after)
        except OSError:
            if previous_diff is None:
                diff_path.unlink(missing_ok=True)
            else:
                atomic_text(diff_path, previous_diff)
            raise
    except (OSError, ValueError):
        shutil.rmtree(out_dir)
        raise
    return out_dir
