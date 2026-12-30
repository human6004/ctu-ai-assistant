# Glossary — Thuật ngữ miền nghiệp vụ

Trạng thái: **DRAFT**. Thuật ngữ được dùng thống nhất trong tài liệu, tên issue, tên test và sau này là tên trong mã nguồn. Cột "Tránh dùng" liệt kê các từ dễ gây nhầm.

Nhiều định nghĩa pháp lý ở đây chỉ là định nghĩa làm việc trong bản thiết kế sơ bộ. Định nghĩa được chốt dần trong quá trình phân tích chi tiết (xem [OPEN_QUESTIONS.md](docs/OPEN_QUESTIONS.md)).

## 1. Văn bản và cấu trúc văn bản

| Thuật ngữ | Tên kỹ thuật | Định nghĩa làm việc | Tránh dùng |
|---|---|---|---|
| Văn bản | `LegalDocument` | Một văn bản được hệ thống quản lý, xét ở mức trừu tượng, độc lập với các lần sửa đổi. Ví dụ: "Quy chế chi tiêu nội bộ ban hành kèm Quyết định số X". Tương ứng mức *Work* trong mô hình FRBR. | "file", "tài liệu" khi muốn nói văn bản pháp lý |
| Phiên bản văn bản | `DocumentVersion` | Nội dung của một văn bản tại một khoảng thời gian hiệu lực xác định, sau khi áp dụng các sửa đổi đến thời điểm đó. Tương ứng mức *Expression* trong FRBR. Là mở rộng không bắt buộc; phiên bản chính quản lý ở mức điều khoản (`LegalUnitVersion`). | "bản cập nhật" không rõ mốc thời gian |
| Tệp nguồn | `SourceFile` | Tệp gốc (PDF, DOCX, ảnh scan…) mà văn bản hoặc phiên bản được lấy từ đó. Tương ứng mức *Manifestation/Item*. | — |
| Văn bản quy phạm pháp luật (VBQPPL) | `document_class = NORMATIVE` | Văn bản do cơ quan nhà nước có thẩm quyền ban hành theo Luật Ban hành VBQPPL (hiện hành: Luật số 64/2025/QH15). Ví dụ: Luật, Nghị định, Thông tư. | — |
| Văn bản hành chính | `document_class = ADMINISTRATIVE` | Văn bản do cơ quan, tổ chức ban hành theo Nghị định 30/2020/NĐ-CP về công tác văn thư. Ví dụ: quyết định cá biệt, quy chế, quy định, hướng dẫn, thông báo, kế hoạch. Phần lớn văn bản nội bộ của CTU thuộc nhóm này. | gọi chung mọi văn bản là "luật" |
| Văn bản nội bộ CTU | `issuer_scope = CTU` | Văn bản do CTU hoặc đơn vị thuộc CTU ban hành. | — |
| Quyết định ban hành kèm theo | quan hệ `PROMULGATES` | Quan hệ giữa một quyết định và quy chế hoặc quy định được ban hành kèm theo; hai bên là hai `LegalDocument` cùng xuất phát từ một hồ sơ nguồn. Văn bản kèm theo ưu tiên hiệu lực riêng; chỉ kế thừa hiệu lực của quyết định khi có căn cứ rõ, không thì UNKNOWN. | — |
| Đơn vị pháp luật | `LegalUnit` | Một thành phần có định danh trong cấu trúc văn bản: phần, chương, mục, điều, khoản, điểm, phụ lục, đoạn của phụ lục. Xét ở mức trừu tượng, độc lập với nội dung từng thời kỳ. | "chunk", "đoạn" |
| Phiên bản đơn vị | `LegalUnitVersion` | Nội dung nguyên văn của một đơn vị pháp luật trong một khoảng hiệu lực. | — |
| Biểu mẫu | `Form` | Mẫu dùng để làm thủ tục (đơn, tờ khai, phiếu). Có phiên bản, hiệu lực, nguồn và quan hệ thay thế riêng; hiệu lực xét theo căn cứ thực tế, không mặc định theo văn bản gốc. Tệp lưu ở File Storage. Khác với phụ lục chứa nội dung quy định (`LegalUnit` loại APPENDIX). | gọi biểu mẫu là "phụ lục" khi nó không chứa quy định |
| Văn bản hợp nhất | quan hệ `CONSOLIDATES` | Văn bản hợp nhất được cơ quan có thẩm quyền công bố, là một `LegalDocument` có nguồn chính thức. Khác với nội dung do hệ thống tự tổng hợp (chỉ hỗ trợ đọc, không làm căn cứ). | gọi bản hệ thống tự ghép là "văn bản hợp nhất" |
| Đoạn nguồn | `SourceFragment` | Vị trí chính xác của nguyên văn trong tệp nguồn (tệp, trang, offset, hash). Dùng để truy nguyên trích dẫn. | — |

