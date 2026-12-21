# Đối chiếu minh chứng đề cương

**Trịnh Hưng Lợi · 220501025 · Windows · GTX 1650**

Xem [bảng so sánh trước và sau điều chỉnh](comparison.md) cho Windows 1.1.5. Các số đo webcam, tốc độ, độ bền và bảng chấm ban đầu bên dưới được thu trước khi chỉnh bộ xác nhận. Bản mới giữ nguyên trọng số YOLO11n.

Chọn đầu vào YOLO 416 px để đối chiếu chất lượng trên ảnh và tốc độ trên máy thử. Mặc định Windows vẫn là 640 px. Các số đo dưới đây không đại diện cho Android.

## Đối chiếu 25 mục

| Mục | Nội dung | Minh chứng và giới hạn |
| --- | --- | --- |
| 1 | Tên đề tài | Hệ thống giám sát và cảnh báo các hành vi không an toàn của tài xế. Tên ứng dụng rút gọn là Giám sát tài xế. |
| 2–6 | YOLO11n, điện thoại, hút thuốc, ăn và uống | [Kết quả từng lớp](results/test-416.csv) và [kiểm thử trên ảnh giữ nguyên](results/held-images.csv). Chưa có video gán nhãn cho hút thuốc và ăn. |
| 7–10 | Face Mesh, nhắm mắt, ngáp và hướng đầu | Xem `app/monitoring/face_analysis.py` và [video đã chấm](results/video-review.csv). Chưa đo sai số góc yaw, pitch với thiết bị chuẩn. |
| 11–13 | Webcam, video, Python và PySide6 | Hai phiên đo riêng với giao diện Qt chạy ngoài màn hình. |
| 14 | Bắt đầu và dừng | Nút đổi theo trạng thái trong `app/ui/monitoring_page.py`. Kiểm thử chuyển trạng thái trong `tests/test_ui.py` và giải phóng nguồn trong `tests/test_sessions.py`. |
| 15–17 | SQLite, ảnh, tra cứu | Phiên chạy lặp kiểm tra tệp ghi ra. Kiểm thử giao diện có lọc, phân trang và mở chi tiết. |
| 18 | Telegram | Có tích hợp trong ứng dụng. Các phép đo này tắt gửi tin, cần dùng minh chứng gửi thành công riêng. |
| 19 | Hạn chế lặp | Có bộ xác nhận theo thời gian. Trong 6 khoảng đã gán nhãn, không phát hiện cảnh báo trùng cùng loại trong một khoảng. |
| 20–21 | Precision, Recall, mAP, F1 | Đã đo lại trên tập test và đối chiếu 8 lớp với bảng tổng hợp. |
| 22 | Mốc 15 FPS | Hai phiên 416 px vượt 15 FPS trung bình. Một số khoảng thấp hơn 15 FPS. |
| 23 | Báo nhầm | Có kết quả thăm dò trên 7 đoạn ngắn. Cần thêm hành trình bình thường liên tục. |
| 24 | Độ ổn định | Kiểm tra luồng webcam bằng nguồn phát lặp. Cần thử dài với camera thật để đánh giá phần cứng. |
| 25 | Khung, tên và độ tin cậy | Bộ minh chứng cục bộ có 16 ảnh giao diện, mỗi hành vi YOLO chính có 4 ảnh. `AnhGiaoDien/source.csv` ghi ảnh nguồn và độ tin cậy. Các ảnh được chọn từ trường hợp phát hiện đúng để minh họa. |

## Chất lượng mô hình trên tập test

YOLO11n PyTorch, Ultralytics 8.4.219, batch 8, 1.952 ảnh và 3.911 nhãn. [Thông số và mã SHA-256 của trọng số](results/test-416.json) cho phép xác định đúng lượt đánh giá.

| Precision | Recall | F1 trung bình theo lớp | mAP50 | mAP50–95 |
| ---: | ---: | ---: | ---: | ---: |
| 88,80% | 80,42% | 84,21% | 88,20% | 61,56% |

