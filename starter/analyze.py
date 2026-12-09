from dataclasses import dataclass

from harness.contracts import read_jsonl


class SplitError(ValueError):
    pass


@dataclass
class Cluster:
    key: str
    task_ids: list[str]
    evidence: list[dict]
    hypothesis: str = ""
    split: str = "dev"


def load_dev_trace(path: str) -> list[dict]:
    """Đọc tệp UTF-8 JSONL tại path, trả danh sách object theo thứ tự tệp.

    Bỏ dòng trắng, tệp rỗng cho danh sách rỗng. Một dòng thiếu split hoặc
    có split khác dev làm hỏng cả lượt đọc và gây SplitError. Tệp thiếu gây
    OSError, JSON lỗi gây ValueError. Ví dụ 2 dòng dev và 1 dòng trắng cho 2 row.

    Xem docs/GUIDE.md § CP1, docs/CONTRACTS.md § Tác vụ và trace.
    """
    rows = read_jsonl(path)
    if any(not isinstance(row, dict) or row.get("split") != "dev" for row in rows):
        raise SplitError("Trace chỉ được chứa tác vụ dev")
    return rows


def cluster_failures(rows: list[dict], min_size: int = 3) -> list[Cluster]:
    """Nhận trace dev và kích thước cụm tối thiểu, trả các Cluster tất định.

    Cụm dùng khóa family:tag đầu tiên, chỉ gồm tác vụ trượt, tính task_id
    duy nhất. Evidence lưu tối thiểu 2 event test_result thật dưới dạng
    {task_id, split, event}. hypothesis ban đầu rỗng. Loại cụm nhỏ hoặc
    thiếu evidence. Từ chối split khác dev bằng SplitError và min_size < 1
    bằng ValueError. Ví dụ 3 tác vụ cùng họ và tag đủ evidence tạo 1 cụm
    với min_size=3, còn 2 tác vụ tạo 0 cụm.

    Xem docs/GUIDE.md § CP1, docs/CONTRACTS.md § Hàm học viên.
    """
    if min_size < 1:
        raise ValueError("Kích thước cụm tối thiểu phải lớn hơn 0")
    if any(not isinstance(row, dict) or row.get("split") != "dev" for row in rows):
        raise SplitError("Trace chỉ được chứa tác vụ dev")

    clusters = {}
    task_ids = {}
    for row in sorted(rows, key=lambda item: item["task_id"]):
        if row["passed"] or not row["failed_tags"]:
            continue
        key = f"{row['family']}:{row['failed_tags'][0]}"
        if key not in clusters:
            clusters[key] = Cluster(key, [], [])
            task_ids[key] = set()
        cluster = clusters[key]
        task_id = row["task_id"]
        if task_id not in task_ids[key]:
            cluster.task_ids.append(task_id)
            task_ids[key].add(task_id)
        cluster.evidence.extend(
            {"task_id": task_id, "split": "dev", "event": event}
            for event in row["events"]
            if event.get("type") == "test_result"
        )

    return [
        cluster for _, cluster in sorted(clusters.items())
        if len(cluster.task_ids) >= min_size and len(cluster.evidence) >= 2
    ]
