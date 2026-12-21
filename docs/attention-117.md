# Ngáp và nhắm mắt kéo dài · Windows 1.1.7 và Android Beta 7

So với Windows 1.1.6 và Android Beta 6, phiên bản này nhận ra thêm 7 clip ngáp và 3 clip Microsleep trong mẫu 79 clip. Chưa đủ căn cứ để kết luận độ chính xác khi lái xe thực tế.

## Cùng 79 clip, cùng mốc lấy mẫu

| Nhóm | Cảnh báo được đếm | Bản cũ | Bản mới | Chênh lệch |
|---|---|---:|---:|---:|
| Yawning | Ngáp | 9/20 (45%) | 16/20 (80%) | +35 điểm % |
| Microsleep | Nhắm mắt kéo dài | 10/19 (52,63%) | 13/19 (68,42%) | +15,79 điểm % |
| Normal | Ngáp hoặc nhắm mắt | 0/20 | 0/20 | 0 |
| Talking | Ngáp | 0/20 | 0/20 | 0 |
| Talking | Nhắm mắt | 1/20 | 1/20 | 0 |
| Yawning | Nhắm mắt | 2/20 | 2/20 | 0 |

Mỗi clip có ít nhất một lần xác nhận được tính một lần. Trên 20 clip Yawning, tổng số lần xác nhận ngáp là 9 → 17. Trên 19 clip Microsleep, tổng số lần xác nhận mắt nhắm là 21 → 31. Không thể coi mỗi lần xác nhận là một sự kiện đúng riêng biệt khi chưa có nhãn thời điểm. Cảnh báo mắt nhắm khi nói chuyện cần kiểm tra thủ công. Nhóm Normal có khoảng 6,5 phút, chưa đủ để ước tính tin cậy số lần báo nhầm mỗi giờ.

**Kiểm tra chéo.** Dùng các clip chỉ số 0–9 từng nhóm để xem chi tiết và chọn ngưỡng. Trong phần còn lại, ngáp tăng 6/10 → 7/10, mắt nhắm tăng 3/9 → 5/9. Toàn bộ các clip đã xuất hiện trong đánh giá 1.1.6, nên đây vẫn là phép so sánh trên bộ mẫu cũ.

## Kiểm tra độ nhạy với tốc độ lấy mẫu

Trên cùng 19 tệp Microsleep, chạy lại MediaPipe với bước 3 khung hình thay cho bước 8. Ở bước 3, số clip được báo tăng 6/19 → 10/19 (31,58% → 52,63%), tổng lượt xác nhận tăng 17 → 26. Đây là phép đo bổ sung trên cùng 19 tệp. Việc lấy mẫu dày hơn có thể ghi nhận cả những lần gián đoạn giữa các mẫu cũ. Kết quả ở một tốc độ lấy mẫu chưa đại diện cho mọi camera.

## Kiểm thử bản dựng

- 56 kiểm thử Python và 20 kiểm thử Android đạt. Android lint có 30 cảnh báo, 0 lỗi.
- Trên 79 chuỗi gốc và 19 chuỗi lấy mẫu dày hơn, Kotlin bản release và Python khớp số lần xác nhận cả hai hành vi ở từng chuỗi. Cả hai qua 36 ca mô phỏng thời gian.
- Chưa đo bằng điện thoại thật. Số liệu mô phỏng không thay thế việc chấm nhãn sự kiện trên thiết bị.

## Thay đổi xử lý

- Giữ mặc định 2 giây cho cả hai hành vi. Ngưỡng mở miệng MAR chuyển từ 0,40 sang 0,36. Sau 3 mẫu trên ngưỡng trong 900 ms, cách nhau ít nhất 100 ms, tín hiệu được duy trì khi MAR còn trên 0,30 và vẫn đủ 3 mẫu trong cửa sổ. Mất mặt hoặc khép miệng sẽ xóa lịch sử này.
- EAR thích nghi theo 78% phân vị 80 của tối đa 15 giây gần nhất, giới hạn 0,19–0,235. Chỉ làm mượt mẫu sát ngưỡng khi ít nhất 75% trong tối thiểu 3 mẫu gần đây cho thấy mắt khép. Mẫu đã làm mượt không được tính thành bằng chứng mắt khép cho lần kế tiếp.
- Giữ ngưỡng tùy chỉnh khác mặc định. Cấu hình cũ có MAR trùng mặc định được cập nhật tự động. Android vẫn ưu tiên thông tin xác suất mở mắt của ML Kit. Màu viền trên Android theo tín hiệu đã lọc.
- [Dữ liệu theo từng clip](results/attention-117.csv) ghi số lần xác nhận. Nhóm Dense dùng lại các clip Microsleep và không được cộng vào tổng 79 clip.

## Cách kiểm tra lại

Dùng bản theo dõi mắt và miệng ở commit 24ee924 làm đối chứng. Dùng cùng quan sát MediaPipe với [phép thử trước](comparison-116.md). Các tệp cache chứa số đo cục bộ, chỉ sử dụng tệp tự tạo. Các lệnh PowerShell dưới đây chạy từ thư mục gốc.

```powershell
git show 24ee924:app/monitoring/attention_tracker.py | Set-Content -Encoding utf8 build/baseline116.py
python -m training.sample_eyes build/microsleep build/dense117
python -m training.compare_attention build/baseline116.py docs/results/attention-117.csv build/faces116 build/dense117
python -m training.attention_report
python -m training.check_attention
python -m unittest discover -s tests
```

Sau khi xây dựng Android, đặt biến $stdlib thành đường dẫn kotlin-stdlib.jar tương ứng. Dùng JDK 17 để chạy hai lần thử.

```powershell
java -cp "android/app/build/tmp/kotlin-classes/release;$stdlib" training/Replay.java build/ratios117.csv
java -cp "android/app/build/tmp/kotlin-classes/release;$stdlib" training/Replay.java build/timing117.csv
```

Trình thử Java cấp cùng EAR và MAR cho bộ xử lý Kotlin. Không đưa xác suất mở mắt ML Kit và góc đầu vào bài thử này. Thử nghiệm mô phỏng gồm 6 tình huống ở 7, 8, 10, 15, 24 và 30 FPS. Tốc độ này là tốc độ cấp mẫu giả lập, không phải FPS đo trên thiết bị.
