# So sánh cảnh báo trên Windows 1.1.5

Chạy lại cùng bốn tệp gốc, cùng mốc khung, nhãn và cấu hình YOLO 416 px trên Windows. Các tệp này cũng được dùng để phân tích lỗi và điều chỉnh thuật toán. Kết quả đo khả năng sửa các lỗi đã biết, chưa ước lượng được độ chính xác khi triển khai trên xe khác.

| Phép đo | Trước | Sau |
| --- | ---: | ---: |
| Nhắm mắt kéo dài | 1/1 | 1/1 |
| Dùng điện thoại | 1/1 | 1/1 |
| Uống nước | 0/1 | 1/1 |
| Ngáp | 2/3 | 3/3 |
| Tổng số khoảng được phát hiện | 4/6 | 6/6 |
| Bỏ sót | 2 | 0 |
| Trùng trong cùng khoảng đã gán nhãn | 0 | 0 |
| Báo nhầm trong 7 đoạn đối chứng, tổng 41,52 giây | 1 | 0 |

Đối chiếu [CSV trước](results/video-review.csv), [CSV sau](results/video-review-115.csv) và [cách chấm](verification.md). Cùng một bộ nhãn được dùng cho hai lượt. Kết quả trước điều chỉnh đã được chạy lại và khớp từng dòng. Dùng lệnh `python -m training.video_audit` với các đối số trong hướng dẫn nếu có bốn video gốc.

- Video A xác nhận lần uống ở giây 14,4841. Bộ xác nhận cho phép mất tín hiệu tối đa 0,32 giây và trừ thời gian mất khỏi thời lượng.
- Video B xác nhận ngáp ở giây 32,48, 44,20 và 52,44. Nếu miệng vẫn mở ít nhất nửa ngưỡng MAR, khoảng gián đoạn có thể dài tối đa 0,75 giây. Trong lúc có tín hiệu ngáp, bộ xác nhận bỏ qua dự đoán uống nước. Cách này có thể bỏ sót khi mô hình nhận nhầm động tác uống thành ngáp.
- Đoạn N6 trước đây báo quay đầu ở giây 3,16. Để bắt đầu tính thời gian quay đầu theo chiều ngang, góc phải vượt ngưỡng một khoảng bằng 10% ngưỡng, tối đa 3°. Ở cấu hình mặc định, bắt đầu ở 33° và duy trì từ 30°. Thay đổi này có thể giảm độ nhạy với góc sát ngưỡng.
- Cảnh báo quay đầu và quay đầu qua lại ngoài các lớp đã gán nhãn ở A và B vẫn cần xem lại. N2 đến N5 trích từ B. Không suy ra tỷ lệ báo nhầm mỗi giờ từ 41,52 giây.

## Kiểm thử bổ sung

Chạy `python -m training.check_scenarios` để đối chiếu [90 kịch bản mô phỏng](results/synthetic-timing.csv). Mỗi hành vi có một ca đủ điều kiện và một ca thiếu điều kiện ở 8, 10, 15, 24 và 30 Hz. Cả 90 ca cho đúng số sự kiện kỳ vọng. Mô phỏng bắt đầu từ tín hiệu đầu vào, không đánh giá chất lượng ảnh.

Trên 50 ảnh có nhãn Seatbelt chọn từ tập test theo thứ tự tên tệp đã sắp xếp với Python random seed 42, Windows ONNX CPU 416 px trả về thấy dây ở 44 ảnh và chưa xác định ở 6 ảnh. Mẫu chỉ có nhãn dương và tính theo ảnh, không đo báo nhầm khi người lái không đeo dây hoặc xác nhận chốt khóa.

## Giới hạn còn lại

Cần video độc lập của hành trình bình thường 15–30 phút, ít nhất 10 tình huống thật cho từng hành vi và các đoạn có người không đeo dây đã được kiểm tra nhãn. Cần đo webcam thật liên tục 30 phút. Các số đo tốc độ và độ bền trong tài liệu trước thuộc phiên cũ. Android Beta 5 dùng ML Kit và cần thử trên điện thoại thật, không áp dụng bảng kết quả Windows cho Android.
