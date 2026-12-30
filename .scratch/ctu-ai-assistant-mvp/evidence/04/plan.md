# Kế hoạch triển khai Ticket 04

> Thực hiện từng lát theo superpowers:executing-plans, kiểm đỏ rồi xanh qua Seam 1 và trình duyệt.

**Mục tiêu** Mỗi giao dịch chỉ ghi một lần. Người dùng nối lại hoặc dừng đúng lượt sau khi mất mạng.

**Kiến trúc** Một tiến trình API sở hữu tác vụ và bộ đệm tạm. PostgreSQL giữ kết quả giao dịch. Backend gọi AI qua Python. UI chỉ đọc lại theo khóa hoặc ID đã biết.

**Công nghệ** Python 3.12, FastAPI, psycopg, LangGraph, TypeScript, React, Playwright, Docker.

**Phạm vi** [04](../../issues/04-noi-lai-va-huy.md), [spec](../../spec.md#testing-decisions), [hợp đồng](../../../../docs/API_DESIGN.md), [E1–E7](../../reviews/ticket-ownership-audit.md#state).

## Ràng buộc

Giữ H1, tách quyền theo chủ, không đổi rotation hoặc hạn mức production. Chỉ thay ChatModelPort ở môi trường thử. Không dùng dataset, không triển khai 29, không commit.

## Trọng tâm review

Hai client cùng khóa và transaction rollback. Mất 201/202 trước hoặc sau commit. SSE đứt giữa hai ID. Hủy đua lưu và adapter trả chậm. Đăng nhập mới trong khi POST cũ đang chờ.

## Các lát kiểm thử

Mỗi lát chạy ca mới trước khi sửa, xác nhận lỗi dự kiến, sửa tối thiểu rồi chạy lại và kiểm kiểu. Ghi kết quả riêng ở thư mục này.

- [x] HTTPS POST tạo qua hai client trong tests/api/test_conversations.py phải trả cùng 201 kể cả khi updated_at thay đổi. Thêm migration và bootstrap, sửa backend/conversations.py và transport/chat.ts. Kiểm thiếu khóa, khóa khác chủ, rollback.
- [x] GET /api/v1/requests/reconcile cho cả hai POST. Chứng minh GET không ghi, đúng đích và không lộ khóa. Kiểm 409, gửi đồng thời và đếm số lần gọi trong tests/fakes/service.py.
- [x] POST /runs/{id}/cancel qua conversations, ai/public và runtime. Kiểm tín hiệu hủy, hủy lặp, đua commit và adapter trả muộn. Chỉ giao dịch thắng được phát trạng thái cuối trong backend/events.py.
- [x] Giới hạn đồng thời, số chờ và hạn chờ tại conversations, api.py và deploy/compose.yaml. Kiểm cùng thread, quá tải UNAVAILABLE, nhả chỗ khi hủy, lỗi và hoàn tất.
- [x] Kiểm Last-Event-ID giữa hai client, hết bộ đệm, khởi động lại API, lỗi PostgreSQL. Đọc bản lưu sau khi xong. Giữ reconcile_failed độc lập.
- [x] Sinh SDK. Kiểm Chat.tsx và transport bằng chat.spec.ts, user.spec.ts và mobile.spec.ts. Giữ khóa riêng trong RAM, Back/Forward/F5, đổi chủ, GET A trong lúc chờ B, Dừng, nối lại và hiển thị chính xác theo run. Đếm POST riêng, loại refresh.
- [x] Chạy suite toàn bộ và production riêng. Đối chiếu năm tiêu chí gốc. Review độc lập Standards và Spec, ghi giới hạn 29 và cập nhật Comments.