Ngưỡng trên đường F1 do Ultralytics chọn là 0,4424. F1 tổng bằng trung bình F1 từng lớp. Ứng dụng dùng ngưỡng độ tin cậy và thời gian xác nhận riêng. Trong bốn hành vi chính, hút thuốc có Recall thấp nhất, 69,37%.

Giữ riêng các lượt đo. Notebook Colab trên Tesla T4 ghi mAP50 90,40%. [Lượt 640 px trên GTX 1650](results/yolo-test.csv) đạt 89,91%. Chưa xác minh được con số 91,35% trên RTX 3050 từ các tệp kết quả của lượt này. Khi trích dẫn nên lấy đủ bộ chỉ số từ một dòng và ghi rõ kích thước đầu vào.

## Thông lượng ứng dụng

Windows chạy ONNX DirectML, Face Mesh và Qt. Tốc độ xử lý tính từ lúc bắt đầu đọc nguồn đến khi kết thúc vòng xử lý, không tính nạp mô hình. FPS giao diện đếm khung Qt nhận. Cột YOLO/s đếm kết quả suy luận mới.

| Nguồn | Giây xử lý | Khung | FPS xử lý | FPS giao diện | FPS thấp nhất theo khoảng 1 giây | YOLO/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Webcam 640 × 480](results/webcam-416.csv) | 60,531 | 1.661 | 27,44 | 27,44 | 10,00 | 13,91 |
| [Video 1 Full HD 25 FPS](results/performance.csv) | 33,219 | 600 | 18,06 | 18,03 | 13,37 | 18,06 |

Cả hai phiên đều có 0 khung dưới ngưỡng sáng. Webcam dùng lại kết quả YOLO giữa các khung. Phiên webcam chạy đồng thời với phép thử độ bền, tắt ghi ảnh, clip và Telegram. Hai sự kiện webcam chưa được gán nhãn nên loại khỏi đánh giá độ chính xác. Phiên webcam cũ ở 640 px có toàn bộ 661 khung thiếu sáng. Chưa có căn cứ cho mức 30 FPS ổn định hoặc tối thiểu 15 lần suy luận YOLO mỗi giây trên webcam.

## Đúng, bỏ sót, trùng và báo nhầm

[Bảng chấm video](results/video-review.csv) dùng thời gian của nội dung gốc. Chỉ số khung bắt đầu từ 0, tính đầu và loại trừ cuối. Mốc xác nhận đầu tiên cùng loại trong khoảng là một lần đúng. Mốc tiếp theo cùng loại trong khoảng là trùng. Khoảng thiếu xác nhận là bỏ sót. Mốc ngoài các khoảng của loại đang chấm là báo nhầm.

| Video | Hành vi | Khoảng khung | Xác nhận ở giây | Đúng / kỳ vọng |
| --- | --- | --- | --- | ---: |
| A | Nhắm mắt | 140–212 | 6,5595 | 1/1 |
| A | Uống nước | 375–438 | Bỏ sót | 0/1 |
| A | Điện thoại | 686–919 | 29,8006 | 1/1 |
| B | Ngáp | 756–843, 1035–1126, 1254–1340 | 32,48 và 52,44 | 2/3 |

Tổng cộng 4/6 tình huống được xác nhận (66,67%), bỏ sót một lần uống và lần ngáp thứ hai. Mẫu nhỏ, một lượt gán nhãn thủ công, có biết trước một số kết quả. A dài 30,5997 giây, B dài 59,6 giây. Ba dòng A dùng chung một video. Cột `unscored` liệt kê theo video các cảnh báo ngoài nhóm đã chấm, gồm cả một cảnh báo uống nước ở B cần xem lại. Không cộng lặp các dòng A hoặc coi mọi cảnh báo ngoài nhóm là đúng.

