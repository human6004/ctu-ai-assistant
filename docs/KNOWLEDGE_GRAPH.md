# Thiết kế Knowledge Graph sơ bộ

Trạng thái: **DRAFT** · Nhãn trạng thái theo [README](../README.md#quy-ước-trạng-thái-quyết-định).

> Danh sách Node, Relationship và Property dưới đây **chỉ mang tính định hướng**, chưa phải schema cuối cùng. Chưa tạo dữ liệu đồ thị thực tế. Các ví dụ dùng tên giả định như "Văn bản A", "Điều 5" chỉ để minh họa cấu trúc, không phải nội dung pháp luật.

## 1. Mục tiêu

Định hướng **Temporal Legal Knowledge Graph** (CONFIRMED) hỗ trợ:

1. Lần theo căn cứ pháp lý và dẫn chiếu.
2. Quản lý hiệu lực, hiệu lực từng phần và điều khoản chuyển tiếp.
3. Xác định đối tượng, đơn vị và điều kiện áp dụng.
4. Phân biệt quy định chung của CTU với quy định riêng của đơn vị.
5. Hướng dẫn quy trình nghiệp vụ có căn cứ; xác định đơn vị có chức năng, nhiệm vụ liên quan.
6. Truy nguyên mọi tri thức pháp lý quan trọng về nguồn.

### 1.1. Nguyên tắc xây dựng schema (CONFIRMED 11/12/2026)

- **Schema pháp lý tổng quát** cho toàn bộ phạm vi nghiệp vụ CTU, không thiết kế riêng cho một nhóm chủ đề.
- Giai đoạn này chỉ chốt **schema khái niệm**. Schema vật lý (thuộc tính, kiểu dữ liệu, index cụ thể) chốt sau khi chạy thử. Không thiết kế lại dataset; dataset do tác giả xây dựng riêng.
- **Tập thử ban đầu**: nhóm nghỉ phép, thai sản, định mức giờ giảng; bổ sung văn bản đại diện về công tác phí, quy trình có biểu mẫu, cơ cấu tổ chức, chức năng nhiệm vụ, văn bản sửa đổi và thay thế.
- **Chọn mẫu theo độ đa dạng** của cấu trúc và quan hệ pháp lý, không theo số lượng hồ sơ. Tập thử phải bao phủ: cấu trúc văn bản, phiên bản, căn cứ, dẫn chiếu, hiệu lực, điều khoản chuyển tiếp, đối tượng áp dụng, tổ chức, quy trình, biểu mẫu.
- Sau khi schema chạy đúng trên tập thử (đạt các câu hỏi năng lực ở §9), mở rộng cho toàn bộ dataset.

## 2. Năm nhóm tri thức

```mermaid
flowchart LR
    subgraph G1["1. Văn bản pháp lý"]
        LD["LegalDocument"] --> LU["LegalUnit"] --> LUV["LegalUnitVersion"]
        LUV --> SF["SourceFragment"]
    end
    subgraph G2["2. Hiệu lực và thời gian"]
        LE["LegalEffect"]
        TR["TransitionRule"]
    end
    subgraph G3["3. Cơ cấu tổ chức, chức năng nhiệm vụ"]
        ORG["Organization"]
    end
    subgraph G4["4. Đối tượng và điều kiện"]
        SUB["Subject"]
        AC["ApplicabilityCondition"]
    end
    subgraph G5["5. Nghiệp vụ và quy trình"]
        PR["Procedure"] --> PS["ProcedureStep"]
        TP["Topic"]
    end
    LE --> LU
    TR --> LUV
    LUV --> SUB
    LUV --> ORG
    PS --> ORG
    PR --> LUV
```

## 3. Văn bản và cấu trúc văn bản

### 3.1. Mô hình phiên bản: ưu tiên mức điều khoản

Tham khảo mô hình FRBR trong Akoma Ntoso và ELI, và hướng mô hình hóa LRMoo cho chuẩn mực pháp lý (Work trừu tượng tách khỏi Expression có phiên bản) [(SAT-Graph RAG, 2025)](https://arxiv.org/abs/2505.00039), [(LRMoo-based legal KG, 2025)](https://arxiv.org/html/2506.07853v3).

**Nguyên tắc khái niệm (CONFIRMED 11/12/2026, E-01; kiểm chứng trên tập thử trước khi chốt schema vật lý):**

1. **Phiên bản quản lý ở mức điều khoản** bằng `LegalUnitVersion`. Không bắt buộc tạo `DocumentVersion` sau mỗi lần sửa đổi.
2. **Cấp văn bản vẫn có lịch sử hiệu lực và tác động pháp lý**: `LegalEffect` có thể nhắm vào cả `LegalDocument` (thay thế, bãi bỏ toàn văn bản, hết hiệu lực), không chỉ nhắm vào điều khoản.
3. **Hỗ trợ thay đổi cấu trúc và số thứ tự**: định danh `LegalUnit` không phụ thuộc số thứ tự; số và nhãn ("Điều 5", "Khoản 2") thuộc về từng `LegalUnitVersion`. Bổ sung điều khoản mới tạo `LegalUnit` mới; bãi bỏ kết thúc phiên bản hiện hành mà không có phiên bản kế tiếp; đánh số lại tạo phiên bản mới với nhãn mới.
4. Bao phủ: bổ sung, bãi bỏ, thay thế, sửa đổi, điều khoản chuyển tiếp (§4.3), đối tượng và điều kiện áp dụng (§5) gắn theo phiên bản.
5. **Truy nguyên bắt buộc**: mọi `LegalUnitVersion` có `SOURCED_FROM` tới đoạn nguồn và liên kết tới tác động tạo ra nó (`PRODUCES` từ `LegalEffect`; phiên bản ban đầu gắn với việc ban hành văn bản gốc).
6. **Không tự sinh nội dung sửa đổi chưa xác minh**. Khi văn bản sửa đổi ghi nguyên văn nội dung mới, phiên bản mới lấy đúng nguyên văn đó. Khi chỉ ghi kiểu "thay cụm từ X bằng Y", nội dung ghép do hệ thống tạo phải được đánh dấu và xác minh trước khi dùng; chưa xác minh thì câu trả lời trích cả điều khoản gốc lẫn điều khoản sửa đổi.
7. **Mở rộng khi cần**: giữ khả năng thêm `DocumentVersion` hoặc snapshot toàn văn, đặc biệt cho văn bản hợp nhất. Phải phân biệt **văn bản hợp nhất được công bố** (có nguồn chính thức, là một `LegalDocument` có quan hệ `CONSOLIDATES`) với **nội dung do hệ thống tự tổng hợp** (chỉ hỗ trợ đọc, không dùng làm căn cứ, luôn ghi rõ là bản tổng hợp).

| Mức | Node | Ý nghĩa |
|---|---|---|
| Work | `LegalDocument`, `LegalUnit` | Văn bản, điều khoản ở mức trừu tượng; định danh không đổi |
| Expression | `LegalUnitVersion` (bắt buộc); `DocumentVersion` (mở rộng, không bắt buộc) | Nội dung trong một khoảng hiệu lực |
| Manifestation/Item | `SourceFragment` (+ tệp gốc trong File Storage) | Vị trí nguyên văn trong tệp cụ thể |

Lý do:

- Khi Điều 5 được sửa từ ngày D, tạo `LegalUnitVersion` mới cho Điều 5, giữ nguyên phiên bản cũ. Không mất lịch sử (NFR-DT-01).
- Trích dẫn trỏ tới phiên bản cụ thể, nên câu trả lời cũ vẫn kiểm chứng được.
- Dataset hiện ghi sửa đổi bằng văn bản riêng, chỉ có ít văn bản hợp nhất ([KG_BUILDER §3.1](KG_BUILDER.md#31-hiện-trạng-dataset-sơ-bộ-quan-sát-ngày-11122026)); dựng `DocumentVersion` cho mỗi lần sửa sẽ nặng mà câu hỏi thực tế ít khi cần toàn văn tại một ngày.

### 3.2. Cấu trúc

```mermaid
flowchart TD
    D["LegalDocument: Văn bản A"] -->|HAS_UNIT| C["LegalUnit: Chương II"]
    C -->|HAS_CHILD| U5["LegalUnit: Điều 5"]
    U5 -->|HAS_CHILD| K2["LegalUnit: Khoản 2"]
    K2 -->|HAS_VERSION| K2a["LegalUnitVersion: Khoản 2@D1"]
    K2 -->|HAS_VERSION| K2b["LegalUnitVersion: Khoản 2@D2"]
    E["LegalEffect: AMEND từ D2"] -->|TERMINATES| K2a
    E -->|PRODUCES| K2b
    K2a -->|SOURCED_FROM| SFa["SourceFragment (Văn bản A)"]
    K2b -->|SOURCED_FROM| SFb["SourceFragment (Văn bản B)"]
```

### 3.3. Văn bản hành chính của CTU

Nhận định: phần lớn văn bản nội bộ của CTU là văn bản hành chính theo Nghị định 30/2020/NĐ-CP, không phải VBQPPL. Mẫu phổ biến là **một quyết định ban hành kèm theo một quy chế hoặc quy định**; điều khoản hiệu lực và trách nhiệm thi hành nằm trong quyết định, còn nội dung nằm trong văn bản kèm theo. Trong danh mục, hai phần thường chung một hồ sơ và một tệp.

**Nguyên tắc (CONFIRMED 11/12/2026, E-02; mức khái niệm):**

- Quyết định và quy chế kèm theo là **hai `LegalDocument`** nối bằng `PROMULGATES` (quyết định → văn bản ban hành kèm theo).
- Hai thực thể có **định danh nội bộ riêng**, dùng chung `SourceFile` nhưng có `SourceFragment` riêng. Không tự tạo số hiệu văn bản chính thức cho văn bản kèm theo.
- Hai thực thể này **cùng xuất phát từ một hồ sơ nguồn**; hệ thống không coi chúng là hai hồ sơ nguồn độc lập (giữ liên kết về mã hồ sơ của dataset).
- **Hiệu lực**: ưu tiên điều khoản hiệu lực riêng của văn bản kèm theo nếu có; nếu không, chỉ kế thừa hiệu lực từ quyết định khi có căn cứ rõ ràng trong quyết định; chưa đủ căn cứ thì `UNKNOWN`. Nguồn xác định hiệu lực luôn truy nguyên được (`SourceFragment` của điều khoản hiệu lực).
- `LegalEffect` của văn bản sửa đổi, bổ sung, thay thế nhắm **trực tiếp vào điều khoản của quy chế**.
- **Không mặc định mọi tài liệu kèm theo là `LegalDocument`**: quy chế, quy định kèm theo là `LegalDocument`; phụ lục chứa nội dung quy định là `LegalUnit` APPENDIX; biểu mẫu là `Form` (§6.1).

Thuộc tính phân loại đề xuất trên `LegalDocument`: `document_class` (NORMATIVE, ADMINISTRATIVE), `document_type` (Luật, Nghị định, Thông tư, Quyết định, Quy chế, Quy định, Hướng dẫn, Thông báo…), `issuer_level` (Trung ương, Bộ, Trường, Đơn vị), `issuer_scope` (EXTERNAL, CTU, UNIT).

## 4. Mô hình hiệu lực và thời gian

### 4.1. Tác động pháp lý là node

PROPOSED. Thay vì chỉ có cạnh `AMENDS` giữa hai văn bản, mỗi tác động được biểu diễn bằng node `LegalEffect`:

```mermaid
flowchart LR
    SRC["LegalUnitVersion<br/>Điều 1 của Văn bản B<br/>(điều khoản gây tác động)"] -->|CAUSES| E["LegalEffect<br/>type: AMEND<br/>effective_from: D2"]
    E -->|TARGETS| T["LegalUnit: Khoản 2 Điều 5<br/>Văn bản A"]
    E -->|TERMINATES| OLD["LegalUnitVersion: Khoản 2@D1"]
    E -->|PRODUCES| NEW["LegalUnitVersion: Khoản 2@D2"]
    B["LegalDocument: Văn bản B"] -.->|AMENDS<br/>(cạnh dẫn xuất)| A["LegalDocument: Văn bản A"]
```

**Loại tác động (CONFIRMED 11/12/2026, E-04; mức khái niệm):**

| Loại | Ý nghĩa | Quy tắc |
|---|---|---|
| AMEND | Sửa nội dung | Tạo `LegalUnitVersion` mới khi nội dung mới đã xác minh |
| SUPPLEMENT | Bổ sung nội dung hoặc điều khoản mới | Có thể tạo `LegalUnit` mới |
| REPLACE | Thay thế | Cấp văn bản hoặc cấp điều khoản |
| REPEAL | Bãi bỏ | Kết thúc phiên bản hiện hành, không có phiên bản kế tiếp |
| EXPIRE | Hết hiệu lực do hết thời hạn | **Không bắt buộc** có văn bản khác gây tác động; nguồn là điều khoản thời hạn |
| SUSPEND / RESUME | Tạm ngưng / tiếp tục hiệu lực | Phải biểu diễn được **lịch sử** nhiều lần tạm ngưng và tiếp tục |
| CORRECT | Đính chính | **Không mặc định** thay đổi hiệu lực hoặc nội dung quy định; chỉ thay đổi nội dung khi đã xác minh |

| Thuộc tính `LegalEffect` | Ý nghĩa |
|---|---|
| `type` | Một trong 8 loại trên |
| `scope` | `DOCUMENT` (`TARGETS` trỏ tới `LegalDocument`), `UNIT` (`TARGETS` trỏ tới `LegalUnit`), `UNDETERMINED` (chưa xác định được phạm vi) |
| `effective_from`, `effective_to` | Thời điểm hiệu lực của tác động |
| `TARGETS` | Đối tượng chịu tác động (văn bản hoặc điều khoản) |
| `CAUSES` (nguồn) | Điều khoản hoặc văn bản gây tác động; có thể rỗng với EXPIRE |
| `SOURCED_FROM` | Căn cứ nguồn chứng minh tác động |
| `verification_status` | Do Builder kiểm tra tự động và LEGAL_OFFICER xác minh trên hệ thống |
| `source_label` | Nhãn quan hệ gốc trong dataset (ví dụ "Sửa đổi bổ sung") |

Nguyên tắc:

- Một văn bản có thể tạo **nhiều** `LegalEffect` khác nhau.
- `LegalEffect` liên kết với `LegalUnitVersion` (`TERMINATES`, `PRODUCES`) **chỉ khi thay đổi nội dung đã được xác minh**.
- Các cạnh cấp văn bản `AMENDS`, `SUPPLEMENTS`, `REPLACES`, `REPEALS` được **dẫn xuất** từ `LegalEffect` để điều hướng nhanh và hiển thị.
- `CONSOLIDATES` (văn bản hợp nhất) **không** mặc định tạo tác động thay đổi hiệu lực.
- Ánh xạ từ quan hệ trong dataset: [KG_BUILDER §3.2](KG_BUILDER.md#32-ánh-xạ-quan-hệ-trong-danh-mục-confirmed-11122026-e-04).

Ưu điểm (nhận định): truy nguyên được điều khoản nào gây ra thay đổi; hỗ trợ hiệu lực từng phần; dễ kiểm tra tính nhất quán (mỗi phiên bản cũ bị kết thúc phải có tác động tương ứng). Nhược điểm: dữ liệu tác động ở mức điều khoản cần được chuẩn bị trong dataset hoặc khai báo thủ công.

### 4.2. Chọn phiên bản theo thời điểm

Thuật toán khái niệm (PROPOSED):

1. Xác định `as_of`: ngày người dùng nêu, hoặc `event_date` của sự việc, mặc định là ngày hỏi.
2. Với mỗi `LegalUnit` ứng viên, chọn `LegalUnitVersion` có `effective_from ≤ as_of` và (`effective_to` rỗng hoặc `as_of` trước `effective_to`).
3. Kiểm tra `TransitionRule` liên quan: nếu sự việc bắt đầu trước ngày hiệu lực của phiên bản mới và quy tắc chuyển tiếp cho phép áp dụng quy định cũ, chọn phiên bản cũ và ghi lý do.
4. Nếu dữ liệu hiệu lực thiếu hoặc mâu thuẫn, trả `UNKNOWN` để Decision Policy xử lý, không đoán.

### 4.3. Điều khoản chuyển tiếp

`TransitionRule` (PROPOSED) lưu: điều khoản nguồn, phạm vi các trường hợp áp dụng (ví dụ "hồ sơ đã nộp trước ngày D"), phiên bản được tiếp tục áp dụng, thời hạn chuyển tiếp. Phần điều kiện thường là văn bản tự do; mức độ mã hóa thành điều kiện máy kiểm được là EXPERIMENTAL.

### 4.4. Thứ bậc văn bản

**Nguyên tắc (CONFIRMED 11/12/2026, E-03; mức khái niệm, chưa triển khai bộ luật suy diễn):**

- Hệ thống **được xác định quy định áp dụng** khi có đầy đủ căn cứ pháp lý và các điều kiện đã được xác minh. Không đủ căn cứ thì trình bày các quy định liên quan, cảnh báo xung đột và hướng dẫn liên hệ đơn vị có thẩm quyền.
- Phân biệt **thứ bậc hiệu lực pháp lý** (`document_class`, loại văn bản) với **thứ bậc tổ chức và thẩm quyền ban hành** (`issuer_level`, `issuer_scope`, căn cứ phân cấp).
- **Không mặc định** quy định riêng luôn ưu tiên hơn quy định chung, cũng không mặc định văn bản mới luôn ưu tiên hơn văn bản cũ.
- Trước khi kết luận, kiểm tra: hiệu lực tại thời điểm áp dụng, điều khoản chuyển tiếp, phạm vi điều chỉnh, đối tượng áp dụng, thẩm quyền ban hành và căn cứ phân cấp.
- Phân biệt quy định **bổ sung cho nhau** với quy định **thực sự xung đột**.
- Quy tắc suy luận pháp lý (ví dụ ưu tiên cấp trên, ưu tiên quy định chuyên biệt) chỉ được áp dụng khi có căn cứ, đã xác minh và phù hợp thời điểm áp dụng. Quy tắc được **quản lý như dữ liệu có phiên bản và nguồn gốc**, không hard-code cố định.
- **LLM không tự phán quyết xung đột** khi chưa đủ căn cứ.
- Mọi kết luận về quy định được áp dụng phải **giải thích được lý do và có trích dẫn** (gồm cả quy tắc suy luận đã dùng).

Xem FR-QA-18 trong [REQUIREMENTS](REQUIREMENTS.md) và Legal Rules ở [AI_PIPELINE §7.1](AI_PIPELINE.md#71-legal-rules).

## 5. Tổ chức, đối tượng và điều kiện áp dụng

| Node | Thuộc tính chính (định hướng) | Quan hệ |
|---|---|---|
| `Organization` | tên, loại (trường, khoa, viện, phòng, trung tâm, bộ môn, cơ quan ngoài), khoảng thời gian tồn tại | `BELONGS_TO` (đơn vị cha), `ISSUED_BY` (văn bản → cơ quan ban hành), `RESPONSIBLE_FOR` |
| `Subject` | nhóm đối tượng theo chiều (nghề nghiệp, quan hệ làm việc, chức danh, chức vụ, đơn vị) | `APPLIES_TO` (phiên bản đơn vị → đối tượng) |
| `ApplicabilityCondition` | nguyên văn và nguồn (bắt buộc); biểu thức mã hóa với AND, OR, ngoại lệ (tùy chọn, EXPERIMENTAL) | `HAS_CONDITION` (từ phiên bản đơn vị) |

**Đối tượng và điều kiện áp dụng (CONFIRMED 11/12/2026, E-05, B-07; mức khái niệm):**

- `Subject` có cấu trúc. Một người có thể thuộc **nhiều nhóm** cùng lúc. Phân biệt các chiều: nghề nghiệp (giảng viên, chuyên viên…), quan hệ làm việc (viên chức, hợp đồng lao động…), chức danh nghề nghiệp, chức vụ quản lý, đơn vị công tác. Vai trò phần mềm (USER, LEGAL_OFFICER, ADMIN) **không** phải `Subject`.
- `APPLIES_TO` và `ApplicabilityCondition` gắn với **phiên bản điều khoản** (`LegalUnitVersion`); mức văn bản chỉ là thông tin tổng quát.
- Nhãn `audience` cấp văn bản của dataset **không** dùng làm bộ lọc loại trừ tuyệt đối; chỉ dùng để ưu tiên và gợi ý.
- `ApplicabilityCondition` luôn giữ **nguyên văn và nguồn**, kể cả khi đã mã hóa. Mã hóa có chọn lọc những điều kiện phổ biến phục vụ hỏi làm rõ, lọc và suy luận có căn cứ; không bắt buộc mã hóa toàn bộ trong MVP.
- Điều kiện mã hóa hỗ trợ kết hợp **AND, OR, ngoại lệ, trường hợp loại trừ**.
- Kết quả kiểm tra điều kiện có ba trạng thái: `SATISFIED`, `NOT_SATISFIED`, `UNKNOWN`. Thiếu dữ kiện mà ảnh hưởng tới kết luận thì hỏi lại (`CLARIFY`).
- Phân biệt **hồ sơ người dùng** (`user_context`: đơn vị, chức danh của người hỏi) với **đối tượng thực tế được nêu trong câu hỏi** (ví dụ hỏi thay cho đồng nghiệp). Dữ kiện trong câu hỏi được ưu tiên; hồ sơ người dùng chỉ là gợi ý.
- Local LLM được đề xuất đối tượng và điều kiện khi build; đề xuất phải được **xác minh trước khi dùng để kết luận**.
- Phương pháp mã hóa và trích xuất tự động là EXPERIMENTAL, thực nghiệm trước khi chốt.

Phân biệt quy định chung và quy định riêng (PROPOSED):

- Văn bản của CTU có `APPLIES_TO` tới `Organization: CTU` (toàn trường).
- Văn bản của một đơn vị có `ISSUED_BY` và `APPLIES_TO` tới đơn vị đó.
- Khi người dùng thuộc đơn vị X, retrieval ưu tiên quy định riêng của X, đồng thời giữ quy định chung làm căn cứ cấp trên, và câu trả lời nói rõ quy định nào thuộc cấp nào.

**Cơ cấu tổ chức (CONFIRMED 11/12/2026, B-08; nguyên tắc thiết kế):**

- **Nguồn chuẩn** của cơ cấu tổ chức pháp lý là dataset và các văn bản đã xác minh. Neo4j quản lý quan hệ tổ chức, lịch sử, chức năng nhiệm vụ và căn cứ; PostgreSQL lưu **bản chiếu** phục vụ nghiệp vụ hệ thống (hồ sơ tài khoản, liên hệ).
- **Định danh đơn vị thống nhất** giữa đồ thị, PostgreSQL và dataset.
- Quản lý lịch sử theo thời gian: thành lập, đổi tên, giải thể, chia tách, sáp nhập (ví dụ `RENAMED_TO`, `MERGED_INTO`, `SPLIT_FROM`), và thay đổi chức năng nhiệm vụ; mọi thay đổi có nguồn. `Organization` có khoảng thời gian tồn tại để câu hỏi về thời điểm cũ không gắn sai đơn vị.
- Phân biệt **dữ liệu pháp lý** (trong đồ thị) với **thông tin vận hành** (tên hiển thị, liên hệ, đơn vị liên hệ mặc định; ở PostgreSQL).
- ADMIN được cập nhật thông tin vận hành và **đề xuất** thay đổi cơ cấu tổ chức. Thay đổi pháp lý phải có căn cứ và qua quy trình xác minh trước khi vào Graph Release.
- Đơn vị chưa có căn cứ vẫn dùng được cho quản lý tài khoản, nhưng **không** được dùng làm căn cứ suy luận pháp lý.

**Chức năng, nhiệm vụ của đơn vị** (CONFIRMED 11/12/2026, E-08; mức khái niệm): dùng để trả lời "việc này do đơn vị nào phụ trách" và để chọn đơn vị trong hướng dẫn liên hệ.

- Node `Function` (một chức năng hoặc nhiệm vụ: nguyên văn, chủ đề, khoảng hiệu lực) với `HAS_FUNCTION` từ `Organization`, `SOURCED_FROM` tới điều khoản quy định chức năng nhiệm vụ, `HAS_TOPIC` tới `Topic`.
- Chức năng có khoảng hiệu lực vì thay đổi khi tổ chức lại; chọn theo `as_of` như phiên bản điều khoản.
- Chỉ dùng khi có căn cứ văn bản. Nhiều đơn vị cùng khớp thì nêu tất cả, không tự chọn một.
- Nếu tập thử cho thấy tách quá tốn công, có thể lùi về truy xuất trực tiếp điều khoản gắn tới `Organization` mà không ảnh hưởng phần còn lại.

Thông tin liên hệ (điện thoại, email, địa chỉ) lấy từ dataset (CONFIRMED, C-11). Thông tin này không phải tri thức pháp lý: lưu ở PostgreSQL theo `Organization` khi tiếp nhận snapshot, không đưa vào đồ thị (PROPOSED).

## 6. Quy trình nghiệp vụ

```mermaid
flowchart LR
    P["Procedure: Thủ tục X"] -->|HAS_STEP| S1["ProcedureStep 1"]
    P -->|HAS_STEP| S2["ProcedureStep 2"]
    S1 -->|NEXT| S2
    ORG["Organization: Phòng Y"] -->|RESPONSIBLE_FOR| S2
    P -->|SOURCED_FROM| U["LegalUnitVersion: Điều 7"]
    S2 -->|SOURCED_FROM| U2["LegalUnitVersion: Khoản 3 Điều 7"]
    P -->|HAS_TOPIC| T["Topic"]
```

**Nguyên tắc (CONFIRMED 11/12/2026, E-06; mức khái niệm):**

- `Procedure` liên kết tới văn bản quy trình và văn bản ban hành nó; có phiên bản và hiệu lực theo văn bản ban hành, giống `Form`.
- **Chỉ tách `ProcedureStep` khi nguồn có bước rõ ràng.** Thuộc tính bước: thứ tự, việc cần làm, hồ sơ và biểu mẫu (`USES_FORM`/`REQUIRES_FORM`), thời hạn, đơn vị thực hiện, nơi tiếp nhận, đầu ra.
- Nguồn không có bước rõ ràng: `Procedure` chỉ trỏ tới điều khoản hoặc mục liên quan; câu trả lời trích nguyên văn, không dựng bước.
- Bước có thể rẽ nhánh theo điều kiện, dùng chung cơ chế `ApplicabilityCondition` (§5).
- Mọi `Procedure` và `ProcedureStep` có `SOURCED_FROM`. Bước do LLM trích xuất phải được xác minh trước khi dùng. Quy trình không có căn cứ văn bản không được dùng để trả lời như quy định.

### 6.1. Biểu mẫu và phụ lục (CONFIRMED 11/12/2026, B-10; mức khái niệm)

- **Phụ lục chứa nội dung quy định** (ví dụ bảng định mức) là `LegalUnit` loại APPENDIX, có phiên bản và trích dẫn như điều khoản.
- **Biểu mẫu phục vụ thủ tục** là node `Form`, có phiên bản, hiệu lực, nguồn gốc và quan hệ thay thế riêng (cách biểu diễn phiên bản cụ thể chốt ở schema vật lý).
- **Hiệu lực biểu mẫu xét theo căn cứ thực tế**: không mặc định biểu mẫu hết hiệu lực cùng văn bản gốc.
- Biểu mẫu có nội dung hướng dẫn hoặc yêu cầu bắt buộc được dùng làm **nguồn thông tin có căn cứ** (có `SOURCED_FROM`), trích dẫn rõ là biểu mẫu.
- Biểu mẫu chưa xác định được nguồn hoặc hiệu lực được **đánh dấu rõ ràng** và hiển thị kèm cảnh báo.
- **Tệp biểu mẫu** lưu trong File Storage; đồ thị chỉ quản lý định danh, metadata và quan hệ.
- Một phụ lục chứa biểu mẫu vừa nằm trong cấu trúc văn bản (`LegalUnit` APPENDIX), vừa liên kết với `Form` qua `APPEARS_IN`, **không sao chép** nội dung giữa hai node.

```mermaid
flowchart LR
    F["Form: Mẫu đơn X"] -->|ATTACHED_TO| D["LegalDocument / LegalUnit gốc"]
    F -->|APPEARS_IN| AP["LegalUnit (APPENDIX): Phụ lục 2"]
    P["Procedure / ProcedureStep"] -->|"USES_FORM / REQUIRES_FORM (có căn cứ bắt buộc)"| F
    I["LegalDocument ban hành biểu mẫu"] -->|ISSUES_FORM| F
    F2["Form: Mẫu đơn X (mẫu mới)"] -->|REPLACES| F
    F -->|SOURCED_FROM| SF["SourceFragment / tệp trong File Storage"]
```

## 7. Truy nguyên nguồn (provenance)

CONFIRMED yêu cầu; cơ chế PROPOSED:

- `SourceFragment`: hash tệp nguồn, trang, vị trí bắt đầu và kết thúc trong văn bản chuẩn hóa, nguyên văn, phương pháp trích xuất (ví dụ: văn bản số, OCR), trạng thái xác minh.
- Mọi node pháp lý có `SOURCED_FROM`; mọi cạnh quan trọng (`CITES`, `BASED_ON`, `APPLIES_TO`, `LegalEffect`) có thuộc tính hoặc liên kết tới đoạn nguồn chứng minh quan hệ.
- Mọi node và cạnh mang `release_id` và `snapshot_hash`.
- Quan hệ được suy luận (không có trong nguồn) phải gắn cờ `derived=true` và quy tắc sinh ra nó; không được dùng như căn cứ trực tiếp.

## 8. Danh mục Node và Relationship sơ bộ

### 8.1. Node

| Node | Nhóm | Trạng thái |
|---|---|---|
| `LegalDocument` | Văn bản | PROPOSED |
| `DocumentVersion` | Văn bản | Mở rộng, không bắt buộc (E-01) |
| `LegalUnit` | Văn bản | PROPOSED |
| `LegalUnitVersion` | Văn bản | PROPOSED |
| `SourceFragment` | Truy nguyên | PROPOSED |
| `LegalEffect` | Hiệu lực | PROPOSED |
| `TransitionRule` | Hiệu lực | PROPOSED |
| `Organization` | Tổ chức | PROPOSED |
| `Function` | Tổ chức (chức năng, nhiệm vụ) | CONFIRMED khái niệm (§5) |
| `Subject` | Đối tượng | PROPOSED |
| `ApplicabilityCondition` | Đối tượng | CONFIRMED khái niệm (nguyên văn có nguồn); mã hóa EXPERIMENTAL |
| `Procedure` | Quy trình | PROPOSED |
| `ProcedureStep` | Quy trình | PROPOSED |
| `Topic` | Phân loại | PROPOSED |
| `Form` | Quy trình (biểu mẫu) | CONFIRMED khái niệm (§6.1) |

### 8.2. Relationship

| Relationship | Từ → Đến | Ý nghĩa | Trạng thái |
|---|---|---|---|
| `HAS_VERSION` | LegalUnit → LegalUnitVersion (LegalDocument → DocumentVersion nếu mở rộng) | Phiên bản theo thời gian | PROPOSED |
| `HAS_UNIT` | LegalDocument → LegalUnit (cấp cao nhất) | Cấu trúc | PROPOSED |
| `HAS_CHILD` | LegalUnit → LegalUnit | Cấu trúc phân cấp | PROPOSED |
| `INCLUDES` | DocumentVersion → LegalUnitVersion | Thành phần của phiên bản (chỉ khi mở rộng `DocumentVersion`) | Mở rộng |
| `CONSOLIDATES` | LegalDocument (văn bản hợp nhất được công bố) → LegalDocument | Hợp nhất | PROPOSED |
| `PROMULGATES` | LegalDocument (quyết định) → LegalDocument (quy chế kèm theo) | Ban hành kèm theo (§3.3) | CONFIRMED khái niệm |
| `BASED_ON` | LegalDocument → LegalDocument | Căn cứ ban hành | PROPOSED |
| `CITES` | LegalUnitVersion → LegalUnit hoặc LegalDocument | Dẫn chiếu trong nội dung | PROPOSED |
| `GUIDES` | LegalDocument → LegalDocument hoặc LegalUnit | Hướng dẫn thi hành | PROPOSED |
| `CAUSES`, `TARGETS`, `TERMINATES`, `PRODUCES` | quanh `LegalEffect` | Tác động pháp lý | PROPOSED |
| `AMENDS`, `SUPPLEMENTS`, `REPLACES`, `REPEALS` | LegalDocument → LegalDocument | Cạnh dẫn xuất từ `LegalEffect` | PROPOSED |
| `HAS_TRANSITION` | LegalUnitVersion → TransitionRule | Điều khoản chuyển tiếp | PROPOSED |
| `ISSUED_BY` | LegalDocument → Organization | Cơ quan ban hành | PROPOSED |
| `APPLIES_TO` | LegalUnitVersion hoặc LegalDocument → Subject hoặc Organization | Đối tượng, phạm vi áp dụng | PROPOSED |
| `BELONGS_TO` | Organization → Organization | Cơ cấu tổ chức, có khoảng hiệu lực | PROPOSED |
| `RENAMED_TO`, `MERGED_INTO`, `SPLIT_FROM` | Organization → Organization | Lịch sử tổ chức, có nguồn (§5) | PROPOSED |
| `RESPONSIBLE_FOR` | Organization → ProcedureStep | Đơn vị thực hiện bước quy trình | PROPOSED |
| `HAS_FUNCTION` | Organization → Function | Chức năng, nhiệm vụ của đơn vị | CONFIRMED khái niệm (§5) |
| `HAS_STEP`, `NEXT` | Procedure → ProcedureStep; ProcedureStep → ProcedureStep | Quy trình | PROPOSED |
| `HAS_TOPIC` | LegalDocument, LegalUnit, Procedure, Form → Topic | Phân loại | PROPOSED |
| `ATTACHED_TO` | Form → LegalDocument hoặc LegalUnit | Văn bản gốc của biểu mẫu | PROPOSED |
| `APPEARS_IN` | Form → LegalUnit (APPENDIX) | Biểu mẫu nằm trong phụ lục, không sao chép nội dung | PROPOSED |
| `ISSUES_FORM` | LegalDocument → Form | Văn bản ban hành biểu mẫu | PROPOSED |
| `USES_FORM` | Procedure hoặc ProcedureStep → Form | Biểu mẫu được dùng trong thủ tục, không bắt buộc | PROPOSED |
| `REQUIRES_FORM` | Procedure hoặc ProcedureStep → Form | Biểu mẫu bắt buộc; chỉ khi có căn cứ | PROPOSED |
| `REPLACES` (Form) | Form → Form | Mẫu mới thay mẫu cũ, kèm căn cứ | PROPOSED |
| `SOURCED_FROM` | node tri thức → SourceFragment hoặc LegalUnitVersion | Truy nguyên | PROPOSED |

Graph Traversal trong luồng hỏi đáp chỉ đi qua **allowlist** các quan hệ trên, có giới hạn độ sâu.

## 9. Câu hỏi năng lực (competency questions)

Đồ thị phải trả lời được các truy vấn sau một cách xác định, không cần LLM. Đây là tiêu chí kiểm tra schema khi dataset sẵn sàng (PROPOSED):

1. Nội dung Khoản k Điều n của văn bản V tại ngày D là gì? Phiên bản đó do văn bản nào tạo ra?
2. Văn bản V hiện bị sửa đổi, thay thế, bãi bỏ bởi những văn bản nào, từ ngày nào, ở những điều khoản nào?
3. Văn bản V được ban hành căn cứ những văn bản nào? Các văn bản căn cứ đó còn hiệu lực tại ngày D không?
4. Những quy định nào áp dụng cho đối tượng S thuộc đơn vị O tại ngày D về chủ đề T?
5. Đơn vị nào chịu trách nhiệm bước b của quy trình P? Căn cứ ở đâu?
6. Có quy định riêng nào của đơn vị O khác với quy định chung của CTU về chủ đề T không?
7. Trường hợp phát sinh trước ngày hiệu lực của văn bản mới thì áp dụng quy định nào theo điều khoản chuyển tiếp?
8. Đơn vị nào có chức năng, nhiệm vụ về chủ đề T tại ngày D? Căn cứ ở đâu?

## 10. Index và ràng buộc

PROPOSED, cấu hình cuối cùng là TBD:

- Ràng buộc duy nhất trên định danh ổn định của từng loại node.
- **Vector index** trên nội dung `LegalUnitVersion` (và có thể trên tiêu đề `LegalDocument`, mô tả `Procedure`). Từ Neo4j 2026.01 vector index hỗ trợ thuộc tính bổ sung để lọc khi tìm kiếm, phù hợp lọc theo hiệu lực ([Neo4j Vector indexes](https://neo4j.com/docs/cypher-manual/25/indexes/semantic-indexes/vector-indexes/)). Khả năng này cần kiểm tra trên edition và phiên bản được chọn.
- **Full-text index** (Lucene) cho BM25. Neo4j không có analyzer tiếng Việt sẵn; analyzer mặc định `standard-no-stop-words` tách theo khoảng trắng và dấu câu, tức tách theo âm tiết tiếng Việt ([Neo4j Full-text indexes](https://neo4j.com/docs/cypher-manual/25/indexes/semantic-indexes/full-text-indexes/)). MVP: tách âm tiết, giữ dấu, không lọc từ dừng, khai báo analyzer rõ ràng (CONFIRMED, F-06). Trường tách từ và trường bỏ dấu là thực nghiệm, chỉ phục vụ tìm kiếm, không thay nguyên văn ([AI_PIPELINE §5](AI_PIPELINE.md#5-hybrid-retrieval)).
## 11. Không đưa vào đồ thị

CONFIRMED: thông tin cá nhân, memory, lịch sử hội thoại không nằm trong đồ thị pháp lý dùng chung. Phản hồi người dùng cũng không ghi vào đồ thị; nếu phản hồi dẫn tới sửa dữ liệu thì đi qua snapshot mới và Builder.

## 12. Phụ thuộc dataset

Các điểm sau là `TBD` cho tới khi dataset có định dạng (xem [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md#b-dataset-và-tiếp-nhận-dữ-liệu)):

- Dataset có cung cấp cấu trúc điều, khoản, điểm và phụ lục không; cách đánh số phụ lục, bảng biểu.
- Dataset có thông tin tác động ở mức điều khoản hay chỉ ở mức văn bản.
- Có văn bản hợp nhất hay hệ thống phải tự dựng phiên bản.
- Thông tin đối tượng, điều kiện áp dụng, quy trình được gán nhãn thủ công, bán tự động hay chưa có.
- Định danh văn bản và đơn vị trong dataset.
