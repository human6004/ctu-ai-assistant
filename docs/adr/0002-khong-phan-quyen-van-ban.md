# ADR-0002: Không phân quyền xem theo từng văn bản

Trạng thái: **CONFIRMED** (11/12/2026)

## Bối cảnh

Bản sơ bộ đề xuất ba mức truy cập văn bản (công khai, nội bộ toàn trường, nội bộ đơn vị) và lọc quyền ngay trong truy vấn retrieval (nguyên tắc P6, FR-QA-15). Dataset được tác giả thu thập từ nguồn công khai. Mọi người dùng là cán bộ CTU đã đăng nhập.

## Quyết định

- Mọi người dùng đã đăng nhập xem và được trả lời từ **mọi văn bản đã phát hành**. Không có thuộc tính mức truy cập văn bản, không lọc quyền trong retrieval.
- Bảo mật tập trung vào dữ liệu của người dùng: hội thoại, Short-term Memory, Long-term Memory, cách ly giữa tài khoản.
- Lọc và ưu tiên theo đơn vị áp dụng (FR-QA-16) vẫn giữ; đó là xét phạm vi áp dụng, không phải phân quyền.

## Phương án đã cân nhắc

| Phương án | Lý do không chọn |
|---|---|
| Ba mức: công khai, nội bộ toàn trường, nội bộ đơn vị | Dataset công khai; mọi người dùng là cán bộ CTU |
| Hai mức: toàn trường, đơn vị | Không có văn bản giới hạn theo đơn vị trong dataset |

## Hệ quả

- Bỏ nguyên tắc P6, yêu cầu FR-QA-15, phần phân quyền văn bản của NFR-SC-01, câu hỏi C-09 và rủi ro K-09.
- AI Service nhận `user_context` (định danh người dùng, đơn vị, chức danh) để cách ly memory và làm gợi ý phạm vi áp dụng, không dùng để lọc văn bản.
- Nếu sau này cần phân quyền theo từng văn bản, phải có ADR mới; việc bổ sung sẽ chạm tới hợp đồng tiếp nhận, index và mọi truy vấn retrieval. Đây là hướng mở rộng sau MVP, chỉ làm khi thực sự cần.

## Làm rõ phạm vi (CONFIRMED 11/12/2026, K-19)

Tiền đề của quyết định là **mọi tài liệu trong hệ thống đều được phép phổ biến cho toàn bộ người dùng hệ thống**, không phải "chỉ tài liệu công khai":

- Được dùng tài liệu nội bộ nếu tài liệu đó được phép phổ biến cho toàn bộ đối tượng sử dụng hệ thống.
- Quyền sử dụng được kiểm tra ở bước tiếp nhận của Builder ([KG_BUILDER §3](../KG_BUILDER.md#3-hợp-đồng-tiếp-nhận-dữ-liệu-mức-khái-niệm)), không thay đổi dataset.
- Tài liệu bị hạn chế hoặc chưa xác định quyền sử dụng không được đưa vào Graph Release, vector index hay luồng hỏi đáp. Metadata của tài liệu đó chỉ được hiển thị nếu bản thân metadata được phép công bố.
- Quyền phổ biến nội bộ không cấp quyền gửi Cloud API. Chỉ dùng bộ dữ liệu thử nghiệm riêng được phép gửi ra ngoài theo [ADR-0001 cập nhật 12/12/2026](0001-hai-che-do-mo-hinh.md). Không thêm ACL văn bản.
- ADR này giữ nguyên trong phạm vi MVP.