**Đối chứng** gồm 7 đoạn không gán hành vi mục tiêu, tổng 41,52 giây. Chạy lại từng đoạn với trạng thái mới. Có 1 cảnh báo nhầm theo nhãn hiện tại, loại HeadTurn ở giây 3,16 của N6 (khung 84–168, tương ứng khoảng giây 6,52 trong video gốc). N2–N5 trích từ B. Không cộng các đoạn này vào thời lượng A và B hoặc ngoại suy số lần báo nhầm mỗi giờ.

**Kiểm tra riêng trên ảnh tĩnh** dùng 20 ảnh mỗi nhóm, chọn theo thứ tự SHA-256 tên tệp. Lặp cùng kết quả nhận diện 30 lần ở 10 Hz qua bộ xác nhận, khởi tạo lại sau từng ảnh. Xác nhận đúng 13/20 ảnh uống, 14/20 ảnh ăn, 14/20 ảnh điện thoại, 12/20 ảnh hút thuốc. Tổng 53/80, bỏ sót 27, trong đó 2 ảnh báo nhầm sang lớp khác. Không có cảnh báo thuộc bốn hành vi này trên 20 ảnh SafeDriving. Phép thử này không đánh giá chuyển động hay Face Mesh.

## Độ ổn định trong 30 phút

Nguồn Full HD 600 khung ở 25 FPS phát lặp qua luồng webcam. Vì vậy, [báo cáo phiên](results/soak-session.csv) ghi nguồn Camera. Chạy Qt ngoài màn hình, DirectML 416 px, Face Mesh, SQLite và ghi ảnh, clip tạm. Tắt âm báo và Telegram. Trong một phần phiên có chạy đồng thời các phép đo khác.

| Thời gian | Khung xử lý | Khung giao diện | FPS xử lý | FPS giao diện | YOLO/s | Khoảng 1 giây thấp nhất |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1.800,031 giây | 39.740 | 39.648 | 22,08 | 22,03 | 20,01 | 7,11 FPS |

[Nhật ký 30 giây một lần](results/soak.csv) ghi 66 lần quay về đầu video, không có khung thiếu sáng. Bộ nhớ RSS ở đầu, cao nhất trong các mẫu và cuối lần lượt là 318,5, 479,3 và 328,8 MiB. Phiên hoàn tất không dừng bất thường. [135 mốc xác nhận](results/soak-events.csv) khớp với [135 bản ghi, 135 ảnh và 135 clip](results/soak-completion.txt). Chỉ kiểm tra sự tồn tại của tệp trước khi xóa dữ liệu tạm. Các sự kiện trên video lặp không phải 135 tình huống độc lập.

## Tái lập trên Windows

Dùng Python 3.11 trong môi trường đã cài `windows/requirements-build.txt` và `psutil`. Từ thư mục gốc, chuẩn bị `data.yaml` trỏ đúng tập test và dùng thư mục đầu ra mới cho từng lần chạy.

```powershell
python training/yolo11n/evaluate.py build/validation/data.yaml --size 416 --batch 8 --device 0
python windows/package_release.py --export-only
python -m training.action_probe build/validation/test build/probe-new.csv
python -m training.video_audit build/review-new A.mp4 N1.mp4 B.mp4 N6.mp4
python -m training.soak N1.mp4 build/replay-new --seconds 1800
python -m unittest discover -s tests
```

Đổi tên minh họa A, N1, B, N6 thành đường dẫn bốn tệp gốc tương ứng. Chương trình đối chiếu SHA-256 với CSV trước khi áp dụng các mốc khung cố định. Mã SHA-256 của ONNX dùng để đo là `1d4c14bea3473814c81ba76dfad6f385a58f581f606940984961f5ce1f482fab`. Để đo webcam khi đã sẵn sàng, chạy riêng `python -m training.soak --webcam build/camera-new --seconds 60`. Lệnh này mở camera 0, tắt ghi hình và gửi Telegram, chỉ lưu số đo.
