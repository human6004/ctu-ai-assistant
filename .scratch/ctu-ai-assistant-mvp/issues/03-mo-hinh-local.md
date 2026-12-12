# 03: Chạy lượt hỏi đầu tiên bằng model local nhỏ

Status: ready-for-agent

Blocked by: 02

Giai đoạn: P1

User story: 2, 3, 14, 35, 97, 113, 116, 117

**Mục tiêu.** Đổi cấu hình sang server local và nhận câu trả lời thật cho câu hỏi phi pháp lý trên cùng Web.

**Phạm vi.** ADR-0001, H-01/H-05, NFR-MT-01. Một adapter tương thích OpenAI cho vLLM trên Colab Pro qua tunnel tới model, cache trọng số trên Drive. Có thể chủ động chọn Ollama dự phòng. Không chốt model id (F-02 DEFERRED), engine production TBD. Không cần dataset.

**Chủ trì và giao diện.** `models` nhận profile, endpoint và assignment từ cấu hình, cung cấp `ChatModelPort` cho `runtime`. Chỉ adapter biết giao thức. Dùng Pydantic kiểm structured output, tách chỉ thị khỏi dữ liệu. Backend gọi `health` qua AI.

**Seam kiểm thử.** Seam 1. CI dùng adapter giả cho ca kết quả sai, timeout và lỗi. Kiểm bổ trợ riêng bằng local model nhỏ qua cùng REST + SSE và giao diện Web.

## Tiêu chí nghiệm thu

- [ ] Với endpoint thật, hỏi về khả năng Trợ lý nhận được tiến trình rồi kết quả an toàn. Ghi bằng chứng riêng gồm provider, profile, engine, model id, phiên bản, số lần gọi và kết quả trong Comments. Adapter giả chưa đủ để đóng ticket.
- [ ] Đổi endpoint theo phiên bằng cấu hình. Giữ cấu hình đã chọn cho lượt đang chạy. Hỗ trợ sinh thường, streaming nội bộ và đầu ra có cấu trúc theo khả năng đã khai báo. Ghi nguồn trọng số chính thức, checksum và giấy phép.
- [ ] Đầu ra sai schema được thử lại hữu hạn trên cùng model rồi đi nhánh xác định an toàn hoặc trả `UNAVAILABLE`. Mất server thể hiện ở health và khi hỏi. Không chuyển sang Cloud API, không đưa khóa hay nội dung suy luận ra client.

## Comments
