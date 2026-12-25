# Auto Click

Tự động click nhiều điểm trên màn hình theo vòng lặp, có bảng điều khiển nổi. Chạy trên Windows 10/11 và macOS.

## Tải và mở trên Windows

1. Tải **[AutoClick.exe](https://github.com/hungtun/auto-click/releases/latest/download/AutoClick.exe)**. Không cần cài đặt, không cần Python. Cần Windows 10 (1809) trở lên, bản 64-bit.
2. Nhấp đúp `AutoClick.exe`. Lần đầu mở có thể mất vài giây.
3. Nếu hiện bảng xanh "Windows protected your PC", đó là vì file chưa được ký số. Nếu bạn tải từ đúng trang này và muốn mở, chọn **More info → Run anyway**.

Để gỡ, xoá file `AutoClick.exe`. Cài đặt đã lưu nằm trong thư mục `%APPDATA%\AutoClick`.

## Dùng

1. Đặt **Số điểm nhấn**, rồi kéo các vòng tròn đánh số tới chỗ cần nhấn. Hoặc trỏ chuột vào chỗ cần nhấn và bấm **F7**.
2. Với từng điểm, chọn nút chuột, số lần nhấn và thời gian chờ sau đó.
3. Đặt **Nghỉ giữa các vòng** và cách lặp: chạy đến khi dừng, theo số vòng, hoặc theo số phút.
4. Bấm **F6** để chạy hoặc dừng. Phím dừng khẩn cấp khi đang chạy: **Esc** trên Windows, **F8** trên macOS.

Một vòng = tổng thời gian của các điểm + thời gian nghỉ giữa các vòng. Cài đặt được tự động lưu.

## Lưu ý

- **Windows:** nếu ứng dụng cần click chạy bằng quyền Administrator, hãy chạy Auto Click bằng quyền Administrator. Nếu không, Windows sẽ âm thầm bỏ qua click.
- **Windows:** phần mềm diệt virus có thể cảnh báo nhầm vì file chưa được ký số và có chức năng điều khiển chuột. Mã nguồn đầy đủ nằm trong repo này.
- **Trò chơi** có chống gian lận có thể chặn click giả lập hoặc khoá tài khoản.
- **MacBook:** có thể phải giữ `fn` khi bấm F6, F7, F8.

## Chạy từ mã nguồn

Cần [Python](https://www.python.org/downloads/) 3.10 trở lên.

| | Cách chạy |
|---|---|
| Windows | Nhấp đúp `run_windows.bat` |
| Windows, tự tạo `.exe` | Nhấp đúp `build_windows.bat`, lấy `dist\AutoClick.exe` |
| Windows, kiểm tra | Nhấp đúp `test_windows.bat`, chuột sẽ tự di chuyển vài giây |
| macOS | Chạy `bash run_mac.command`, rồi cấp quyền Accessibility cho Terminal khi được hỏi |

Mỗi lần đẩy mã lên, GitHub Actions kiểm tra và build trên Windows. Đẩy tag dạng `v1.0.0` sẽ đăng bản tải mới.