## 2. Hiệu lực và thời gian

| Thuật ngữ | Tên kỹ thuật | Định nghĩa làm việc |
|---|---|---|
| Ngày ban hành | `issued_date` | Ngày ký ban hành ghi trên văn bản. |
| Ngày có hiệu lực | `effective_from` | Ngày bắt đầu có hiệu lực của văn bản, của một phiên bản hoặc của một phần văn bản. |
| Ngày hết hiệu lực | `effective_to` | Ngày cuối cùng còn hiệu lực (hoặc rỗng nếu chưa xác định). Quy ước bao gồm hay không bao gồm ngày này là `TBD`. |
| Hiệu lực từng phần | `partial_effect` | Trường hợp chỉ một số đơn vị của văn bản có hoặc hết hiệu lực, hoặc có ngày hiệu lực khác với phần còn lại. |
| Tác động pháp lý | `LegalEffect` | Sự kiện tác động đến hiệu lực hoặc nội dung của văn bản hay đơn vị pháp luật. Tám loại (E-04): sửa đổi (AMEND), bổ sung (SUPPLEMENT), thay thế (REPLACE), bãi bỏ (REPEAL), hết hiệu lực do hết thời hạn (EXPIRE), tạm ngưng (SUSPEND), tiếp tục hiệu lực (RESUME), đính chính (CORRECT). Phạm vi `scope`: DOCUMENT, UNIT hoặc UNDETERMINED. Mỗi tác động có ngày bắt đầu áp dụng và nguồn chứng minh; đơn vị gây tác động có thể rỗng với EXPIRE. |
| Điều khoản chuyển tiếp | `TransitionRule` | Quy định về việc tiếp tục áp dụng quy định cũ hoặc áp dụng quy định mới cho các trường hợp phát sinh trước thời điểm văn bản mới có hiệu lực. |
| Ngày áp dụng | `as_of` | Thời điểm mà câu trả lời cần xét hiệu lực. Mặc định là ngày hỏi, trừ khi người dùng nêu thời điểm xảy ra sự việc. |
| Thời điểm xảy ra sự việc | `event_date` | Thời điểm của sự việc người dùng hỏi (ví dụ: ngày bắt đầu nghỉ phép). Có thể khác ngày hỏi. |
| Thời điểm ghi nhận | `recorded_at` | Thời điểm hệ thống ghi nhận hoặc cập nhật dữ liệu. Không mang ý nghĩa pháp lý. |
| Graph Release | `GraphRelease` | Một bản đồ tri thức bất biến, đã xác minh, gắn với snapshot dữ liệu nguồn, schema và cấu hình embedding. Chatbot chỉ đọc release đang được kích hoạt. |

**Tránh dùng** "còn hiệu lực" mà không nêu mốc thời gian. Luôn nói "có hiệu lực tại ngày X".

## 3. Tổ chức và phạm vi áp dụng

| Thuật ngữ | Tên kỹ thuật | Định nghĩa làm việc |
|---|---|---|
| Đơn vị (tổ chức) | `Organization` | Một đơn vị trong cơ cấu tổ chức CTU: trường, khoa, viện, phòng, ban, trung tâm, bộ môn. Cũng dùng cho cơ quan ban hành bên ngoài (Bộ, Chính phủ…). |
| Đối tượng áp dụng | `Subject` | Nhóm người hoặc tổ chức mà quy định hướng tới. Ví dụ: viên chức giảng dạy, người lao động hợp đồng, nghiên cứu sinh. |
| Điều kiện áp dụng | `ApplicabilityCondition` | Điều kiện cần thỏa để quy định được áp dụng. Ví dụ: thâm niên, chức danh, loại hợp đồng, loại hoạt động. |
| Phạm vi điều chỉnh | `scope` | Lĩnh vực hoặc hoạt động mà văn bản điều chỉnh. |
| Chức năng, nhiệm vụ | `Function` (đề xuất), `RESPONSIBLE_FOR` | Chức năng, nhiệm vụ của một đơn vị theo văn bản quy định, và trách nhiệm của đơn vị đối với một bước quy trình. Cách biểu diễn trong đồ thị: TBD. |

