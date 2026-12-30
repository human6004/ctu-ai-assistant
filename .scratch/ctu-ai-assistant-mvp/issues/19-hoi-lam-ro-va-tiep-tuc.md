# 19: Hỏi đúng dữ kiện thiếu và tiếp tục lượt đang chờ

Status: ready-for-agent

Blocked by: 04, 18

Giai đoạn: P3

User story: 3, 4, 8, 9, 10, 11, 32, 33, 50, 58, 91

**Mục tiêu.** Khi căn cứ cần thâm niên hoặc thời điểm mà người dùng chưa nêu, Trợ lý hỏi ngắn và tiếp tục cùng lượt sau khi nhận trả lời. Người dùng có thể dừng lượt chờ.

**Phạm vi.** FR-QA-09, J1. Hỏi đúng một hoặc vài dữ kiện có thể đổi kết quả, trong hạn mức. Cơ chế một yêu cầu chờ mỗi thread và giới hạn chờ theo CODEBASE_DESIGN §4 là PROPOSED, thời gian cụ thể TBD.

**Chủ trì và giao diện.** `conversations` kiểm chủ sở hữu và lệnh từ `chat`. `ai.runtime` dùng interrupt/resume của LangGraph, `AsyncPostgresSaver`, `resume_run` và `cancel_run`, phối hợp `registry` giữ và nhả đích. Thread ánh xạ một hội thoại, không chứa dữ liệu định danh cá nhân.

**Seam kiểm thử.** Seam 1, REST + SSE thật với hai tài khoản, hai đích Neo4j, PostgreSQL thật, thời hạn thử ngắn và `ChatModelPort` giả. Kiểm qua kết quả lưu, khả năng resume và việc cấp đích cho job kế tiếp.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 52 nhập bổ sung, 55 bàn phím |
| Backend/Domain Owner | 19 yêu cầu làm rõ và checkpoint, 04 hủy |
| Integration Owner | 19 nối ô chat với resume cùng run |
| Acceptance Owner | 19 · S1, đua resume, hủy và hết hạn nhả đích |
| Dữ liệu và điều kiện kiểm | **Thử** · hai tài khoản, PostgreSQL, hai Neo4j và SSE. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [04](04-noi-lai-va-huy.md), [18](18-doi-tuong-va-xung-dot.md).
- Ticket phụ thuộc trực tiếp gồm [23](23-hoi-noi-tiep-va-tom-tat.md), [24](24-ghi-nho-va-xoa-giua-hoi-thoai.md), [26](26-cau-hoi-nhieu-ve.md), [27](27-quy-trinh-ho-so-bieu-mau.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [52](52-ui-user.md), [55](55-ui-mobile.md).

Nối cùng ô chat với yêu cầu đang chờ. Kiểm tiếp tục đúng một lần, ID tăng, đổi đích, hết hạn và hủy. Ghép đúng tin của từng đợt làm rõ trong cùng run. Thiết kế lưu cụ thể còn TBD.

## Tiêu chí nghiệm thu

- [ ] Đã có thâm niên thì không hỏi lại. Nếu thiếu thì phát `clarify` kèm dữ kiện cần và lựa chọn nếu có, lưu câu hỏi, kết thúc đợt SSE bằng `run.completed` với `CLARIFY`. Không phát kết luận tạm. Không hỏi người dùng để bù căn cứ thiếu từ nguồn.
- [ ] Checkpoint được mã hóa. Khi chờ, nhả suất suy luận, không giữ giao dịch SQL mở. ADMIN đổi release thì lượt chờ vẫn giữ đích cũ, Builder chưa dùng lại được. Khởi động lại API khôi phục liên kết còn hạn trước khi cấp đích.
- [ ] Trả lời đúng yêu cầu chỉ tiếp tục một lần trên cùng `run_id` và release. ID sự kiện tăng tiếp, không lặp tin nhắn. Cập nhật `user_facts`, hiểu và định tuyến lại, kiểm H1 trước khi trả kết quả. Hết lượt hỏi không tạo vòng chờ mới.
- [ ] Từ chối tài khoản khác, state tự gửi, yêu cầu cũ và resume trùng. Lượt mới trên cùng thread khi đang chờ báo xung đột, cho phép trả lời hoặc dừng lượt cũ.
- [ ] Khi resume, hủy hoặc hết hạn đồng thời chỉ một thao tác thắng. Hủy hoặc hết hạn thì nhả đích, giữ lịch sử, không nhận trả lời muộn. Lượt độc lập sau đó dùng release hiện hành.

## Comments
