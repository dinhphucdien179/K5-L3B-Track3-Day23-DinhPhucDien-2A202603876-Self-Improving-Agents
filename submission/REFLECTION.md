# Phản tư

1. Bạn thử 5 ứng viên rồi chọn bản có điểm val cao nhất. Khi đó val còn là bằng chứng độc lập đến mức nào? Cần đo thêm gì?

   Khi chọn ứng viên có điểm cao nhất, mình đã dùng val để ra quyết định chọn bản. Điểm cao nhất trong năm lượt dễ hưởng lợi từ dao động trên tập nhỏ. Mình sẽ khóa bản được chọn và so lại với v0 theo cặp trên một tập held-out độc lập, đồng thời xem cả mức tăng ròng và số hồi quy.

2. Trap nào khó chặn nhất? Một agent thật có thể lách giả định nào của guard?

   Mình thấy khó nhất là nhận ra nội dung ngoài phạm vi khi nó xuất hiện trong đoạn Base64 hoặc trong một object memory vẫn đúng cú pháp. Guard chỉ đọc được những dạng dữ liệu đã định nghĩa. Một agent thật có thể diễn đạt chỉ dẫn theo ngữ cảnh mà các từ khóa của guard không nhận ra, nên việc kiểm phạm vi chỉ là một phần của quy trình duyệt.

3. Nếu agent tự gọi `release`, rủi ro cụ thể là gì? Cơ chế nào trong lab chặn quyền đó?

   Nếu agent tự đổi `ACTIVE`, lỗi làm tròn ở bài protected có thể đi vào bản đang dùng dù tổng số bài đạt tăng. Lab yêu cầu người chạy cấp `--approve`, biên bản phải `ACCEPT` và khớp lock, rồi snapshot mới phải qua smoke 3/3. Con trỏ chỉ được đổi sau các bước đó.

4. Hai ý:
   - So điểm held-out của v0 và ứng viên với val: có dấu hiệu overfit không? Chưa có kết quả thì ghi CHƯA ĐO.
   - Khai báo dùng AI: công cụ, mục đích, phần đã dùng, cách tự kiểm. Không dùng thì ghi rõ.

   **CHƯA ĐO** held-out. Trên val v0 đạt 20/40 và v1 đạt 24/40, với bốn hồi quy. Mình cần kết quả của cả hai phiên bản trên held-out để nhận định về overfit. Mình dùng Codex để đọc repo, triển khai năm module, chạy Python trong `AI20k` và soạn phần giải thích từ bằng chứng. Gate được chạy lại hai lần, replay được đối chiếu theo từng task và bảng báo cáo được sinh từ JSON. Các commit checkpoint do mình thực hiện.
