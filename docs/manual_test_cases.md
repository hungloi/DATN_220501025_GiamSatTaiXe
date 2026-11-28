# Ca kiểm thử thủ công — Giám sát tài xế

Thực hiện trên webcam hoặc video trong môi trường mô phỏng. Các mốc thời gian dưới đây áp dụng cho cấu hình hiện tại trong config/monitoring.json.

## Nguồn hình ảnh

TC01 — Khởi động ứng dụng
Thao tác: Mở app khi webcam đang rảnh.
Mong đợi: Webcam tự mở và khung hình cập nhật liên tục.

TC02 — Hủy chọn tệp
Thao tác: Bấm Tải video / ảnh rồi đóng hộp thoại.
Mong đợi: Nguồn đang chạy tiếp tục hiển thị.

TC03 — Nhận diện trên ảnh tĩnh
Thao tác: Tải ảnh có người đang dùng điện thoại.
Mong đợi: Hiển thị nhãn và khung nhận diện khi dự đoán đạt ngưỡng. Số sự kiện trong lịch sử giữ nguyên.

## Nhận diện và ghi sự kiện

TC04 — Dùng điện thoại trong video
Thao tác: Mở clip có hành vi dùng điện thoại kéo dài đủ ngưỡng.
Mong đợi: Mỗi lần hành vi diễn ra liên tục được ghi thành một sự kiện. Có ảnh minh chứng và có thể phát clip sau khi ghi xong.

TC05 — Camera thiếu sáng
Thao tác: Thử webcam khi vùng giữa ảnh tối, có rèm ở sát mép khung.
Mong đợi: App hiển thị trạng thái thiếu sáng và tạm ngưng xác nhận sự kiện.

TC06 — Quay đầu qua lại
Thao tác: Nhìn thẳng, quay rõ sang trái rồi quay rõ sang phải trong vòng 10 giây.
Mong đợi: Ghi một sự kiện Quay đầu qua lại khi cả hai lượt vượt ngưỡng góc. Thử lại bằng cách quay nhiều lần về cùng một bên để kiểm tra trường hợp không tạo sự kiện này.

TC07 — Quay hoặc cúi đầu kéo dài
Thao tác: Giữ đầu lệch hoặc cúi qua ngưỡng góc trong ít nhất 3 giây.
Mong đợi: Ghi sự kiện Quay hoặc cúi đầu kéo dài.

TC08 — Nhắm mắt và ngáp
Thao tác: Thử riêng từng tình huống: chớp mắt, nhắm mắt kéo dài, nói chuyện và ngáp.
Mong đợi: Viền mắt và miệng bám theo khuôn mặt. Chớp mắt ngắn không tạo sự kiện nhắm mắt kéo dài. Ngáp được ghi khi MAR vượt ngưỡng liên tục theo cấu hình. Ghi lại nếu app bỏ sót ngáp hoặc báo nhầm khi nói.

TC09 — Dấu hiệu không chú ý
Thao tác: Phát clip mà YOLO nhận diện Distracted và hướng đầu lệch đạt ngưỡng trong ít nhất 2,5 giây.
Mong đợi: Ghi Dấu hiệu không chú ý khi cả hai điều kiện cùng được duy trì.

## Cảnh báo và báo cáo

TC10 — Âm thanh
Thao tác: Tạo một sự kiện mới bằng webcam khi bật Âm thanh. Tắt Âm thanh rồi thử lại với một sự kiện mới.
Mong đợi: Lần đầu có tiếng còi. Lần sau vẫn có sự kiện trong lịch sử và không phát còi.

TC11 — Telegram
Thao tác: Cấu hình bot và chat ID, mở lại app rồi tạo một sự kiện mới bằng webcam.
Mong đợi: Telegram nhận được cảnh báo và cột trạng thái của sự kiện hiện Đã gửi.

TC12 — Xuất Excel theo bộ lọc
Thao tác: Lọc theo thời gian hoặc hành vi trong Thống kê, sau đó xuất Excel.
Mong đợi: File có ba sheet Báo cáo, Biểu đồ và Chi tiết sự kiện. Số liệu khớp bộ lọc. Dòng có ảnh minh chứng hiển thị ảnh thu nhỏ.

TC13 — Xuất kèm minh chứng
Thao tác: Chọn Kèm ảnh và clip, xuất ZIP rồi giải nén toàn bộ.
Mong đợi: Mở được ảnh gốc và clip từ liên kết trong Excel nếu sự kiện có các tệp tương ứng.

## Ghi kết quả

Với mỗi ca, ghi ngày chạy, kết quả thực tế và trạng thái Đạt hoặc Không đạt. Nếu có lỗi nhận diện, ghi thêm nguồn hình ảnh, điều kiện ánh sáng và thời điểm xảy ra để có thể chạy lại.