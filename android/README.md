# Giám sát tài xế trên Android

Bản thử nghiệm dùng chung cho Android 7.0 (API 24) trở lên. Tệp `GiamSatTaiXe_TrinhHungLoi.apk` có thư viện cho arm64-v8a, armeabi-v7a, x86 và x86_64. Mỗi điện thoại chỉ cần một tệp. Ứng dụng không chạy trên iPhone.

## Cài đặt và sử dụng

Beta 8 lấy mốc hướng đầu khi bắt đầu camera hoặc video. Đặt máy cố định và nhìn thẳng khoảng hai giây. Bản này cũng lọc dao động khi mắt nhắm. [Phương pháp và giới hạn](../docs/head-118.md).

Beta 7 điều chỉnh nhận diện ngáp và nhắm mắt, đồng bộ màu viền với trạng thái đã lọc. [Kết quả phát lại và giới hạn thử nghiệm](../docs/attention-117.md).

Beta 6 cập nhật ngưỡng ngáp, xử lý mắt theo từng người và lọc gián đoạn ngắn khi thấy điện thoại hay hút thuốc. [Xem số liệu và giới hạn kiểm thử](../docs/comparison-116.md).

Beta 5 dùng 4 trong 5 mẫu để ổn định chỉ báo dây an toàn trên video và camera. Ảnh tĩnh được phân tích riêng. Khi chưa thấy rõ dây, ứng dụng hiển thị “Chưa xác định”. Hai cạnh chéo ở vùng vai có thể gợi ý có dây. Camera không xác minh được khóa cài.

Beta 5 cũng lọc dao động nhỏ khi bắt đầu quay đầu, bỏ qua các đoạn ngắn mất tín hiệu khi uống nước hoặc ngáp và trừ các đoạn đó khi tính thời lượng. Khi đang nhận diện ngáp, bộ xác nhận tạm bỏ qua dự đoán uống nước.

1. Chép APK đã ký vào điện thoại và mở tệp. Nếu Android hỏi quyền cài ứng dụng từ nguồn này, chỉ cấp khi bạn đã xác nhận đúng nguồn và tệp. Có thể tắt quyền đó sau khi cài.
2. Mở **Giám sát tài xế**, cho phép dùng camera khi ứng dụng đang mở. Có thể chọn **Mở ảnh / video** nếu không có camera.
3. Thử lúc xe đang đỗ. Chọn camera bằng nút hai mũi tên. Đặt điện thoại cố định sao cho thấy rõ mặt, mắt, miệng và thân trên. Khi chuyển sang tab khác hoặc đưa ứng dụng xuống nền, camera dừng.
4. Mở **Thống kê** để xem theo ngày, **Tra cứu** để lọc theo hành vi, nguồn và ngày tháng, hoặc **Cài đặt** để cấu hình Telegram API và ngưỡng nhận diện. Trong chi tiết, dùng thanh tua để chọn ảnh cần chia sẻ. Chỉ ảnh đang xem được gửi sang ứng dụng bạn chọn.

Trong Beta 4, chạm **Thông số** ở góc trên khung hình để hiện hoặc ẩn EAR, MAR, Yaw và Pitch. Dấu gạch ngang chỉ phép đo không khả dụng. Khung YOLO có tên hành vi và độ tin cậy, kể cả khi dùng camera trước. Android dùng ML Kit và có thể dùng xác suất mở mắt để phát hiện nhắm mắt. Các chỉ số khuôn mặt có thể khác bản Windows.

## Phạm vi bản thử

- CameraX cho camera trước và sau. ML Kit Face Detection được đóng gói trong APK, dùng đường viền mắt, môi và góc đầu. YOLO11n chạy trên CPU bằng ONNX Runtime. Quyền `INTERNET` chỉ dùng khi bạn cấu hình Telegram Bot API trong mục **Cài đặt**. Ứng dụng không yêu cầu quyền vị trí hoặc micrô.
- Dùng lại mô hình và các ngưỡng thời gian mặc định trong `config/monitoring.json` của bản Windows; có thể chỉnh lại trực tiếp trong tab **Cài đặt**. Đầu vào YOLO là 480 hoặc 320 pixel tùy cấu hình và thời gian xử lý. Trên máy yếu tốc độ phân tích có thể thấp hơn tốc độ hình camera.
- Chọn khuôn mặt lớn nhất trong khung. Khi mất dấu mặt, ứng dụng bỏ qua nhận diện hành vi bằng vật thể. Ảnh tĩnh dùng để xem kết quả, không tạo cảnh báo theo thời gian.
- Mỗi sự kiện lưu ảnh và tối đa 12 khung hình rời trong khoảng 3 giây trước lúc xác nhận, có thể xem lại và tua. Dữ liệu nằm trong bộ nhớ riêng của ứng dụng. Xóa sự kiện hoặc gỡ ứng dụng sẽ xóa minh chứng tương ứng. Chưa đồng bộ với bản Windows và chưa xuất Excel; gửi Telegram hoạt động khi bạn đã điền Bot Token và Chat ID trong mục **Cài đặt**.
- Đây là bản thử cho đồ án. Cảnh báo có thể sai hoặc bị bỏ sót khi thiếu sáng, mặt bị che, góc đặt không phù hợp hoặc thiết bị xử lý chậm. Không dùng làm căn cứ duy nhất để đánh giá an toàn.

## Biên dịch

Dùng JDK 17, Android SDK Platform 36, Build Tools 35.0.0 và Python với các thư viện ở `windows/requirements-build.txt`. Chạy từ thư mục gốc của dự án, đặt `JAVA_HOME` và `ANDROID_HOME` theo máy của bạn.

```powershell
.venv\Scripts\python.exe windows\package_release.py --export-only
Set-Location android
.\gradlew.bat :app:testDebugUnitTest :app:lintDebug :app:assembleDebug
.\gradlew.bat :app:assembleRelease
```

Gradle lấy trọng số từ `build/onnx/best.onnx` và đọc đúng ba tài nguyên dùng chung là ảnh chào, tệp âm báo và cấu hình giám sát. Các tệp lịch sử, thông tin Telegram và khóa ký không thuộc APK. Kiểm thử thiết bị bằng `gradlew.bat :app:connectedDebugAndroidTest` khi đã kết nối máy ảo riêng cho kiểm thử.

## Ký bản APK để chia sẻ trên Windows

Thêm `bin` của JDK và thư mục Build Tools vào PATH. Chạy `.\sign-release.ps1` trong thư mục `android` sau bước `assembleRelease`. Kết quả nằm ở `dist/GiamSatTaiXe_TrinhHungLoi.apk` tại thư mục gốc.

Lần đầu, lệnh tạo khóa ký riêng trong `android/.signing/`. Các lần sau dùng lại khóa này. Mật khẩu được bảo vệ bằng Windows DPAPI của tài khoản tạo khóa. Giữ khóa và mật khẩu ở nơi riêng, sao lưu để tiếp tục ký bản cập nhật trước khi cài lại Windows hay chuyển máy. Không đưa thư mục này vào Git hoặc gửi kèm APK. Bản debug dùng chữ ký khác, nên dùng máy ảo riêng cho debug để tránh phải gỡ bản đang có dữ liệu.
