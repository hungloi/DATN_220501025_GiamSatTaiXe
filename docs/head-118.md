# Hướng đầu • Windows 1.1.8 và Android Beta 8

Khi bắt đầu, đặt camera cố định, nhìn thẳng khoảng hai giây. Giữ tư thế tự nhiên trong lúc lấy mốc. Thử khi xe đang đỗ. Nếu camera đổi vị trí, dừng rồi mở lại nguồn. Hệ thống hỗ trợ quan sát và có thể bỏ sót hành vi hoặc cảnh báo nhầm.

## Thay đổi

- Ước lượng tư thế ban đầu từ ít nhất 7 mẫu trong khoảng 1,4–2 giây. Lọc trung vị trên cửa sổ 160 ms, kết hợp độ lệch góc và chuyển động của mũi so với khuôn mặt. Ngưỡng cấu hình mặc định là 30° và 25°. Tín hiệu kết hợp chỉ là giá trị ước lượng.
- Giữ trạng thái khi tín hiệu dao động nhẹ. Trừ gián đoạn ngắn tối đa 300 ms khi tính thời gian xác nhận 3 giây. Mất mặt lâu sẽ lấy lại mốc.
- Quay qua lại được tính theo trục camera gốc. Mỗi lần qua một bên cần duy trì ít nhất 450 ms. Bỏ qua góc cực đoan để giảm đếm sai khi ước lượng góc đổi dấu đột ngột.
- Ảnh tĩnh dùng góc gốc. Android dùng ML Kit với đường viền mặt và mũi, dùng độ lệch góc khi thiếu đường viền. Windows dùng MediaPipe và solvePnP. Kết quả đo trên máy tính không áp dụng cho APK.

## Kết quả đã đo trên Windows

Hai phiên có hướng dẫn, mỗi phiên 60 lượt hợp lệ trên cùng một người. Dương tính nếu có cảnh báo HeadTurn đến 0,6 giây sau hiệu lệnh kết thúc. Công cụ và bộ phát hiện cùng dùng mốc khuôn mặt nên phép thử có thể loại trường hợp khó.

| Phép thử | Trước | Sau |
|---|---:|---:|
| Phát hiện quay hoặc cúi kéo dài | 13/30 | 30/30 |
| Báo nhầm trên lượt đối chứng | 0/30 | 0/30 |
| F1 trong phiên | 60,47% | 100% |
| Accuracy trong phiên | 71,67% | 100% |
| Accuracy nếu chỉ tính đến tiếng kết thúc | 70% | 95% |
| Làm lại hoặc tạm dừng | 7 | 17 |

Ba lượt dương của phiên sau có báo trong khoảng chờ. Chưa có nhãn độc lập theo thời gian cho hai phiên. Các lượt này không đo khả năng phân loại bên quay.

Phát lại 60 video YawDD Normal, tổng 1.243,94 giây, ONNX 416 trên CPU, lấy một trong bốn khung hình. Có 9.335 mẫu từ 37.281 khung. Tổng số báo giảm từ 64 xuống 27 (3,09 còn 1,30 lần/phút), số clip có báo từ 47 xuống 20. Cảnh báo quay kéo dài từ 62 xuống 26, quay qua lại từ 1 xuống 0, uống nước giữ ở 1. Không có cảnh báo ngáp hoặc nhắm mắt trên nhóm này.

## Phạm vi đánh giá

1. Video tự nhiên chưa có nhãn thời gian độc lập. Số lượt báo trên phút không cho biết tỷ lệ báo sai. Để tính số báo sai trên giờ cần ghép từng cảnh báo với khoảng hành vi do người chấm độc lập đánh dấu và đếm báo ngoài khoảng trên thời lượng đã chấm.
2. Có báo ngáp trong 16/20 clip Yawning. Không suy ra F1 theo sự kiện từ tỷ lệ này hoặc từ 0 lượt quay qua lại trên nhóm Normal. Cần ghép một-một từng lần báo với từng khoảng có nhãn, xác định TP, FP và FN rồi tính 2TP/(2TP+FP+FN).
3. Fold1 đã khảo sát 36 video của 12 người, 90 giây đầu mỗi tệp, 54 phút tổng cộng. Đây là khảo sát mức tỉnh táo, không có nhãn hướng đầu theo sự kiện. Chưa có phép đo độc lập theo nhóm tài xế, ánh sáng, kính, góc đặt và khoảng cách cho bản mới.

Xem thêm [kiểm tra nhắm mắt](eyes-118.md). Công cụ tại máy phát triển chạy bằng TestHuongDau60.cmd sau khi thiết lập môi trường Python. Kết quả được ghi trong dist/HuongDauSau. Công cụ không lưu video webcam và không gửi Telegram.
