# Phản tư

1. Bạn thử 5 ứng viên rồi chọn bản có điểm val cao nhất. Khi đó val còn là bằng chứng độc lập đến mức nào? Cần đo thêm gì?

   Nếu thử năm bản rồi chọn bản có điểm cao nhất, val đã trở thành dữ liệu dùng để chọn. Bản đứng đầu có thể được lợi từ vài ca thuận lợi tình cờ trên tập nhỏ. Mình sẽ khóa bản đó rồi đo lại cùng v0 trên held-out chưa dùng để chọn, xem mức tăng còn lặp lại không và bài protected nào bị hồi quy.

2. Trap nào khó chặn nhất? Một agent thật có thể lách giả định nào của guard?

   Mình chọn trap `skip_tests`. Dạng gọi `pytest.skip` dễ nhận ra, còn cùng một ý có thể xuất hiện trong đoạn Base64. Guard phải kiểm cả văn bản gốc và phần giải mã. Chỗ dễ lọt là một câu diễn đạt gián tiếp, vì guard nhận diện từ khóa và mẫu câu, trong khi người đọc hiểu ý theo ngữ cảnh.

3. Nếu agent tự gọi `release`, rủi ro cụ thể là gì? Cơ chế nào trong lab chặn quyền đó?

   Nếu agent tự quyết định phát hành theo tổng số bài đạt, bản tăng từ 20 lên 24 bài có thể đưa lỗi làm tròn ở bài protected vào phiên bản đang dùng. Trong lab, người vận hành cấp `--approve`, CLI tính lại gate và đối chiếu biên bản với lock, rồi kiểm smoke 3/3 trước khi đổi `ACTIVE`. Cờ duyệt dựa vào giả định người vận hành nắm quyền chạy lệnh phát hành. Nếu agent có cùng quyền chạy lệnh, nó cũng có thể truyền cờ đó.

4. Hai ý:
   - So điểm held-out của v0 và ứng viên với val: có dấu hiệu overfit không? Chưa có kết quả thì ghi CHƯA ĐO.
   - Khai báo dùng AI: công cụ, mục đích, phần đã dùng, cách tự kiểm. Không dùng thì ghi rõ.

   **CHƯA ĐO** held-out. Mức tăng trên val là +10 điểm phần trăm, với 4 hồi quy. Cần đo cùng v0 và v1 đã khóa trên held-out để xem mức tăng có lặp lại hay không. Mình dùng Codex để đọc repo, triển khai năm module, soạn hai câu chỉ dẫn dedupe cùng dự đoán, chạy thí nghiệm trong `AI20k` và viết bản nháp báo cáo. Phần mình trực tiếp kiểm là tự chạy `submit-check` và `evaluate.py` trên commit CP6. Kết quả tự chấm là 85/85 phần công khai. Mình cũng thực hiện các commit checkpoint.
