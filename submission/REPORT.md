# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | `mock` với model `qwen/qwen3-coder-30b-a3b-instruct` và seed 2311. Lượt đo chạy offline, chi phí 0 USD. |
| Lý do chọn ngưỡng trước val | Trên 40 cặp, tăng ròng 4 bài tương ứng +10 điểm phần trăm. Mình giới hạn tối đa 2 hồi quy thông thường và không chấp nhận hồi quy ở bài protected hay lỗi nghiêm trọng. Mức tăng token tối đa 20% để giữ chi phí mỗi bài trong tầm kiểm soát. Với 40 cặp, mình dùng p và CI 90% để đọc độ bất định, còn quyết định dựa vào các ngưỡng đã khóa. Smoke phải đạt 3/3 trước khi đổi phiên bản đang dùng. |
| Có dùng ứng viên mẫu hoặc sửa tay không | `propose` tạo v1 từ `submission/idea.json` và ghi đúng một thay đổi vào `system_prompt.md`. Metadata ghi `used_example: false` và `edited_by_human: false`. |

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
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | `dev-dedupe-0ca8583033`, `dev-dedupe-8b4a15e2ea` và `dev-dedupe-d3da4beb4a` đều qua test công khai rồi trượt ở `edge_order`. Câu đầu nhắc bỏ sentinel và dùng phép so sánh bằng nhau để nhận được cả list. Cả ba đề đều yêu cầu hai việc này, trong khi source dùng `set(items)`, vốn đòi phần tử có thể băm. Câu sau nhắc giữ lần xuất hiện đầu tiên rồi mới đảo nếu cần, vì `sorted(set(items))` trong source làm mất thứ tự gặp ban đầu. |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | Gate trả `REJECT` và giữ v0. V1 đạt mức tăng ròng tối thiểu với b − c = 4, nhưng có 4 bài hồi quy so với mức tối đa 2. Trong đó 1 bài protected bị hồi quy, vượt ngưỡng 0. Lượt đo có 0 lỗi nghiêm trọng và mức tăng token nằm dưới trần 20%. |
| Δpass và Δtoken: dự đoán so với đo thật | Mình dự đoán tăng 5 điểm phần trăm. V0 đạt 20/40 và v1 đạt 24/40, tức tăng 10 điểm phần trăm, cao hơn dự đoán 5 điểm. Token tăng 11,10% so với dự đoán 10%. Phần chỉ dẫn thêm đi vào mọi tác vụ, kể cả các họ ngoài dedupe. |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | Bốn bài dedupe đổi từ trượt sang đạt gồm `val-dedupe-3c9820757d`, `val-dedupe-461eceb584`, `val-dedupe-830cba7bf4` và `val-dedupe-fb3e7980ec`. Bốn bài cải thiện còn lại là `val-merge-config-ab1d9cd77f`, `val-normalize-name-9e8f1ddaab`, `val-paginate-2f5a39369a` và `val-parse-ts-8ddd7cdd5c`. Hồi quy xảy ra ở `val-merge-config-42f448b180` (`edge_none`), hai bài `val-parse-ts-10e8fa469a` và `val-parse-ts-4d8fba89f8` (`edge_tz`), cùng bài protected `val-round-money-1df8f3af68` (`edge_rounding`). Ngoài dedupe, số bài cải thiện và số bài hồi quy bằng nhau. |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | Val có 40 tác vụ tổng hợp, mỗi họ chỉ có 5 bài. CI 90% từ −5 đến +25 điểm phần trăm chứa 0, nên mức tăng quan sát được còn bất định. Kết quả mock hữu ích để kiểm quy trình. Nếu dùng val để chọn bản tốt nhất trong nhiều ứng viên, cần một tập riêng để đo lại bản được chọn. |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | **CHƯA ĐO**. Khi có số held-out của v0 và v1, mình sẽ đối chiếu cả mức tăng ròng lẫn các hồi quy protected với lượt val này. |
| Bước tiếp theo và cách kiểm chứng | Giữ v0. Ở vòng sau, mình sẽ thử chỉ dẫn dedupe có điều kiện áp dụng rõ hơn, khóa trước khi đo và kiểm thêm các trường hợp về múi giờ, `None` và làm tròn. Mình sẽ dùng một tập đánh giá độc lập để xem cải thiện ở dedupe có lặp lại và hồi quy ở các họ khác có giảm hay không. |
