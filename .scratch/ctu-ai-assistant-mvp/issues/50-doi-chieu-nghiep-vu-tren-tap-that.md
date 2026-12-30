# 50: Đối chiếu câu trả lời tình huống và thủ tục trên nguồn thật

Status: needs-info

Blocked by: 14, 26, 27, 36, 37, 39

Giai đoạn: P6

User story: 4, 5, 7, 8, 9, 10, 12, 13, 15, 16, 17, 18, 19, 20, 23, 24, 25, 26, 27, 37, 38, 39, 41, 45, 49, 52, 67, 79, 94

**Mục tiêu.** Người nghiệm thu có thể lần từ kết quả hỏi đáp trên hai kênh tới văn bản gốc, kiểm tra áp dụng, thời điểm và giới hạn của câu trả lời.

**Phạm vi.** Chờ văn bản được phép, tình huống đối chiếu có nguồn đã xác minh, mức nhãn và phạm vi thực tế của B-03, B-04, B-07–B-12, C-07, K-18. Dùng release từ bản bàn giao, độc lập với upload B-06. Đây là nghiệm thu chức năng P3–P5, không thiết kế bộ đánh giá.

**Chủ trì và giao diện.** Web và Android qua Public API, model local, `runtime` dùng release đã phát hành trong môi trường nghiệm thu. `documents` đối chiếu nguyên văn. Người rà soát chỉ xem lượt tự nguyện gửi qua `legal`.

**Seam kiểm thử.** Seam 1 và 2. Dùng kết quả Builder trên tập thật và so với tệp nguồn được phép. Kiểm bằng tài khoản thử, câu tự soạn và local model thực. Test UI tự động vẫn PROPOSED. Không lấy hội thoại người dùng cho đánh giá.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 52 hỏi, 55 cảm ứng, 53 rà soát |
| Backend/Domain Owner | 19 làm rõ, 26 vế, 27 thủ tục, 32 nguồn, 37 xử lý phản hồi |
| Integration Owner | 50 nghiệm thu thật J1/2/3/5/7 |
| Acceptance Owner | 50 · S1+S2 + Web và APK, từng Claim |
| Dữ liệu và điều kiện kiểm | Thật · nguồn CTU đã xác minh và Local LLM. Độc lập B-06. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [14](14-nghiem-thu-p2-tren-tap-that.md), [26](26-cau-hoi-nhieu-ve.md), [27](27-quy-trinh-ho-so-bieu-mau.md), [36](36-co-cau-va-dau-moi.md), [37](37-phan-loai-phan-hoi.md), [39](39-dong-bo-web-android.md).
- Không có ticket phụ thuộc trực tiếp.
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [52](52-ui-user.md), [53](53-ui-legal-officer.md), [55](55-ui-mobile.md).

### Nghiệm thu từng Claim trên nguồn thật

Chỉ dùng dataset bàn giao được phép và văn bản CTU đã xác minh, Local LLM, Web và APK Android. Đối chiếu S2 với S1 và kết quả trên từng kênh. Ghi riêng theo bốn tiêu chí gốc, không dùng fixture hay UI Acceptance thay thế.

| AC gốc | Kịch bản phải có | Cách xác nhận và lý do phải trả lại |
| --- | --- | --- |
| 1 · J1, J3 | Tình huống thiếu dữ kiện, hỏi bổ sung, xét hai ngày ở hai phía lần sửa đổi hoặc chuyển tiếp. Đổi người được hỏi thay. | Chọn đúng đối tượng, đơn vị, phiên bản ở từng mốc và đoạn gốc. Phân biệt ngày sự việc với ngày hỏi. Không đủ dữ kiện hay nguồn phải nêu giới hạn, không tự kết luận. |
| 2 · J2 | Nhiều vế có phần đúng và phần thiếu, quy định riêng so với chung, xung đột chưa giải được, thủ tục có Form. | Lần từng Claim tới nguyên văn, ngày và vị trí. Đối chiếu bước, hồ sơ, trách nhiệm, hạn và hiệu lực Form. Giữ phần có căn cứ, cảnh báo phần thiếu. Nếu xung đột phải nêu căn cứ và đầu mối. |
| 3 · J5, J7 | Bắt đầu trên một kênh, theo dõi cùng run ở kênh kia, mở lại sau đổi release và hỏi tiếp. Gửi một phản hồi tự nguyện. | Không tạo lượt trùng. Bản cũ giữ nguồn cũ, lượt mới tìm lại. Kiểm đúng gợi ý liên hệ. Reviewer chỉ xem đúng lượt chia sẻ, không dùng memory hoặc kết quả cũ làm căn cứ. |
| 4 · Hồ sơ nghiệm thu | Ghi riêng từng ca, từng kênh và kết quả kiểm nguồn trong Comments của 50 khi thực hiện. | Ghi mã ca, release, ngày xét, đối tượng, model và phiên bản, kênh, nguồn và vị trí, kỳ vọng, thực tế, giới hạn đã che dữ liệu riêng. Tách đạt, sai và thiếu mẫu. Không dùng fixture, lịch sử người thật hay điểm benchmark để thay thế. |

### Ghi chú nghiệm thu bổ sung · Embedding trong nghiệm thu nghiệp vụ

Ticket 50 chỉ đạt khi kiểm chứng được embedding thật chạy trên CPU với nguồn CTU đã xác minh. Đối chiếu bằng chứng dựng vector của release ở S2 với một ca truy vấn qua kênh vector ở S1. Xác nhận model, phiên bản và số chiều của vector truy vấn khớp với cấu hình của release mà lượt hỏi sử dụng.

Ghi vào `Comments` mã ca, `release_id`, kết quả đối chiếu và log đã che dữ liệu riêng chứng minh cả hai lần chạy trên CPU. Thiếu bằng chứng thì ghi **chưa kiểm**. Không dùng mock embedding, fixture hoặc kết quả mô phỏng để xác nhận đạt.

## Tiêu chí nghiệm thu

- [ ] J1 và J3. Dùng một tình huống cần làm rõ, đổi mốc sự việc qua lần sửa đổi hoặc chuyển tiếp. Đối chiếu đúng phiên bản, căn cứ, đối tượng và vị trí nguồn. Thiếu dữ kiện hoặc căn cứ thì không tự đưa ra kết luận.
- [ ] J2. Thử câu nhiều vế, tình huống riêng của đơn vị và quy trình có Form. Đối chiếu từng Claim, nguồn đã kiểm, bước, hồ sơ và đơn vị. Cảnh báo khi mẫu hoặc danh sách chưa chắc chắn. Xung đột chưa giải được phải trình bày và hướng dẫn liên hệ.
- [ ] J5 và J7. Theo dõi cùng lượt trên kênh khác, hỏi nối tiếp sau đổi release, gửi một phản hồi và xác nhận đúng phạm vi rà soát. Kiểm lại đề xuất liên hệ với thông tin có nguồn. Không dùng kết quả cũ hoặc memory làm căn cứ.
- [ ] Ghi release, mốc xét, nguồn đối chiếu, phiên bản model, kết quả và giới hạn từng ca trong Comments. Không dùng fixture để xác nhận nội dung thật, không coi ca thiếu mẫu là đạt. J4 thật theo 41, J6 theo 35. Không chặn phát hành bằng điểm benchmark.

## Comments
