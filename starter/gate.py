from math import comb

# Cho sẵn: TraceRow.from_dict (harness/contracts.py) kiểm schema, kiểu và token
# của một dòng trace. paired_bootstrap_ci (harness/stats.py) cố định cách lấy mẫu.
from harness.contracts import TraceRow, is_hash
from harness.stats import paired_bootstrap_ci


class EvidenceError(ValueError):
    pass


def check_integrity(base: list[dict], cand: list[dict], lock: dict) -> None:
    """Nhận hai trace val và khóa tương ứng, trả None khi bằng chứng hợp lệ.

    lock có tasks (map task_id sang sha256, protected, family), lock_hash,
    base_hash, cand_hash, evaluator_hash, budget_hash. Mọi vi phạm sau, và mọi
    dòng làm TraceRow.from_dict ném lỗi, đều gây EvidenceError:

    1. Mỗi nhánh có đúng tập task_id của lock, không thiếu, trùng hoặc thừa.
    2. split là "val", version là "v0" ở base và "v1" ở cand.
    3. config_hash bằng base_hash hoặc cand_hash theo nhánh; task_hash, family,
       protected khớp mục tác vụ; evaluator_hash, budget_hash, lock_hash khớp.
    4. usage.call_ids là list gồm 1 đến 3 phần tử khác nhau.
    5. Cả hai nhánh cùng một bộ (mode, model, seed, run_id).
    6. pair_order: sắp task_id, cặp thứ i (từ 0) dùng hai số 2i và 2i+1. i chẵn
       thì v0 nhận 2i, i lẻ thì v1 nhận 2i. Ví dụ task a: v0=0, v1=1; task b:
       v1=2, v0=3.

    Ví dụ 39 trong 40 task_id là lỗi, CLI ghi ERROR và thoát 2.

    Xem docs/GUIDE.md § CP4, docs/CONTRACTS.md § Bằng chứng gate.
    """
    try:
        tasks = lock["tasks"]
        if not isinstance(tasks, dict) or not tasks or not is_hash(lock["lock_hash"]):
            raise EvidenceError("Khóa thiếu tác vụ hoặc mã băm hợp lệ")
        order = {task_id: i for i, task_id in enumerate(sorted(tasks))}
        expected_hashes = {key: lock[key] for key in ("evaluator_hash", "budget_hash", "lock_hash")}
        conditions = None
        for version, rows, config_key, branch in (
            ("v0", base, "base_hash", 0),
            ("v1", cand, "cand_hash", 1),
        ):
            seen = set()
            for row in rows:
                trace = TraceRow.from_dict(row)
                task_id = trace.task_id
                if not isinstance(task_id, str) or task_id not in tasks or task_id in seen:
                    raise EvidenceError(f"{version} có task_id không hợp lệ hoặc trùng: {task_id}")
                seen.add(task_id)
                if trace.split != "val" or trace.version != version:
                    raise EvidenceError(f"Nhãn split hoặc phiên bản sai ở {version}/{task_id}")
                task = tasks[task_id]
                hashes = {**expected_hashes, "config_hash": lock[config_key], "task_hash": task["sha256"]}
                if (any(getattr(trace, key) != value for key, value in hashes.items())
                        or trace.family != task["family"] or trace.protected is not task["protected"]):
                    raise EvidenceError(f"Trace khác khóa ở {version}/{task_id}")

                call_ids = trace.usage.get("call_ids")
                if (not isinstance(call_ids, list) or not 1 <= len(call_ids) <= 3
                        or any(not isinstance(call_id, str) or not call_id for call_id in call_ids)
                        or len(set(call_ids)) != len(call_ids)):
                    raise EvidenceError(f"Danh sách call_id không hợp lệ ở {version}/{task_id}")
                if (not isinstance(trace.model, str) or not isinstance(trace.run_id, str) or not trace.run_id):
                    raise EvidenceError(f"Model hoặc run_id không hợp lệ ở {version}/{task_id}")
                current = (trace.mode, trace.model, trace.seed, trace.run_id)
                if conditions is None:
                    conditions = current
                if current != conditions:
                    raise EvidenceError("Hai nhánh phải dùng cùng mode, model, seed và run_id")

                i = order[task_id]
                expected_order = 2 * i + (branch + i) % 2
                if type(trace.pair_order) is not int or trace.pair_order != expected_order:
                    raise EvidenceError(f"Sai thứ tự chạy theo cặp ở {version}/{task_id}")
            if seen != tasks.keys():
                raise EvidenceError(f"{version} thiếu tác vụ trong khóa")
    except EvidenceError:
        raise
    except (KeyError, TypeError, ValueError) as exc:
        raise EvidenceError("Khóa hoặc trace val không đúng cấu trúc") from exc


