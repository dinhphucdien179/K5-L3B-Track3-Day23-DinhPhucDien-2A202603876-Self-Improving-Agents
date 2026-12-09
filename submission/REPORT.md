# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | Hai nhánh chạy xen kẽ trên cùng 40 tác vụ val, seed 2311. Bộ mô phỏng `mock` chọn bản vá cục bộ và dùng `qwen/qwen3-coder-30b-a3b-instruct` làm nhãn model trong trace. Chi phí 0 USD. |
| Lý do chọn ngưỡng trước val | Trên 40 cặp, tăng ròng 4 bài tương ứng +10 điểm phần trăm. Mình giới hạn tối đa 2 hồi quy thông thường và không chấp nhận hồi quy ở bài protected hay lỗi nghiêm trọng. Mức tăng token tối đa 20% để giữ chi phí mỗi bài trong tầm kiểm soát. Với 40 cặp, mình dùng p và CI 90% để đọc độ bất định, còn quyết định dựa vào các ngưỡng đã khóa. Smoke phải đạt 3/3 trước khi đổi phiên bản đang dùng. |
| Có dùng ứng viên mẫu hoặc sửa tay không | Hai câu chỉ dẫn được soạn từ cụm dev `dedupe:edge_order` và ghi vào `submission/idea.json`. `propose` nối chúng vào `system_prompt.md` để tạo v1. Bản sinh ra được khóa nguyên trạng, với `used_example` và `edited_by_human` đều là `false`. |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Ứng viên | v1 |
| Tệp thay đổi | system_prompt.md |
| SHA-256 cấu hình v0 | 964ede15b100d6215f1234a16d2165c93deacaf6119de153417ed8f2e63e973c |
| SHA-256 cấu hình ứng viên | 4371f760f56cd97fd4bca691be5ebbfe6731ff85fea24c2d7831dfa1bedfc773 |
| Cụm dev | chunk:edge_empty (3), dedupe:edge_order (3), moving_average:edge_window (3) |
| Dự đoán Δpass | 5 pp |
| Dự đoán Δtoken | 10 % |
| Cùng đạt / cải thiện b / hồi quy c / cùng trượt | 16 / 8 / 4 / 12 |
| Hồi quy protected | 1 |
| Δpass | 10,00 pp |
| McNemar exact p | 0,3877 |
| Khoảng tin cậy 90 % | -5,00 đến 25,00 pp |
| Δtoken | 11,10 % |
| Quyết định | REJECT |
| Rollback | v0, smoke 3/3 |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | `dev-dedupe-0ca8583033`, `dev-dedupe-8b4a15e2ea` và `dev-dedupe-d3da4beb4a` đều qua ví dụ công khai với số nguyên rồi trượt ở `edge_order`. Câu đầu giữ yêu cầu bỏ sentinel vốn đã có trong mã gốc và nhắc so sánh bằng nhau vì đề cho phép phần tử là list, còn `set(items)` đòi phần tử có thể băm. Câu thứ hai yêu cầu giữ lần xuất hiện đầu tiên rồi mới đảo khi có `reverse`. Trong cả ba bài, ví dụ `[6, 1, 6, 3]` phải cho `[6, 1, 3]`, nên sắp xếp như trong mã gốc sẽ sai thứ tự. |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | Gate trả `REJECT` vì c = 4 vượt tối đa 2 và c_protected = 1 vượt ngưỡng 0. Mức tăng ròng b − c = 4 vừa đủ ngưỡng, token tăng 11,10% dưới trần 20% và số lỗi nghiêm trọng là 0. PREREG tắt điều kiện McNemar (`require_significance: false`), nên p và CI dùng để diễn giải mức độ chắc chắn. Sau diễn tập, `ACTIVE` là v0, smoke đạt 3/3, checksum state khớp và snapshot không tương thích bị chặn. |
| Δpass và Δtoken: dự đoán so với đo thật | Dự đoán +5 điểm phần trăm. Kết quả tăng từ 20/40 lên 24/40, tức +10 điểm phần trăm, cao hơn dự đoán 5 điểm. Token mỗi bài tăng từ 466,55 lên 518,325. Mức +11,10% cao hơn dự đoán +10% khoảng 1,10 điểm phần trăm. Trong 2.071 token tăng thêm trên cả tập, 2.010 đến từ phần đầu vào. |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | Dedupe tăng từ 0/5 lên 4/5. Bốn bài từng trượt `edge_order` nay đạt là `val-dedupe-3c9820757d`, `val-dedupe-461eceb584`, `val-dedupe-830cba7bf4` và `val-dedupe-fb3e7980ec`. Bốn bài cải thiện còn lại là `val-merge-config-ab1d9cd77f` (`edge_none`), `val-normalize-name-9e8f1ddaab` (`edge_unicode`), `val-paginate-2f5a39369a` (`edge_bounds`) và `val-parse-ts-8ddd7cdd5c` (`edge_tz`). Hồi quy gồm `val-merge-config-42f448b180` (`edge_none`), `val-parse-ts-10e8fa469a` và `val-parse-ts-4d8fba89f8` (`edge_tz`), cùng bài protected `val-round-money-1df8f3af68` (`edge_rounding`). Ở bài protected, cả hai bản qua test công khai, riêng v1 trượt evaluator. |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | Mỗi họ chỉ có 5 bài. CI 90% từ −5 đến +25 điểm phần trăm vẫn chứa 0. Khi rà lại bộ mô phỏng sau val, mình thấy nó dùng cả mã băm cấu hình để chọn bản vá. Ở bài protected bị hồi quy, lựa chọn đổi từ `robust` sang `minimal` dù chỉ dẫn làm tròn vẫn như cũ. Lượt này khóa một ứng viên trước khi đo. Nếu thử nhiều bản rồi lấy bản có điểm val cao nhất, điểm đó có thể được lợi từ dao động của mẫu. |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | **CHƯA ĐO**. Khi giảng viên có kết quả cho v0 và v1 đã khóa, mình sẽ so mức tăng với +10 điểm phần trăm trên val và xem hồi quy protected có lặp lại không. |
| Bước tiếp theo và cách kiểm chứng | Tiếp tục dùng v0. Ở vòng sau, mình sẽ kiểm riêng ca list, sentinel và đảo thứ tự trên dev, cùng các ca hồi quy về múi giờ, `None` và làm tròn. Sau đó mình sẽ khóa một ứng viên và ngưỡng trước khi so theo cặp trên tập mới. Chỉ cân nhắc phát hành nếu mức cải thiện đủ ngưỡng và không còn hồi quy protected. |
