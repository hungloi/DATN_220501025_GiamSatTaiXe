# Giám sát tài xế

Hệ thống giám sát và cảnh báo các hành vi không an toàn của tài xế
Trịnh Hưng Lợi · MSSV 220501025

Ứng dụng Desktop viết bằng Python và PySide6. YOLO11n nhận diện hành vi từ webcam, video và ảnh. MediaPipe Face Mesh theo dõi mắt, miệng và hướng đầu để phát hiện nhắm mắt kéo dài, ngáp và quay đầu.

## Cài đặt

Dùng Python 3.11 hoặc 3.12 bản 64 bit trên Windows. Đặt trọng số tại `models/yolo11n/best.pt`. Mở CMD trong thư mục dự án và chạy từng dòng.

```cmd
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Nếu dùng Python 3.12, thay `-3.11` bằng `-3.12`.

### Chạy YOLO bằng GPU NVIDIA

Chạy `nvidia-smi` trong CMD để kiểm tra driver có nhận GPU. Sau khi cài các thư viện ở trên, cài PyTorch và torchvision bản CUDA 11.8. Cấu hình này đã được kiểm tra trên GeForce GTX 1650. [Hướng dẫn cài đặt của PyTorch](https://pytorch.org/get-started/previous-versions/#v271).

```cmd
.venv\Scripts\python.exe -m pip install torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cu118
.venv\Scripts\python.exe -c "import torch; print(torch.__version__); print(torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CUDA unavailable')"
```

Nếu lệnh kiểm tra in `True` và tên GPU, đặt `"device": "0"` trong `config/monitoring.json`. Ứng dụng tự dùng GPU số 0 cho YOLO khi khởi động. Nếu máy không có GPU NVIDIA hoặc lệnh trả về `False`, đặt `"device": "cpu"` để chạy bằng CPU.

## Chạy ứng dụng

    .venv\Scripts\python.exe -m app

Webcam tự mở khi khởi động. Dùng nút Tải video / ảnh để chọn tệp. Ảnh tĩnh chỉ hiển thị kết quả nhận diện. Webcam và video có thể tạo sự kiện khi đạt ngưỡng xác nhận.

Trong màn Thống kê, nhấp đúp vào một sự kiện để xem ảnh hoặc clip. Báo cáo Excel lấy dữ liệu theo bộ lọc đang chọn và gồm ba sheet: Báo cáo, Biểu đồ và Chi tiết sự kiện. Nếu xuất ZIP kèm minh chứng, giải nén cả gói trước khi mở liên kết trong Excel.

Lịch sử nằm trong runtime/events.sqlite. Ảnh và clip nằm trong runtime/evidence/.

## Cấu hình

config/monitoring.json chứa lựa chọn camera, thiết bị xử lý và ngưỡng xác nhận. Đặt device là "cpu" để chạy YOLO trên CPU hoặc "0" khi PyTorch đã nhận GPU NVIDIA.

assets/alert.mp3 là tệp âm báo cho sự kiện mới từ webcam. Có thể bật hoặc tắt âm báo trên màn Giám sát.

Để dùng Telegram, sao chép config/telegram.env.example thành config/telegram.env, điền TELEGRAM_BOT_TOKEN và TELEGRAM_CHAT_ID rồi mở lại ứng dụng. Khi chia sẻ mã nguồn, chỉ đưa tệp mẫu vào gói.

## Kiểm thử

    .venv\Scripts\python.exe -m unittest discover -s tests -v

Các ca kiểm thử thủ công nằm trong docs/. Notebook và kết quả huấn luyện nằm trong training/yolo11n/.

## Tham khảo

Phần nhận diện tham khảo nhánh Soham YOLO11n của AlbatrossC. Trọng số best.pt được huấn luyện lại cho đồ án.

https://github.com/AlbatrossC/Driver-Monitoring-System
