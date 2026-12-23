# Giám sát tài xế

Hệ thống giám sát và cảnh báo các hành vi không an toàn của tài xế
Trịnh Hưng Lợi · MSSV 220501025

[Minh chứng đối chiếu đề cương trên Windows](docs/verification.md) · [Hướng dẫn đo và chấm sự kiện](docs/evaluation.md)

Ứng dụng dùng YOLO11n để nhận diện hành vi từ camera, video và ảnh. Bản Windows dùng Python, PySide6 và MediaPipe Face Mesh. Bản Android dùng Kotlin, CameraX, ML Kit và ONNX Runtime.

## Windows 1.1.9 và Android Beta 9

Khi bắt đầu giám sát, đặt camera cố định và nhìn thẳng khoảng hai giây. Hệ thống kết hợp góc quay đầu và vị trí mũi, đếm các lần đổi bên được giữ ít nhất 0,32 giây và giữ lịch sử khi mất dấu mặt tối đa 0,30 giây. Android dùng ML Kit và dựa vào góc quay khi thiếu đường viền mặt.

[Kết quả tốt nhất từng hành vi theo F1 và phạm vi đo trên Windows](docs/best-results.md)

Trên máy phát triển Windows, chạy `TestQuayLai30.cmd` để thử 15 lượt quay và 15 lượt đối chứng hoặc `TestNgapQuay60.cmd` để thử thêm ngáp mô phỏng. Chỉ thử tại bàn. Nhấn Space để bắt đầu. Công cụ lưu số đo tại `dist`, không lưu ảnh webcam hoặc gửi Telegram.

## Tải ứng dụng cho Android 7.0 trở lên

