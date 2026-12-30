# Yêu cầu hệ thống

Trạng thái: **DRAFT** · Nhãn trạng thái theo [README](../README.md#quy-ước-trạng-thái-quyết-định).

Tài liệu này là danh mục yêu cầu. Chi tiết thiết kế đáp ứng từng yêu cầu nằm ở tài liệu chuyên đề được liên kết. Chỉ tiêu định lượng (độ trễ, số người dùng đồng thời) **chưa được đặt** vì chưa có thông tin hạ tầng và tải thực tế.

## 1. Ràng buộc nền tảng

| ID | Ràng buộc | Trạng thái |
|---|---|---|
| C-01 | Local model là chế độ chạy chính, gồm cả khi triển khai tại trường ([ADR-0001](adr/0001-hai-che-do-mo-hinh.md)). | CONFIRMED |
| C-02 | API model (cloud) chỉ dùng để test luồng bằng cấu hình riêng với dữ liệu thử nghiệm được phép gửi ra ngoài. Không thêm module quản lý quyền. | CONFIRMED (12/12/2026) |
| C-03 | Không tự động fallback sang Cloud API khi local model lỗi. | CONFIRMED |
| C-04 | Không phụ thuộc dịch vụ AI bên ngoài khi chạy chính. | CONFIRMED |
| C-05 | Không sử dụng Jev Decision Layer. | CONFIRMED |
| C-06 | Dataset là phụ thuộc bên ngoài, không can thiệp trong giai đoạn hiện tại. | CONFIRMED |
| C-07 | Hệ thống hỗ trợ tra cứu, không thay thế thẩm quyền quyết định của phòng pháp chế. | CONFIRMED |
| C-08 | Kiến trúc module hóa, không lạm dụng microservices. | CONFIRMED |
| C-09 | Cán bộ (`USER`) dùng được cả Mobile và Web; Web có thêm chức năng pháp chế và quản trị. | CONFIRMED |

## 2. Yêu cầu chức năng — hỏi đáp

| ID | Yêu cầu | Trạng thái | Thiết kế |
|---|---|---|---|
| FR-QA-01 | Hiểu câu hỏi bằng ngôn ngữ tự nhiên tiếng Việt. | CONFIRMED | [AI_PIPELINE](AI_PIPELINE.md) |
| FR-QA-02 | Hiểu ngữ cảnh hội thoại nhiều lượt, câu hỏi nối tiếp. | CONFIRMED | [AI_PIPELINE §3.2](AI_PIPELINE.md#32-hiểu-câu-hỏi-nối-tiếp), [MEMORY](MEMORY.md) |
| FR-QA-03 | Truy xuất và suy luận dựa trên Knowledge Graph. | CONFIRMED | [AI_PIPELINE](AI_PIPELINE.md), [KNOWLEDGE_GRAPH](KNOWLEDGE_GRAPH.md) |
| FR-QA-04 | Xác định đúng văn bản, điều khoản và căn cứ pháp lý. | CONFIRMED | [AI_PIPELINE §5](AI_PIPELINE.md#5-hybrid-retrieval) |
| FR-QA-05 | Xác định hiệu lực và thời điểm áp dụng, gồm hiệu lực từng phần và điều khoản chuyển tiếp. | CONFIRMED | [KNOWLEDGE_GRAPH §4](KNOWLEDGE_GRAPH.md#4-mô-hình-hiệu-lực-và-thời-gian) |
| FR-QA-06 | Xác định đối tượng, đơn vị và điều kiện áp dụng. | CONFIRMED | [KNOWLEDGE_GRAPH §5](KNOWLEDGE_GRAPH.md#5-tổ-chức-đối-tượng-và-điều-kiện-áp-dụng) |
| FR-QA-07 | Hướng dẫn quy trình nghiệp vụ của trường. | CONFIRMED | [KNOWLEDGE_GRAPH §6](KNOWLEDGE_GRAPH.md#6-quy-trình-nghiệp-vụ) |
| FR-QA-08 | Trả lời có trích dẫn nguyên văn, kiểm chứng được. | CONFIRMED | [AI_PIPELINE §7](AI_PIPELINE.md#7-kiểm-chứng-và-hiển-thị-câu-trả-lời) |
| FR-QA-09 | Chủ động hỏi lại khi thiếu dữ kiện có thể làm thay đổi kết luận. | CONFIRMED | [AI_PIPELINE §6](AI_PIPELINE.md#6-decision-policy) |
| FR-QA-10 | Không kết luận khi thiếu căn cứ; có thể trả lời một phần. | CONFIRMED | [AI_PIPELINE §6](AI_PIPELINE.md#6-decision-policy) |
| FR-QA-11 | Câu hỏi đơn giản đi đường xử lý trực tiếp để giảm độ trễ. | CONFIRMED | [AI_PIPELINE §3](AI_PIPELINE.md#3-định-tuyến-và-các-đường-xử-lý) |
| FR-QA-12 | Câu hỏi phức tạp được phân rã thành nhiệm vụ có phụ thuộc. | CONFIRMED | [AI_PIPELINE §4](AI_PIPELINE.md#4-planner-và-specialist) |
| FR-QA-13 | Giới hạn vòng lặp, số lần gọi công cụ, độ sâu đồ thị, token và thời gian. | CONFIRMED | [AI_PIPELINE §8](AI_PIPELINE.md#8-hạn-mức-budget) |
| FR-QA-14 | Streaming tiến trình xử lý và nội dung đã kiểm chứng. | CONFIRMED | [API_DESIGN §4](API_DESIGN.md#4-hợp-đồng-streaming) |
| FR-QA-15 | ~~Chỉ trả lời từ văn bản người dùng được phép truy cập.~~ Bỏ: mọi người dùng đã đăng nhập dùng được mọi văn bản đã phát hành ([ADR-0002](adr/0002-khong-phan-quyen-van-ban.md)). | — | — |
| FR-QA-16 | Phân biệt quy định chung của CTU với quy định riêng của đơn vị. | CONFIRMED | [KNOWLEDGE_GRAPH §5](KNOWLEDGE_GRAPH.md#5-tổ-chức-đối-tượng-và-điều-kiện-áp-dụng) |
| FR-QA-17 | Nêu rõ mốc thời gian đã dùng để xét hiệu lực trong mọi câu trả lời pháp lý. | PROPOSED | [AI_PIPELINE](AI_PIPELINE.md) |
| FR-QA-18 | Khi các văn bản quy định khác nhau: chỉ xác định quy định được áp dụng khi có đủ căn cứ và quy tắc suy luận đã xác minh, kèm lý do và trích dẫn; nếu không đủ căn cứ, nêu các quy định liên quan, cảnh báo xung đột và hướng dẫn liên hệ đơn vị có thẩm quyền. LLM không tự phán quyết xung đột. Phân biệt quy định bổ sung cho nhau với quy định xung đột. | CONFIRMED (E-03) | [AI_PIPELINE §6](AI_PIPELINE.md#6-decision-policy) |
| FR-QA-19 | Hướng dẫn liên hệ đơn vị có thẩm quyền khi chưa đủ căn cứ, có mâu thuẫn hoặc kết luận cần thẩm quyền chuyên môn. | CONFIRMED | [AI_PIPELINE §6.4](AI_PIPELINE.md#64-hướng-dẫn-liên-hệ-đơn-vị-có-thẩm-quyền) |
| FR-QA-20 | Không hiển thị kết luận pháp lý chưa được kiểm chứng rồi mới sửa lại sau. | CONFIRMED | [AI_PIPELINE §7](AI_PIPELINE.md#7-kiểm-chứng-và-hiển-thị-câu-trả-lời) |

## 3. Yêu cầu chức năng — người dùng, hội thoại và memory

| ID | Yêu cầu | Trạng thái |
|---|---|---|
| FR-US-01 | Đăng nhập và quản lý tài khoản cá nhân. | CONFIRMED |
| FR-US-02 | Quản lý lịch sử hội thoại: xem, đổi tên, xóa, xuất. | CONFIRMED (xuất: 12/12/2026, G-01) |
| FR-US-03 | Xem văn bản và căn cứ trích dẫn từ câu trả lời. | CONFIRMED |
| FR-US-04 | Tìm kiếm văn bản đã phát hành. | CONFIRMED |
| FR-US-05 | Xem và xóa Long-term Memory cá nhân trong Cài đặt tài khoản. Memory tự động ghi theo danh sách loại được phép; không bật/tắt từng lần, không module Memory Control riêng. | CONFIRMED (12/12/2026, G-01/G-03) |
| FR-US-06 | Phản hồi câu trả lời chưa chính xác. | CONFIRMED |
| FR-US-07 | Web và Mobile đều là kênh sử dụng chính thức. Hỏi đáp và tra cứu tương đương trên hai kênh. Mobile là Android APK cài trực tiếp; địa chỉ Backend cấu hình được, không gắn cứng trong gói. Chưa phát hành CH Play hoặc App Store; iOS để sau. | CONFIRMED (J-02, 12/12/2026) |
| FR-US-08 | Tài khoản, lịch sử hội thoại và memory đồng bộ giữa web và mobile khi mở hoặc tải lại; chức năng hỏi đáp tương đương trên hai kênh. | CONFIRMED (C-12) |
| FR-MM-01 | Short-term Memory: ngữ cảnh trong một hội thoại. | CONFIRMED |
| FR-MM-02 | Long-term Memory tự động giữa các hội thoại; phạm vi theo danh sách loại được phép; thời hạn và bảo mật theo [MEMORY](MEMORY.md). | CONFIRMED (12/12/2026) |
| FR-MM-03 | Không dùng memory hoặc câu trả lời cũ thay thế căn cứ pháp lý. | CONFIRMED |

## 4. Yêu cầu chức năng — pháp chế

| ID | Yêu cầu | Trạng thái |
|---|---|---|
| FR-LO-01 | Xem và tìm kiếm văn bản. | CONFIRMED |
| FR-LO-02 | Upload và cập nhật văn bản. | CONFIRMED |
| FR-LO-03 | Quản lý metadata văn bản. | CONFIRMED |
| FR-LO-04 | Quản lý phiên bản và hiệu lực. | CONFIRMED |
| FR-LO-05 | Kiểm tra quan hệ pháp lý (căn cứ, dẫn chiếu, sửa đổi, thay thế, bãi bỏ). | CONFIRMED |
| FR-LO-06 | Tóm tắt và thống kê văn bản. | CONFIRMED |
| FR-LO-07 | Kiểm tra và xác minh dữ liệu pháp lý. | CONFIRMED |
| FR-LO-08 | Xử lý phản hồi của người dùng về câu trả lời sai. | CONFIRMED (Must-have, C-08) |
| FR-LO-09 | Quyền phê duyệt và phát hành dữ liệu: LEGAL_OFFICER chạy Builder và xác nhận nội dung release; kích hoạt, rollback do ADMIN ([FUNCTIONAL_DESIGN §2.2](FUNCTIONAL_DESIGN.md#22-quyền-phê-duyệt-nghiệp-vụ)). | CONFIRMED |

`LEGAL_OFFICER` tập trung vào nghiệp vụ quản lý, kiểm tra và cập nhật văn bản; không có quyền quản trị toàn hệ thống, quản lý tài khoản hoặc cấu hình mô hình AI (CONFIRMED).

## 5. Yêu cầu chức năng — quản trị

| ID | Yêu cầu | Trạng thái |
|---|---|---|
| FR-AD-01 | Quản lý tài khoản. | CONFIRMED |
| FR-AD-02 | Quản lý vai trò và phân quyền. | CONFIRMED |
| FR-AD-03 | Quản lý thông tin vận hành của đơn vị (tên hiển thị, liên hệ, đơn vị liên hệ mặc định) và đề xuất thay đổi cơ cấu tổ chức. Cơ cấu tổ chức pháp lý lấy từ dataset và văn bản đã xác minh; thay đổi pháp lý phải có căn cứ, qua xác minh trước khi vào Graph Release (B-08). | CONFIRMED |
| FR-AD-04 | Quản lý văn bản. | CONFIRMED |
| FR-AD-05 | Quản lý cấu hình mô hình AI: local model (chạy chính) và API model (chỉ test luồng, [ADR-0001](adr/0001-hai-che-do-mo-hinh.md)). | CONFIRMED |
| FR-AD-06 | Quản lý Knowledge Graph Release (xem, kiểm tra, kích hoạt, rollback). | CONFIRMED |
| FR-AD-07 | Giám sát hoạt động hệ thống. | CONFIRMED |
| FR-AD-08 | Sao lưu và khôi phục bằng script, tôn trọng các yêu cầu xóa dữ liệu của người dùng. | CONFIRMED |
| FR-AD-09 | Quyền quản trị không mặc định cho phép đọc dữ liệu cá nhân hoặc hội thoại của người dùng khi không có chính sách kiểm soát. | CONFIRMED |
| FR-AD-10 | `ADMIN` có đầy đủ chức năng của hệ thống, gồm toàn bộ chức năng nghiệp vụ pháp chế (FR-LO-01 đến FR-LO-08) và chức năng quản trị. | CONFIRMED |

Quyền sử dụng chức năng, quyền phê duyệt nghiệp vụ và quyền truy cập dữ liệu cá nhân là ba lớp quyền tách biệt ([FUNCTIONAL_DESIGN §2](FUNCTIONAL_DESIGN.md#2-phân-quyền)).

## 6. Yêu cầu phi chức năng

| ID | Nhóm | Yêu cầu | Trạng thái | Thiết kế |
|---|---|---|---|---|
| NFR-PF-01 | Hiệu năng | Streaming để giảm thời gian chờ cảm nhận; đo TTFT, P50/P95. | CONFIRMED (chỉ tiêu: TBD) | [PERFORMANCE](PERFORMANCE.md) |
| NFR-PF-02 | Hiệu năng | Kiểm soát đồng thời, hàng đợi suy luận, timeout và hủy yêu cầu. | CONFIRMED | [PERFORMANCE](PERFORMANCE.md) |
| NFR-SC-01 | Bảo mật | Authentication, RBAC. Không phân quyền theo từng văn bản ([ADR-0002](adr/0002-khong-phan-quyen-van-ban.md)). | CONFIRMED | [SECURITY](SECURITY.md) |
| NFR-SC-02 | Bảo mật | Phòng chống prompt injection; agent chỉ có công cụ đọc. | CONFIRMED | [SECURITY §6](SECURITY.md#6-an-toàn-llm-và-agent) |
| NFR-SC-03 | Bảo mật | Kiểm soát upload, quản lý secrets, audit log, rate limiting. | CONFIRMED | [SECURITY](SECURITY.md) |
| NFR-SC-04 | Bảo mật | Bảo mật hội thoại và memory, cách ly giữa tài khoản. | CONFIRMED | [MEMORY](MEMORY.md), [SECURITY](SECURITY.md) |
| NFR-PR-01 | Quyền riêng tư | Tuân thủ Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15 và văn bản hướng dẫn ở mức hệ thống: thông báo/đồng ý cần thiết, mã hóa, cách ly tài khoản, che log, thời hạn lưu, xem/xuất/xóa, không ADMIN đọc nội dung mặc định, kiểm soát Cloud API. | CONFIRMED hướng (12/12/2026, G-01) | [SECURITY §8](SECURITY.md#8-dữ-liệu-cá-nhân) |
| NFR-MT-01 | Bảo trì | Module hóa; thay mô hình và inference engine không sửa toàn hệ thống. | CONFIRMED | [MODEL_SERVING](MODEL_SERVING.md) |
| NFR-OP-01 | Vận hành | Logging, monitoring, health check, backup, restore, rollback. Sao lưu: script `pg_dump` hằng ngày, giữ 7 bản, mã hóa, không WAL, không giao diện riêng. Trước khi mở lại hệ thống, phải loại dữ liệu người dùng đã yêu cầu xóa kể cả khi khôi phục bản cũ. | CONFIRMED (J-03) | [DEPLOYMENT §4](DEPLOYMENT.md#4-sao-lưu-và-khôi-phục) |
| NFR-OP-02 | Vận hành | Triển khai trong mạng nội bộ CTU. | CONFIRMED (áp dụng ở giai đoạn triển khai tại trường, sau luận văn — [SCOPE §5](SCOPE.md#5-giai-đoạn-dự-án-và-triển-khai)) | [DEPLOYMENT](DEPLOYMENT.md) |
| NFR-DT-01 | Dữ liệu | Không xóa lịch sử văn bản cũ khi cập nhật văn bản mới. | CONFIRMED | [KNOWLEDGE_GRAPH](KNOWLEDGE_GRAPH.md), [DATABASE_DESIGN](DATABASE_DESIGN.md) |
| NFR-DT-02 | Dữ liệu | Mọi tri thức pháp lý quan trọng truy nguyên được về nguồn. | CONFIRMED | [KNOWLEDGE_GRAPH §7](KNOWLEDGE_GRAPH.md#7-truy-nguyên-nguồn-provenance) |
| NFR-DT-03 | Dữ liệu | Không đưa thông tin cá nhân, memory, lịch sử hội thoại vào đồ thị pháp lý dùng chung. | CONFIRMED | [KNOWLEDGE_GRAPH](KNOWLEDGE_GRAPH.md) |
| NFR-DT-04 | Dữ liệu | Chatbot chỉ dùng dữ liệu đã xác minh và phát hành. | CONFIRMED | [KG_BUILDER](KG_BUILDER.md) |
| NFR-EV-01 | Đánh giá | Mọi cấu hình so sánh chạy trên cùng release, cùng mốc `as_of`, cùng bộ câu hỏi. | PROPOSED | [EVALUATION](EVALUATION.md) |

## 7. Ma trận yêu cầu nghiệp vụ pháp lý

Các yêu cầu nghiệp vụ pháp lý cốt lõi (CONFIRMED) và nơi thiết kế đáp ứng. Bảng dùng để kiểm tra độ bao phủ khi phân tích chi tiết từng chủ đề.

| Yêu cầu nghiệp vụ | Yêu cầu trong tài liệu | Thiết kế đáp ứng | Còn mở |
|---|---|---|---|
| Thuộc tính và liên kết giữa các văn bản | FR-LO-03, FR-LO-05, NFR-DT-02 | Metadata registry ([DATABASE_DESIGN §5](DATABASE_DESIGN.md#5-mô-hình-khái-niệm-dữ-liệu-nghiệp-vụ-postgresql)); quan hệ trong [KNOWLEDGE_GRAPH §8](KNOWLEDGE_GRAPH.md#8-danh-mục-node-và-relationship-sơ-bộ) | Danh sách thuộc tính cuối cùng (B-05) |
| Căn cứ và dẫn chiếu pháp lý | FR-QA-04, FR-LO-05 | `BASED_ON`, `CITES`, `GUIDES`, `PROMULGATES` | Mức dẫn chiếu tới điều khoản hay văn bản (B-04) |
| Hiệu lực toàn bộ và từng phần | FR-QA-05, FR-LO-04 | `LegalEffect` theo văn bản hoặc đơn vị pháp luật ([KNOWLEDGE_GRAPH §4](KNOWLEDGE_GRAPH.md#4-mô-hình-hiệu-lực-và-thời-gian)) | B-03, B-04 |
| Sửa đổi, bổ sung, thay thế, bãi bỏ | FR-QA-05, FR-LO-05 | `LegalEffect.type`; cạnh dẫn xuất cấp văn bản | Đã quyết: 8 loại tác động và `scope` (E-04) |
| Điều khoản chuyển tiếp | FR-QA-05 | `TransitionRule`; mức tối thiểu ở [FUNCTIONAL_DESIGN §4.1](FUNCTIONAL_DESIGN.md#41-chức-năng-cốt-lõi-mức-tối-thiểu-và-nâng-cao) | Đã quyết nguyên tắc (E-05); phương pháp mã hóa điều kiện EXPERIMENTAL |
| Thời điểm và điều kiện áp dụng | FR-QA-05, FR-QA-06, FR-QA-17 | `as_of`, `event_date`; `Subject`, `ApplicabilityCondition` | E-05 |
| Quy định riêng của từng đơn vị | FR-QA-16 | `ISSUED_BY`, `APPLIES_TO` theo đơn vị; lọc và ưu tiên theo đơn vị áp dụng, không phải phân quyền ([ADR-0002](adr/0002-khong-phan-quyen-van-ban.md)) | Đã quyết nguyên tắc thứ bậc và xử lý khác biệt (E-03) |
| Cơ cấu tổ chức, chức năng nhiệm vụ, quy trình nghiệp vụ | FR-QA-07, FR-AD-03 | `Organization`, chức năng nhiệm vụ, `Procedure` ([KNOWLEDGE_GRAPH §5–6](KNOWLEDGE_GRAPH.md#5-tổ-chức-đối-tượng-và-điều-kiện-áp-dụng)) | Đã quyết: nguồn chuẩn là dataset (B-08), node `Function` (E-08) |
| Hỏi lại khi thiếu dữ kiện | FR-QA-09 | Decision Policy, hỏi làm rõ có căn cứ ([AI_PIPELINE §6.3](AI_PIPELINE.md#63-hỏi-làm-rõ-có-căn-cứ)) | — |
| Không kết luận khi thiếu căn cứ | FR-QA-10 | Decision Policy; kiểm chứng trước khi hiển thị | — |
| Hướng dẫn liên hệ đơn vị có thẩm quyền | FR-QA-19 | [AI_PIPELINE §6.4](AI_PIPELINE.md#64-hướng-dẫn-liên-hệ-đơn-vị-có-thẩm-quyền) | — (nguồn thông tin liên hệ: dataset, C-11) |
