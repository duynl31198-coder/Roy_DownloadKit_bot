# Roy DownloadKit V1

Bot cá nhân, long polling. Cấu hình BOT_TOKEN và ALLOWED_USER_ID trong biến môi trường của máy chủ, không commit bí mật. Build: docker build -t roy-downloadkit . ; chạy: docker run --rm --env-file .env roy-downloadkit .

MVP: URL trực tiếp và video công khai qua yt-dlp, tối đa 49 MB, một tác vụ đồng thời, tự dọn file. Chỉ tải nội dung được phép. Không hỗ trợ DRM, đăng nhập, file lớn hoặc mọi website. Không dùng GitHub Actions làm hosting liên tục. Cần máy chủ chạy Docker; gói miễn phí tùy nhà cung cấp. Trước khi triển khai cần cấu hình firewall/egress chặn mạng nội bộ, metadata và DNS rebinding cho cả HTTP và yt-dlp; kiểm tra DNS trong ứng dụng không đủ để bảo đảm chống SSRF. Chưa kiểm thử Telegram thực tế.