**[Tải GiamSatTaiXe_TrinhHungLoi.apk · Android Beta 9](https://github.com/hungloi/DATN_220501025_GiamSatTaiXe/releases/download/android-v1.0.0-beta.9/GiamSatTaiXe_TrinhHungLoi.apk)** · [Hướng dẫn sử dụng](android/README.md)

Bản thử nghiệm 1.0.0 Beta 9 dùng chung một APK cho ARM và x86, cả 32-bit lẫn 64-bit. Mở tệp trên điện thoại để cài hoặc cập nhật từ Beta 1 đến 8. Thử khi xe đang đỗ.

Khi mở camera, ứng dụng ưu tiên 30 FPS nếu thiết bị hỗ trợ. **Cam** đo số khung hình camera thu được mỗi giây. **Mặt** đo số lần phân tích khuôn mặt mỗi giây, kể cả khi không tìm thấy mặt. Tốc độ thực tế còn phụ thuộc thiết bị và ánh sáng.

## Tải ứng dụng cho Windows 64 bit

**[Tải GiamSatTaiXe_TrinhHungLoi.exe](https://github.com/hungloi/DATN_220501025_GiamSatTaiXe/releases/latest/download/GiamSatTaiXe_TrinhHungLoi.exe)** · [Xem bản phát hành](https://github.com/hungloi/DATN_220501025_GiamSatTaiXe/releases/latest)

Từ 1.1.2, **FPS** đo tốc độ giao diện nhận ảnh, còn **YOLO** đo số lần nhận diện vật thể mỗi giây. Cả Windows và Android đều chạy YOLO riêng khi dùng camera, bỏ qua kết quả quá 350 ms để tránh hiển thị khung nhận diện cũ. Khi phân tích tệp, mỗi ảnh được xử lý với kết quả tương ứng.

### Dây an toàn trên Windows và Android

- **Nhìn thấy dây an toàn** khi YOLO phát hiện dây với độ tin cậy từ 50%. Camera không xác minh được chốt khóa.
- **Có dấu hiệu dây an toàn** khi vùng vai và ngực có hai cạnh chéo gần song song giống dây. Quai túi hoặc họa tiết áo cũng có thể tạo ra dấu hiệu này.
- **Dây an toàn · Chưa xác định** khi thiếu bằng chứng. Không dùng trạng thái này để kết luận tài xế vi phạm.

Với webcam và video, chương trình lấy mẫu cách nhau ít nhất 0,2 giây và cần ít nhất 4 mẫu ủng hộ trong 5 mẫu gần nhất. Khi mất tín hiệu ngắn, kết quả được giữ tối đa một giây sau lần đủ bằng chứng gần nhất. Khi thiếu sáng hoặc đổi nguồn, bộ lọc được đặt lại. Ảnh tĩnh được xét riêng từng ảnh.

Tải một tệp EXE và nhấp đúp để mở. Không cần giải nén thủ công, cài Python hoặc CUDA. Ứng dụng tự mở webcam sau màn hình chào. Lần khởi động đầu tiên có thể mất vài giây để nạp thư viện.

Từ v1.1.0, bản EXE chạy mô hình YOLO11n đã chuyển sang ONNX. Ứng dụng ưu tiên DirectML trên GPU, tự chuyển sang CPU nếu không khởi tạo được GPU hoặc gặp lỗi khi xử lý khung hình. Bản chạy từ mã nguồn vẫn dùng trọng số `best.pt` và PyTorch.

### Điều khiển và đo hiệu năng trên Windows 1.1.9

- **Dừng** giải phóng camera hoặc ngừng video sau khi lưu minh chứng. **Bắt đầu** mở lại webcam. Lịch sử được giữ nguyên.
- Nhấn **Thông số** trong khung hình để xem EAR, MAR, Yaw và Pitch khi có khuôn mặt. Độ tin cậy trên khung YOLO thuộc về dự đoán của mô hình. Hệ thống còn kiểm tra ngưỡng và thời gian duy trì trước khi tạo sự kiện.
- Trong **Cài đặt**, thử YOLO 320 hoặc 480 px để giảm tải. Với hai mức này, ứng dụng thu nhỏ khung video hoặc camera có cạnh dài trên 960 px trước khi phân tích. Lưu rồi mở lại nguồn. Mặc định vẫn là 640 px.
- Nhấn biểu tượng thư mục cạnh **Thông số** để xem hai tệp CSV của mỗi phiên đã kết thúc. [Cách đọc kết quả và chấm cảnh báo](docs/evaluation.md).

### Dữ liệu và cấu hình của bản EXE

Nhấn **Windows + R**, nhập `%LOCALAPPDATA%\GiamSatTaiXe_TrinhHungLoi` rồi nhấn Enter. Thư mục được tạo khi mở ứng dụng lần đầu.

- `config\monitoring.json` lưu thiết bị, camera và các ngưỡng. Đặt `"device": "cpu"` để dùng CPU.
- `config\telegram.env.example` là tệp mẫu. Nếu muốn bật Telegram, sao chép thành `telegram.env`, điền thông tin bot và khởi động lại.
- `runtime` chứa lịch sử, ảnh, clip và nhật ký khởi động. Chỉ chia sẻ EXE để giữ riêng dữ liệu này.

Nếu nâng cấp từ v1.0.0, chỉ cần tải EXE mới. Không cần ghép hai gói ZIP cũ. Lịch sử cũ vẫn nằm cạnh EXE cũ. Muốn chuyển lịch sử sang máy mới hoặc bản mới, đóng ứng dụng rồi sao chép toàn bộ thư mục `runtime` vào thư mục dữ liệu đích khi chưa có lịch sử tại đó. Sao lưu trước nếu đã có dữ liệu.

### Đóng gói lại cho Windows

Từ thư mục gốc của dự án, dùng Python 3.11 64 bit và chạy các lệnh sau.

```cmd
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r windows\requirements-build.txt
.venv\Scripts\python.exe windows\package_release.py
```

Lệnh cuối xuất ONNX từ `models\yolo11n\best.pt`, tạo icon từ `assets\GiamSatTaiXe.png` dùng chung với Android, đóng gói `dist\GiamSatTaiXe_TrinhHungLoi.exe` rồi chạy kiểm tra tự động.

Để kiểm tra lại mà không bật webcam, chạy `dist\GiamSatTaiXe_TrinhHungLoi.exe --self-test`. Nhật ký nằm ở `self-test.log` trong thư mục chạy lệnh.

Ảnh chào mặc định `assets\GiamSatTaiXe.png` được nhúng trong EXE. Có thể tùy chỉnh bằng cách đặt ảnh khác cùng tên trong thư mục `assets` dưới thư mục dữ liệu của bản EXE.

## Cài đặt để chạy từ mã nguồn

Dùng Python 3.11 hoặc 3.12 bản 64 bit trên Windows. Đặt trọng số tại `models/yolo11n/best.pt`. Mở CMD trong thư mục dự án và chạy từng dòng.

```cmd
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Nếu dùng Python 3.12, thay `-3.11` bằng `-3.12`.

## Chạy mã nguồn bằng GPU NVIDIA

### 1. Kiểm tra driver và cài PyTorch CUDA

Mở CMD trong thư mục dự án. Chạy `nvidia-smi` để kiểm tra driver có liệt kê GPU NVIDIA, rồi cài PyTorch và torchvision bản CUDA 11.8 vào môi trường `.venv` đã tạo ở trên. Cấu hình này đã được kiểm tra trên GeForce GTX 1650. [Hướng dẫn cài đặt của PyTorch](https://pytorch.org/get-started/previous-versions/#v271)

```cmd
nvidia-smi
.venv\Scripts\python.exe -m pip install torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cu118
```

### 2. Kiểm tra CUDA và chọn GPU

```cmd
.venv\Scripts\python.exe -c "import torch; print(torch.__version__); print(torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CUDA unavailable')"
```

Nếu lệnh in `True` và tên GPU, đặt `"device": "0"` trong `config/monitoring.json`. YOLO tự dùng GPU số 0 khi ứng dụng xử lý khung hình. MediaPipe Face Mesh vẫn chạy trên CPU và có thể in dòng `XNNPACK delegate for CPU`.

### 3. Mở ứng dụng và theo dõi GPU

```cmd
.venv\Scripts\python.exe -m app
```

Giữ ứng dụng mở và cho camera hoặc video chạy. Trong **cửa sổ CMD thứ hai**, chạy `nvidia-smi -l 1` để theo dõi. Khi YOLO đã xử lý khung hình, bảng tiến trình có thể hiển thị `python.exe` với loại `C` (compute). Nhấn `Ctrl+C` trong cửa sổ theo dõi để dừng lệnh.

## Chạy bằng CPU

Nếu máy không có GPU NVIDIA hoặc kiểm tra CUDA trả về `False`, đặt `"device": "cpu"` trong `config/monitoring.json` và chạy cùng lệnh `.venv\Scripts\python.exe -m app`.

## Sử dụng ứng dụng

**Giám sát** tự mở webcam khi khởi động. Dùng nút **Mở video hoặc ảnh** để chọn tệp và **Về camera** để quay lại. Ảnh tĩnh chỉ hiển thị kết quả nhận diện. Webcam và video có thể tạo sự kiện khi đạt ngưỡng xác nhận. Nhấn biểu tượng toàn màn hình để phóng to, nhấn Esc để thoát.

**Thống kê** hiển thị số liệu và biểu đồ theo khoảng ngày, hành vi và nguồn đang chọn. Báo cáo Excel dùng cùng bộ lọc và gồm hai trang tính **Báo cáo chi tiết** và **Biểu đồ**. Trang đầu có bộ lọc, số dòng đang hiển thị và ảnh thu nhỏ. Mã sự kiện nằm ở cột K ẩn. Biểu đồ tổng hợp toàn bộ dữ liệu đã xuất theo hành vi và theo ngày (theo giờ nếu chỉ có một ngày). Nếu xuất ZIP kèm minh chứng, giải nén cả gói trước khi bấm ảnh thu nhỏ để mở ảnh gốc hoặc chọn Mở clip trong Excel.

**Tra cứu** cho phép lọc thêm theo trạng thái Telegram. Nhấn **Tìm kiếm** để áp dụng hoặc **Đặt lại** để xem toàn bộ lịch sử. Mỗi trang hiển thị tối đa 5 sự kiện. Nhấn vào một sự kiện trên bất kỳ màn hình nào để mở ảnh, xem clip hoặc mở thư mục minh chứng. Nhấn biểu tượng phát trong cột Clip để xem video ngay.

**Cài đặt** cho phép nhập Bot Token / Chat ID Telegram, bật gửi Telegram cho video, và chỉnh các ngưỡng nhận diện (`confidence`, `iou`, `ear`, `mar`, góc đầu, thời gian xác nhận…). Cấu hình vẫn được lưu cục bộ tại `config\monitoring.json` và `config\telegram.env`.

Lịch sử nằm trong runtime/events.sqlite. Ảnh và clip nằm trong runtime/evidence/.

## Cấu hình

`config/monitoring.json` chứa lựa chọn camera, thiết bị xử lý và ngưỡng xác nhận.

assets/alert.mp3 là tệp âm báo cho sự kiện mới từ webcam. Có thể bật hoặc tắt âm báo trên màn Giám sát.

Để dùng Telegram, sao chép config/telegram.env.example thành config/telegram.env, điền TELEGRAM_BOT_TOKEN và TELEGRAM_CHAT_ID rồi mở lại ứng dụng. Khi chia sẻ mã nguồn, chỉ đưa tệp mẫu vào gói.

## Kiểm thử

    .venv\Scripts\python.exe -m unittest discover -s tests -v

Các ca kiểm thử thủ công nằm trong docs/. Notebook và kết quả huấn luyện nằm trong training/yolo11n/.

## Tham khảo

Phần nhận diện tham khảo nhánh Soham YOLO11n của AlbatrossC. Trọng số best.pt được huấn luyện lại cho đồ án.

https://github.com/AlbatrossC/Driver-Monitoring-System
