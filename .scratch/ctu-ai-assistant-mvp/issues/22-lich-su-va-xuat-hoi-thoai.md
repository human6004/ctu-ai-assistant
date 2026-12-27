# 22: Tìm, đổi tên và xuất hội thoại với trích dẫn gốc

Status: done

Blocked by: 11

Giai đoạn: P4

User story: 46, 48, 51, 58, 61, 103

**Mục tiêu.** Người dùng tìm lại cuộc trao đổi, biết câu trả lời dựa trên dữ liệu thời điểm nào và tải lịch sử của mình từ Cài đặt tài khoản.

**Phạm vi.** FR-US-02, G-06, E-07. Danh sách, tìm kiếm, đổi tên, đọc lại và xuất một hoặc mọi hội thoại. Xóa hội thoại thuộc #25. G-05 cấm dùng lịch sử cho đánh giá và huấn luyện.

**Chủ trì và giao diện.** `conversations` kiểm chủ sở hữu từ phiên trước khi trả lịch sử hoặc bản xuất qua REST cho `chat` và `account`. Dùng bản đã lưu và descriptor của Graph Release. Nội dung tin nhắn vẫn mã hóa khi lưu.

**Seam kiểm thử.** Seam 1, Public API. Dùng hai tài khoản, PostgreSQL thật, hai Graph Release thử nối tiếp và adapter mô hình giả có đếm lần gọi. So sánh kết quả lúc nhận, khi mở lại và khi xuất.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 52 lịch sử và tài khoản, 55 chọn lại |
| Backend/Domain Owner | 22 lịch sử, đổi tên, tìm và xuất |
| Integration Owner | 22 nối REST vào hai lối mở lịch sử và xuất |
| Acceptance Owner | 22 · S1, đủ trang, giữ nguyên Citation, không sinh lại |
| Dữ liệu và điều kiện kiểm | **Thử** · hai tài khoản, hai release, DB thật. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [11](11-tra-truc-tiep-co-trich-dan.md).
- Ticket phụ thuộc trực tiếp gồm [25](25-xoa-hoi-thoai-va-checkpoint.md), [45](45-sao-luu-va-giu-nguon.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [52](52-ui-user.md), [55](55-ui-mobile.md).

Dùng chung Lịch sử và Cài đặt. Kiểm trang cắt giữa câu hỏi và câu trả lời. Lấy đủ cặp cho Feedback, xuất đủ trang, giữ Citation của bản cũ và cảnh báo khi đổi release.

## Tiêu chí nghiệm thu

- [x] Tìm thấy hội thoại của mình, đổi tên rồi tải lại vẫn thấy tên mới. Duyệt qua nhiều trang không lẫn tin nhắn giữa các hội thoại.
- [x] Mở lại sau khi đổi release vẫn thấy thời điểm trả lời, `release_id`, trạng thái, nội dung và trích dẫn nguyên văn đúng phiên bản cũ. Cảnh báo dữ liệu có thể đã đổi chỉ khi release khác. Không gọi lại mô hình.
- [x] Xuất một hội thoại chỉ chứa lịch sử đã chọn. Xuất tất cả bao phủ đủ các trang của chủ sở hữu, không kèm checkpoint, bộ đệm SSE hay Long-term Memory.
- [x] Thử đổi định danh bằng tài khoản khác, kể cả ADMIN, không đọc, tìm, đổi tên hoặc xuất được lịch sử của chủ sở hữu. Nội dung không lọt vào log hoặc vết run.

## Comments

### 27/12/2026 · Nghiệm thu chức năng trên dữ liệu thử

[Biên bản, lệnh và ảnh kiểm tra](../evidence/22/README.md) · [Kiểm thử Public API](../../../tests/api/test_history.py). Nhánh `feat/22-conversation-history` từ `b191209`.

- **AC1 đạt.** Tìm theo tiêu đề toàn bộ lịch sử, đổi tên và tải lại, phân trang không lẫn hội thoại. Đọc đủ cặp cho Feedback cả khi trang cắt giữa câu hỏi và câu trả lời.
- **AC2 đạt.** Hai Graph Release thử nối tiếp. SSE, bản lưu và JSON khớp nội dung, trạng thái, thời điểm đã lưu và Citation nguyên văn. Cảnh báo riêng từng câu có release khác. Không tăng bộ đếm model lúc đọc hoặc xuất.
- **AC3 đạt.** Kiểm tệp tải một và tất cả qua Lịch sử và Tài khoản. API xuất đủ 101 hội thoại và 202 tin trong hội thoại dài, không kèm dữ liệu nội bộ.
- **AC4 đạt.** LEGAL_OFFICER và ADMIN không đọc, tìm, đổi tên hay xuất được của USER. Kiểm log, vết run, cursor chéo và thu hồi phiên khi đọc chậm.

Kiểm sau review qua 27 ca API, 1 kiểm tra import, 43 ca Playwright chọn lọc và 10 ca chạy lại sau chỉnh chữ giao diện. Ruff, mypy, ESLint, TypeScript và build Web đạt. Chưa kiểm tải tệp APK native. Full regression dành cho CI. Không dùng dataset thật hoặc model local.

### 27/12/2026 · Review độc lập trước PR

**4/4 AC đạt trên dữ liệu thử.** Standards và Spec Compliance đã kiểm lại các bản sửa, không còn lỗi chặn. Đã sửa quyền gọi API xuất của WebView, thứ tự lưu tên, đọc lại khi chuyển màn hình hoặc có thay đổi ở tab khác và sự phụ thuộc thứ tự giữa hai ca thử. [Biên bản và kiểm thử chọn lọc](../evidence/22/README.md#review-độc-lập-trước-pr) gồm 13/13 ca lịch sử, 8/8 ca Android qua API, 4/4 ca đảo thứ tự và 34/34 ca Playwright ở lượt cuối. Chưa kiểm lưu tệp trên APK native.

[PR #41](https://github.com/human6004/ctu-ai-assistant/pull/41) · [Kiểm nâng cấp sau CI](../evidence/22/README.md#kiểm-nâng-cấp-sau-ci). Bổ sung kỳ vọng tiêu đề chưa đặt cho dữ liệu trước migration 013. Hai ca nâng cấp và cài lại đạt.
