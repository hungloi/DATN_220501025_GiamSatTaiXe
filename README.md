# Giám sát tài xế

Hệ thống giám sát và cảnh báo các hành vi không an toàn của tài xế
Trịnh Hưng Lợi · MSSV 220501025

Ứng dụng Desktop viết bằng Python và PySide6. YOLO11n nhận diện hành vi từ webcam, video và ảnh. MediaPipe Face Mesh theo dõi mắt, miệng và hướng đầu để phát hiện nhắm mắt kéo dài, ngáp và quay đầu.

## Cài đặt

Dùng Python 3.11 hoặc 3.12 bản 64 bit trên Windows. Đặt trọng số tại models/yolo11n/best.pt. Mở CMD trong thư mục dự án và chạy:

    py -3.11 -m venv .venv && .venv\Scripts\python.exe -m pip install -r requirements.txt

Nếu dùng Python 3.12, thay -3.11 bằng -3.12.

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