# So sánh Windows 1.1.6 và Android Beta 6 với cấu hình 1.1.5 và Beta 5

## Đọc kết quả

Các phép đo dùng cùng đầu vào cho hai cấu hình. Hai ứng dụng dùng chung trọng số YOLO11n. Bản cập nhật thay đổi ngưỡng và bộ xác nhận theo thời gian. Điểm F1 theo ảnh bên dưới đo sự hiện diện của hành vi, khác với F1 theo hộp và mAP trong [bảng YOLO gốc](results/test-416.csv).

### Ngáp và nhắm mắt

| Nhóm clip | Số clip | Có ngáp trước → sau | Có nhắm mắt kéo dài trước → sau |
|---|---:|---:|---:|
| Yawning | 20 | 3 → 9 | 0 → 2 |
| Microsleep | 19 | 0 → 0 | 4 → 10 |
| Normal | 20 | 0 → 0 | 0 → 0 |
| Talking | 20 | 0 → 0 | 0 → 1 |

[Chi tiết theo clip](results/faces-116.csv) ghi số lần xác nhận. Bảng trên đếm clip có ít nhất một lần xác nhận. Nhãn ở cấp clip không xác định thời điểm nhắm mắt. Cần xem lại cảnh báo trong một clip nói chuyện và hai clip ngáp. Còn 11 clip ngáp và 9 clip Microsleep chưa có cảnh báo tương ứng.

- Phát lại các quan sát MediaPipe trên Windows. YawDD lấy cách 4 khung hình. Trộn tên tệp đã sắp xếp theo từng nhóm với seed 42, bỏ 60 clip Normal và 20 clip mỗi nhóm Talking, Yawning đã dùng trước đó. Lấy tiếp 20 clip mỗi nhóm. Microsleep lấy cách 8 khung hình trên 19 clip đã khảo sát trước, chỉ coi là đánh giá thăm dò.
- So sánh MAR 0,55 với 0,40 và EAR cố định 0,19 với ngưỡng thích nghi. Với mặc định EAR, sau 10 mẫu, dùng 74% phân vị 80 của tối đa 15 giây gần nhất, giới hạn 0,19–0,235. Lọc dao động sát ngưỡng theo tỷ lệ mẫu mắt khép trong 1,5 giây. Mất mặt sẽ xóa lịch sử. Giữ thời gian xác nhận mặc định 2 giây.
- Android dùng ML Kit và xét thêm xác suất mở mắt. Các số đo MediaPipe chỉ áp dụng cho phép thử trên máy tính. Chưa có số đo camera Android hoặc số lần báo nhầm mỗi giờ ở phiên bản này.

Kiểm tra chéo bằng `training/Replay.java` với các lớp Kotlin đã biên dịch của bản release và `build/ratios.csv` do `training.compare_faces` tạo. Trên cùng EAR, MAR và mốc thời gian, số lần xác nhận của hai hành vi khớp với Python ở 79/79 clip. Trình thử đặt góc đầu bằng 0 và không có xác suất mở mắt ML Kit. Kết quả này chỉ kiểm tra logic sau trích xuất đặc trưng.

### Điện thoại và hút thuốc

Chọn ngưỡng trên 2.053 ảnh valid của [Driver Monitoring System v1](https://universe.roboflow.com/dataset-b2ns9/driver-monitoring-system-v0mei-mpvgx/dataset/1) (CC BY 4.0), sau đó đo trên 1.952 ảnh test. Mỗi ảnh được tính một lần cho từng lớp. Có nhãn và dự đoán cùng lớp là TP, chỉ có dự đoán là FP, chỉ có nhãn là FN. Không yêu cầu khớp vị trí hộp. Các ảnh có thể cùng người hoặc cùng video. Không suy rộng sang người lái hoàn toàn mới.

| PyTorch 416 trên test | Ngưỡng | TP | FP | FN | F1 theo ảnh |
|---|---:|---:|---:|---:|---:|
| Điện thoại trước | 0,50 | 325 | 0 | 47 | 93,26% |
| Điện thoại sau | 0,30 | 341 | 6 | 31 | 94,85% |
| Hút thuốc trước | 0,45 | 410 | 1 | 127 | 86,50% |
| Hút thuốc sau | 0,30 | 463 | 2 | 74 | 92,42% |

| ONNX trên test | F1 điện thoại | FP điện thoại | F1 hút thuốc | FP hút thuốc |
|---|---:|---:|---:|---:|
| 416 | 93,26% → 95,00% | 0 → 6 | 86,26% → 92,20% | 1 → 2 |
| 320 | 91,25% → 93,80% | 1 → 5 | 75,32% → 84,38% | 1 → 7 |
| 480 | 93,12% → 95,97% | 1 → 2 | 88,03% → 93,82% | 1 → 4 |

[Toàn bộ kết quả theo kích thước và mô hình](results/actions-116.csv). ONNX dùng tiền xử lý Windows trên CPU ở các kích thước 416, 320, 480. Hai kích thước sau mô phỏng đầu vào Android. Kết quả trên điện thoại có thể khác do cách nội suy ảnh, bộ lọc mặt và tốc độ máy.

Cả hai ứng dụng cho phép mất tín hiệu điện thoại hoặc hút thuốc tối đa 250 ms và trừ thời gian thiếu khỏi thời gian xác nhận 1,5 giây. Các bài kiểm thử thời gian dùng tín hiệu giả lập. Chưa có đủ video mới gắn mốc thời gian để kết luận về tỷ lệ cảnh báo đúng theo sự kiện.

Một thử nghiệm huấn luyện bộ phân loại phụ trên đặc trưng YOLO11n cố định từ 3MDAD Day (S21–40 huấn luyện, S41–44 kiểm tra) có nhiều dự đoán nhầm. Ở ngưỡng 0,5 có 81 FP điện thoại và 40 FP hút thuốc trên 904 khung hình mang nhãn theo chuỗi. Đã loại bộ phân loại này khỏi cả hai bản. Không có kết quả mới trên S45–50. Các kết quả theo ảnh ở trên không chứng minh đã khắc phục trường hợp điện thoại ở góc quay 3MDAD.

### Cách chạy lại

Chạy từ thư mục gốc với dữ liệu cục bộ. Thay các đường dẫn trong dấu ngoặc nhọn. Chỉ dùng tệp cache do chính bạn tạo. Không đưa ảnh người tham gia vào Git.

```text
python -m training.cache_faces <YawDD> <Microsleep> build/faces116
python -m training.compare_faces build/faces116 docs/results/faces-116.csv
python -m training.action_scores <driver_dataset> models/yolo11n/best.pt build/base116
python windows/package_release.py --export-only
python -m training.portable_scores <driver_dataset> 416 320 480
python -m training.report_actions
python -m unittest discover -s tests
```

Sau khi biên dịch Android, chạy thêm lệnh dưới với đường dẫn Kotlin stdlib trên máy. Trên Linux hoặc macOS thay dấu phân cách classpath bằng dấu hai chấm.

```text
java -cp "android/app/build/tmp/kotlin-classes/release;<kotlin-stdlib.jar>" training/Replay.java build/ratios.csv
```

Khi nâng cấp, cấu hình cũ trùng giá trị mặc định sẽ chuyển sang ngưỡng mới. Các ngưỡng tùy chỉnh khác được giữ lại. Chỉ thử khi xe đang đỗ.