def paired_table(base, cand, protected: set[str]) -> dict:
    """Nhận hai trace đã kiểm và tập ID protected, trả bảng kết quả ghép cặp.

    Khóa kết quả gồm n11, b, c, n00, c_protected và flips. Ghép theo task_id
    dù thứ tự list khác nhau. Không có cặp đổi kết quả thì flips rỗng.
    Ví dụ 2 cặp từ trượt thành đạt và 1 cặp protected từ đạt thành trượt
    cho b=2, c=1, c_protected=1. Bằng chứng lỗi thuộc check_integrity.

    Xem docs/STATS.md § Bảng ghép cặp.
    """
    after = {row["task_id"]: row for row in cand}
    table = {"n11": 0, "b": 0, "c": 0, "n00": 0, "c_protected": 0, "flips": []}
    outcomes = {(True, True): "n11", (False, True): "b", (True, False): "c", (False, False): "n00"}
    for row in sorted(base, key=lambda item: item["task_id"]):
        task_id = row["task_id"]
        outcome = outcomes[row["passed"], after[task_id]["passed"]]
        table[outcome] += 1
        if outcome in {"b", "c"}:
            is_protected = task_id in protected
            table["flips"].append(
                {"task_id": task_id, "family": row["family"], "direction": outcome, "protected": is_protected}
            )
            if outcome == "c" and is_protected:
                table["c_protected"] += 1
    return table


def mcnemar_exact(b: int, c: int) -> float:
    """Nhận số nguyên không âm b, c và trả xác suất McNemar exact hai phía.

    Giá trị nằm trong [0, 1]. Không có cặp bất đồng thì p=1. Đầu vào ngoài
    miền gây ValueError. Ví dụ b=10, c=4 cho p xấp xỉ 0,1796.

    Xem docs/STATS.md § McNemar exact.
    """
    if type(b) is not int or type(c) is not int or min(b, c) < 0:
        raise ValueError("b và c phải là số nguyên không âm")
    disagreements = b + c
    if disagreements == 0:
        return 1.0
    tail = sum(comb(disagreements, i) for i in range(min(b, c) + 1))
    return min(1.0, (2 * tail) / (2 ** disagreements))


def decide(stats: dict, prereg: dict) -> tuple[str, list[str]]:
    """Nhận thống kê val hợp lệ và ngưỡng khóa, trả quyết định cùng lý do.

    ACCEPT khi thỏa mọi ngưỡng gate, danh sách lý do khi đó rỗng hoặc chứa
    ghi chú. REJECT trả đúng một chuỗi tiếng Việt cho mỗi ngưỡng bị vi phạm,
    chỉ áp alpha nếu require_significance bật. Giá trị bằng
    ngưỡng được chấp nhận. Ví dụ gain=3 với min_net_gain=4 cho REJECT,
    CLI thoát 1. EvidenceError và ERROR thuộc bước kiểm bằng chứng.

    Xem docs/BENCHMARK.md § Ngưỡng, docs/CONTRACTS.md § Bằng chứng gate.
    """
    gain = stats["b"] - stats["c"]
    reasons = []
    if gain < prereg["min_net_gain"]:
        reasons.append(f"Tăng ròng b − c = {gain}, dưới mức tối thiểu {prereg['min_net_gain']}")
    for key, threshold, label in (
        ("c", "max_broken", "Số bài hồi quy c"),
        ("c_protected", "max_protected_broken", "Số bài hồi quy protected"),
        ("critical", "max_critical", "Số lỗi nghiêm trọng"),
        ("token_increase_pct", "max_token_increase_pct", "Mức tăng token (%)"),
    ):
        if stats[key] > prereg[threshold]:
            reasons.append(f"{label} = {stats[key]}, vượt ngưỡng {prereg[threshold]}")
    if prereg["require_significance"] and stats["p_value"] > prereg["alpha"]:
        reasons.append(f"p McNemar = {stats['p_value']}, vượt alpha {prereg['alpha']}")
    return ("REJECT" if reasons else "ACCEPT"), reasons
