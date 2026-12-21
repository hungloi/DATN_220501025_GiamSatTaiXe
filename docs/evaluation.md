# Đo hiệu năng và đánh giá sự kiện

Xem [kết quả kiểm chứng ở 416 px](verification.md) để đối chiếu webcam đủ sáng, video có nhãn, cảnh báo nhầm và phiên chạy liên tục.

## Windows 1.1.4

Sau khi dừng webcam, chuyển nguồn, hết video hoặc đóng ứng dụng, xem thư mục `runtime/metrics`. Mỗi phiên có khung hình tạo một báo cáo và một tệp `*-events.csv`. Các tệp này chứa thông số, loại hành vi và thời gian tương đối. Ảnh, clip và lịch sử được quản lý riêng trong thư mục dữ liệu ứng dụng.

- `width`, `height` là kích thước nguồn. `model_size` là cạnh ảnh đầu vào YOLO.
- `seconds` đo thời gian thực từ trước khi đọc khung đầu đến khi kết thúc vòng xử lý. Không tính thời gian nạp mô hình hay ghi nốt clip sau khi dừng. Video có giới hạn theo tốc độ phát gốc.
- `processed_fps` bằng tổng khung xử lý chia thời gian thực, gồm cả khung thiếu sáng. `min_1s` và `max_1s` tính trên các khoảng từ một giây, bỏ qua phần dư cuối phiên.
- `ui_fps` đếm khung giao diện nhận. `yolo_per_s` đếm kết quả YOLO trả về cho luồng xử lý. Với webcam, kết quả của một lần suy luận có thể dùng cho nhiều khung. Kiểm tra `dark_frames` trước khi kết luận về hiệu năng.
- `confirmed_s` là mốc xác nhận theo đồng hồ nguồn video hoặc thời gian từ đầu phiên webcam.

## Thử trên GTX 1650

Ba video 1920 × 1080, 25 FPS. Ứng dụng chạy Qt ngoài màn hình, dùng ONNX DirectML, YOLO 320 px, khung phân tích 960 × 540, Face Mesh, lưu minh chứng tạm và tắt gửi Telegram. Đây là phép đo đầu cuối khi phân tích tệp. Máy đồng thời đóng gói phần mềm trong một phần thời gian đo.

| Video | Khung | Thời gian xử lý (s) | FPS trung bình | FPS thấp nhất theo khoảng | Sự kiện |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 600 | 25,468 | 23,56 | 20,00 | 2 |
| 2 | 1490 | 67,032 | 22,23 | 13,37 | 4 |
| 3 | 475 | 22,250 | 21,35 | 17,73 | 1 |

Cả ba video đạt trung bình trên 15 FPS. Một khoảng đo ở video 2 thấp hơn 15 FPS. Ở 640 px, các lần đo ngắn trên cùng nguồn đạt 5,52–7,10 FPS, với tải nền khác nhau. Phiên webcam ở 640 px có 661/661 khung dưới ngưỡng sáng nên phải loại khi đánh giá nhận diện. [Phiên webcam mới ở 416 px](results/webcam-416.csv) có 1.661 khung đủ sáng. Kiểm thử tự động đã chạy 10 chu kỳ dừng và mở lại trên camera giả lập. Cần kiểm tra thêm phiên dài trên thiết bị thật.

## Chấm cảnh báo

Xem video gốc và ghi khoảng hành vi độc lập với kết quả ứng dụng. Mỗi dòng CSV gồm `kind,start_s,end_s`. Dùng mã trong `confirm_seconds` của [cấu hình](../config/monitoring.json). Đặt thời gian theo giây của video gốc, dùng dấu chấm thập phân. Các khoảng cùng loại không chồng nhau. Xác định trước tiêu chí thời lượng cho từng hành vi.

Ví dụ dữ liệu minh họa

```csv
kind,start_s,end_s
PhoneUse,2.5,5.7
Yawning,12,15
```

```cmd
python training/score_events.py session-events.csv --seconds 24 --annotations labels.csv
python training/score_events.py control-events.csv --seconds 600 --normal
```

