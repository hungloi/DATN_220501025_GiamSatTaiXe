# Kết quả tốt nhất theo F1 • Windows

Chọn một hàng nguyên vẹn có F1 cao nhất trong từng nhóm. Đây là kết quả chọn lọc sau thử nghiệm.
Webcam có hướng dẫn trên một người. Tính theo lượt hợp lệ, nhận cảnh báo đến 0,6 giây sau hiệu lệnh.
Nhắm mắt chỉ xét phiên 2. Quay qua lại chọn trong 3 phiên trực tiếp. Loại phép phát lại.
Ngáp và quay qua lại tách theo hành vi. Mỗi phép thử có một nửa số lượt đối chứng.
ONNX chấm sự hiện diện trong 1.952 ảnh test. YOLO chấm theo hộp trên cùng tập test.
Mỗi dòng có thể khác cấu hình. Dòng all lấy từ một lần đo chung, không lấy trung bình các dòng tốt nhất.
Kết quả thuộc nhiều phiên bản Windows. Chưa đo trên Android hoặc xác nhận trên tập độc lập mới.

## Webcam

| Hành vi | Phiên | Lượt | TP | FP | FN | TN | Precision | Recall | F1 | Accuracy | Báo nhầm | Bỏ sót |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Nhắm mắt kéo dài | 20261222-080603-273899 | 60 | 25 | 1 | 5 | 29 | 96,15% | 83,33% | 89,29% | 90,00% | 3,33% | 16,67% |
| Ngáp mô phỏng | 20261222-195122-455900 | 30 | 15 | 1 | 0 | 14 | 93,75% | 100,00% | 96,77% | 96,67% | 6,67% | 0,00% |
| Quay hoặc cúi đầu kéo dài | 20261222-085558-111428 | 60 | 30 | 0 | 0 | 30 | 100,00% | 100,00% | 100,00% | 100,00% | 0,00% | 0,00% |
| Quay đầu qua lại | 20261222-220610-044329 | 30 | 14 | 0 | 1 | 15 | 100,00% | 93,33% | 96,55% | 96,67% | 0,00% | 6,67% |

## ONNX theo ảnh

| Hành vi | px | Ngưỡng | Ảnh | TP | FP | FN | precision | recall | F1 |
|---|---|---|---|---|---|---|---|---|---|
| PhoneUse | 480 | 0.3 | 1952 | 345 | 2 | 27 | 99,42% | 92,74% | 95,97% |
| Smoking | 480 | 0.3 | 1952 | 478 | 4 | 59 | 99,17% | 89,01% | 93,82% |

## YOLO theo hộp

| Lớp | px | precision | recall | F1 | mAP50 | mAP50-95 |
|---|---|---|---|---|---|---|
| all | 640 | 88,47% | 84,93% | 86,55% | 89,91% | 64,74% |
| Distracted | 640 | 93,27% | 94,01% | 93,64% | 97,01% | 82,15% |
| Drinking | 640 | 80,35% | 78,63% | 79,48% | 84,56% | 55,63% |
| Drowsy | 480 | 77,39% | 78,87% | 78,13% | 82,81% | 61,04% |
| Eating | 640 | 90,48% | 92,75% | 91,60% | 92,12% | 67,36% |
| PhoneUse | 480 | 94,29% | 85,59% | 89,73% | 91,99% | 65,36% |
| SafeDriving | 640 | 92,08% | 93,99% | 93,02% | 96,83% | 76,07% |
| Seatbelt | 416 | 92,89% | 76,37% | 83,82% | 83,46% | 55,70% |
| Smoking | 640 | 89,91% | 78,70% | 83,93% | 88,64% | 49,63% |