**Tránh dùng** "đơn vị" khi muốn nói đơn vị pháp luật (điều, khoản). Dùng "đơn vị pháp luật" hoặc `LegalUnit` cho cấu trúc văn bản, "đơn vị" cho tổ chức.

## 4. Nghiệp vụ và quy trình

| Thuật ngữ | Tên kỹ thuật | Định nghĩa làm việc |
|---|---|---|
| Quy trình nghiệp vụ | `Procedure` | Chuỗi bước để thực hiện một thủ tục, có căn cứ trong văn bản. Ví dụ: quy trình thanh toán công tác phí. |
| Bước quy trình | `ProcedureStep` | Một bước trong quy trình, có đơn vị thực hiện, hồ sơ, thời hạn nếu văn bản quy định. |
| Chủ đề | `Topic` | Nhãn phân loại phục vụ tìm kiếm và điều hướng (nghỉ phép, tiền lương, nghiên cứu khoa học…). Không mang ý nghĩa pháp lý. |

## 5. Hỏi đáp và kiểm chứng

| Thuật ngữ | Tên kỹ thuật | Định nghĩa làm việc |
|---|---|---|
| Căn cứ | `EvidenceItem` | Một đơn vị pháp luật (kèm nguyên văn và định vị nguồn) được truy xuất để hỗ trợ câu trả lời. |
| Nhận định | `Claim` | Một mệnh đề nhỏ trong câu trả lời cần được căn cứ hỗ trợ. |
| Mức hỗ trợ | `support_status` | `SUPPORTED`, `PARTIALLY_SUPPORTED`, `UNSUPPORTED`, `CONFLICTED`, `UNKNOWN`. |
| Trích dẫn | `Citation` | Tham chiếu từ câu trả lời đến văn bản, đơn vị pháp luật, phiên bản và nguyên văn cụ thể. |
| Dữ kiện thiếu | `missing_fact` | Thông tin người dùng chưa cung cấp nhưng có thể làm thay đổi kết luận. |
| Hỏi làm rõ | `CLARIFY` | Hệ thống hỏi lại người dùng một dữ kiện còn thiếu. |
| Trả lời một phần | `PARTIAL` | Chỉ trả lời phần đủ căn cứ, nêu rõ phần chưa đủ căn cứ. |
| Không kết luận | `ABSTAIN` | Hệ thống không đưa ra kết luận vì thiếu căn cứ, ngoài phạm vi hoặc có mâu thuẫn chưa giải quyết. |
| Không khả dụng | `UNAVAILABLE` | Lỗi hạ tầng hoặc dịch vụ. Không được diễn giải thành "không có quy định". |
| Decision Policy | `DecisionPolicy` | Tập quy tắc xác định hành động tiếp theo (trả lời, tìm thêm, hỏi lại, trả lời một phần, không kết luận) dựa trên chất lượng căn cứ và hạn mức. |
| Hạn mức | `Budget` | Giới hạn số vòng lặp, số lần gọi công cụ, độ sâu đồ thị, số token và thời gian của một lượt hỏi. |
| Kiểm chứng trước khi hiển thị | `verify_answer` | Bước kiểm nội dung, trích dẫn và điều kiện áp dụng của câu trả lời đã sinh trước khi gửi cho người dùng. Nội dung chưa đạt không được hiển thị. |
| Kiểm hỗ trợ ngữ nghĩa | Answer Verifier | Phần bắt buộc của `verify_answer`: kiểm căn cứ có thực sự hỗ trợ từng nhận định không. Phương pháp (quy tắc, LLM, NLI) chọn qua thực nghiệm. |
| Đánh giá tập căn cứ | Evidence Judge | Local LLM đánh giá tập căn cứ trước khi sinh câu trả lời. EXPERIMENTAL; chỉ đề xuất hạ quyết định, hỏi làm rõ hoặc tìm thêm. |
| Kế hoạch nhiệm vụ | Task Plan (DAG) | Tập nhiệm vụ có kiểu và quan hệ phụ thuộc do Template Planner hoặc LLM Planner lập, chỉ dùng loại nhiệm vụ trong Task Registry và phải qua Plan Validator. |
| Tiến trình xử lý | `progress` | Thông báo giai đoạn đang chạy (tìm căn cứ, kiểm tra hiệu lực, kiểm chứng…). Không chứa nội dung pháp lý. |
| Câu khuyến cáo pháp lý | disclaimer template | Câu cố định do hệ thống gắn vào câu trả lời `ANSWER`/`PARTIAL` khi có kết luận về quyền lợi, nghĩa vụ hoặc điều kiện hưởng; không do LLM sinh (F-08). |
| Phát hiện khoảng trống tri thức | Knowledge Gap Detection | Thống kê văn bản và nhóm câu hỏi thường thiếu căn cứ để ADMIN xem xét bổ sung dữ liệu. Không tự bổ sung dataset. PROPOSED, không bắt buộc trong MVP. |
| Đơn vị có thẩm quyền | `competent_unit` | Đơn vị mà người dùng được hướng dẫn liên hệ khi hệ thống không đủ căn cứ để kết luận, xác định theo căn cứ hoặc cấu hình. |