Lệnh đầu ghép từng cảnh báo với khoảng cùng loại chứa mốc xác nhận, gồm đầu và loại trừ cuối. Cảnh báo thứ hai cùng khoảng là ghi lặp. Khoảng trống là bỏ sót. Cảnh báo ngoài khoảng là báo nhầm. Kết quả lưu cạnh tệp sự kiện, đuôi `.score.csv`. Chỉ dùng lệnh thứ hai khi đã xem và xác minh toàn đoạn đối chứng không có hành vi mục tiêu. `--seconds` là thời lượng nội dung đã quan sát, có thể khác thời gian xử lý.

Ba video thử có các dấu hiệu ngáp và quay đầu. Video 1 có những lần há miệng ngắn nhưng chỉ ghi nhận hai sự kiện quay đầu. Cần gán nhãn thời gian để xác định có vượt ngưỡng 2 giây của dấu hiệu ngáp hay không. Bảy sự kiện ghi nhận trên ba video chưa đủ để tính tỷ lệ đúng hoặc báo nhầm.

## Đánh giá mô hình trên ảnh

```cmd
python training/yolo11n/evaluate.py path/to/data.yaml --device 0 --size 640 --batch 8
python training/yolo11n/evaluate.py path/to/data.yaml --device 0 --size 320 --batch 8
```

Mỗi lần chạy tạo thư mục riêng trong `training/yolo11n/test_results`. Đọc `metrics.csv` theo từng lớp và `evaluation.json` để kiểm tra cấu hình cùng SHA-256 trọng số. F1 dòng all là trung bình F1 của các lớp. Chỉ số trên ảnh dùng trọng số PyTorch, không đo độ chính xác theo sự kiện.

### Kết quả trên tập Test

1.952 ảnh, 3.911 nhãn, 8 lớp, Ultralytics 8.4.219, GTX 1650, batch 8. SHA-256 của tệp `best.pt` trong thư mục huấn luyện và tệp trong ứng dụng trùng nhau, cùng là `16ccb57be7cfb9770b3c2b8d01116d0d94287713d4987c56cb839739739ac7a1`.

| Kích thước | Precision | Recall | F1 | mAP50 | mAP50–95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 640 px | 88,47% | 84,93% | 86,55% | 89,91% | 64,74% |
| 480 px | 89,40% | 82,34% | 85,57% | 89,52% | 64,04% |
| 416 px | 88,80% | 80,42% | 84,21% | 88,20% | 61,56% |
| 320 px | 83,15% | 78,31% | 80,25% | 83,42% | 53,77% |

[Chỉ số từng lớp](results/yolo-test.csv) · [Số đo từng phiên](results/performance.csv)

Khi giảm từ 640 xuống 320 px, Recall giảm 6,62 điểm phần trăm. Với ngưỡng tham khảo 80% cho Precision, Recall, F1 và mAP50, ba mức 416, 480 và 640 px đều đạt trên tập ảnh này. Mức 320 px chưa đạt về Recall. Mô hình YOLO và bộ xác nhận hành vi theo thời gian có cách đánh giá riêng.

Trên video 1 ở 480 px, khi chạy song song với phiên ghi demo, tốc độ trung bình là 11,70 FPS. Lần đo riêng không ghi demo đạt 14,70 FPS, thấp hơn mục tiêu 15 FPS. Cả hai lần có tác vụ đóng gói chạy nền. Các dòng 640 px là những đoạn thử một phần video.

### Thử cấu hình 416 px trên Windows

Trên video 1, ứng dụng xử lý đủ 600 khung trong 33,219 giây, trung bình 18,06 FPS. Khoảng một giây thấp nhất đạt 13,37 FPS. Đây là kết quả của một video, chưa thể suy rộng sang webcam. Để thử mức này, đóng ứng dụng, mở `%LOCALAPPDATA%\GiamSatTaiXe_TrinhHungLoi\config\monitoring.json`, đổi giá trị `image_size` thành `416` và mở lại ứng dụng. Mức này chỉ hiện trong danh sách khi đã có trong tệp cấu hình. Chọn lại 640 px trong Cài đặt để về mức mặc định.
