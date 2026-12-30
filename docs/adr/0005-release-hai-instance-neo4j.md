# ADR-0005: Đổi Graph Release bằng hai instance Neo4j, instance rảnh tắt khi không dùng

Trạng thái: **CONFIRMED** · Ngày: 11/12/2026

## Bối cảnh

Neo4j Community (D-02) chỉ có một database người dùng và chỉ sao lưu offline. Builder phải dựng release mới ở đích tách khỏi release đang phục vụ ([KG_BUILDER §6](../KG_BUILDER.md#6-chiến-lược-graph-release)). Giai đoạn luận văn chạy trên laptop 16 GB RAM; đồ thị nhỏ (vài nghìn tới vài chục nghìn node).

## Quyết định

Chiến lược **R1'**:

- Hai container Neo4j Community (`neo4j-blue`, `neo4j-green`), mỗi instance giới hạn bộ nhớ nhỏ (khoảng 1 GB, chỉnh theo đo thực tế).
- Builder dựng và xác minh release trên instance rảnh. Kích hoạt là đổi con trỏ release active trong registry PostgreSQL; run đang chạy giữ instance cũ tới khi xong.
- Khi không build và không cần rollback, instance rảnh được tắt. Rollback: khởi động instance cũ (nếu chưa bị ghi đè) rồi trỏ lại.
- Release cũ hơn release trước đó dựng lại từ snapshot. Metadata mọi release giữ trong PostgreSQL. Vùng đang chạy mặc định giữ snapshot của hai release gần nhất. Snapshot cũ nằm ở bản lưu riêng, mã hóa, giữ khi còn hội thoại tham chiếu (E-07).

## Hệ quả

- Cách ly thật giữa release đang phục vụ và release đang dựng; kích hoạt không có thời gian chết.
- Rollback mất vài giây thay vì tức thì.
- Chỉ một release trước được giữ để rollback nhanh.
- Backend cần thao tác bật, tắt container Neo4j rảnh (qua Docker API hoặc script vận hành); cách làm cụ thể chọn khi triển khai.
