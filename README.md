# Giám sát tài xế

Hệ thống giám sát và cảnh báo các hành vi không an toàn của tài xế
Trịnh Hưng Lợi · MSSV 220501025

Ứng dụng Desktop viết bằng Python và PySide6. YOLO11n nhận diện hành vi từ webcam, video và ảnh. MediaPipe Face Mesh theo dõi mắt, miệng và hướng đầu để phát hiện nhắm mắt kéo dài, ngáp và quay đầu.

## Mở bản Windows đã đóng gói

1. Tải cả hai tệp `GiamSatTaiXe_TrinhHungLoi-Windows-1.zip` và `GiamSatTaiXe_TrinhHungLoi-Windows-2.zip` trong [GitHub Releases](https://github.com/hungloi/DATN_220501025_GiamSatTaiXe/releases/latest).
2. Giải nén lần lượt hai tệp vào **cùng một thư mục đích**, ví dụ `D:\UngDung`. Khi Windows hỏi, chọn gộp thư mục. Cả hai gói đều cần thiết, kể cả khi dùng CPU.
3. Mở `D:\UngDung\GiamSatTaiXe_TrinhHungLoi` và nhấp đúp `GiamSatTaiXe_TrinhHungLoi.exe`. Ứng dụng tự mở webcam và không cần cài Python.

Khi chuyển máy, chép nguyên thư mục gồm cả `_internal` và `config` vào vị trí có quyền ghi.

Bản EXE dùng `config\monitoring.json` và lưu lịch sử trong `runtime` cạnh file EXE. Nếu GPU số 0 được chọn nhưng CUDA không khả dụng, bản này chuyển sang CPU. Telegram chỉ gửi khi có thông tin bot trong môi trường hoặc trong `config\telegram.env` của bản EXE.

Khi chia sẻ, bỏ thư mục `runtime` và tệp `config\telegram.env` để giữ riêng ảnh, video, lịch sử và thông tin bot.

Để đóng gói lại trên Windows sau khi cài các thư viện ở phần dưới, chạy các lệnh sau từ thư mục dự án. Chọn thư mục đầu ra mới nếu đã có bản chứa dữ liệu cần giữ.

```cmd
.venv\Scripts\python.exe -m pip install pyinstaller==6.22.3
.venv\Scripts\python.exe -m PyInstaller GiamSatTaiXe_TrinhHungLoi.spec
```

Bản chạy nằm trong `dist\GiamSatTaiXe_TrinhHungLoi`. Để tạo hai gói ZIP từ bản PyTorch CUDA 11.8 ở dưới, chạy `.venv\Scripts\python.exe windows\package_release.py`.

Tham số `--self-test` kiểm tra mô hình, Face Mesh, giao diện và cơ sở dữ liệu tạm mà không bật webcam. Xem kết quả trong `runtime\self-test.log` cạnh file EXE.

## Cài đặt

Dùng Python 3.11 hoặc 3.12 bản 64 bit trên Windows. Đặt trọng số tại `models/yolo11n/best.pt`. Mở CMD trong thư mục dự án và chạy từng dòng.

```cmd
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Nếu dùng Python 3.12, thay `-3.11` bằng `-3.12`.

## Chạy ứng dụng bằng GPU NVIDIA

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

**Thống kê** hiển thị số liệu và biểu đồ theo khoảng ngày, hành vi và nguồn đang chọn. Báo cáo Excel dùng cùng bộ lọc và gồm ba trang tính Báo cáo, Biểu đồ và Chi tiết sự kiện. Nếu xuất ZIP kèm minh chứng, giải nén cả gói trước khi mở liên kết trong Excel.

**Tra cứu** cho phép lọc thêm theo trạng thái Telegram. Nhấn **Tìm kiếm** để áp dụng hoặc **Đặt lại** để xem toàn bộ lịch sử. Mỗi trang hiển thị tối đa 5 sự kiện. Nhấn vào một sự kiện trên bất kỳ màn hình nào để mở ảnh, xem clip hoặc mở thư mục minh chứng. Nhấn biểu tượng phát trong cột Clip để xem video ngay.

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
