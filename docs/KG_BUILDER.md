# Kiến trúc Knowledge Graph Builder

Trạng thái: **DRAFT** · Nhãn trạng thái theo [README](../README.md#quy-ước-trạng-thái-quyết-định).

> Giai đoạn hiện tại chỉ xác định **trách nhiệm và ranh giới**. Không thiết kế chi tiết pipeline thu thập hoặc xử lý dataset (CONFIRMED).

## 1. Vai trò và ranh giới

Native Knowledge Graph Builder là quy trình **do dự án tự xây dựng** (CONFIRMED định hướng; thiết kế chi tiết PROPOSED), nhận **dữ liệu đã được chuẩn bị**, dựng đồ thị trên đích staging, xác minh và tạo Graph Release. Các thành phần tự xây dựng gồm Schema Manager, GraphPlan, Native Writer, Verification và Graph Release (xem [ARCHITECTURE.md §2.3](ARCHITECTURE.md#23-thành-phần-tự-xây-dựng)).

| Builder làm | Builder không làm |
|---|---|
| Kiểm tra dữ liệu đầu vào theo hợp đồng | Thu thập, OCR, parsing, chuẩn hóa văn bản thô |
| Quản lý schema đồ thị và index | Trả lời câu hỏi |
| Lập GraphPlan có hash | Ghi vào release đang phục vụ |
| Entity resolution và cấp định danh ổn định | Nhận Cypher từ LLM hoặc từ giao diện |
| Tạo embedding qua Model Provider Abstraction | Tự kích hoạt release |
| Ghi node, readback, ghi quan hệ, xác minh | Tự sửa nội dung pháp lý khi phát hiện lỗi (chỉ báo lỗi) |
| Tạo release descriptor và báo cáo xác minh | |

Chatbot chỉ dùng dữ liệu đã xác minh và phát hành theo quy trình được thống nhất (CONFIRMED). Quy trình phê duyệt: [FUNCTIONAL_DESIGN §2.2](FUNCTIONAL_DESIGN.md#22-quyền-phê-duyệt-nghiệp-vụ) (CONFIRMED).

## 2. Luồng xử lý

```mermaid
flowchart TD
    IN["Snapshot dữ liệu đã chuẩn bị<br/>(manifest + hash)"] --> VAL["1. Validate input<br/>theo hợp đồng tiếp nhận"]
    SM["Schema Manager<br/>(schema contract có version)"] --> MAP
    VAL --> MAP["2. Mapping<br/>bản ghi → node/quan hệ ứng viên"]
    MAP --> ER["3. Entity resolution<br/>+ cấp định danh ổn định"]
    ER --> PLAN["4. GraphPlan<br/>thứ tự chuẩn + plan hash"]
    PLAN --> EMB["5. Embedding<br/>(model id + dimension ghi vào plan)"]
    EMB --> PRE["6. Preflight<br/>đích staging, phạm vi, GraphLock"]
    PRE --> WN["7. Ghi node theo lô<br/>(transaction, idempotent)"]
    WN --> RB["8. Readback barrier node"]
    RB --> WR["9. Ghi quan hệ"]
    WR --> VER["10. Xác minh<br/>cấu trúc, thời gian, provenance,<br/>index, câu hỏi năng lực"]
    VER --> REL["11. Release descriptor<br/>(bất biến)"]
    REL --> REV["12. Xác nhận nội dung<br/>(LEGAL_OFFICER hoặc ADMIN)"]
    REV --> ACT["13. Kích hoạt release<br/>(ADMIN)"]
```

Nguyên tắc ghi ở các bước 6–9: chỉ nhận GraphPlan đã kiểm; Cypher có tham số; ghi node trước quan hệ; quan hệ chỉ ghi sau khi readback node đạt; lỗi trong lô thì rollback giao dịch; thử lại phải idempotent; GraphLock chỉ cho một writer trên một đích ([Neo4j Python Driver — Transactions](https://neo4j.com/docs/python-manual/current/transactions/)).

## 3. Hợp đồng tiếp nhận dữ liệu (mức khái niệm)

PROPOSED. Đây là **những thông tin Builder cần**, không phải định dạng dataset. Định dạng, schema và cấu trúc cuối cùng của dataset do tác giả quyết định riêng (CONFIRMED).

| Nhóm | Thông tin Builder cần | Bắt buộc |
|---|---|---|
| Manifest | Danh sách văn bản trong snapshot, hash từng tệp, phiên bản hợp đồng | Có |
| Văn bản | Định danh, loại, số ký hiệu, trích yếu, cơ quan ban hành, ngày ban hành, ngày hiệu lực, ngày hết hiệu lực (nếu có) | Có (một số trường có thể rỗng kèm lý do) |
| Cấu trúc | Cây đơn vị (chương, mục, điều, khoản, điểm, phụ lục) với nguyên văn và định vị nguồn | Có |
| Phiên bản | Nếu có: các phiên bản theo thời gian; nếu không: chỉ phiên bản gốc | Tùy dataset |
| Tác động | Văn bản/điều khoản gây tác động, đích tác động, loại, ngày áp dụng | Nên có |
| Quan hệ khác | Căn cứ, dẫn chiếu, hướng dẫn, ban hành kèm theo | Nên có |
| Tổ chức, đối tượng, quy trình | Nhãn hoặc liên kết tới đơn vị, đối tượng, quy trình | Tùy dataset (TBD) |
| Thông tin liên hệ đơn vị | Điện thoại, email, địa chỉ của đơn vị (C-11) | Nên có; thiếu thì chỉ nêu tên đơn vị |
| Provenance | Tệp nguồn, trang, vị trí, phương pháp trích xuất | Có |
| Quyền sử dụng | Quyền phổ biến cho toàn bộ người dùng và quyền công bố metadata. Bộ thử Cloud API được chọn riêng theo ADR-0001. | Có |

Kiểm tra quyền sử dụng (CONFIRMED 11/12/2026, K-19): ở bước 1, Builder loại khỏi Graph Release và vector index mọi tài liệu bị hạn chế hoặc **chưa xác định** quyền sử dụng. Nếu metadata được phép công bố, Builder chỉ giữ metadata (không có nguyên văn, không tạo chunk); nếu không, bỏ hẳn. Quyền sử dụng nội bộ không cho phép suy ra quyền gửi tới Cloud API. Kiểm soát Cloud API bằng bộ thử riêng, không yêu cầu thêm trường cho dataset. Thông tin quyền có thể lấy từ dataset hoặc do tác giả khai báo kèm snapshot; cách khai báo cụ thể là TBD, không thay đổi dataset.

### 3.1. Hiện trạng dataset sơ bộ (quan sát ngày 11/12/2026)

Nguồn: danh mục `CTU-pham-vi-dataset-nguon-thu-thap.html` và bản bàn giao rà soát cùng ngày của tác giả (ngoài repo, chưa chốt). Đây là dữ kiện quan sát được, không phải quyết định về dataset.

| Khía cạnh | Hiện trạng |
|---|---|
| Giai đoạn | Mới **thu thập danh mục và liên kết**: chưa tải tệp về, chưa OCR, chưa chuẩn hóa. Tác giả sẽ chuẩn hóa (dự kiến ra Markdown và JSON) rồi mới đưa vào Builder |
| Bản chất | **Danh mục nguồn ở mức hồ sơ văn bản**, chưa có toàn văn tách điều khoản. 857 hồ sơ, 802 trong phạm vi: 239 văn bản pháp luật bên ngoài, 65 quy chế/quy định CTU, 93 văn bản nội bộ khác, 157 quy trình/hướng dẫn, 192 biểu mẫu/phụ lục |
| Định danh | Dataset cấp mã hồ sơ (`F001`, `CTU-427`, `S036`…), có `legacyIds` khi gộp hồ sơ |
| Metadata cấp văn bản | Có số ký hiệu ở khoảng 51% hồ sơ, ngày ban hành 52%, ngày hiệu lực 37%, cơ quan ban hành 54%. Ngày ghi lẫn hai định dạng (`dd/mm/yyyy`, ISO). Tình trạng hiệu lực phần lớn là văn bản tự do; 258/857 đã xác nhận |
| Đối tượng, phạm vi | Nhãn `audience` cấp văn bản (dùng chung, giảng viên, chuyên viên, quản lý, viên chức, người lao động hợp đồng…); `applies` và `transition` là văn bản tự do |
| Chủ đề | 31 chủ đề trong 4 nhánh nhu cầu; 17 tình huống hỏi kèm câu trả lời tham chiếu |
| Quan hệ | 1.032 cạnh giữa hồ sơ: căn cứ 574, văn bản gốc của biểu mẫu 113, dẫn chiếu 110, thay thế 70, sửa đổi bổ sung 43, chuyển tiếp 19, hướng dẫn thi hành 12, bãi bỏ 9, hợp nhất 9. 792 cạnh có vị trí dạng chữ tự do ("Khoản 2 Điều 140", "phần căn cứ, trang 1") |
| Tệp nguồn | 625 tệp: PDF 418, DOC 122, DOCX 66, còn lại xls, ảnh, nén. Trên 262 PDF đã kiểm: 2.847 trang, chỉ 1.321 trang có lớp chữ, phần còn lại là ảnh quét cần OCR |
| Thông tin liên hệ đơn vị | Gần như chưa có |
| Tài liệu cần xin trực tiếp | 22 hồ sơ; có câu hỏi mở về "tài liệu nội bộ có hạn chế công bố hoặc dữ liệu cá nhân" |

### 3.2. Ánh xạ quan hệ trong danh mục (CONFIRMED 11/12/2026, E-04)

Nguyên tắc ánh xạ phía Builder; không thay đổi dataset. Khi chưa xác định được ánh xạ chính xác, **giữ nguyên nhãn quan hệ gốc** (cạnh nguồn chưa phân loại, không dùng để suy luận hiệu lực) và đánh dấu cần xác minh; không tự suy diễn.

| Quan hệ trong danh mục | Trong schema |
|---|---|
| Căn cứ | `BASED_ON` |
| Dẫn chiếu / Dẫn chiếu điều khoản | `CITES` cấp văn bản / cấp điều khoản |
| Hướng dẫn thi hành | `GUIDES` |
| Hợp nhất | `CONSOLIDATES`; không tạo tác động hiệu lực |
| Văn bản gốc của biểu mẫu | `ATTACHED_TO` hoặc `ISSUES_FORM` tùy căn cứ (xem dưới) |
| Biểu mẫu sử dụng | `USES_FORM`; chỉ thành `REQUIRES_FORM` khi có căn cứ bắt buộc |
| Ban hành quy trình | `Procedure` có `SOURCED_FROM` tới văn bản ban hành |
| Chuyển tiếp | `TransitionRule` |
| Sửa đổi bổ sung | `LegalEffect` AMEND hoặc SUPPLEMENT; chưa tách được thì giữ `source_label`, chờ xác minh |
| Thay thế / Thay thế một phần | `LegalEffect` REPLACE, `scope` DOCUMENT / UNIT |
| Bãi bỏ / Bãi bỏ một phần | `LegalEffect` REPEAL, `scope` DOCUMENT / UNIT |
| Vị trí dạng chữ tự do ("Khoản 2 Điều 140") | Chỉ dùng để xác định điều khoản đích khi khớp được cấu trúc; không khớp thì `scope` `UNDETERMINED` |

Bốn quan hệ của biểu mẫu được phân biệt:

| Quan hệ | Ý nghĩa |
|---|---|
| `ATTACHED_TO` | Biểu mẫu đính kèm văn bản hoặc điều khoản |
| `ISSUES_FORM` | Văn bản ban hành biểu mẫu (biểu mẫu có giá trị theo văn bản đó) |
| `USES_FORM` | Quy trình hoặc bước có dùng biểu mẫu, không bắt buộc |
| `REQUIRES_FORM` | Biểu mẫu bắt buộc; **chỉ dùng khi có căn cứ** quy định bắt buộc |

Builder đặt một **adapter** giữa dataset và hợp đồng nội bộ. Khi định dạng dataset thay đổi, chỉ adapter thay đổi.

## 4. Thành phần

Mọi thành phần dưới đây do dự án tự xây dựng; Builder chỉ dùng thư viện client của Neo4j và Model Provider Abstraction của hệ thống.

| Thành phần | Trách nhiệm | Ghi chú |
|---|---|---|
| Schema Manager | Lưu schema contract có version (nhãn node, kiểu quan hệ, thuộc tính, ràng buộc, index, allowlist cho traversal); tính `schema_fingerprint`; áp dụng ràng buộc và index lên đích staging | Định dạng contract (JSON, YAML, Pydantic) là TBD |
| Input Validator | Kiểm hợp đồng, hash, trường bắt buộc, khoảng thời gian hợp lệ (`effective_from` không sau `effective_to`), tham chiếu tồn tại | Báo lỗi theo từng bản ghi |
| Mapping | Chuyển bản ghi thành node và quan hệ ứng viên | |
| Entity Resolution | Gộp tham chiếu trùng: cùng một văn bản được nêu theo nhiều cách ("Quyết định số …", "Quy chế … ban hành kèm theo…"); khớp tên đơn vị với cây tổ chức; khớp dẫn chiếu "Điều 5 Quy chế này" với đơn vị cụ thể | Quy tắc xác định trước; dùng LLM chỉ để gợi ý, kết quả phải được người xác nhận (EXPERIMENTAL) |
| Identity Manager | Cấp và giữ định danh ổn định qua các snapshot (xem [DATABASE_DESIGN.md §3](DATABASE_DESIGN.md#3-định-danh-ổn-định)) | Định danh không đổi khi nội dung không đổi |
| GraphPlan | Danh sách node và quan hệ dự kiến theo thứ tự chuẩn, hash; dùng để đối soát sau ghi | |
| Embedding | Tạo vector cho nội dung cần tìm kiếm ngữ nghĩa; ghi `model_id`, `dimension`, tham số chuẩn hóa | Embedding gắn với release; đổi model embedding nghĩa là release mới |
| Native Writer | Ghi theo lô bằng Neo4j Python Driver, `MERGE` theo định danh, giao dịch có giới hạn | Chỉ ghi vào đích staging |
| Verification & Readback | Đếm node và quan hệ so với GraphPlan; kiểm từng mẫu; kiểm ràng buộc thời gian (không có hai phiên bản chồng lấn của cùng một đơn vị, trừ khi được giải thích); kiểm mọi node pháp lý có provenance; kiểm index ONLINE; chạy bộ câu hỏi năng lực | Kết quả lưu thành báo cáo |
| Graph Release | Tạo descriptor, quản lý trạng thái, kích hoạt, rollback | Descriptor lưu ở PostgreSQL |

## 5. Vòng đời release

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Validated: input + schema đạt
    Validated --> Planned: GraphPlan đạt
    Planned --> Writing: đích + phạm vi + lock đạt
    Writing --> Readback: đã ghi
    Readback --> Verified: dữ liệu, vector, provenance đạt
    Readback --> Failed: sai lệch
    Verified --> Approved: LEGAL_OFFICER hoặc ADMIN xác nhận nội dung
    Approved --> Active: ADMIN kích hoạt
    Active --> Retired: release mới thay thế
    Retired --> Active: rollback
    Failed --> [*]
```

Release descriptor (PROPOSED) gồm: `release_id`, snapshot hash, schema fingerprint, plan hash, embedding model và dimension, cấu hình full-text index (analyzer, phiên bản bộ tách từ và từ điển thuật ngữ nếu có — F-06), trạng thái index, số node và quan hệ, báo cáo xác minh, người và thời điểm phê duyệt, người và thời điểm kích hoạt, phiên bản mã Builder.

## 6. Chiến lược Graph Release

Neo4j Community Edition chỉ có **một database người dùng** và chỉ hỗ trợ sao lưu offline; Enterprise Edition hỗ trợ nhiều database và sao lưu online ([Neo4j Operations Manual](https://neo4j.com/docs/operations-manual/current/introduction/)). Thiết kế cần đích staging tách khỏi đích phục vụ, nên cần chọn một trong các phương án:

| Phương án | Mô tả | Ưu | Nhược | Trạng thái |
|---|---|---|---|---|
| R1. Blue/green theo container | Hai (hoặc nhiều) instance Neo4j Community; Builder dựng trên instance rảnh; kích hoạt bằng cách chuyển AI Service sang instance mới | Cách ly thật; rollback nhanh nếu instance cũ còn | Gấp đôi RAM; cần quản lý nhiều volume | Thay bằng R1' |
| **R1'. Như R1, instance rảnh tắt khi không dùng** | Instance rảnh chỉ bật khi build hoặc rollback; mỗi instance giới hạn bộ nhớ nhỏ | Như R1, không tốn RAM khi không build | Rollback mất vài giây để khởi động instance | **CONFIRMED** ([ADR-0005](adr/0005-release-hai-instance-neo4j.md)) |
| R2. Namespace theo release trong một database | Mọi node có `release_id`; truy vấn luôn lọc theo release | Một instance | Mọi truy vấn và index phải lọc; dễ rò rỉ giữa release; dữ liệu phình | Không khuyến nghị |
| R3. Enterprise multi-database | Mỗi release một database | Cách ly theo database, có phân quyền chi tiết | Cần giấy phép phù hợp | Loại (dùng Community, D-02) |
| R4. Dump/load | Dựng trên staging, dump, load vào instance phục vụ | Một instance phục vụ | Có thời gian dừng; rollback chậm | Dự phòng |

## 7. Cập nhật gia tăng

PROPOSED: với quy mô văn bản của một trường, **dựng lại toàn bộ** release từ snapshot là đơn giản và dễ kiểm chứng nhất. Cập nhật gia tăng chỉ tối ưu bước tốn kém:

- Tái sử dụng embedding của đơn vị có nội dung (hash) không đổi và cùng model embedding.
- Chỉ chạy entity resolution và xác minh sâu cho phần thay đổi; vẫn chạy kiểm tra toàn cục.
- Báo cáo khác biệt (diff) giữa release mới và release đang phục vụ để LEGAL_OFFICER hoặc ADMIN rà soát: văn bản mới, phiên bản mới, tác động mới, quan hệ bị mất.

Ghi gia tăng trực tiếp lên release đang phục vụ không được phép.

## 8. Rollback

- Kích hoạt lại release trước đó đã ở trạng thái `Retired` (R1': khởi động và chuyển lại instance cũ).
- Câu trả lời sinh ra trong thời gian release lỗi được đánh dấu theo `release_id` để rà soát.
- Lưu giữ release cũ (CONFIRMED, E-07, [DATABASE_DESIGN §4](DATABASE_DESIGN.md#4-phân-biệt-các-loại-thời-gian)): descriptor mọi release giữ trong PostgreSQL; vùng đang chạy giữ snapshot của hai release gần nhất (cấu hình được), nên luôn còn ít nhất một release trước release đang phục vụ; snapshot cũ hơn nén, mã hóa, lưu riêng, giữ khi còn hội thoại tham chiếu `release_id`.

## 9. Quyền

- Neo4j Community không có phân quyền theo vai trò chi tiết, nên không thể dựa vào tài khoản "chỉ đọc" trong cùng một instance. Cách ly được đặt ở kiến trúc (theo [SECURITY.md §5](SECURITY.md#5-bảo-mật-dịch-vụ-và-dữ-liệu)): Builder chỉ có kết nối tới instance staging; AI Service chỉ có kết nối tới instance đang active và chỉ chạy mẫu truy vấn đã đăng ký trong giao dịch đọc (chiến lược R1').
- Builder được chạy qua job do backend tạo, không có endpoint công khai. Vai trò được tạo job: ADMIN và LEGAL_OFFICER (CONFIRMED, C-06).
- Mọi lần chạy, phê duyệt, kích hoạt, rollback được ghi audit.

## 10. Phụ thuộc dataset

Trong môi trường test cô lập, adapter test được cấp fixture giả lập để dựng snapshot, ghi và xác minh Knowledge Graph, tạo Graph Release thử nghiệm cho luồng hỏi đáp đầu-cuối. Giữ nguyên các bước kiểm tra và phê duyệt. Không chuyển dữ liệu hay release thử sang hệ thống phục vụ người dùng. Xem [SCOPE](SCOPE.md#dataset-là-phụ-thuộc-bên-ngoài).

TBD: định dạng snapshot; cách nhận diện phiên bản; mức chi tiết tác động; nguồn của cơ cấu tổ chức; có hay không nhãn đối tượng, điều kiện, quy trình. Danh sách đầy đủ ở [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md#b-dataset-và-tiếp-nhận-dữ-liệu).