**Tránh dùng** "AI quyết định", "kết luận chính thức". Câu trả lời của hệ thống là **thông tin tham khảo có căn cứ**.

## 6. Hội thoại và bộ nhớ

| Thuật ngữ | Tên kỹ thuật | Định nghĩa làm việc |
|---|---|---|
| Hội thoại | `Conversation` | Một chuỗi lượt hỏi đáp của một người dùng, hiển thị trong lịch sử. |
| Lượt | `Turn` / `Message` | Một tin nhắn của người dùng hoặc của trợ lý. |
| Thread | `thread_id` | Định danh chuỗi checkpoint của LangGraph cho một hội thoại. Không dùng làm căn cứ phân quyền. |
| Bộ nhớ ngắn hạn | Short-term Memory | Ngữ cảnh trong phạm vi một hội thoại: lượt gần đây, tóm tắt, dữ kiện người dùng đã nêu. |
| Bộ nhớ dài hạn | Long-term Memory | Thông tin về người dùng được lưu và dùng lại giữa các hội thoại. Tự động trích xuất theo danh sách loại được phép; không xác nhận từng lần. Không phải căn cứ pháp lý. |
| Ngữ cảnh từ memory | `memory_context` | Phần Long-term Memory được nạp vào một lượt xử lý; chỉ dùng như giả định về người hỏi. |
| Hồ sơ người dùng | `UserProfile` | Thông tin tài khoản do hệ thống quản trị quản lý (đơn vị, vai trò). Khác với bộ nhớ AI. |

**Tránh dùng** "bộ nhớ" để chỉ tri thức pháp lý. Tri thức pháp lý chỉ nằm trong Knowledge Graph đã phát hành.

## 7. Vai trò

| Vai trò | Mã | Mô tả |
|---|---|---|
| Cán bộ, giảng viên | `USER` | Hỏi đáp và tra cứu văn bản, trên cả website và ứng dụng di động. |
| Phòng pháp chế | `LEGAL_OFFICER` | Hỏi đáp như `USER`; quản lý, kiểm tra và cập nhật văn bản: metadata, phiên bản, hiệu lực, quan hệ pháp lý; chạy Builder và xác nhận nội dung release. Không có quyền quản trị hệ thống, không kích hoạt release. |
| Quản trị viên | `ADMIN` | Có đầy đủ chức năng của hệ thống: toàn bộ chức năng nghiệp vụ pháp chế và chức năng quản trị (tài khoản, vai trò, đơn vị, cấu hình mô hình, Graph Release, giám sát). Không mặc định được đọc dữ liệu cá nhân hoặc hội thoại của người khác. |

| Thuật ngữ | Tên kỹ thuật | Định nghĩa làm việc |
|---|---|---|
| Quyền chức năng | `permission` | Quyền dùng một màn hình hoặc API, gắn với vai trò. |
| Quyền phê duyệt | `approval` | Quyền xác nhận một bước nghiệp vụ (ví dụ cho phép phát hành release). Tách khỏi quyền chức năng; quy trình: [FUNCTIONAL_DESIGN §2.2](docs/FUNCTIONAL_DESIGN.md#22-quyền-phê-duyệt-nghiệp-vụ). |
| Quyền truy cập dữ liệu cá nhân | — | Quyền đọc hội thoại, memory, dữ liệu cá nhân của người khác. Không suy ra từ vai trò. |
| Kênh | `channel` | Website hoặc ứng dụng di động. Hai kênh dùng chung tài khoản, lịch sử hội thoại và memory. |

**Tránh dùng** "pháp chế" để chỉ riêng vai trò `LEGAL_OFFICER` khi nói về chức năng: chức năng nghiệp vụ pháp chế dùng được bởi cả `LEGAL_OFFICER` và `ADMIN`.
