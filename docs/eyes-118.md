# Nhắm mắt kéo dài · Windows 1.1.8 và Android Beta 8

So sánh với Windows 1.1.7 và Android Beta 7. Bộ lọc mới cho phép số đo EAR dao động nhẹ sau khi có tín hiệu nhắm mắt. Thời gian xác nhận mặc định vẫn là 2 giây.

## Kết quả theo clip

| Nhóm | Trước | Sau | Số lần cảnh báo mắt trước → sau |
|---|---:|---:|---:|
| Microsleep, bước 8 | 13/19 (68,42%) | 14/19 (73,68%) | 31 → 33 |
| Microsleep, bước 5 | 10/19 (52,63%) | 10/19 (52,63%) | 27 → 32 |
| Microsleep, bước 3 | 10/19 (52,63%) | 12/19 (63,16%) | 26 → 30 |
| Normal | 0/20 | 0/20 | 0 → 0 |
| Talking | 1/20 | 1/20 | 1 → 1 |
| Yawning | 2/20 | 2/20 | 2 → 2 |

Bước N nghĩa là lấy một mẫu mỗi N khung hình. Các lượt Microsleep dùng lại cùng 19 tệp. Có 79 clip riêng biệt khi tính cả 60 clip đối chiếu. Ngáp vẫn được xác nhận ở 16/20 clip Yawning. Xem [số lần xác nhận theo từng clip](results/eyes-118.csv).

Khi lấy lại một phần số đo từ lượt bước 3 theo 5 cách khác nhau, số clip có cảnh báo mắt tăng ở 4 cách và giữ nguyên ở 1 cách. Không mất clip dương tính cũ trong 5 phép thử này. Các nhóm Normal, Talking và Yawning không tăng cảnh báo mắt so với bản cũ ở cùng cách lấy mẫu. [Bảng kiểm tra độ nhạy theo cách lấy mẫu](results/sampling-118.csv) ghi khoảng cách và vị trí bắt đầu trong chuỗi số đo, không phải chỉ số khung hình gốc.

## Ý nghĩa và giới hạn

Số clip có ít nhất một lần báo mắt nhắm tăng nhẹ ở bước 3 và 8. Chạy lại MediaPipe ở bước 5 sau khi chọn ngưỡng cho thấy số clip có cảnh báo không đổi dù có thêm 5 lần xác nhận. Các clip đã dùng khi chỉnh bộ lọc. Chưa có nhãn xác định thời điểm và độ dài của từng lần nhắm mắt. Không thể kết luận cảnh báo tăng thêm là đúng hay trùng chỉ từ nhãn clip. Nhóm Normal dài khoảng 6,5 phút. Một clip Talking và hai clip Yawning có cảnh báo mắt nhắm cần được xem lại. Không dùng các tỷ lệ này làm độ chính xác tổng thể hoặc tỷ lệ báo nhầm mỗi giờ.

## Cách xử lý

- Với EAR mặc định, sau ít nhất 300 ms tín hiệu liên tiếp, cho phép dao động nhỏ trong tối đa 360 ms kể từ lần đo dưới ngưỡng gần nhất. Khoảng nới thêm bị giới hạn bởi 15% ngưỡng đang dùng, mức tăng tuyệt đối 0,035 và trần EAR 0,25. Mẫu được giữ không tự làm mới thời hạn.
- Không áp dụng phần nới thêm khi miệng vừa mở rộng trong một giây gần đây. Giữ cơ chế làm mượt cũ độc lập. Xóa lịch sử khi mất mặt. Trên Android tôn trọng tín hiệu mắt mở rõ của ML Kit.
- Thử nghiệm Windows dùng MediaPipe. Bộ xử lý Kotlin nhận cùng EAR, MAR và thời điểm, không có xác suất mở mắt ML Kit. Kiểm tra này chưa đánh giá camera trên điện thoại thật.

## Kiểm tra chéo

Windows so sánh thời gian sau khi làm tròn chênh lệch đến 9 chữ số thập phân để tránh gộp sự kiện khi khoảng nghỉ đúng 1,2 giây. Sau sửa, Python và Kotlin khớp số lần xác nhận mắt và ngáp trên cả 117 lượt phát lại gồm 79 clip gốc và hai lần lấy mẫu bổ sung cho 19 clip Microsleep. Hai bộ xử lý cũng khớp kết quả kỳ vọng trên 54 tình huống mô phỏng ở 7–30 mẫu/giây. 59 kiểm thử Python và 22 kiểm thử Android đã qua.

## Chạy lại trên dữ liệu cục bộ

Dùng thư mục cache của [lần đo trước](attention-117.md) và video gốc Microsleep. Chỉ nạp tệp cache và mã đối chứng tin cậy. Chạy từ thư mục gốc dự án bằng PowerShell.

```powershell
git show d208915:app/monitoring/attention_tracker.py | Set-Content -Encoding utf8 build/baseline117.py
git show d208915:app/monitoring/event_processor.py | Set-Content -Encoding utf8 build/old_events117.py
python -m training.sample_eyes build/microsleep build/stride5-118 5
python -m training.compare_attention build/baseline117.py docs/results/eyes-118.csv build/faces116 build/dense117 build/stride5-118 --baseline-events build/old_events117.py --baseline-mar .36 --ratios build/ratios118.csv
python -m training.eye_sampling build/baseline117.py docs/results/sampling-118.csv build/dense117 build/faces116
python -m training.check_attention
python -m training.attention_report --eyes
python -m unittest discover -s tests
```

Sau khi build bản release Android, dùng JDK 17 và gán $stdlib bằng đường dẫn kotlin-stdlib.jar tương ứng.

```powershell
java -cp "android/app/build/tmp/kotlin-classes/release;$stdlib" training/Replay.java build/ratios118.csv
java -cp "android/app/build/tmp/kotlin-classes/release;$stdlib" training/Replay.java build/timing118.csv
```
