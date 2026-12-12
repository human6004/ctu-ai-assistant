# 50: Đối chiếu câu trả lời tình huống và thủ tục trên nguồn thật

Status: needs-info

Blocked by: 14, 26, 27, 36, 37, 39

Giai đoạn: P6

User story: 4, 5, 7, 8, 9, 10, 12, 13, 15, 16, 17, 18, 19, 20, 23, 24, 25, 26, 27, 37, 38, 39, 41, 45, 49, 52, 67, 79, 94

**Mục tiêu.** Người nghiệm thu có thể lần từ kết quả hỏi đáp trên hai kênh tới văn bản gốc, kiểm tra áp dụng, thời điểm và giới hạn của câu trả lời.

**Phạm vi.** Chờ văn bản được phép, tình huống đối chiếu có nguồn đã xác minh, mức nhãn và phạm vi thực tế của B-03, B-04, B-07–B-12, C-07, K-18. Dùng release từ bản bàn giao, độc lập với upload B-06. Đây là nghiệm thu chức năng P3–P5, không thiết kế bộ đánh giá.

**Chủ trì và giao diện.** Web và Android qua Public API, model local, `runtime` dùng release đã phát hành trong môi trường nghiệm thu. `documents` đối chiếu nguyên văn. Người rà soát chỉ xem lượt tự nguyện gửi qua `legal`.

**Seam kiểm thử.** Seam 1 và 2. Dùng kết quả Builder trên tập thật và so với tệp nguồn được phép. Kiểm bằng tài khoản thử, câu tự soạn và local model thực. Test UI tự động vẫn PROPOSED. Không lấy hội thoại người dùng cho đánh giá.

## Tiêu chí nghiệm thu

- [ ] J1 và J3. Dùng một tình huống cần làm rõ, đổi mốc sự việc qua lần sửa đổi hoặc chuyển tiếp. Đối chiếu đúng phiên bản, căn cứ, đối tượng và vị trí nguồn. Thiếu dữ kiện hoặc căn cứ thì không tự đưa ra kết luận.
- [ ] J2. Thử câu nhiều vế, tình huống riêng của đơn vị và quy trình có Form. Đối chiếu từng Claim, nguồn đã kiểm, bước, hồ sơ và đơn vị. Cảnh báo khi mẫu hoặc danh sách chưa chắc chắn. Xung đột chưa giải được phải trình bày và hướng dẫn liên hệ.
- [ ] J5 và J7. Theo dõi cùng lượt trên kênh khác, hỏi nối tiếp sau đổi release, gửi một phản hồi và xác nhận đúng phạm vi rà soát. Kiểm lại đề xuất liên hệ với thông tin có nguồn. Không dùng kết quả cũ hoặc memory làm căn cứ.
- [ ] Ghi release, mốc xét, nguồn đối chiếu, phiên bản model, kết quả và giới hạn từng ca trong Comments. Không dùng fixture để xác nhận nội dung thật, không coi ca thiếu mẫu là đạt. J4 thật theo 41, J6 theo 35. Không chặn phát hành bằng điểm benchmark.

## Comments
