# Các quyết định chưa được xác định

Trạng thái: **DRAFT** · Nhãn trạng thái theo [README](../README.md#quy-ước-trạng-thái-quyết-định).

Tài liệu này là đầu vào cho các phiên grill-me theo [README.md — Phương pháp phát triển](../README.md#phương-pháp-phát-triển). Tác giả là người trả lời và quyết định mọi câu hỏi. Mỗi câu hỏi có:

- **Mức ảnh hưởng:** **Cao** — thay đổi kiến trúc, schema hoặc phạm vi; **TB** — thay đổi một thành phần; **Thấp** — chi tiết có thể quyết sau.
- **Đề xuất hiện tại:** phương án AI đang nghiêng về trong bản thiết kế sơ bộ, **chưa phải quyết định**. Khi phân tích chi tiết, đề xuất có thể thay đổi nếu tìm được phương án tốt hơn.

Một số câu cần dữ kiện bên ngoài mà AI không tự tra cứu được (ví dụ cấu hình máy chủ của trường); tác giả cung cấp dữ kiện khi phân tích. Các vấn đề kỹ thuật tra cứu được thì AI tự nghiên cứu trước khi hỏi.

Khi một câu hỏi được trả lời: cập nhật tài liệu liên quan và các thành phần chịu ảnh hưởng, đổi nhãn sang CONFIRMED, ghi ADR trong `docs/adr/` nếu là quyết định kiến trúc quan trọng, rồi đánh dấu câu hỏi là đã xử lý tại đây. ID đã xóa không được dùng lại.

Thứ tự đề xuất để thảo luận các nhóm: [ROADMAP.md §1](ROADMAP.md#1-thứ-tự-phân-tích-chi-tiết).

**Phiên grill-me thiết kế hệ thống kết thúc 12/12/2026.** Không còn quyết định kiến trúc hoặc chức năng cần hỏi thêm trước khi viết mã. Phần còn lại là dữ liệu (nhóm B, C-07), đánh giá (nhóm I, F-02, H-03) và người vận hành sau bàn giao (J-01). Chi tiết triển khai được chọn khi viết mã, không mở câu hỏi mới.

**Xác nhận bổ sung khi lập spec MVP** ([.scratch/ctu-ai-assistant-mvp/spec.md](../.scratch/ctu-ai-assistant-mvp/spec.md), CONFIRMED). Đây là làm rõ, không phải câu hỏi mới:

1. SSE chỉ lưu tạm sự kiện để kết nối lại; mất kết nối không chạy lại run; kết quả đã hoàn thành lấy từ dữ liệu đã lưu ([API_DESIGN §4.2](API_DESIGN.md#42-vòng-đời-một-lượt-hỏi), [MEMORY §10](MEMORY.md#10-thời-hạn-lưu-trữ-và-dọn-dữ-liệu)).
2. Công cụ đánh giá offline và benchmark DEFERRED; MVP chỉ chuẩn bị interface và thông tin kỹ thuật để tích hợp sau ([EVALUATION](EVALUATION.md)).
3. Benchmark chưa chặn kích hoạt Graph Release; kiểm tra hợp lệ, toàn vẹn, nhất quán của đồ thị vẫn bắt buộc ([EVALUATION §7](EVALUATION.md#7-cổng-kiểm-tra-release)).
4. Fixture giả lập được dùng xuyên suốt kiểm thử đầu-cuối trong môi trường test cô lập, kể cả Graph Release thử nghiệm. Không đưa vào dataset chính thức hoặc Graph Release phục vụ người dùng ([SCOPE](SCOPE.md#dataset-là-phụ-thuộc-bên-ngoài)).
5. Thành phần EXPERIMENTAL đã triển khai bật/tắt được bằng cấu hình; không bắt buộc triển khai tất cả ngay ([AI_PIPELINE §11](AI_PIPELINE.md#11-các-điểm-experimental-cần-thực-nghiệm)).

**Cập nhật trước `to-tickets` (CONFIRMED, 12/12/2026).** Mở rộng mục 4 ở trên, giới hạn Cloud API theo A-06 và K-17, giữ hiệu lực yêu cầu xóa khi phục hồi theo J-03. [Issue tracker](agents/issue-tracker.md) bổ sung `in-progress` và `done` cho ticket triển khai, giữ năm trạng thái triage.

## A. Bối cảnh dự án

| ID | Câu hỏi | Ảnh hưởng | Đề xuất hiện tại | Liên quan |
|---|---|---|---|---|
| A-02 | ~~Hệ thống là nguyên mẫu cho luận văn hay dự kiến vận hành thật tại CTU?~~ **Đã xử lý (11/12/2026):** luận văn xây dựng nguyên mẫu chatbot; triển khai cho trường là giai đoạn sau, chỉ khi hệ thống chạy ổn định. SSO, MFA, sao lưu có kiểm thử định kỳ, giám sát đầy đủ, SLA chưa làm ở giai đoạn luận văn (CONFIRMED). Xem [SCOPE §5](SCOPE.md#5-giai-đoạn-dự-án-và-triển-khai) | — | — | SECURITY, DEPLOYMENT |
| A-03 | ~~Hệ thống có đơn vị sử dụng hoặc bảo trợ cụ thể trong trường không?~~ **Đã xử lý (11/12/2026):** chưa có; người dùng là cán bộ CTU nói chung; đơn vị bảo trợ xét ở giai đoạn triển khai tại trường, cùng J-01 (CONFIRMED) | — | — | DEPLOYMENT, SECURITY |
| A-04 | ~~Hạn chót luận văn và các mốc bắt buộc?~~ **Đã xử lý (11/12/2026):** hạn chót tháng 3/2027; ưu tiên hoàn thành sớm nhất có thể (CONFIRMED). Ngày cụ thể và mốc giữa kỳ: chưa có | — | — | ROADMAP |
| A-06 | ~~Ở chế độ API model, dữ liệu nào được phép gửi ra dịch vụ bên ngoài?~~ **Cập nhật 12/12/2026 (CONFIRMED).** Chỉ test luồng trên bộ dữ liệu thử nghiệm riêng được phép gửi ra ngoài. Không xây module quản lý quyền riêng. | — | — | [ADR-0001](adr/0001-hai-che-do-mo-hinh.md) |
| A-07 | ~~Khi triển khai tại trường, chế độ API model có được bật không?~~ **Đã xử lý (11/12/2026):** chỉ local model (CONFIRMED) | — | — | ADR-0001 |
| A-05 | ~~Các hình minh họa trong báo cáo tham khảo V6 có nội dung cần đưa vào thiết kế không?~~ **Đã phân tích (11/12/2026):** 10 hình; phần lớn đã có trong thiết kế; phần gắn với giao thông (Sanction Agent, Vehicle & Sign Agent, mã biển, OpenSPG) không dùng. Bổ sung vào AI_PIPELINE §3 (PROPOSED), đã điều chỉnh cho CTU: resume sau hỏi làm rõ; sửa hoặc bỏ nhận định lỗi (không lặng lẽ bỏ bước quy trình); chọn kênh truy xuất theo nhiệm vụ (thực nghiệm) | — | — | [AI_PIPELINE §3](AI_PIPELINE.md#3-định-tuyến-và-các-đường-xử-lý) |

## B. Dataset và tiếp nhận dữ liệu

Các câu hỏi dưới đây chỉ xác định **hệ thống cần biết gì** từ dataset. Quyết định định dạng và cấu trúc dataset thuộc về tác giả (CONFIRMED).

**Quyết định 11/12/2026 (CONFIRMED):** bỏ bước chốt hợp đồng tiếp nhận lúc này. Dataset mới ở giai đoạn thu thập danh mục ([KG_BUILDER §3.1](KG_BUILDER.md#31-hiện-trạng-dataset-sơ-bộ-quan-sát-ngày-11122026)). Schema đồ thị được dựng ở Bước 3 dựa trên các loại văn bản và quan hệ thật trong danh mục; làm thử trên một số văn bản trước, sau đó mới làm toàn bộ. Các câu B-01 đến B-11 còn mở, xử lý khi dataset chuẩn hóa. Đề xuất ba tầng (thông tin văn bản; toàn văn tách Điều–Khoản; tác động tới điều khoản) giữ ở mức PROPOSED.

| ID | Câu hỏi | Ảnh hưởng | Đề xuất hiện tại | Liên quan |
|---|---|---|---|---|
| B-01 | Dataset bàn giao cho Builder dưới dạng nào (định dạng tệp, đơn vị bàn giao, cách đánh version snapshot)? | Cao | Builder đọc qua adapter, không phụ thuộc định dạng | [KG_BUILDER §3](KG_BUILDER.md#3-hợp-đồng-tiếp-nhận-dữ-liệu-mức-khái-niệm) |
| B-02 | Dataset có tách cấu trúc tới chương, mục, điều, khoản, điểm không? Văn bản không có cấu trúc điều khoản (thông báo, công văn, hướng dẫn) được biểu diễn thế nào? | Cao | Đơn vị nhỏ nhất là điều hoặc khoản; văn bản không cấu trúc dùng đoạn | KNOWLEDGE_GRAPH §3 |
| B-03 | Dataset cung cấp phiên bản theo thời gian (văn bản hợp nhất) hay chỉ văn bản gốc và văn bản sửa đổi riêng? | Cao | Cần ít nhất ngày hiệu lực và tác động để dựng phiên bản | KNOWLEDGE_GRAPH §4 |
| B-04 | Tác động pháp lý (sửa đổi, bổ sung, thay thế, bãi bỏ) được ghi ở mức văn bản hay tới từng điều khoản? | Cao | Mức văn bản là tối thiểu; mức điều khoản khi có | KNOWLEDGE_GRAPH §4 |
| B-05 | Dataset có những metadata nào: loại văn bản, số ký hiệu, cơ quan ban hành, ngày ban hành, ngày hiệu lực, tình trạng hiệu lực, lĩnh vực, đơn vị áp dụng? | Cao | Xem danh sách đề xuất ở DATABASE_DESIGN §5 | DATABASE_DESIGN |
| B-06 | Văn bản LEGAL_OFFICER tải lên hệ thống trở thành dữ liệu có cấu trúc bằng cách nào: đi qua pipeline dataset bên ngoài rồi quay lại dạng snapshot, hay hệ thống tự xử lý? | Cao | Phương án A: PostgreSQL chỉ giữ registry, nội dung có cấu trúc đến từ snapshot | [DATABASE_DESIGN §6](DATABASE_DESIGN.md), ARCHITECTURE §5 |
| B-07 | Đối tượng áp dụng, điều kiện áp dụng, quy trình có được gán nhãn trong dataset không? ~~Hệ thống có được trích xuất bằng LLM khi build không?~~ **Một phần đã xử lý (11/12/2026):** Local LLM được đề xuất đối tượng và điều kiện, phải xác minh trước khi dùng để kết luận (CONFIRMED). Mức gán nhãn của dataset vẫn chờ dataset chuẩn hóa (hiện có `audience` cấp văn bản) | TB | — | KNOWLEDGE_GRAPH §5–6 |
| B-08 | ~~Nguồn chuẩn của cơ cấu tổ chức là dataset hay dữ liệu quản trị? Có lịch sử đổi tên, sáp nhập không?~~ **Đã xử lý (11/12/2026):** dataset và văn bản đã xác minh là nguồn chuẩn; Neo4j quản lý quan hệ, lịch sử, chức năng; PostgreSQL giữ bản chiếu và thông tin vận hành; ADMIN chỉ đề xuất thay đổi pháp lý (CONFIRMED, [KNOWLEDGE_GRAPH §5](KNOWLEDGE_GRAPH.md#5-tổ-chức-đối-tượng-và-điều-kiện-áp-dụng)) | — | — | DATABASE_DESIGN §2 |
| B-09 | Định danh văn bản và đơn vị do dataset cấp hay hệ thống sinh? Khi điều khoản bị đánh số lại thì định danh xử lý thế nào? | TB | Dataset cấp nếu có; nếu không, hệ thống sinh theo quy tắc ở DATABASE_DESIGN §3 | [DATABASE_DESIGN §3](DATABASE_DESIGN.md#3-định-danh-ổn-định) |
| B-10 | ~~Phụ lục, bảng biểu, biểu mẫu được biểu diễn thế nào?~~ **Đã xử lý (11/12/2026):** phụ lục quy định là `LegalUnit` APPENDIX; biểu mẫu là node `Form` có phiên bản, hiệu lực, nguồn, quan hệ thay thế riêng (CONFIRMED khái niệm, [KNOWLEDGE_GRAPH §6.1](KNOWLEDGE_GRAPH.md#61-biểu-mẫu-và-phụ-lục-confirmed-11122026-b-10-mức-khái-niệm)). Cách bảng biểu được trích xuất vẫn phụ thuộc dataset | — | — | KNOWLEDGE_GRAPH |
| B-11 | Phạm vi văn bản Nhà nước (tầng T1–T3) được đưa vào tới đâu? | TB | Chỉ văn bản được văn bản CTU viện dẫn trực tiếp | [SCOPE](SCOPE.md) |
| B-12 | ~~Dữ liệu nào dùng cho phát triển trước khi dataset hoàn thành?~~ **Đã xử lý (11/12/2026):** dựng schema trên một số văn bản thật trong danh mục trước, sau đó mở rộng toàn bộ (CONFIRMED). Cho phép fixture đầu-cuối trong test cô lập, không thay nghiệm thu trên dữ liệu thật. Tập thử và nguyên tắc chọn mẫu: [KNOWLEDGE_GRAPH §1.1](KNOWLEDGE_GRAPH.md#11-nguyên-tắc-xây-dựng-schema-confirmed-11122026) | — | — | ROADMAP |

## C. Chức năng và phân quyền

| ID | Câu hỏi | Ảnh hưởng | Đề xuất hiện tại | Liên quan |
|---|---|---|---|---|
| C-01 | ~~Quy trình phê duyệt nghiệp vụ: ai xác nhận nội dung pháp lý, ai kích hoạt release? Một hay hai người?~~ **Đã xử lý (11/12/2026):** hai bước — LEGAL_OFFICER hoặc ADMIN xác nhận nội dung, ADMIN kích hoạt; một người được làm cả hai; four-eyes để giai đoạn triển khai tại trường (CONFIRMED) | — | — | [FUNCTIONAL_DESIGN §2.2](FUNCTIONAL_DESIGN.md#22-quyền-phê-duyệt-nghiệp-vụ), [KG_BUILDER](KG_BUILDER.md) |
| C-02 | ~~Văn bản CTU có những mức truy cập nào?~~ **Đã xử lý (11/12/2026):** không phân quyền theo văn bản; dataset thu thập công khai; bảo mật tập trung vào hội thoại và memory (CONFIRMED, [ADR-0002](adr/0002-khong-phan-quyen-van-ban.md)) | — | — | [SECURITY §3](SECURITY.md#3-phân-quyền) |
| C-03 | ~~Ai cấp tài khoản? Thông tin đơn vị, chức danh lấy từ đâu?~~ **Đã xử lý (11/12/2026):** không có tự đăng ký; ADMIN đầu tiên tạo sẵn khi cài đặt; ADMIN tạo tài khoản USER, LEGAL_OFFICER trên giao diện; đơn vị, chức danh do ADMIN nhập, người dùng tự sửa được; ADMIN có chế độ chuyển sang giao diện USER (CONFIRMED) | — | — | [SECURITY §2](SECURITY.md#2-xác-thực) |
| C-04 | ~~`USER` có được hỏi đáp qua website không, hay chỉ mobile?~~ **Đã xử lý (11/12/2026):** `USER` dùng được cả mobile và web (CONFIRMED) | — | — | [SCOPE](SCOPE.md) |
| C-05 | ~~LEGAL_OFFICER có được xem câu hỏi và câu trả lời kèm phản hồi người dùng gửi không?~~ **Đã xử lý (11/12/2026):** phản hồi sai kích hoạt agent tìm lại căn cứ, đồng thời vào hàng đợi; LEGAL_OFFICER chỉ xem lượt được phản hồi (CONFIRMED) | — | — | [MEMORY §9](MEMORY.md#9-phản-hồi-của-người-dùng) |
| C-06 | ~~LEGAL_OFFICER có được chạy Builder, kích hoạt hoặc rollback release không?~~ **Đã xử lý (11/12/2026):** được chạy Builder và xác nhận nội dung; không được kích hoạt, rollback (CONFIRMED) | — | — | [FUNCTIONAL_DESIGN §2.1](FUNCTIONAL_DESIGN.md#21-quyền-sử-dụng-chức-năng) |
| C-07 | Có bổ sung văn bản của Đảng, Công đoàn, Đoàn thể không? **Hoãn (11/12/2026):** quyết định sau khi dataset chốt. Phía hệ thống không cần thiết kế riêng cho các loại văn bản này | TB | Hệ thống không chặn, không xử lý riêng; phạm vi do dataset quyết định | [SCOPE](SCOPE.md) |
| C-08 | ~~Phân loại MoSCoW có phù hợp thời gian luận văn không? FR-LO-06 ở Could-have có chấp nhận được không?~~ **Đã xử lý (11/12/2026):** giữ toàn bộ Must ở mức tối thiểu, thêm hàng đợi phản hồi và giám sát cơ bản; mốc kiểm tra 15/01/2027 kèm thứ tự hạ cấp; FR-LO-06 giữ Could-have (CONFIRMED). Xem [FUNCTIONAL_DESIGN §4.3](FUNCTIONAL_DESIGN.md#43-điều-kiện-giữ-phạm-vi-must-have) | — | — | [FUNCTIONAL_DESIGN §4](FUNCTIONAL_DESIGN.md#4-phân-loại-chức-năng-moscow) |
| C-09 | ~~Khi văn bản không được phép có tác động lên văn bản được phép, hệ thống báo gì?~~ **Không còn áp dụng (11/12/2026)** theo C-02 | — | — | — |
| C-10 | ~~Có cần thông báo đẩy khi có văn bản mới hoặc văn bản bị sửa đổi không?~~ **Đã xử lý (11/12/2026):** thông báo trong ứng dụng khi có release mới (Could-have); push notification Won't-have (CONFIRMED) | — | — | API_DESIGN |
| C-11 | ~~Thông tin liên hệ và đơn vị mặc định?~~ **Đã xử lý (12/12/2026):** ưu tiên đơn vị trong căn cứ; không có thì đơn vị mặc định theo chủ đề do ADMIN cấu hình trên màn hình sẵn có; phân biệt đơn vị trong văn bản với đầu mối gợi ý; không suy đoán; liên hệ lấy từ dataset, thiếu thì chỉ nêu tên (CONFIRMED) | — | — | [AI_PIPELINE §6.4](AI_PIPELINE.md#64-hướng-dẫn-liên-hệ-đơn-vị-có-thẩm-quyền) |
| C-12 | ~~Đồng bộ web và mobile ở mức nào?~~ **Đã xử lý (11/12/2026):** đồng bộ khi mở hoặc tải lại; lượt đang chạy xem tiếp qua endpoint sự kiện SSE (CONFIRMED) | — | — | [FUNCTIONAL_DESIGN §5](FUNCTIONAL_DESIGN.md#5-màn-hình-dự-kiến) |
| C-13 | ~~Chân dung người dùng ở FUNCTIONAL_DESIGN §1 có đúng với cán bộ, giảng viên CTU không?~~ **Đã xử lý (11/12/2026):** giữ nguyên (CONFIRMED) | — | — | [FUNCTIONAL_DESIGN §1](FUNCTIONAL_DESIGN.md#1-chân-dung-người-dùng) |

## D. Kiến trúc và công nghệ

| ID | Câu hỏi | Ảnh hưởng | Đề xuất hiện tại | Liên quan |
|---|---|---|---|---|
| D-01 | ~~Backend dùng Rust/Axum hay FastAPI?~~ **Đã xử lý (11/12/2026):** Python/FastAPI (CONFIRMED, [ADR-0003](adr/0003-backend-python-fastapi.md)) | — | — | [TECH_STACK](TECH_STACK.md) |
| D-02 | ~~Dùng Neo4j Community hay Enterprise?~~ **Đã xử lý (11/12/2026):** Neo4j Community (CONFIRMED). Phương án R3 (Enterprise multi-database) loại | — | — | [TECH_STACK](TECH_STACK.md), [KG_BUILDER §6](KG_BUILDER.md#6-chiến-lược-graph-release) |
| D-03 | ~~Chấp nhận chiến lược release R1?~~ **Đã xử lý (11/12/2026):** R1' – hai instance, instance rảnh tắt khi không dùng; giữ một release trước để rollback nhanh (CONFIRMED, [ADR-0005](adr/0005-release-hai-instance-neo4j.md)) | — | — | [KG_BUILDER §6](KG_BUILDER.md#6-chiến-lược-graph-release) |
| D-04 | ~~Chấp nhận kiến trúc modular monolith với ba tiến trình?~~ **Đã xử lý (11/12/2026):** hai tiến trình: API (module backend và module AI) và Builder worker (CONFIRMED, [ADR-0004](adr/0004-hai-tien-trinh-ung-dung.md)) | — | — | [ARCHITECTURE](ARCHITECTURE.md) |
| D-05 | ~~Công nghệ mobile?~~ **Đã xử lý (11/12/2026):** đóng gói codebase web bằng Capacitor (CONFIRMED) | — | — | [TECH_STACK §7](TECH_STACK.md#7-mobile) |
| D-06 | ~~Lưu tệp gốc trên filesystem hay MinIO?~~ **Đã xử lý (11/12/2026):** filesystem (volume Docker), đường dẫn và hash lưu trong PostgreSQL, truy cập qua interface lưu trữ để đổi sau được (CONFIRMED) | — | — | TECH_STACK |
| D-07 | ~~Công nghệ frontend cho website?~~ **Đã xử lý (11/12/2026):** React + TypeScript, build bằng Vite (CONFIRMED) | — | — | [TECH_STACK §6](TECH_STACK.md#6-web) |

## E. Knowledge Graph và mô hình pháp lý

| ID | Câu hỏi | Ảnh hưởng | Đề xuất hiện tại | Liên quan |
|---|---|---|---|---|
| E-01 | ~~Mô hình phiên bản FRBR có quá nặng? Mức tối thiểu là gì?~~ **Đã xử lý (11/12/2026):** phiên bản ở mức điều khoản (`LegalUnitVersion`); `DocumentVersion` không bắt buộc, mở rộng khi cần (đặc biệt văn bản hợp nhất); vẫn có lịch sử và tác động cấp văn bản; hỗ trợ đổi cấu trúc, số thứ tự; truy nguyên bắt buộc; không tự sinh nội dung chưa xác minh (CONFIRMED nguyên tắc khái niệm; kiểm chứng trên tập thử) | — | — | [KNOWLEDGE_GRAPH §3](KNOWLEDGE_GRAPH.md) |
| E-02 | ~~Hiệu lực của quy chế ban hành kèm theo quyết định có luôn lấy theo quyết định không?~~ **Đã xử lý (11/12/2026):** hai `LegalDocument` nối bằng `PROMULGATES`; ưu tiên hiệu lực riêng, chỉ kế thừa khi có căn cứ rõ, không đủ căn cứ thì UNKNOWN (CONFIRMED khái niệm, [KNOWLEDGE_GRAPH §3.3](KNOWLEDGE_GRAPH.md#33-văn-bản-hành-chính-của-ctu)) | — | — | KNOWLEDGE_GRAPH §3 |
| E-03 | ~~Thứ bậc văn bản và xử lý khi quy định riêng khác quy định chung?~~ **Đã xử lý (11/12/2026):** xác định quy định áp dụng khi đủ căn cứ và quy tắc suy luận đã xác minh; không đủ thì trình bày, cảnh báo, hướng dẫn liên hệ; quy tắc suy luận có phiên bản và nguồn gốc; LLM không tự phán quyết (CONFIRMED khái niệm, [KNOWLEDGE_GRAPH §4.4](KNOWLEDGE_GRAPH.md#44-thứ-bậc-văn-bản), FR-QA-18 đã sửa) | — | — | KNOWLEDGE_GRAPH §4–5, [AI_PIPELINE §6](AI_PIPELINE.md#6-decision-policy) |
| E-04 | ~~Danh sách loại tác động pháp lý cần hỗ trợ?~~ **Đã xử lý (11/12/2026):** 8 loại AMEND, SUPPLEMENT, REPLACE, REPEAL, EXPIRE, SUSPEND, RESUME, CORRECT; `scope` DOCUMENT/UNIT/UNDETERMINED; ánh xạ quan hệ danh mục phía Builder, giữ nhãn gốc khi chưa ánh xạ được (CONFIRMED khái niệm, [KNOWLEDGE_GRAPH §4.1](KNOWLEDGE_GRAPH.md#41-tác-động-pháp-lý-là-node), [KG_BUILDER §3.2](KG_BUILDER.md#32-ánh-xạ-quan-hệ-trong-danh-mục-confirmed-11122026-e-04)) | — | — | KNOWLEDGE_GRAPH §4 |
| E-05 | ~~Điều kiện áp dụng có cần mã hóa có cấu trúc?~~ **Đã xử lý (11/12/2026):** nguyên văn có nguồn luôn giữ; mã hóa có chọn lọc (AND, OR, ngoại lệ), kết quả SATISFIED/NOT_SATISFIED/UNKNOWN; gắn với phiên bản điều khoản (CONFIRMED khái niệm; phương pháp mã hóa EXPERIMENTAL, [KNOWLEDGE_GRAPH §5](KNOWLEDGE_GRAPH.md#5-tổ-chức-đối-tượng-và-điều-kiện-áp-dụng)) | — | — | KNOWLEDGE_GRAPH §5 |
| E-06 | ~~Quy trình nghiệp vụ có được mô hình hóa thành bước riêng?~~ **Đã xử lý (11/12/2026):** tách bước khi nguồn có bước rõ ràng; không thì trích nguyên văn; bước có nhánh điều kiện; quy trình có phiên bản và hiệu lực (CONFIRMED khái niệm, [KNOWLEDGE_GRAPH §6](KNOWLEDGE_GRAPH.md#6-quy-trình-nghiệp-vụ)) | — | — | KNOWLEDGE_GRAPH §6 |
| E-07 | ~~Có cần thời gian hai trục (bi-temporal)?~~ **Đã xử lý (11/12/2026):** thời gian hiệu lực ở cấp văn bản và điều khoản; thời gian hệ thống sử dụng tri thức ở cấp Graph Release; mỗi lượt cố định `release_id` và lưu căn cứ; không bi-temporal trên từng node (CONFIRMED). Chính sách lưu snapshot và thời hạn giữ release **đã xử lý (12/12/2026):** metadata giữ hết; vùng đang chạy mặc định 2 release; snapshot cũ nén, mã hóa, lưu riêng, không theo vòng 7 bản hằng ngày; giữ khi còn hội thoại tham chiếu; xóa khỏi vùng đang chạy sau khi bản lưu mở được; job dọn tự động; dùng script J-03, không có giao diện (CONFIRMED) | — | — | [DATABASE_DESIGN §4](DATABASE_DESIGN.md) |
| E-08 | ~~Chức năng, nhiệm vụ của đơn vị biểu diễn bằng node riêng hay chỉ truy xuất điều khoản?~~ **Đã xử lý (11/12/2026):** node `Function` có nguồn và khoảng hiệu lực; có thể lùi về truy xuất điều khoản nếu tập thử cho thấy quá tốn công (CONFIRMED khái niệm) | — | — | [KNOWLEDGE_GRAPH §5](KNOWLEDGE_GRAPH.md#5-tổ-chức-đối-tượng-và-điều-kiện-áp-dụng) |

## F. AI pipeline và mô hình

| ID | Câu hỏi | Ảnh hưởng | Đề xuất hiện tại | Liên quan |
|---|---|---|---|---|
| F-01 | ~~Có nguồn câu hỏi thật của cán bộ để xây phân loại ý định không?~~ **Đã xử lý (11/12/2026):** kết hợp câu thật (nếu có, được phép, đã ẩn danh), câu tự soạn, biến thể LLM có duyệt; ý định và Specialist chia theo nhiệm vụ; nhiều ý định mỗi câu; Local LLM + structured output + quy tắc, chưa huấn luyện classifier; tách tập chống rò rỉ; câu đánh giá có đáp án và căn cứ đã kiểm chứng (CONFIRMED phương pháp) | — | — | [AI_PIPELINE §3](AI_PIPELINE.md#3-định-tuyến-và-các-đường-xử-lý) |
| F-02 | Chọn mô hình generator, router, embedding cụ thể? | Cao | **DEFERRED (12/12/2026):** chưa chốt model id. Chọn khi chạy thực nghiệm, theo MODEL_SERVING §8. Hệ thống vẫn ghi model id và phiên bản trên mỗi run | [MODEL_SERVING §8](MODEL_SERVING.md) |
| F-03 | ~~Câu hỏi về văn bản Nhà nước không có trong dữ liệu: từ chối hay trả lời có cảnh báo?~~ **Đã xử lý (11/12/2026):** không dùng kiến thức LLM, không tìm Internet; PARTIAL/ABSTAIN chỉ sau vòng lặp agentic đầy đủ (kiểm dữ kiện, CLARIFY, hiểu lại và lập kế hoạch lại, truy xuất bổ sung trong hạn mức); thiếu văn bản dẫn chiếu thì chỉ nêu dẫn chiếu đã xác minh và phần đủ căn cứ; phân biệt thiếu căn cứ với UNAVAILABLE; không tự bổ sung dataset (CONFIRMED nguyên tắc). Knowledge Gap Detection: PROPOSED, không bắt buộc trong MVP | — | — | [AI_PIPELINE §6.6](AI_PIPELINE.md#66-căn-cứ-nằm-ngoài-graph-release) |
| F-04 | ~~Phương án hiển thị sau kiểm chứng: H1, H2 hay H3?~~ **Đã xử lý (11/12/2026):** MVP dùng H1, stream tiến trình thực tế và stream nội dung sau khi toàn bộ đã kiểm chứng; H3 thực nghiệm, chỉ triển khai sau khi so sánh độ chính xác, độ trễ, chi phí inference; H2 ngoài phạm vi luận văn (CONFIRMED) | — | — | [AI_PIPELINE §7.3](AI_PIPELINE.md#73-phương-án-hiển-thị) |
| F-05 | ~~Có dùng LLM judge local trong Decision Policy không?~~ **Đã xử lý (11/12/2026):** Decision Policy xác định bằng quy tắc; tách Evidence Judge (EXPERIMENTAL, chỉ đề xuất hạ quyết định) và Answer Verifier (bắt buộc trong MVP, phương pháp cần thực nghiệm); kiểm chứng bắt buộc lỗi thì không coi là đạt; dùng chung Local LLM với prompt riêng; so sánh V1/V2/V3 (CONFIRMED) | — | — | [AI_PIPELINE §6.1](AI_PIPELINE.md#61-tín-hiệu-đầu-vào) |
| F-06 | ~~Full-text tiếng Việt: tách âm tiết mặc định hay tách từ?~~ **Đã xử lý (11/12/2026):** MVP tách âm tiết, giữ dấu, không lọc từ dừng, khai báo analyzer rõ; ưu tiên truy vấn cụm từ; thực nghiệm năm biến thể; trường tìm kiếm phụ không thay nguyên văn; cấu hình index quản lý cùng Graph Release (CONFIRMED) | — | — | [AI_PIPELINE §5](AI_PIPELINE.md#5-hybrid-retrieval) |
| F-07 | ~~Planner bằng LLM hay theo mẫu ý định?~~ **Đã xử lý (11/12/2026):** Hybrid Planner; Template Planner là baseline bắt buộc, LLM Planner thực nghiệm; dùng chung Task Schema, Task Registry, Plan Validator, Executor; tái sử dụng kết quả khi REPLAN; fallback về Template; so sánh ba loại (CONFIRMED) | — | — | [AI_PIPELINE §4.1](AI_PIPELINE.md#41-planner) |
| F-08 | ~~Văn phong, xưng hô và câu khuyến cáo pháp lý cố định trong câu trả lời?~~ **Đã xử lý (12/12/2026):** văn phong chuyên nghiệp, dễ hiểu; tự xưng "Trợ lý", mặc định "Anh/Chị" hoặc trung tính, tùy chỉnh được, không thu giới tính; khuyến cáo do template hệ thống, áp dụng ANSWER và PARTIAL khi kết luận về quyền lợi/nghĩa vụ/điều kiện hưởng; nhất quán Web và Mobile; chưa thiết kế câu chữ template (CONFIRMED) | — | — | [AI_PIPELINE §7.4](AI_PIPELINE.md#74-nội-dung-câu-trả-lời) |

## G. Bộ nhớ và dữ liệu cá nhân

| ID | Câu hỏi | Ảnh hưởng | Đề xuất hiện tại | Liên quan |
|---|---|---|---|---|
| G-01 | ~~Nghĩa vụ BVDLCN trong hệ thống?~~ **Đã xử lý (12/12/2026):** tự động hóa; bỏ Consent Management và Memory Control riêng; STM/LTM tự chạy; quyền xem/xuất/xóa trong Cài đặt tài khoản; mã hóa, cách ly, che log, audit, thời hạn ở backend; ADMIN không đọc nội dung mặc định; kiểm soát Cloud API; thông báo/đồng ý ở mức cần thiết (CONFIRMED) | — | — | [SECURITY §8](SECURITY.md#8-dữ-liệu-cá-nhân), [MEMORY](MEMORY.md) |
| G-02 | ~~Thời hạn lưu hội thoại, checkpoint, Long-term Memory, log, trace, sự kiện SSE?~~ **Đã xử lý (12/12/2026):** mặc định 180 ngày hội thoại/checkpoint, 365 ngày LTM và audit, 90 ngày vết run; cấu hình được; job dọn ở backend (CONFIRMED hướng) | — | — | [MEMORY §10](MEMORY.md#10-thời-hạn-lưu-trữ-và-dọn-dữ-liệu) |
| G-03 | ~~Phương pháp Long-term Memory?~~ **Đã xử lý (12/12/2026):** tự động trích xuất có giới hạn, không xác nhận từng lần; `PostgresStore` theo user (CONFIRMED) | — | — | [MEMORY §6](MEMORY.md#6-long-term-memory) |
| G-04 | ~~Truy cập ngoại lệ vào hội thoại và memory?~~ **Đã xử lý (12/12/2026):** không có trong phiên bản đầu (CONFIRMED hướng) | — | — | [MEMORY §8](MEMORY.md#8-quyền-truy-cập-dữ-liệu-cá-nhân) |
| G-05 | ~~Có dùng hội thoại thật cho đánh giá không?~~ **Đã xử lý (12/12/2026):** không dùng hội thoại phát sinh trên hệ thống và Memory cá nhân để đánh giá hay huấn luyện; tập đánh giá xây riêng theo F-01; biến thể LLM chỉ ở tập phát triển; vẫn tự động thu chỉ số vận hành; không xây quy trình xuất, ẩn danh (CONFIRMED) | — | — | [EVALUATION §2](EVALUATION.md#2-nguyên-tắc) |
| G-06 | ~~Người dùng có cần xuất dữ liệu hội thoại?~~ **Đã xử lý (12/12/2026):** có — xem, xuất, xóa lịch sử hội thoại trong Cài đặt tài khoản (CONFIRMED) | — | — | [MEMORY §8](MEMORY.md#8-quyền-truy-cập-dữ-liệu-cá-nhân) |
| G-07 | ~~Phạm vi Long-term Memory và bảo mật?~~ **Đã xử lý (12/12/2026):** danh sách loại được phép / cấm; mã hóa khi lưu; che log/trace; cách ly tài khoản (CONFIRMED) | — | — | [MEMORY §6.2](MEMORY.md#62-phạm-vi-ghi-nhớ-g-07), [MEMORY §7](MEMORY.md#7-thông-tin-nhạy-cảm-và-mã-hóa) |

## H. Hạ tầng và hiệu năng

| ID | Câu hỏi | Ảnh hưởng | Đề xuất hiện tại | Liên quan |
|---|---|---|---|---|
| H-01 | ~~Máy chủ triển khai có GPU gì, bao nhiêu VRAM, RAM, CPU?~~ **Đã xử lý (11/12/2026):** giai đoạn luận văn chạy local model trên Google Colab Pro (CONFIRMED). Máy chủ của trường xét ở giai đoạn triển khai tại trường | — | — | [MODEL_SERVING](MODEL_SERVING.md), [PERFORMANCE](PERFORMANCE.md) |
| H-02 | ~~Số người dùng và số người dùng đồng thời dự kiến?~~ **Đã xử lý (11/12/2026):** giai đoạn luận văn 1–5 người dùng đồng thời (CONFIRMED) | — | — | [PERFORMANCE §7](PERFORMANCE.md) |
| H-03 | Chỉ tiêu độ trễ và thông lượng chấp nhận được? | TB | **DEFERRED (12/12/2026):** chưa chốt chỉ tiêu chính thức. Mốc sơ bộ 5 giây / 30 giây chỉ là ghi chú, không phải chuẩn benchmark. Hệ thống vẫn ghi độ trễ từng bước | PERFORMANCE |
| H-04 | ~~Hệ thống truy cập từ ngoài mạng trường, qua VPN hay chỉ nội bộ?~~ **Đã xử lý (11/12/2026):** giai đoạn luận văn mặc định dùng trên laptop hoặc LAN; mở tunnel HTTPS tạm thời khi cần cho cán bộ dùng thử từ xa (CONFIRMED). Truy cập khi triển khai tại trường: xét sau | — | — | [DEPLOYMENT](DEPLOYMENT.md) |
| H-05 | ~~Máy chủ có cho phép chạy Docker không? Hệ điều hành gì?~~ **Đã xử lý (11/12/2026):** giai đoạn luận văn, Colab Pro chỉ chạy LLM server qua tunnel; phần còn lại chạy trên laptop Windows bằng Docker Compose (CONFIRMED). Xem [DEPLOYMENT §1.1](DEPLOYMENT.md#11-giai-đoạn-luận-văn-confirmed-11122026) | — | — | DEPLOYMENT |

## I. Đánh giá

**DEFERRED (12/12/2026).** Chưa chốt số lượng câu hỏi, tỷ lệ chia tập, rubric, người chấm hay cấu hình benchmark. Giữ nguyên tắc F-01 và G-05. Phiên riêng khi hệ thống đã chạy sẽ thiết kế tập đánh giá, benchmark, ablation và tối ưu hiệu năng. Không đổi dataset.

| ID | Câu hỏi | Ảnh hưởng | Đề xuất hiện tại | Liên quan |
|---|---|---|---|---|
| I-01 | Bộ câu hỏi đánh giá do ai xây, từ nguồn nào, quy mô bao nhiêu, chia tập thế nào? | Cao | **DEFERRED** | [EVALUATION](EVALUATION.md) |
| I-02 | Đánh giá thủ công độ đúng câu trả lời do ai chấm, bao nhiêu người, theo rubric nào? | Cao | **DEFERRED** | EVALUATION §6 |
| I-03 | Các hệ thống so sánh S0–S4 và ablation có đủ không? | TB | **DEFERRED** | EVALUATION §3 |
| I-04 | Ngưỡng của cổng kiểm tra trước khi kích hoạt release? | Thấp | **DEFERRED** | [EVALUATION §7](EVALUATION.md#7-cổng-kiểm-tra-release) |

## J. Triển khai và vận hành

| ID | Câu hỏi | Ảnh hưởng | Đề xuất hiện tại | Liên quan |
|---|---|---|---|---|
| J-01 | Ai vận hành hệ thống sau khi luận văn kết thúc? | TB | — | [DEPLOYMENT](DEPLOYMENT.md) |
| J-02 | ~~Ứng dụng mobile phân phối qua cửa hàng ứng dụng hay nội bộ?~~ **Đã xử lý (12/12/2026):** Web và Mobile đều là kênh chính thức; Android APK cài trực tiếp; chưa phát hành CH Play/App Store; iOS để sau; cùng Backend API, Agent, tài khoản, lịch sử, Memory; địa chỉ Backend cấu hình được; ký ứng dụng và cập nhật phiên bản để giai đoạn triển khai (CONFIRMED) | — | — | [TECH_STACK §7](TECH_STACK.md#7-mobile) |
| J-03 | ~~Tần suất sao lưu và thời hạn giữ bản sao lưu?~~ **Đã xử lý (12/12/2026):** `pg_dump` mỗi ngày, giữ 7 bản; Neo4j dựng lại từ snapshot, không dump riêng; bản lưu snapshot dài hạn tách khỏi vòng 7 bản (E-07); mã hóa bằng `age`, lưu ngoài volume đang chạy, khóa riêng có bản sao để khôi phục; script backup/restore phải áp dụng lại yêu cầu xóa trước khi mở truy cập; không WAL, không màn hình quản lý; tần suất và số bản giữ cấu hình được (CONFIRMED) | — | — | [DEPLOYMENT §4](DEPLOYMENT.md#4-sao-lưu-và-khôi-phục) |
| J-04 | ~~Dùng nền tảng CI nào?~~ **Đã xử lý (12/12/2026), cập nhật phạm vi (28/12/2026).** GitHub Actions chạy trên mọi pull request và khi push vào `master`. CI chạy lint, test, kiểm tra build và quét dependency. Không dùng máy CI riêng, không Continuous Deployment, không chạy LLM lớn trong CI thường. Kiểm tra cần model chạy riêng khi cần (CONFIRMED) | — | — | [DEPLOYMENT §6](DEPLOYMENT.md#6-ci) |

## K. Rủi ro và mâu thuẫn

### K.1. Mâu thuẫn giữa các yêu cầu

| ID | Mâu thuẫn | Ảnh hưởng | Hướng xử lý đề xuất |
|---|---|---|---|
| K-01 | Yêu cầu streaming và yêu cầu không hiển thị kết luận chưa kiểm chứng | Cao | **Đã xử lý hướng (11/12/2026):** chỉ stream tiến trình; nội dung chỉ hiển thị sau kiểm chứng (CONFIRMED). Phương án hiển thị: H1 cho MVP (F-04). Còn mở: độ trễ thực tế (H-03) |
| K-02 | Thiết kế cần đích staging tách khỏi đích phục vụ; Neo4j Community chỉ có một database người dùng và không có phân quyền chi tiết | Cao | **Đã xử lý:** Community với chiến lược R1' ([ADR-0005](adr/0005-release-hai-instance-neo4j.md)) |
| K-03 | ~~Định hướng Rust cho backend và thời gian có hạn của luận văn~~ **Đã xử lý:** chọn FastAPI ([ADR-0003](adr/0003-backend-python-fastapi.md)) | — | — |
| K-04 | Long-term Memory bắt buộc và yêu cầu không tự động lưu thông tin nhạy cảm | TB | **Đã xử lý hướng (12/12/2026):** LTM tự động nhưng chỉ theo danh sách loại được phép; người dùng xem/xóa trong Cài đặt tài khoản (G-03, G-07) |
| K-05 | Yêu cầu lưu nhiều thuộc tính và liên kết văn bản và yêu cầu không can thiệp dataset | TB | Hệ thống chỉ nêu nhu cầu thông tin; dataset quyết định cách cung cấp (B-05) |
| K-15 | ADMIN có đầy đủ chức năng, trong khi phương án tách người xác nhận và người kích hoạt release cần hai người khác nhau | TB | **Đã xử lý (C-01):** không áp dụng four-eyes ở giai đoạn luận văn |
| K-17 | Cloud API có thể nhận nhầm dữ liệu thật từ lịch sử hoặc retrieval | TB | **Cập nhật 12/12/2026.** Chỉ dùng bộ thử riêng được phép gửi ra ngoài, bao gồm ngữ cảnh và căn cứ. Tách kho thử khỏi môi trường phục vụ người dùng ([ADR-0001](adr/0001-hai-che-do-mo-hinh.md)). |
| K-18 | Dataset mới là danh mục và liên kết: chưa tải tệp, chưa OCR, chưa chuẩn hóa; khoảng một nửa số trang PDF là ảnh quét (phía dataset). Đây là đường găng của tích hợp P2 trên dữ liệu thật | Cao | Thu hẹp tập văn bản cho MVP; chốt sớm yêu cầu tối thiểu ([KG_BUILDER §3.1](KG_BUILDER.md#31-hiện-trạng-dataset-sơ-bộ-quan-sát-ngày-11122026)) |
| K-20 | Colab Pro không phải máy chủ: phiên có giới hạn thời gian và bị ngắt khi rảnh, địa chỉ endpoint đổi mỗi phiên, phải tải lại trọng số mô hình, loại GPU không đảm bảo. Điều khoản Colab cấm "web service offerings not related to interactive compute", nên mở endpoint qua tunnel là vùng xám | Cao | Chỉ bật Colab khi chạy đánh giá và demo; endpoint cấu hình được; cache trọng số trên Drive |
| K-19 | Dataset có thể gồm tài liệu xin trực tiếp từ pháp chế, có hạn chế công bố hoặc chứa dữ liệu cá nhân, trái với tiền đề "dataset công khai" của ADR-0002 | TB | **Đã xử lý (11/12/2026):** chỉ đưa vào tài liệu được phép phổ biến cho toàn bộ người dùng; Builder kiểm tra quyền sử dụng ở bước tiếp nhận; quyền gửi Cloud API tách riêng; giữ ADR-0002 (CONFIRMED, [ADR-0002](adr/0002-khong-phan-quyen-van-ban.md#làm-rõ-phạm-vi-confirmed-11122026-k-19)) |
| K-16 | Must-have gồm nhiều chức năng pháp lý phức tạp (chuyển tiếp, điều kiện áp dụng, quy trình, memory) trong thời gian luận văn có hạn (tháng 3/2027) | Cao | **Đã xử lý hướng (C-08):** Must chỉ ở mức tối thiểu; mốc kiểm tra 15/01/2027 với thứ tự hạ cấp ([FUNCTIONAL_DESIGN §4.3](FUNCTIONAL_DESIGN.md#43-điều-kiện-giữ-phạm-vi-must-have)) |
| K-21 | Story 92 và [ADR-0005](adr/0005-release-hai-instance-neo4j.md) kỳ vọng rollback trong vài giây. Theo R1', instance rảnh bị tắt nên rollback luôn khởi động lạnh rồi kiểm hash toàn đồ thị. Ticket 10 đo 14,20 giây đến dấu đổi con trỏ và 17,40 giây toàn yêu cầu trên dữ liệu tổng hợp ([bằng chứng](../.scratch/ctu-ai-assistant-mvp/evidence/10/README.md#thời-gian-rollback)). Chi phí hash tăng theo kích thước đồ thị | TB | **TBD, chờ tác giả.** Phương án: chấp nhận số đo và sửa kỳ vọng; giữ bản trước chạy ấm một thời gian sau kích hoạt (đổi R1'); hoặc đo lại trên dữ liệu thật trước khi quyết. Liên quan H-03 |

### K.2. Rủi ro

| ID | Rủi ro | Ảnh hưởng | Giảm thiểu đề xuất |
|---|---|---|---|
| K-06 | Dataset thiếu ngày hiệu lực hoặc tác động pháp lý, làm suy luận theo thời gian không đáng tin | Cao | Hệ thống trả `UNKNOWN` và cảnh báo; LEGAL_OFFICER khai báo tác động bổ sung trên hệ thống (B-03, B-04) |
| K-07 | Phần cứng không đủ chạy mô hình đủ chất lượng tiếng Việt | Cao | Đo sớm; mô hình theo vai trò; quantization (H-01) |
| K-08 | Người dùng coi câu trả lời là tư vấn pháp lý chính thức | Cao | Khuyến cáo trong câu trả lời; luôn kèm căn cứ; hướng tới đơn vị có thẩm quyền (F-08) |
| K-09 | ~~Phân quyền văn bản thực tế phức tạp hơn ba mức đề xuất~~ | — | **Không còn áp dụng** theo C-02 ([ADR-0002](adr/0002-khong-phan-quyen-van-ban.md)) |
| K-10 | Không đủ người chấm có chuyên môn | TB | **DEFERRED** cùng I-02 |
| K-11 | Prompt injection gián tiếp qua nội dung văn bản | TB | Công cụ chỉ đọc; tách dữ liệu và chỉ thị; bộ kiểm thử đối kháng |
| K-12 | Benchmark công khai về embedding tiếng Việt cho kết quả mâu thuẫn và không thuộc miền văn bản CTU | TB | **DEFERRED** cùng F-02. Khi thực nghiệm, đo lại trên dữ liệu CTU |
| K-13 | Agent nhiều bước làm tăng độ trễ trên GPU dùng chung | TB | Đường trực tiếp; hạn mức; admission control |
