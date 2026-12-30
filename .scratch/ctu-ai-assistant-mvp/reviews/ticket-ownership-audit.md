# CTU AI Assistant · Báo cáo phân công 55 ticket

**13/12/2026 · Đã duyệt Ticket 36 chủ trì tích hợp cơ cấu tổ chức · Bản đồ tích hợp 03–49 chờ duyệt tổng thể · Nhánh `codex/ui-52-user` tại `e36e42c`**

**Giữ 55 ticket và thứ tự UI First.** Đã duyệt mở rộng 52–55 trên khung 51. Mỗi màn hình và component có một chủ UI. Ticket chức năng phụ trách nghiệp vụ, nối API và kiểm lại trên giao diện đó. Xem [phạm vi 51–55](#ui-mo-rong), [phân công Graph Release](#graph-release-web), [điều kiện S1 của 18](#nghiem-thu-18), [hàng đợi phản hồi J5](#tich-hop-j5) và [quy trình cơ cấu tổ chức](#co-cau-36). [Bản đồ 03–49](#owner) dành cho lần duyệt này.

**Chưa dùng trạng thái `done` của 52 làm bằng chứng sẵn sàng cho 55.** Review ngày 13/12 phát hiện P2 sau lần ghi nghiệm thu. 53 và 54 có thể tiếp tục độc lập với 52. Đã thống nhất [tách 52](#tach-52), [đối soát của 04](#doi-soat-04) và [phiên của 29](#phien-29). Chỉ cập nhật tracker một lần sau khi duyệt toàn bộ bản đồ trách nhiệm.

[Phân loại](#phan-loai) · [Phân công 03–49](#owner) · [79 cặp](#cap) · [Khoảng trống](#thieu) · [50–55](#danh-gia) · [UI mở rộng](#ui-mo-rong) · [Trạng thái 52](#state) · [Điều chỉnh](#dieu-chinh) · [Phụ thuộc](#phu-thuoc) · [Lộ trình](#lo-trinh) · [Cần duyệt](#duyet)

## 1. Tổng quan 55 ticket

| Nhóm theo công việc | Số ticket | Tiêu chí gốc | Đã đánh dấu | Phụ thuộc trực tiếp | Trạng thái ghi trong tệp |
| --- | --- | --- | --- | --- | --- |
| Nền hiện có · 01–02 | 2 | 10 | 10 | 1 | 2 done |
| B · 03–49 | 47 | 202 | 0 | 88 | 42 ready-for-agent, 5 needs-info |
| C · 50 | 1 | 4 | 0 | 6 | 1 needs-info |
| A · 51–55 | 5 | 30 | 11 | 7 | 2 done, 3 ready-for-agent |
| Tổng | 55 | 246 | 21 | 102 | 4 done, 45 ready-for-agent, 6 needs-info |

- **Đã đọc toàn văn** 01–55 ở bản làm việc, kể cả phạm vi, chủ trì, thành phần, phần loại trừ, seam, phụ thuộc, từng ô nghiệm thu và Comments. Chỉ 01, 02, 51, 52 có nội dung sau tiêu đề Comments. 03–50 thường mô tả giới hạn ngay trong phạm vi hoặc tiêu chí. Không suy rằng phần không có tiêu đề riêng được phép làm thêm.
- **Cách đếm.** Đọc dòng `Status`, `Blocked by`, `User story` của từng tệp. Mở rộng khoảng số, bỏ `None`, đếm từng ô từ tiêu đề nghiệm thu tới Comments. 01–50 có 216 ô và 95 cạnh. UI thêm 30 ô và 7 cạnh. Mốc hoàn thành UI là quy tắc điều hành riêng. AC là tiêu chí nghiệm thu, đánh số theo thứ tự các ô trong mỗi ticket. Các ô đánh dấu phản ánh bản ghi, không xác nhận lại chất lượng hiện tại.
- **Độ phủ tham chiếu.** 119 số story duy nhất trong [spec, dòng 36–182](../spec.md#user-stories). 01–50 dẫn 479 lượt, đủ 119/119. 51–55 thêm 72 lượt dẫn tới 53 story khác nhau. Không story nào chỉ dựa vào UI. §3 phân cho mỗi story một đầu mối, kể cả các mục chưa bắt buộc. Không đồng nhất số tham chiếu với số ca đạt.
- **Tình trạng Git.** HEAD, `master` và `origin/master` ở local cùng `e36e42ce4c7eeaa6a524bc703e92c0e1791472d2`. Lúc rà có 14 tệp sửa và 26 tệp mới, index trống. 39 tệp thuộc 52 và một ghi chú của 51. Dùng bản làm việc, gồm Comments mới và 13 tệp client chưa theo dõi. Không suy trạng thái remote từ ref local.
- **Giới hạn.** Rà soát tĩnh tracker, tài liệu, mã liên quan và bằng chứng kiểm thử sẵn có. Không chạy lại ứng dụng, test, APK, CI, mô hình hay kiểm chứng tài liệu CTU. Không truy cập thư mục dataset. Các đánh giá liên quan quyền và pháp lý ở đây đối chiếu yêu cầu dự án. Chưa đánh giá tuân thủ pháp luật hay chất lượng câu trả lời thực tế.

### Nguồn và thứ tự ưu tiên

- [AGENTS](../../../AGENTS.md), [quy ước tracker](../../../docs/agents/issue-tracker.md), [README tracker](../README.md), [spec](../spec.md), [nhãn quyết định](../../../README.md#quy-ước-trạng-thái-quyết-định), [thuật ngữ](../../../GLOSSARY.md). `ready-for-agent` chỉ thể hiện đủ mô tả. Tôn trọng thứ tự và điều kiện đầu vào. `done` cần bằng chứng trong Comments. Báo cáo này không thay Status.
- Đọc trọn [REQUIREMENTS](../../../docs/REQUIREMENTS.md), [FUNCTIONAL_DESIGN](../../../docs/FUNCTIONAL_DESIGN.md), [CODEBASE_DESIGN](../../../docs/CODEBASE_DESIGN.md), [ARCHITECTURE](../../../docs/ARCHITECTURE.md), [API_DESIGN](../../../docs/API_DESIGN.md), [DATABASE_DESIGN](../../../docs/DATABASE_DESIGN.md), [AI_PIPELINE](../../../docs/AI_PIPELINE.md), [KG_BUILDER](../../../docs/KG_BUILDER.md), [TECH_STACK](../../../docs/TECH_STACK.md), [SECURITY](../../../docs/SECURITY.md) và [ROADMAP](../../../docs/ROADMAP.md). Đối chiếu thêm các mục liên quan trong [OPEN_QUESTIONS](../../../docs/OPEN_QUESTIONS.md), [MEMORY](../../../docs/MEMORY.md), [KNOWLEDGE_GRAPH](../../../docs/KNOWLEDGE_GRAPH.md) và [PERFORMANCE](../../../docs/PERFORMANCE.md).
- Theo spec dòng 5–7, ưu tiên ADR và tài liệu chuyên đề. Giữ [ADR-0001](../../../docs/adr/0001-hai-che-do-mo-hinh.md) về local và bộ thử cloud tách biệt, [ADR-0002](../../../docs/adr/0002-khong-phan-quyen-van-ban.md) về quyền phổ biến, [ADR-0003](../../../docs/adr/0003-backend-python-fastapi.md) về FastAPI, [ADR-0004](../../../docs/adr/0004-hai-tien-trinh-ung-dung.md) về API và worker, [ADR-0005](../../../docs/adr/0005-release-hai-instance-neo4j.md) về hai đích Neo4j. Không thêm dịch vụ, ACL văn bản hay quyết định kiến trúc.
- **Phân biệt các mã trùng.** Ví dụ `REQUIREMENTS C-03` cấm tự chuyển cloud, còn `OPEN_QUESTIONS C-03` nói về tài khoản. Mốc 15/01/2027 thuộc `OPEN_QUESTIONS C-08` và FUNCTIONAL_DESIGN §4.3. `OPEN_QUESTIONS C-07` còn chờ phạm vi nguồn, trong khi ràng buộc hỗ trợ tra cứu ở `REQUIREMENTS C-07` đã chốt.

<a id="phan-loai"></a>

## 2. Phân loại từng ticket

**Lớp chính** đứng trước dấu cách. Cột này phân loại theo đầu ra cần chứng minh, không theo thư mục chứa mã. **UI** là trình bày. **B** là Backend / Domain. **K** là AI / Knowledge Graph. **I** là Integration. **O** là Acceptance / Operations. Sau lớp chính là trách nhiệm phụ. `I*` ở UI chỉ dùng lại API 01–02. Tổng cộng **5 UI, 13 B, 16 K, 11 I, 10 O**. 14, 41 và 47–49 vẫn thuộc dải công việc B theo kế hoạch, dù một số đầu ra chính là nghiệm thu.

**Cách đọc bảng**

- Cột UI ghi những màn hình, nơi dùng kết quả hoặc nơi kiểm tra liên quan trực tiếp tại §4. Với 51–55, cột này ghi chính ticket sở hữu. Mobile kế thừa nội dung 52. Chỉ ghi thêm 55 khi có thao tác hoặc phép kiểm riêng cho kênh. Dấu — nghĩa là không có màn hình chuyên biệt cần giao.
- **F** là fixture hoặc kịch bản thử. **R** là bản bàn giao hoặc tệp thật được phép. **P** là PostgreSQL, **N** là Neo4j, **N²** cần hai đích, **S** là File Storage. **P¹** chỉ tiếp cận gián tiếp qua 01–02. Dấu `*` chỉ áp dụng khi phải dựng môi trường hoặc có thành phần tương ứng.
- **T** là quy tắc và mẫu cố định của 02. **M** là adapter chat giả trong kiểm thử. **E** là embedding giả, **L** là Local LLM thật, **CPU** là embedding local thật. Dấu + yêu cầu tách bằng chứng, dấu / chỉ nhánh khác nhau. Dấu – ở model nghĩa là không cần suy luận riêng. Có dữ liệu thật không tự động đòi LLM sinh. 41 tra cứu bản sửa đổi, dùng nhúng thật khi build cần vector. 42 đối chiếu dữ liệu vLLM khi bật, 48 đo local riêng.
- **Cột Model mô tả bằng chứng của ticket.** M và E không thay thế Local LLM ở môi trường phục vụ. 11 và 16–28 kiểm theo kịch bản khi cần gọi model. Ví dụ 23 tóm tắt, 24 trích ứng viên memory và 26 lập kế hoạch dùng port giả trong test, giữ đường local cho chức năng có suy luận. Không bắt mọi ticket UI tải model. 03 chứng minh local nhỏ, 14 và 50 kiểm trên tập thật, 48 tách riêng phép đo local. 31 chỉ mô phỏng provider bên ngoài trong CI. Cloud chỉ được chọn chủ động trong môi trường thử riêng với dữ liệu được phép gửi ra ngoài theo ADR-0001.
- Nhãn cuối là **đề xuất xử lý** ở §8. Bảng không đổi priority, Status hay hợp đồng. Các đường API chưa hiện thực là tên minh họa theo API_DESIGN dòng 5.

### 01–05 · Phiên, lượt hỏi, model và CI

| Ticket | Chính và phụ | UI | Module và API chịu trách nhiệm | Dữ liệu | Model | Giao với ticket khác | Xử lý |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [01 · Đăng nhập Web bằng tài khoản cấp sẵn và quản lý phiên](../issues/01-dang-nhap-web.md) | B UI+I | 51 52 55 | identity · auth, /me, terms, password | P | – | 51 khung, 29 mở rộng hồ sơ | KEEP |
| [02 · Hỏi Trợ lý làm được gì và nhận tiến trình thật trên Web](../issues/02-hoi-dap-dau-tien.md) | I B+K+UI | 51 52 55 | conversations · tạo, tin, run, SSE → ai.public | P | T/M | 04 mở rộng run, 22 phân trang | KEEP |
| [03 · Chạy lượt hỏi đầu tiên bằng model local nhỏ](../issues/03-mo-hinh-local.md) | K I+O | 52 54 | models · ChatModelPort, runtime, health | P | M+L | 31 lưu cấu hình, 42 đo | KEEP |
| [04 · Gửi lại, nối lại và dừng một lượt mà không chạy hai lần](../issues/04-noi-lai-va-huy.md) | B I+K | 52 55 | conversations, runtime · run, events, cancel | P | M | 02 đã có khóa tin và mốc SSE. Thiếu khóa tạo | CLARIFY |
| [05 · Phát hiện thay đổi làm hỏng lượt hỏi ngay trong CI](../issues/05-ci-luot-hoi.md) | O I | — | CI · OpenAPI, SDK, import, build, audit phụ thuộc | F P N* S* | M | 47 dùng lại CI để kiểm quyền | KEEP |

### 06–14 · Từ snapshot đến Citation

| Ticket | Chính và phụ | UI | Module và API chịu trách nhiệm | Dữ liệu | Model | Giao với ticket khác | Xử lý |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [06 · Gửi snapshot thử và nhận báo cáo tiếp nhận](../issues/06-kiem-tra-snapshot-thu.md) | I K+B | 53 54 | releases → registry → intake/plan · job, lỗi | F P S | – | 12 thay adapter, 35 nối Web | CLARIFY |
| [07 · Dựng lại điều khoản trên staging và đối chiếu với tệp nguồn](../issues/07-dung-dieu-khoan-tren-staging.md) | K I | 53 54 | plan, writer · schema, GraphPlan, khóa, embedding | F P N S | E | 08 thêm quan hệ, 09 đọc báo cáo | CLARIFY |
| [08 · Lần theo tác động và phát hiện quan hệ chưa xác minh](../issues/08-doi-chieu-quan-he-phap-ly.md) | K I | 53 | plan, writer, verify, graph · E-04, 8 truy vấn | F P N S | E | 09 báo cáo, 34 người xác minh | KEEP |
| [09 · Xem chênh lệch và xác nhận Graph Release đã kiểm tra](../issues/09-xac-minh-va-phe-duyet-release.md) | K B+I | 53 54 | verify → registry, releases · diff, Verified, Approved | F P N S | E | 08 bộ truy vấn, 10 đổi đích | CLARIFY |
| [10 · Đổi Graph Release và rollback khi vẫn có lượt đang chạy](../issues/10-kich-hoat-va-rollback-release.md) | B I+K | 54 53 | releases, registry · kích hoạt, rollback, giữ đích | F P N² S | M E | 35 nối Web, 48 kiểm tải | KEEP |
| [11 · Tra điều khoản và hỏi ngắn có trích dẫn từ Graph Release thử](../issues/11-tra-truc-tiep-co-trich-dan.md) | K I+B | 52 55 | planning, retrieval, answer · Exact/Vector, H1, Citation | F P N S | M E | 21 mở rộng H1, 32 mở nguồn | CLARIFY |
| [12 · Tiếp nhận snapshot thật theo cách bàn giao của tác giả](../issues/12-tiep-nhan-snapshot-that.md) | I K | 53 | intake, files · đọc bàn giao vào job 06 | R P S | – | 06 kiểm chung, 40 upload khác đường | NEEDS_INFO |
| [13 · Đối chiếu phiên bản, định danh và quan hệ trên văn bản thật](../issues/13-anh-xa-van-ban-that.md) | K I | 53 | intake, plan · định danh, ánh xạ thật, staging | R P N S | E | 07–08 cơ chế, 14 chạy thật. 13 đối chiếu tổ chức cho 36 | NEEDS_INFO |
| [14 · Nghiệm thu hỏi đáp trực tiếp trên tập văn bản thật](../issues/14-nghiem-thu-p2-tren-tap-that.md) | O I+K | 52 | releases + conversations · kiểm P2 trên release thật | R P N S | L+CPU | 11 hành vi, 50 nghiệm thu P3–P5 | NEEDS_INFO |

### 15–21 · Quyết định, truy xuất, áp dụng và kiểm chứng

| Ticket | Chính và phụ | UI | Module và API chịu trách nhiệm | Dữ liệu | Model | Giao với ticket khác | Xử lý |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [15 · Chọn hành động khi thiếu dữ kiện, thiếu căn cứ hoặc lỗi nguồn](../issues/15-quyet-dinh-khi-thieu-can-cu.md) | K O | — | ai.rules · Decision Policy có phiên bản | F | – | 16–21 dùng cùng quyết định | KEEP |
| [16 · Tìm thêm căn cứ theo bốn kênh và giải thích dẫn chiếu còn thiếu](../issues/16-tim-bo-sung-bon-kenh.md) | K I | 52 | runtime, retrieval · 4 kênh, RRF, Budget | F P N S | M E | 11 Exact/Vector, 17 chọn phiên bản | CLARIFY |
| [17 · Tra đúng phiên bản khi quy định thay đổi hoặc có chuyển tiếp](../issues/17-hieu-luc-va-chuyen-tiep.md) | K I | 52 | rules, retrieval · as_of, LegalEffect, chuyển tiếp | F P N S | M E | 11 ngày rõ, 32 dùng lại quy tắc | KEEP |
| [18 · Đối chiếu đối tượng và phân biệt quy định chung, riêng, xung đột](../issues/18-doi-tuong-va-xung-dot.md) | K I+B | 52 | rules, retrieval · đối tượng, điều kiện, xung đột | F P N S | M E | 29 cấp ngữ cảnh cho S1. S3 dùng fixture có kiểu | CLARIFY |
| [19 · Hỏi đúng dữ kiện thiếu và tiếp tục lượt đang chờ](../issues/19-hoi-lam-ro-va-tiep-tuc.md) | I K+B | 52 55 | conversations, runtime · clarification, resume, checkpoint | F P N² S | M E | 04 hủy, 23 lượt mới, 52 thiếu ô làm rõ | CLARIFY |
| [20 · Tra đơn vị phụ trách và hướng dẫn liên hệ có căn cứ](../issues/20-don-vi-phu-trach-va-lien-he.md) | K B+I | 52 | retrieval, answer · đơn vị theo ngày, liên hệ | F P N S | M E | 36 quản trị đầu mối | KEEP |
| [21 · Trả lời tình huống sau khi kiểm chứng toàn bộ nhận định](../issues/21-kiem-chung-toan-bo-cau-tra-loi.md) | K I | 52 | answer, rules · nhiều Claim, Verifier, khuyến cáo | F P N S | M E | 11 H1, 26 thử nhiều vế | CLARIFY |

### 22–28 · Hội thoại, memory, nhiều vế và phản hồi

| Ticket | Chính và phụ | UI | Module và API chịu trách nhiệm | Dữ liệu | Model | Giao với ticket khác | Xử lý |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [22 · Tìm, đổi tên và xuất hội thoại với trích dẫn gốc](../issues/22-lich-su-va-xuat-hoi-thoai.md) | B I | 52 55 | conversations · tìm, cursor, đổi tên, export | F P N S | M | 02 còn giới hạn, 52 lọc cục bộ | CLARIFY |
| [23 · Hỏi nối tiếp sau khi hội thoại dài hoặc đổi Graph Release](../issues/23-hoi-noi-tiep-va-tom-tat.md) | K I | 52 | memory, planning · STM, tóm tắt, viết lại | F P N S | M | 19 resume, 24 giữa hội thoại | KEEP |
| [24 · Tự ghi nhớ có giới hạn và cho chủ tài khoản xem, xóa](../issues/24-ghi-nho-va-xoa-giua-hoi-thoai.md) | K B+I | 52 55 | memory, ai.public · /me/memories, PostgresStore | F P N S | M | 25 xóa thread riêng, 46 phát lại dấu | CLARIFY |
| [25 · Xóa ngay hội thoại và ngăn tiếp tục lượt đã xóa](../issues/25-xoa-hoi-thoai-va-checkpoint.md) | B K+I | 52 55 | conversations · DELETE, cancel_run, delete_thread | F P N S | M | 28 nội dung chia sẻ, 44 dọn | CLARIFY |
| [26 · Trả lời từng vế và chỉ rõ phần thiếu căn cứ](../issues/26-cau-hoi-nhieu-ve.md) | K I+O | 52 | planning, runtime · Template Planner, DAG | F P N S | M E | 21 kiểm Claim, 50 ca thật | KEEP |
| [27 · Hướng dẫn thủ tục, hồ sơ và biểu mẫu theo căn cứ](../issues/27-quy-trinh-ho-so-bieu-mau.md) | K I | 52 | retrieval, answer · quy trình, hồ sơ, Form | F P N S | M E | 08 dựng quan hệ, 50 kiểm mẫu thực | KEEP |
| [28 · Báo sai, tìm lại căn cứ và chỉ chia sẻ lượt được chọn](../issues/28-phan-hoi-va-tim-lai-can-cu.md) | B K+I | 52 53 55 | conversations · tiếp nhận, giới hạn lượt chia sẻ, start_run | F P N S | M E | 37 phân loại, 25 xóa liên đới | CLARIFY |

### 29–39 · API nghiệp vụ và tích hợp hai kênh

| Ticket | Chính và phụ | UI | Module và API chịu trách nhiệm | Dữ liệu | Model | Giao với ticket khác | Xử lý |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [29 · Cấp tài khoản và kiểm tra quyền sau khi đổi hồ sơ](../issues/29-cap-va-quan-ly-tai-khoan.md) | B I | 51 52 54 55 | identity · users, roles, /me, preferences | P | – | 01 phiên, 51 chế độ USER, S1 của 18 cần hồ sơ từ phiên | CLARIFY |
| [30 · Đăng nhập và gửi câu hỏi từ APK Android](../issues/30-hoi-dap-tren-apk.md) | I B | 51 52 55 | app, transport, identity · APK, địa chỉ, phiên native | P | M | 55 mô phỏng, 39 liên thông | CLARIFY |
| [31 · Đổi model theo nhiệm vụ và thử kết nối trong đúng môi trường](../issues/31-cau-hinh-model.md) | B K+I | 54 | operations, models · profile, assignment, kiểm kết nối | F P | M/L | 03 adapter, 42 sức khỏe, 47 đổi nhúng | CLARIFY |
| [32 · Tìm văn bản theo ngày và mở đúng nguồn trích dẫn](../issues/32-tra-cuu-va-mo-nguon.md) | I B+K | 52 55 | documents → ai.public.lookup, files · tìm, đọc nguồn | F P N S | –/E | 17 chọn thời điểm, 11 gắn Citation | CLARIFY |
| [33 · Sửa khai báo văn bản và xem lại lịch sử trước phát hành](../issues/33-khai-bao-van-ban.md) | B I | 53 | documents, files · khai báo, tác động, lịch sử, xóa mềm | F P S | – | 34 xác minh, 40 nhận tệp | CLARIFY |
| [34 · Đối chiếu bản dựng với tệp gốc và xử lý đề xuất chưa xác minh](../issues/34-doi-chieu-va-xac-minh.md) | I B+K | 53 | documents, files · đối chiếu, quyết định từng đề xuất | F P N S | E | 08–09 báo cáo, 34 xác minh từng mục cho 36, 35 nối J6 | CLARIFY |
| [35 · Dựng, phê duyệt và đổi Graph Release từ Web](../issues/35-dieu-hanh-release-tren-web.md) | I B+K | 53 54 | releases, operations · J6, tác vụ và log đã che | F P N² S | M E | 06–10 giữ nghiệp vụ, 42 tổng hợp | CLARIFY |
| [36 · Tra cây đơn vị và đổi đầu mối gợi ý cho câu hỏi](../issues/36-co-cau-va-dau-moi.md) | B I+K | 54 52 53 | operations · cây theo ngày, liên hệ, đề xuất có nguồn | F P N S | M E | 36 tích hợp vòng đời, 34 xác minh, 10 đổi đích, 20 liên hệ | CLARIFY |
| [37 · Đi từ tổng quan pháp chế tới xử lý một phản hồi](../issues/37-phan-loai-phan-hoi.md) | B I | 53 54 | conversations · tổng quan, phân loại, chuyển và lưu lịch sử xử lý | F P | – | 28 giới hạn lượt, 42 chỉ đo kỹ thuật | CLARIFY |
| [38 · Tra lại ai đã thay đổi tài khoản và cấu hình](../issues/38-tra-cuu-audit.md) | B O+I | 54 | operations · đọc audit, lọc và phân trang | F P | – | 01 và từng lệnh ghi, 47 đối soát | CLARIFY |
| [39 · Tiếp tục cùng hội thoại và memory giữa Android và Web](../issues/39-dong-bo-web-android.md) | I B+O | 51 52 55 | transport, conversations · cùng tài nguyên khi mở lại | F P N S | M E | 30 APK, 04 run, 50 dữ liệu thật | CLARIFY |

### 40–50 · Bàn giao thật, vận hành và nghiệm thu

| Ticket | Chính và phụ | UI | Module và API chịu trách nhiệm | Dữ liệu | Model | Giao với ticket khác | Xử lý |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [40 · Tải tệp nguồn và nhận kết quả bàn giao theo B-06](../issues/40-tai-tep-theo-b06.md) | B I+O | 53 | documents, files · tiếp nhận và trạng thái B-06 | R P S | – | 33 khai báo, 12 đọc bàn giao | NEEDS_INFO |
| [41 · Phát hành một văn bản sửa đổi từ tệp thật và tra lại bản cũ](../issues/41-phat-hanh-sua-doi-that.md) | I O+K | 53 54 52 | documents, releases, Builder · khép kín J4 | R P N S | CPU* | 40 đầu vào, 35 J6, 32 đọc. Kiểm luồng 36 khi đủ mẫu | NEEDS_INFO |
| [42 · Phát hiện lượt chậm hoặc lỗi trên trang giám sát](../issues/42-giam-sat-tu-vet-run.md) | O B+I | 54 | operations, runtime · vết run, health, metrics | F P N S | M+L* | 02 mốc đầu, 35 job, 48 tạo tải | CLARIFY |
| [43 · Chạy một câu hỏi độc lập trên release và cấu hình cố định](../issues/43-hoi-doc-lap-co-dinh-release.md) | I K+O | — | ai.offline · runtime với release, as_of và cấu hình cố định | F P N S | M E | 42 trường vết, công cụ chấm để sau | KEEP |
| [44 · Dọn đúng hạn và loại phản hồi khi chủ sở hữu xóa hội thoại](../issues/44-don-du-lieu-het-han.md) | O B+I | — | operations · dọn, gọi lại xóa conversation và memory | F P N* S* | M* | 25 xóa, 28 hàng đợi, 45 giữ nguồn | CLARIFY |
| [45 · Sao lưu mã hóa và giữ nguồn của trích dẫn cũ](../issues/45-sao-luu-va-giu-nguon.md) | O B+I | — | backup · pg_dump, age, kho snapshot dài hạn | F P N S | E* | 44 tính tham chiếu, 46 phục hồi | KEEP |
| [46 · Khôi phục bản cũ mà không làm sống lại dữ liệu đã xóa](../issues/46-khoi-phuc-sau-khi-xoa.md) | O I | — | restore · pg_restore, dấu xóa, dựng lại qua worker | F P N S | M* E | 44 dọn, 45 bản sao | KEEP |
| [47 · Kiểm quyền và bảo vệ dữ liệu khi có chỉ thị không đáng tin](../issues/47-kiem-tra-quyen-va-an-toan.md) | O I+B+K | 51 52 53 54 55 | identity, runtime, audit · kiểm chéo toàn hệ thống | F P N S | M E | từng API tự bảo vệ, 40 riêng upload | CLARIFY |
| [48 · Kiểm tải khi vừa hỏi, vừa dựng và đổi release](../issues/48-thu-tai-khi-doi-release.md) | O I+K | — | proxy, runtime, registry · tải và đổi release | F P N² S | M E+L | 04 hàng đợi, 10 đổi đích, 42 đo | KEEP |
| [49 · Mở và đóng đường dùng thử HTTPS qua reverse proxy](../issues/49-truy-cap-thu-qua-https.md) | O I | — | proxy TLS, Compose · tunnel thử riêng | P | T | 01 xác thực, 04 nối lại, 03 tunnel model khác | KEEP |
| [50 · Đối chiếu câu trả lời tình huống và thủ tục trên nguồn thật](../issues/50-doi-chieu-nghiep-vu-tren-tap-that.md) | O I+K | 52 53 55 | runtime, documents, legal · nghiệm thu CTU hai kênh | R P N S | L+CPU | 14 P2, 41 J4, 35 J6, 39 J7 kỹ thuật | NEEDS_INFO |

### 51–55 · UI First

| Ticket | Chính và phụ | UI | Module và API chịu trách nhiệm | Dữ liệu | Model | Giao với ticket khác | Xử lý |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [51 · Khung ứng dụng và điều hướng](../issues/51-khung-ung-dung-va-dieu-huong.md) | UI I* | 51 | app · AppShell, navigation, StateView, tokens | F P¹ | T | 01 phiên, 02 chat, 29/47 quyền | CLARIFY |
| [52 · Giao diện USER](../issues/52-ui-user.md) | UI I* | 52 | chat, documents, account · giao diện và trạng thái cục bộ | F P¹ | T | 51 điều hướng, 04 đối soát, 29 phiên và khóa | SPLIT |
| [53 · Giao diện LEGAL_OFFICER](../issues/53-ui-legal-officer.md) | UI — | 53 | legal · tổng quan, văn bản, xác minh, duyệt, phản hồi | F P¹ | – | 53 giữ hàng đợi J5 và màn hình J6. 37 và 35 nối tương ứng | CLARIFY |
| [54 · Giao diện ADMIN](../issues/54-ui-admin.md) | UI — | 54 | admin · vận hành, tài khoản, tổ chức, log và sức khỏe | F P¹ | – | Dùng lại 53 cho J5 và J6. 54 chỉ mở hàng đợi đã lọc | MERGE |
| [55 · Giao diện Mobile](../issues/55-ui-mobile.md) | UI I* | 55 | app, chat, documents · cảm ứng, bàn phím, safe area | F P¹ | T | 52 dùng chung, 30 native, 39 đồng bộ | CLARIFY |

<a id="owner"></a>

## 3. Bản đồ trách nhiệm và điều kiện nghiệm thu

**Đề nghị duyệt 47 ticket 03–49.** Có 42 ticket dùng được dữ liệu thử và 5 ticket cần nguồn thật. Các hàng 01–02 và 50–55 chỉ làm rõ nơi bàn giao, không tính vào 47. Phân công đã duyệt cho [04](#doi-soat-04), [29](#phien-29), [18](#nghiem-thu-18), [J5](#tich-hop-j5), [J6](#graph-release-web) và [36](#co-cau-36) tiếp tục áp dụng. Bản đồ này dùng để duyệt phân công trước khi cập nhật tracker một lượt.

| Nhóm | Dùng dữ liệu thử | Cần nguồn thật | Điểm bàn giao cần kiểm |
| --- | --- | --- | --- |
| [03–05](#map-03) · Model, run, CI | 03–05 | — | 03 kiểm model local. 04 đối soát yêu cầu khi mất phản hồi. 05 kiểm hợp đồng trong CI. |
| [06–14](#map-03) · Builder và căn cứ | 06–11 | 12–14 | 06–10 nối Builder và API. 35 nối Web. 11 trả lời có trích dẫn. 14 kiểm P1–P2 với nguồn thật. |
| [15–21](#map-15) · Quyết định và kiểm chứng | 15–21 | — | 15 kiểm quy tắc thuần, 16 nối vào runtime. 18 phải kiểm S1 qua phiên do 29 cung cấp. 21 kiểm toàn bộ nhận định. |
| [22–28](#map-15) · Hội thoại, memory và phản hồi | 22–28 | — | 25 xóa hội thoại. 28 nhận một lượt chia sẻ. 37 xử lý. 44 kiểm dọn, 46 kiểm sau khôi phục. |
| [29–39](#map-29) · Tài khoản, hai kênh và quản trị | 29–39 | — | 30 nối APK, 39 kiểm cả hai chiều. 34 xác minh từng mục, 35 nối J6 trên Web, 36 theo dõi đề xuất, 37 xử lý J5. |
| [40–41](#map-29), [42–49](#map-42) · Nguồn, vận hành và kiểm liên thông | 42–49 | 40–41 | 40 nhận tệp, 41 kiểm J4. 42–49 kiểm giám sát, dữ liệu, quyền, tải và vận hành. 50 giữ nghiệm thu nghiệp vụ CTU. |

**Cách đọc bốn vai trò**

- **UI Owner** giữ màn hình hoặc thành phần. Các số khác nhau trong cùng ô phụ trách các thao tác riêng. Dấu — nghĩa là không cần giao thêm màn hình. 51 giữ khung, 52 giữ nội dung cá nhân, 53 giữ pháp chế, 54 giữ quản trị, 55 giữ hành vi Mobile.
- **Backend/Domain Owner** giữ quy tắc, dữ liệu và kiểm quyền của từng thao tác. Với AI, KG, CI hoặc vận hành, cột này ghi chủ module hoặc công cụ thực tế. Lỗi nghiệp vụ trả về đúng chủ đó.
- **Integration Owner** là ticket ghi đầu ô, chịu trách nhiệm ghép và kiểm luồng được nêu trong ô. Khi có UI, nối API vào màn hình có sẵn, kiểm quyền, trạng thái chờ, lỗi và dữ liệu sau khi tải lại. Với luồng nội bộ, kiểm đầu ra qua giao diện module, job hoặc script. Không phát sinh màn hình mới để kiểm thử.
- **Acceptance Owner** là ticket phải cung cấp bằng chứng cho các tiêu chí của dòng đó. Bảng nêu các ca đại diện. Giữ đủ **202 tiêu chí gốc của 03–49** và ghi bằng chứng vào Comments khi triển khai. 14 kiểm P1–P2, 41 kiểm J4, 47 kiểm an toàn, 48 đo tải và 50 kiểm nghiệp vụ thật. Các lần kiểm này không chuyển quyền sở hữu nghiệp vụ cho bên nghiệm thu.

**Phạm vi kiểm.** S1 là Public API qua HTTP và SSE. S2 là job Builder, registry, staging và báo cáo. S3 là bảng Decision Policy và Legal Rules thuần, có phiên bản, không I/O. Theo [spec dòng 332–375](../spec.md#testing-decisions), chỉ thay model tại port thích hợp. Dùng PostgreSQL và Neo4j thật khi cần, kho tệp tạm, hủy môi trường sau thử. Không thay toàn bộ AI, Planner, Retrieval, Policy hoặc Verifier. Trình duyệt, APK, build, tải và script là bằng chứng bổ trợ. Phải kiểm trình duyệt khi triển khai phần giao diện. Tự động hóa trọn J1–J7 vẫn PROPOSED.

**Cách đọc cột dữ liệu.** **Thử** cho phép dùng fixture cô lập, tài khoản thử hoặc câu tự soạn. Tùy tiêu chí, vẫn cần kiểm quyền trên server, DB thật, APK, model hoặc hạ tầng thật. **Thật** cần bản bàn giao hoặc tệp thật được phép. Các nhãn mô tả đầu vào, không xác nhận ca đã đạt. [README tracker dòng 72–82 và 196–201](../README.md) và [CODEBASE_DESIGN §7–8](../../../docs/CODEBASE_DESIGN.md) quy định ranh giới.

**Thứ tự.** Giữ UI First và [102 phụ thuộc cứng](#phu-thuoc). Việc nêu một ticket kiểm lại ở giai đoạn sau không thêm `Blocked by`. Ví dụ, 15 nghiệm thu S3 độc lập. 16 chịu trách nhiệm đưa kết quả của 15 vào luồng hỏi. 18 có thể làm S3 trước 29 nhưng chưa được `done` khi thiếu S1. Không gom việc tích hợp vào cuối dự án.

<a id="map-03"></a>

### 3.1. 01–14 · Nền, run, Builder và luồng trực tiếp

| Ticket | Layer chính | UI Owner | Backend/Domain Owner | Integration Owner | Acceptance Owner | Dữ liệu và điều kiện kiểm |
| --- | --- | --- | --- | --- | --- | --- |
| [01](../issues/01-dang-nhap-web.md) | B | 01 đăng nhập, 51 lối vào, 52 Tài khoản | 01 phiên Web | 01 đăng nhập → app | 01 · S1 + Web, phiên cũ bị từ chối | Nền · tài khoản và phiên thử. |
| [02](../issues/02-hoi-dap-dau-tien.md) | I | 52 chat, 51 khung | 02 hội thoại và run P1 | 02 chat → REST/SSE | 02 · S1 + Web, một run, lưu rồi phát | Nền · hội thoại thử, cấu hình 02. |
| [03](../issues/03-mo-hinh-local.md) | K | 52 chat, 54 cấu hình qua 31 | 03 adapter model và kiểm tra kết nối | 03 nối endpoint local vào luồng hỏi 02 | 03 · S1 + Web, engine, phiên bản và số lần gọi thật | **Thử** · câu phi pháp lý và model local nhỏ thật. Ghi nguồn, checksum, giấy phép. |
| [04](../issues/04-noi-lai-va-huy.md) | B | 52 dừng và khôi phục, 55 thao tác chạm | 04 chống trùng hai POST, đối soát, hàng đợi và vòng đời run | 04 nối REST, SSE, dừng và [đối soát 201/202](#doi-soat-04) | 04 · S1 hai client, mất phản hồi, hủy, nối lại không chạy lặp | **Thử** · SSE thật, adapter chờ. 29 kiểm lại phần phiên. |
| [05](../issues/05-ci-luot-hoi.md) | O | — | 05 quy trình CI, không thêm API | 05 nối OpenAPI, client, kiểm phụ thuộc và build | 05 · S1, thử phá hợp đồng. Bổ sung S2/S3 khi có | **Thử** · CI và build thật, kho tạm. Không gọi cloud. |
| [06](../issues/06-kiem-tra-snapshot-thu.md) | I | 53 job, 54 tác vụ qua 35 | 06 releases, registry và tiếp nhận snapshot | 06 nối API với worker qua job PostgreSQL | 06 · S1+S2, tranh job, loại bản ghi sai quyền | **Thử** · snapshot, hai worker, PostgreSQL và tệp tạm. |
| [07](../issues/07-dung-dieu-khoan-tren-staging.md) | K | 53 đối chiếu, 54 tiến độ | 07 Builder lập kế hoạch, ghi staging | 07 nối đầu vào đã kiểm với ghi và đọc lại | 07 · S2, chạy lại ổn định, sai chiều vector phải dừng | **Thử** · PostgreSQL, Neo4j và embedding giả. |
| [08](../issues/08-doi-chieu-quan-he-phap-ly.md) | K | 53 quan hệ qua 34 | 08 ánh xạ quan hệ, mẫu đọc đăng ký | 08 nối quan hệ, truy vấn và báo cáo staging | 08 · S2, tám tác động, tám truy vấn, nguồn | **Thử** · thay đổi có nguồn, thiếu nguồn và nhãn gốc. |
| [09](../issues/09-xac-minh-va-phe-duyet-release.md) | K | 53 báo cáo và duyệt, 54 xem dấu duyệt | 09 kiểm toàn vẹn, diff, duyệt nội dung | 09 nối báo cáo Builder với REST duyệt | 09 · S2+S1, quyền, lỗi, ghi rõ truy vấn chưa kiểm | **Thử** · hai snapshot. 34 kiểm đủ tám ca khi có 08. |
| [10](../issues/10-kich-hoat-va-rollback-release.md) | B | 54 lệnh ADMIN, 53 danh sách chung | 10 con trỏ release, giữ đích và bản chiếu | 10 nối registry với run, đổi đích và rollback | 10 · S1+S2, run cũ giữ đích, bản chiếu đổi đúng | **Thử** · hai Neo4j, hai release, adapter giữ chậm. |
| [11](../issues/11-tra-truc-tiep-co-trich-dan.md) | K | 52 thẻ căn cứ, 55 chạm | 11 tra trực tiếp và tạo Citation | 11 nối kết quả đã kiểm với SSE, thẻ và tin lưu | 11 · S1, chặn sai số, sai nghĩa và sai phiên bản | **Thử** · Builder, duyệt, kích hoạt. Chỉ giả lập port model. |
| [12](../issues/12-tiep-nhan-snapshot-that.md) | I | 53 xem báo cáo qua 35 | 12 adapter tiếp nhận qua files | 12 đưa bàn giao thật qua cùng job 06 | 12 · S2, đối chiếu quyền, hash, lỗi từng bản ghi | **Thật** · B-01, K-19, bản bàn giao được phép. Độc lập B-06. |
| [13](../issues/13-anh-xa-van-ban-that.md) | K | 53 đối chiếu qua 34 | 13 ánh xạ, định danh và lịch sử đơn vị | 13 nối adapter với kế hoạch dựng và nguồn | 13 · S2, đánh số lại, nguyên văn, hash, `org_id` và lịch sử | **Thật** · mẫu và quy ước đã bàn giao. Có thể giả lập embedding. |
| [14](../issues/14-nghiem-thu-p2-tren-tap-that.md) | O | 52 hỏi và xem căn cứ | 03 model, 06–10 release, 11 trả lời, 13 ánh xạ | 14 kiểm chuỗi thật P1–P2 từ Builder tới client | 14 · S2+S1, tách kết quả luồng và điều kiện mở rộng 8/8 | **Thật** · B-12, K-18, LLM local và embedding CPU thật. |

<a id="map-15"></a>

### 3.2. 15–28 · AI, hội thoại và phản hồi

| Ticket | Layer chính | UI Owner | Backend/Domain Owner | Integration Owner | Acceptance Owner | Dữ liệu và điều kiện kiểm |
| --- | --- | --- | --- | --- | --- | --- |
| [15](../issues/15-quyet-dinh-khi-thieu-can-cu.md) | K | — | 15 Decision Policy, bảng hành động | 16 đưa Policy vào runtime lần đầu | 15 · S3, ưu tiên tín hiệu, thiếu căn cứ, hết Budget | **Thử** · bảng có phiên bản, không cần I/O, DB hay model. |
| [16](../issues/16-tim-bo-sung-bon-kenh.md) | K | 52 kết quả và lý do | 16 truy xuất bốn kênh và Budget | 16 nối 15 với truy xuất, câu trả lời và SSE | 16 · S1, cạn hạn mức, thiếu nguồn, PARTIAL | **Thử** · index Neo4j thật, vector và lỗi có kịch bản. |
| [17](../issues/17-hieu-luc-va-chuyen-tiep.md) | K | 52 ngày và căn cứ | 17 hiệu lực, phiên bản và chuyển tiếp | 17 nối ngày xét với Citation và cảnh báo | 17 · S3+S1, hai mốc, biên chưa rõ, đọc lại | **Thử** · thời điểm có kiểm soát và release thử. |
| [18](../issues/18-doi-tuong-va-xung-dot.md) | K | 52 giả định áp dụng | 18 xét đối tượng và thẩm quyền, 29 cấp ngữ cảnh | 18 nối ngữ cảnh phiên với quy tắc và giải thích | 18 · S3, [S1 bắt buộc](#nghiem-thu-18) hai tài khoản, có hỏi thay | **Thử** · S3 dùng hồ sơ có kiểu. S1 cần phiên thật từ 29. |
| [19](../issues/19-hoi-lam-ro-va-tiep-tuc.md) | I | 52 nhập bổ sung, 55 bàn phím | 19 yêu cầu làm rõ và checkpoint, 04 hủy | 19 nối ô chat với resume cùng run | 19 · S1, đua resume, hủy và hết hạn nhả đích | **Thử** · hai tài khoản, PostgreSQL, hai Neo4j và SSE. |
| [20](../issues/20-don-vi-phu-trach-va-lien-he.md) | K | 52 liên hệ | 20 xác định đơn vị theo căn cứ, 36 dữ liệu vận hành | 20 đưa liên hệ và loại hướng dẫn vào kết quả lưu | 20 · S1, căn cứ trước gợi ý, thiếu thì không đoán | **Thử** · đổi tên, sáp nhập, có hoặc thiếu liên hệ. |
| [21](../issues/21-kiem-chung-toan-bo-cau-tra-loi.md) | K | 52 câu trả lời và cảnh báo | 21 kiểm toàn bộ Claim, mẫu trả lời | 21 nối Verifier với tin lưu, lịch sử và SSE | 21 · S1+S3, sai số, đúng số sai nghĩa, không lộ nháp | **Thử** · adapter sinh lỗi, Verifier thật. 29 lưu cách xưng hô. |
| [22](../issues/22-lich-su-va-xuat-hoi-thoai.md) | B | 52 lịch sử và tài khoản, 55 chọn lại | 22 lịch sử, đổi tên, tìm và xuất | 22 nối REST vào hai lối mở lịch sử và xuất | 22 · S1, đủ trang, giữ nguyên Citation, không sinh lại | **Thử** · hai tài khoản, hai release, DB thật. |
| [23](../issues/23-hoi-noi-tiep-va-tom-tat.md) | K | 52 hỏi nối tiếp | 23 ngữ cảnh trong thread và tóm tắt | 23 nối lịch sử đã kiểm quyền vào lượt mới | 23 · S1, vượt cửa sổ, đổi release, truy xuất lại | **Thử** · hội thoại ngắn và dài. Giả lập tóm tắt, viết lại. |
| [24](../issues/24-ghi-nho-va-xoa-giua-hoi-thoai.md) | K | 52 cài đặt, 55 chạm | 24 memory qua hội thoại, REST cá nhân và dấu xóa | 24 nối cài đặt qua Backend tới bộ nhớ của chủ | 24 · S1, lọc nhạy cảm, xóa, chặn ghi muộn | **Thử** · hai chủ, PostgreSQL, ứng viên hợp lệ và lỗi. |
| [25](../issues/25-xoa-hoi-thoai-va-checkpoint.md) | B | 52 xác nhận xóa, 55 chạm | 25 xóa hội thoại, sự kiện và checkpoint | 25 nối hai lối xóa với cùng lệnh và hủy run | 25 · S1, mất ngay, không resume, giữ memory dài hạn | **Thử** · hai chủ, client thứ hai, run chờ. 44 kiểm cùng 28. |
| [26](../issues/26-cau-hoi-nhieu-ve.md) | K | 52 kết quả theo vế | 26 lập và kiểm kế hoạch nhiều vế | 26 kiểm J2 từ job Builder qua phê duyệt tới SSE | 26 · S2→S1, sai số và sai nghĩa, giữ Claim đúng | **Thử** · Builder và DB thật, adapter giả, không thay Planner. |
| [27](../issues/27-quy-trinh-ho-so-bieu-mau.md) | K | 52 các bước, hồ sơ và biểu mẫu | 27 quy trình và hiệu lực biểu mẫu | 27 nối căn cứ từng bước và cảnh báo vào chat | 27 · S1, thiếu bước, mẫu bị thay, hiệu lực chưa rõ | **Thử** · quy trình, phụ lục và mẫu thay thế. |
| [28](../issues/28-phan-hoi-va-tim-lai-can-cu.md) | B | 52 gửi, 55 chạm, 53 xem qua 37 | 28 nhận, giới hạn một lượt và tìm lại | 28 nối hộp thoại với API phản hồi và SSE khi báo sai | 28 · S1, đúng chủ và lượt, hủy, nguồn lỗi. 37 kiểm xử lý | **Thử** · nhiều lượt, hai chủ, ba vai trò, không lộ memory. |

<a id="map-29"></a>

### 3.3. 29–41 · Quản trị, Mobile và phát hành

| Ticket | Layer chính | UI Owner | Backend/Domain Owner | Integration Owner | Acceptance Owner | Dữ liệu và điều kiện kiểm |
| --- | --- | --- | --- | --- | --- | --- |
| [29](../issues/29-cap-va-quan-ly-tai-khoan.md) | B | 54 cấp, 52 sửa, 51 chế độ, 55 Mobile | 29 identity, hồ sơ, quyền, phiên và khóa | 29 nối hai form, cấp lại khóa và cấp ngữ cảnh phiên | 29 · S1 + Web, lưu rồi tải lại, phiên cũ, khóa và thu hồi | **Thử** · ba vai trò, đăng nhập và refresh thật. [S1 của 18](#nghiem-thu-18) do 18 kiểm. |
| [30](../issues/30-hoi-dap-tren-apk.md) | I | 51 khung, 52 chat, 55 cấu hình và chạm | 01 xác thực, 02 chat, 30 cấu hình và phiên Android | 30 nối Capacitor với REST/SSE của 01–02 | 30 · S1 + APK, đổi máy chủ, không chuyển bí mật cũ | **Thử** · cài APK trên máy hoặc giả lập, adapter chat giả. |
| [31](../issues/31-cau-hinh-model.md) | B | 54 cấu hình model | 31 lưu profile, gán nhiệm vụ và thử kết nối | 31 nối form với health và adapter 03 | 31 · S1, thử không đổi cấu hình, không tự chuyển cloud | **Thử** · local hoặc port giả. Cloud chỉ ở môi trường riêng với dữ liệu được phép, ngoài CI. |
| [32](../issues/32-tra-cuu-va-mo-nguon.md) | I | 52 tra cứu và chi tiết, 55 chạm | 32 documents và tệp, 17 chọn phiên bản | 32 nối tra cứu và thẻ đến cùng chi tiết nguồn | 32 · S1, ba vai, đổi đích khi đọc, sai hash | **Thử** · hai phiên bản, tệp tạm và bản chưa phát hành. |
| [33](../issues/33-khai-bao-van-ban.md) | B | 53 quản lý văn bản | 33 khai báo, tác động, quyền và lịch sử | 33 nối form vào registry, đọc lại bản khai và audit | 33 · S1 + Web, F5, xóa mềm, không đổi active | **Thử** · tệp có sẵn, hai bản khai. Upload thuộc 40. |
| [34](../issues/34-doi-chieu-va-xac-minh.md) | I | 53 đối chiếu và xác minh | 34 căn cứ, người xử lý và kết quả từng đề xuất | 34 nối báo cáo, đoạn nguồn và xác minh trên 53 | 34 · S1+S2, tám truy vấn, nhận hoặc bác, không sửa staging | **Thử** · nguồn lệch, đề xuất chờ. 36 theo dõi cùng đề xuất tổ chức. |
| [35](../issues/35-dieu-hanh-release-tren-web.md) | I | 53 màn hình chung, 54 vận hành | 06 job, 07 dựng, 08 quan hệ, 09 duyệt, 10 đổi đích | 35 nối toàn bộ [J6 trên Web](#graph-release-web) với API và tác vụ | 35 · S1+S2 + Web, hai dấu, rollback, tải lại | **Thử** · hai Neo4j, embedding giả. Không chờ upload. |
| [36](../issues/36-co-cau-va-dau-moi.md) | B | 54 tạo và theo dõi, 53 xác minh, 52 liên hệ | 36 vòng đời đề xuất, trạng thái, dữ liệu vận hành. 34 xác minh | 36 [điều phối đề xuất](#co-cau-36), kiểm cây sau kích hoạt và rollback | 36 · S1+S2, một đề xuất, hai mốc, kiểm gợi ý qua 20 | **Thử** · hai release đổi tên hoặc sáp nhập. 13 và 41 kiểm nguồn thật. |
| [37](../issues/37-phan-loai-phan-hoi.md) | B | 53 hàng đợi chung, 54 lối vào lọc sẵn | 37 tổng quan pháp chế, phân công và lịch sử xử lý | 37 nối [J5](#tich-hop-j5) với dữ liệu giới hạn của 28 | 37 · S1 + Web, quyền, trạng thái, ghi chú, số chờ và lịch sử sau F5 | **Thử** · hai hội thoại, một lượt gửi, ba vai trò. |
| [38](../issues/38-tra-cuu-audit.md) | B | 54 Audit Log | 38 truy vấn qua operations. Mỗi lệnh tự ghi audit | 38 nối bộ lọc, phân trang và chi tiết chỉ đọc | 38 · S1, che dữ liệu, cấm sửa hoặc đọc trái quyền | **Thử** · sự kiện thành công và thất bại. 47 kiểm chéo. |
| [39](../issues/39-dong-bo-web-android.md) | I | 51 khung, 52 chức năng, 55 chạm | 02 run, 04 nối lại, 19 làm rõ, 22–25 dữ liệu, 28 phản hồi, 29 phiên, 32 tra cứu | 39 nối J7 hai chiều Web và APK qua cùng API | 39 · S1 + Web và APK, một run, đọc lại thay đổi, đổi người | **Thử** · hai client, cùng chủ và khác chủ, DB thật. |
| [40](../issues/40-tai-tep-theo-b06.md) | B | 53 chọn tệp và theo dõi bàn giao | 40 tiếp nhận, kiểm tệp và quyền. 33 khai báo | 40 nối upload với files, khai báo và kết quả bàn giao | 40 · S1 + Web, tệp sai, quyền, hash và lỗi | **Thật** · B-06, tệp được phép và quy ước nhận tệp. |
| [41](../issues/41-phat-hanh-sua-doi-that.md) | I | 53 sửa và kiểm, 54 kích hoạt, 52 tra | 40 tệp, 13 ánh xạ, 34 xác minh, 09–10 release, 32 đọc | 41 kiểm J4 trên Web qua 35 và tra lại bằng tài khoản khác | 41 · S2→S1, hai mốc sửa đổi. Kiểm liên thông cơ cấu khi đủ mẫu | **Thật** · đầu ra B-06, bản sửa đổi B-12/K-18, nguồn đối chiếu. |

<a id="co-cau-36"></a>

#### Cơ cấu tổ chức · Phương án A đã duyệt

**[36](../issues/36-co-cau-va-dau-moi.md) là Integration Owner của toàn bộ quy trình thay đổi cơ cấu.** 36 quản lý một đề xuất xuyên suốt vòng đời, theo dõi trạng thái và kiểm cây sau kích hoạt hoặc rollback. Không nhân bản đề xuất khi chuyển vai trò hoặc tiếp nhận kết quả xác minh.

1. **Tạo và theo dõi.** [54](../issues/54-ui-admin.md) sở hữu giao diện ADMIN tạo đề xuất kèm nguồn và theo dõi tiến độ. 36 nối giao diện với nghiệp vụ. Cây pháp lý chỉ đọc. Tách tên hiển thị, liên hệ có nguồn và đầu mối vận hành khỏi quan hệ pháp lý.
2. **Xem xét và xác minh.** [53](../issues/53-ui-legal-officer.md) dùng lại màn hình pháp chế để nhận, xem xét và xác minh cùng đề xuất. [34](../issues/34-doi-chieu-va-xac-minh.md) kiểm căn cứ và ghi người xử lý, thời điểm, kết quả chấp nhận hoặc bác. 36 dùng kết quả đó để theo dõi trạng thái. Không xây màn hình xác minh thứ hai. Xác minh từng mục không tự phê duyệt release.
3. **Ánh xạ và phát hành.** Trên bản bàn giao được phép, [13](../issues/13-anh-xa-van-ban-that.md) đối chiếu ánh xạ, `org_id` và lịch sử với nguồn thật. [35](../issues/35-dieu-hanh-release-tren-web.md) nối toàn bộ J6 trên Web. 09 giữ nghiệp vụ phê duyệt, 10 giữ kích hoạt, rollback và đổi bản chiếu. 36 không ghi trực tiếp vào Neo4j hay sửa cây pháp lý.
4. **Kiểm kết quả.** 36 dùng hai release thử có đổi tên hoặc sáp nhập. Kiểm cùng đề xuất ở 54 và 53, cây giữ nguyên khi chưa đủ điều kiện, thay đổi đúng sau xác minh, duyệt và kích hoạt, trở về bản chiếu cũ khi rollback. [41](../issues/41-phat-hanh-sua-doi-that.md) kiểm liên thông trên nguồn thật khi có đủ mẫu. Thiếu mẫu cơ cấu phải ghi riêng phần chưa kiểm, giữ nguyên yêu cầu J4 về hai mốc sửa đổi thật.

**Điều kiện dữ liệu.** Mọi thay đổi phải có nguồn và được xác minh. Nguồn chuẩn đã chốt tại [B-08](../../../docs/OPEN_QUESTIONS.md) và [FR-AD-03](../../../docs/REQUIREMENTS.md), gồm dataset và văn bản đã xác minh. Dòng 186 của [KG_BUILDER](../../../docs/KG_BUILDER.md) vẫn ghi nguồn cơ cấu là TBD. Áp dụng quyết định CONFIRMED, để ngỏ chi tiết bàn giao vào snapshot thật. Không suy diễn schema, cách sinh ID, quy tắc hoặc trạng thái còn TBD.

**Giữ nguyên thứ tự.** 53 và 54 cùng chờ 51, dùng fixture cô lập trong UI First. 36 vẫn chỉ chờ 20. Không thêm cạnh cứng giữa 36 và 34, 13, 35 hoặc 41. 34 và 36 kiểm phần mình trên dữ liệu thử rồi kiểm lại cùng một đề xuất khi ghép. 13 dùng bản bàn giao trực tiếp, không chờ B-06. 41 cần đầu ra B-06 theo J4. Bằng chứng fixture không thay kết quả của 13 và 41.

<a id="map-42"></a>

### 3.4. 42–55 · Vận hành, nghiệm thu và UI

| Ticket | Layer chính | UI Owner | Backend/Domain Owner | Integration Owner | Acceptance Owner | Dữ liệu và điều kiện kiểm |
| --- | --- | --- | --- | --- | --- | --- |
| [42](../issues/42-giam-sat-tu-vet-run.md) | O | 54 giám sát | 42 tổng hợp vết, health và metrics | 42 nối số liệu đã lọc vào trang giám sát | 42 · S1, vết khớp SSE, thiếu số liệu khác 0, không lộ nội dung | **Thử** · lượt tự soạn. Đối chiếu metrics khi demo local. |
| [43](../issues/43-hoi-doc-lap-co-dinh-release.md) | I | — | 43 interface Python gọi runtime | 43 ghép câu hỏi độc lập với đích và cấu hình cố định | 43 · S1+S2 và gọi Python, không phát sinh dữ liệu cá nhân | **Thử** · release đã duyệt, cấu hình cố định. Không làm benchmark. |
| [44](../issues/44-don-du-lieu-het-han.md) | O | — | 44 lịch dọn và tham chiếu, 24–25 xóa, 28 lượt chia sẻ | 44 nối dọn với API lịch sử, hàng đợi và resume | 44 · S1, sát hạn, lặp an toàn, đúng chủ, không đọc lại | **Thử** · hai chủ, đồng hồ kiểm soát. Kiểm lại khi 37 có dữ liệu. |
| [45](../issues/45-sao-luu-va-giu-nguon.md) | O | — | 45 sao lưu, mã hóa và thu hồi bản lưu | 45 nối registry, tệp nguồn, kho lưu và dấu xóa | 45 · S1+S2, giải mã, so hash, giữ nguồn cũ qua nhiều vòng | **Thử** · ít nhất ba release, khóa riêng, chạy pg_dump và age. |
| [46](../issues/46-khoi-phuc-sau-khi-xoa.md) | O | — | 46 khôi phục, 44 dọn, 45 bản lưu | 46 nối restore, dựng lại, dọn rồi mở truy cập | 46 · S2+S1, dừng khi lỗi, không hồi sinh dữ liệu đã xóa | **Thử** · bản sao mã hóa, hai chủ, pg_restore và Builder thật. |
| [47](../issues/47-kiem-tra-quyen-va-an-toan.md) | O | 51 khung, 52 USER, 53 pháp chế, 54 ADMIN, 55 Mobile | 29 quyền, 16 công cụ, 21 đầu ra, 28/37 phản hồi. Từng API kiểm quyền | 47 kiểm quyền xuyên module và kênh, không thêm API | 47 · S1+S2, ba vai, hai chủ, hai kênh, log sạch, đổi embedding | **Thử** · dấu nhận biết giả, hai kênh. Upload thật kiểm ở 40. |
| [48](../issues/48-thu-tai-khi-doi-release.md) | O | — | 04 hàng đợi, 10 giữ đích, 42 số đo | 48 nối tải qua proxy với dựng, đổi đích và đo | 48 · S1+S2, hủy, quá tải, giữ nguồn và tách số đo | **Thử** · Builder thật, hai Neo4j. Đo riêng model local với cấu hình được phép. |
| [49](../issues/49-truy-cap-thu-qua-https.md) | O | — | 49 proxy và giới hạn, 01 xác thực, 04 nối lại | 49 nối HTTPS vào Web và Public API qua proxy | 49 · S1, SSE, 429, đóng tunnel, LAN còn dùng được | **Thử** · có phép mở từng phiên HTTPS. Dùng tài khoản thử, câu phi pháp lý. Không đưa fixture nội bộ ra Internet. |
| [50](../issues/50-doi-chieu-nghiep-vu-tren-tap-that.md) | O | 52 hỏi, 55 cảm ứng, 53 rà soát | 19 làm rõ, 26 vế, 27 thủ tục, 32 nguồn, 37 xử lý phản hồi | 50 nghiệm thu thật J1/2/3/5/7 | 50 · S1+S2 + Web và APK, từng Claim | Thật · nguồn CTU đã xác minh và Local LLM. Độc lập B-06. |
| [51](../issues/51-khung-ung-dung-va-dieu-huong.md) | UI | 51 khung, route, token thiết kế | 01 và 02 có sẵn | 51 ghép khung, 29 quyền, 47 kiểm chéo | 51 · Web + hồi quy S1, 3 vai, 2 chế độ | UI · 01–02 và fixture khung riêng. |
| [52](../issues/52-ui-user.md) | UI | 52 giao diện USER và trạng thái Frontend | 01 và 02 có sẵn | 52 giữ 01–02. Nối mới theo §4.2, gồm 04 đến 32 theo từng thao tác | 52 · Web + hồi quy S1, 6 tiêu chí và §7 | UI · 01–02 và fixture USER, 04 và 29 kiểm tích hợp sau. |
| [53](../issues/53-ui-legal-officer.md) | UI | 53 pháp chế, hàng đợi J5 và màn hình Graph Release chung | 01 phiên có sẵn | 33 khai báo, 34 xác minh cả đề xuất từ 36, 35 J6, 37 phản hồi, 40 upload | 53 · Web, ba vai, hủy, tải lại, không ghi | UI · fixture pháp chế, không chạy Builder hoặc ghi thật. |
| [54](../issues/54-ui-admin.md) | UI | 54 thao tác ADMIN, tác vụ, log và giám sát | 01 phiên có sẵn | 29 tài khoản, 31 model, 35 lệnh, 36 cây và đề xuất, 37 lối vào J5, 38 audit, 42 đo | 54 · Web, chế độ USER, không ghi hoặc thử kết nối | UI · fixture ADMIN, không tác động hệ thống thật. |
| [55](../issues/55-ui-mobile.md) | UI | 55 bố cục Mobile | 01 và 02 có sẵn | 30 APK, 39 liên thông | 55 · Web cảm ứng + hồi quy S1, tách bằng chứng APK | UI · mô phỏng kênh và thao tác chạm, 01–02 khi có. |

### 3.5. Đối chiếu ngược 119 story

Mỗi số story xuất hiện **một lần** trong bảng này. Chọn đầu mối chịu trách nhiệm giải trình kết quả từ các ticket đã dẫn story đó, giữ nguyên mọi liên kết bổ trợ. Cột trái và phải độc lập. Ticket không có dòng riêng vẫn có nghĩa vụ ở §2–3.4. Ví dụ 50 kiểm tổng hợp, 14 kiểm release thật và 41 kiểm J4. Không giao lại nghiệp vụ nguồn cho ba ticket này.

| Ticket | Story phụ trách chính | Ticket | Story phụ trách chính |
| --- | --- | --- | --- |
| 01 | 1, 59, 63, 64, 88 | 25 | 47 |
| 02 | 3, 35 | 26 | 19 |
| 03 | 117 | 27 | 24, 25, 37 |
| 04 | 32, 33, 34 | 28 | 40ᵖ, 67, 68, 69, 79 |
| 05 | 119 | 29 | 29, 62, 89, 90 |
| 06 | 81, 106 | 30 | 65, 66 |
| 07 | 108, 110, 111 | 31 | 96, 97, 116 |
| 08 | 107, 112 | 32 | 41, 42, 43ᵖ, 44, 45 |
| 09 | 82, 83, 109 | 33 | 72, 73, 77 |
| 10 | 84, 91, 92 | 34 | 74, 75, 76, 78 |
| 11 | 2, 5, 30, 31 | 35 | 93, 99, 104ᶜ |
| 12 | 105 | 36 | 94, 95 |
| 15 | 12, 13, 14 | 37 | 71, 80, 86ᶜ |
| 16 | 27 | 38 | 85ᵖ, 100 |
| 17 | 6ᵖ, 7, 8, 38, 39 | 39 | 49, 50, 70 |
| 18 | 20, 22, 23 | 42 | 98, 113, 115 |
| 19 | 9, 10 | 43 | 114 |
| 20 | 15, 16, 17, 26 | 44 | 60, 102 |
| 21 | 4, 21, 28, 36 | 46 | 101 |
| 22 | 46, 48, 51 | 47 | 58, 61, 87, 103 |
| 23 | 11, 18, 52 | 49 | 118 |
| 24 | 53, 54, 55, 56, 57 | — | — |

- ᵖ là PROPOSED. 6 nêu ngày trong mọi câu trả lời, 40 cách xử lý khi bị phản bác, 43 khung bên và 85 quyền xem audit văn bản của pháp chế. ᶜ là Could-have. 86 tóm tắt/thống kê văn bản vẫn thuộc FR-LO-06 CONFIRMED. 104 là thông báo trong ứng dụng. Không biến sáu mục này thành điều kiện đóng MVP. Vẫn phải lưu ngày xét và tìm lại khi báo sai.
- Các story kết hợp được chia theo động từ. Ví dụ **46** giao 22 xem, tìm, đổi tên và đối soát tập lịch sử, 25 thực thi xóa. **72** giao 33 khai báo, 40 nhận tệp, 41 kiểm chuỗi thật. **93** giao 35 chứng minh hai dấu riêng, 09 và 10 ghi từng dấu. **101** giao 45 tạo bản sao, 46 chịu trách nhiệm kết quả khôi phục.
- 13 story chỉ có một tham chiếu trong toàn bộ 55 ticket, gồm 6, 28, 40, 53, 56, 65, 66, 85, 86, 88, 104, 114, 118. Khi cập nhật tracker phải giữ các liên kết này. Đặc biệt, story 28 là khuyến cáo của **21**, khác Ticket 28 về phản hồi. Story 52 thuộc **23** và được kiểm thật ở 50, khác Ticket 52 về giao diện.

<a id="cap"></a>

## 4. Chồng lấn theo từng cặp

Đối chiếu ma trận 5 × 50 theo thao tác và đầu ra. Giữ **36 cặp gợi ý**, thêm **43 cặp** có dấu +. Trong **171 cặp còn lại** không thấy giao điểm riêng cần phân công ngoài việc dùng gián tiếp một đầu ra hoặc khung chung. Ví dụ 15 quyết định thuần, 05 chạy CI, 45–46 là script. Không gán một màn hình cho mọi ticket đi qua cùng chuỗi phụ thuộc.

**Hai kết luận áp dụng cho từng dòng**. Không cặp nào giao trùng nghiệp vụ Backend, vì 51–55 loại trừ xử lý thật mới. Không cặp nào bắt buộc vẽ lại màn hình đã hoàn thành. Những câu như “từ Web” hoặc “trên trang” ở ticket chức năng chỉ ra nơi quan sát. Nếu triển khai thành trang riêng sẽ trùng FE. Nguy cơ lớn nhất là 32–38 và 42.

- **Màn hình** ghi nơi hai bên cùng dùng. “Qua” chỉ gián tiếp, “—” là không. Cột kế ghi component trùng hoặc dữ liệu đi qua, dấu — nghĩa là không có component chung.
- **FE** ghi **D** khi dùng lại phần thật, **R** khi có nguy cơ làm hai lần nếu giữ cả bản mẫu và trang mới, **K** khi chỉ hồi quy hoặc tiêu thụ kết quả. **AC** ghi **H** nếu kiểm lại cùng hành vi, **P** nếu chung phần hiển thị nhưng khác điều kiện hoặc dữ liệu, **–** nếu hai phép kiểm khác nhau. Không có bộ AC nào thay trọn bộ kia.
- **Nối** ghi ticket thực hiện. Dấu **!** chỉ việc thiếu mô tả rõ ở một đầu hoặc cần chốt hợp đồng, giải thích ở §5 và §7. “Qua” không sinh API trung gian. Ở giai đoạn A, mọi hành vi ngoài 01–02 chỉ dùng mẫu riêng, không gửi lệnh.

### 4.1. Khung chung · 6 cặp

| Cặp | Màn hình chung | Component / điểm chạm | FE | AC | Nối thật, ranh giới và chỗ thiếu |
| --- | --- | --- | --- | --- | --- |
| 51×01 | Vào ứng dụng, hồ sơ | Account và cửa kiểm phiên | D | H | 01 giữ đăng nhập, đồng ý và đăng xuất. 51 chỉ gắn khung sau khi xác minh. |
| 51×02 | Chat | Header, drawer, danh sách gần đây | D | H | 02 gửi và đọc. 51 giữ một nav và một header, không sở hữu run. |
| 51×29 | Tài khoản và menu | Chuyển chế độ, dấu vai trò | R | P | 29 nạp quyền mới, khóa và kiểm API. Chuyển chế độ ở 51 không đổi vai trò. |
| 51×30 + | Qua khung Mobile | Điều hướng theo kênh | K | P | 30 truyền kênh thực cho 55 và khung. Không đoán kênh qua chiều rộng. |
| 51×39 + | Qua đổi kênh | Lối vào hội thoại | K | – | 39 chứng minh cùng bản lưu trên hai kênh, không đồng bộ menu. |
| 51×47 | Tuyến theo vai trò | Chặn hiển thị | K | P | 47 gọi thẳng và kiểm chéo API. Menu ẩn không chứng minh từ chối phía server. |

### 4.2. USER · 27 cặp

| Cặp | Màn hình chung | Component / điểm chạm | FE | AC | Nối thật, ranh giới và chỗ thiếu |
| --- | --- | --- | --- | --- | --- |
| 52×01 | Tài khoản | Account, mật khẩu, đăng xuất | D | H | 01 giữ phiên Web. 52 hiển thị dữ liệu cá nhân và xóa trạng thái cục bộ. |
| 52×02 | Chat và lịch sử | Chat, ô nhập, tiến trình | D | H | 02 vận hành luồng hiện tại. 52 không tự gửi lại hoặc gắn trích dẫn mẫu. |
| 52×03 + | Qua chat | Kết quả và lỗi model | K | – | 03 nối local từ server, chứng minh bằng log đã lọc và lượt thật. |
| 52×04 | Chat | Dừng, tiến trình, tải lại | R | P | ! 04 bật dừng và nối lại. 04 đối soát khi chưa biết ID. Hợp đồng chi tiết còn mở ở §7.5. |
| 52×11 | Chat | Thẻ Citation | R | P | 11 đưa căn cứ đã kiểm vào kết quả và lưu. 32 mở nguồn sâu. |
| 52×14 + | Qua chat | Kết quả và thẻ | K | P | 14 kiểm trên release thật. Không lấy thẻ mẫu làm bằng chứng. |
| 52×16 + | Chat | Cảnh báo, kết quả thiếu | K | P | ! 16 nối PARTIAL, lý do và phân biệt không có dữ liệu với lỗi nguồn. |
| 52×17 + | Chat, tra cứu | Ngày xét, phiên bản | K | P | 17 chọn nội dung đúng thời điểm. 32 nối thay ngày ở tra cứu. |
| 52×18 + | Chat | Giả định áp dụng | K | – | ! 18 giải thích đối tượng, giả định và xung đột. 29 cấp ngữ cảnh từ phiên khi kiểm S1. |
| 52×19 + | Chat | Câu làm rõ, ô trả lời | R | – | ! 19 gắn yêu cầu, hạn và tiếp tục đúng run. 52 thiếu mẫu riêng. |
| 52×20 + | Chat | Mục liên hệ | K | – | ! 20 gắn nguồn, đầu mối hoặc cảnh báo thiếu. Không tra cây ở client. |
| 52×21 + | Chat và lịch sử | Câu trả lời, căn cứ | K | P | ! 21 gắn Claim đã kiểm, cảnh báo và khuyến cáo, không phát nháp. |
| 52×22 | Lịch sử, Cài đặt | Tìm, đổi tên, xuất | R | P | ! 22 tìm toàn bộ và đọc đủ trang. 52 chỉ lọc tiêu đề đã tải. |
| 52×23 + | Qua chat | Chuỗi tin, chỉ báo đổi release | K | – | 23 tạo run mới, tìm lại. 22 hiển thị bản cũ và cảnh báo theo hợp đồng. |
| 52×24 | Cài đặt | Danh sách memory, chọn xóa | R | P | 24 nối xem và xóa thật. Không thêm công tắc tự ghi nhớ. |
| 52×25 | Lịch sử, Cài đặt | Xác nhận xóa | R | P | 25 dùng một lệnh cho các lối vào, vô hiệu checkpoint. Không xóa LTM theo. |
| 52×26 + | Chat | Các vế của kết quả | K | – | ! 26 nối từng phần đủ và thiếu. 21 kiểm từng nhận định. |
| 52×27 + | Chat | Bước, hồ sơ, Form | K | – | ! 27 nối trình tự, nguồn, hiệu lực và cảnh báo riêng của Form. |
| 52×28 | Chat | FeedbackDialog | R | P | ! 28 gắn loại phản hồi, đúng cặp tin, xem trước, gửi và tìm lại. |
| 52×29 | Tài khoản | Đơn vị, chức danh, xưng hô | R | P | 29 đổi mẫu thành dữ liệu thật được phép sửa, không cho tự nâng quyền. |
| 52×30 + | Qua USER | Đăng nhập và chat chung | D | H | 30 dùng lại UI, thay cách gọi theo kênh và lưu bí mật native. |
| 52×32 | Tra cứu, chi tiết | Bộ lọc và mở nguyên văn | R | P | 32 nối tìm, mở từ thẻ hoặc danh sách, kiểm phiên bản và tệp gốc. |
| 52×36 + | Qua chat | Kết quả liên hệ | K | – | 36 thay dữ liệu gợi ý, kiểm tác động qua 20. Cây quản trị ở 54. |
| 52×39 + | Chat, lịch sử, Cài đặt | Cùng ID và memory | K | P | 39 đối chiếu đọc, xóa, tiếp tục hai chiều. Không tạo kho đồng bộ riêng. |
| 52×41 + | Qua tra cứu | So phiên bản | K | P | 41 kiểm bằng tài khoản khác sau phát hành thật, dùng 32. |
| 52×47 + | Qua tài khoản, chat | Đổi người, dữ liệu còn sót | K | P | 47 kiểm riêng tư xuyên phiên và gọi trái quyền. 52 sửa lỗi hiển thị. |
| 52×50 + | Qua USER | Hỏi, đọc căn cứ, phản hồi | K | P | 50 đối chiếu CTU, gồm đổi kênh. Giao diện mẫu không đủ. |

### 4.3. LEGAL_OFFICER · 17 cặp

| Cặp | Màn hình chung | Component / điểm chạm | FE | AC | Nối thật, ranh giới và chỗ thiếu |
| --- | --- | --- | --- | --- | --- |
| 53×06 + | Dựng release | Nút chạy và trạng thái job | R | P | ! 06 nhận snapshot, 35 nối lệnh từ danh sách 53. Không bắt buộc upload. |
| 53×07 + | Qua đối chiếu | Đoạn nguồn, lỗi build | K | P | 07 sinh kết quả có vị trí. 34 mở đoạn, 35 hiển thị lỗi job. |
| 53×08 | Chi tiết quan hệ | Chiều vào, ra và cảnh báo | K | P | 08 định nghĩa và kiểm quan hệ. 34 đưa dữ liệu thật lên mẫu đọc. |
| 53×09 | Release | Báo cáo, diff, xác nhận | R | P | 09 kiểm và ghi phê duyệt, 35 nối thao tác. Không kích hoạt ở 53. |
| 53×10 + | Qua danh sách | Nhãn active, lịch sử | K | P | 35 đọc đích sau lệnh 10 từ 54, hiển thị nhất quán ở 53. |
| 53×12 + | Qua báo cáo | Lỗi tiếp nhận | K | – | 12 ghi lý do theo nguồn thực, 35 dùng cùng báo cáo với 06. |
| 53×13 + | Qua đối chiếu | Ánh xạ và đoạn gốc | K | – | 13 giải quyết định danh thật. 34 hiển thị, không đoán schema ở 53. |
| 53×28 | Hàng đợi | Chi tiết một lượt | R | P | 28 kiểm quyền và giới hạn dữ liệu chia sẻ ở Backend. 37 xử lý đúng lượt đó. |
| 53×33 | Quản lý văn bản | Form, lịch sử, phiên bản | R | P | ! 33 nối khai báo, hiệu chỉnh và xóa mềm có lý do. Bản mẫu chưa nêu đủ. |
| 53×34 | Đối chiếu | Lỗi, căn cứ, xác minh | R | P | 34 xác minh từng mục, kể cả đề xuất cơ cấu, ghi căn cứ và người xử lý. 09 giữ phê duyệt cả release. |
| 53×35 | Release | Trạng thái, diff, duyệt | R | P | 35 đầu mối duy nhất nối Web J6. 53 hiển thị bước pháp chế cho cả ADMIN. |
| 53×36 + | Qua xác minh | Đề xuất đổi cơ cấu | K | – | 53 nhận cùng đề xuất từ 54. 34 xác minh, 36 theo dõi vòng đời và kiểm cây theo [phân công đã duyệt](#co-cau-36). |
| 53×37 | Tổng quan pháp chế và hàng đợi chung | Lọc, chi tiết, phân loại, trạng thái | R | P | 37 nối phân công, chuyển đầu mối, ghi chú và lịch sử xử lý. Kiểm lại sau F5, kể cả số chờ trên 53. |
| 53×40 | Khai báo văn bản | Chỗ chọn tệp minh họa | R | – | ! 40 nối upload khi B-06 chốt. 53 chỉ dùng tệp minh họa có sẵn. |
| 53×41 | Qua khai báo, release | Đối chiếu sửa đổi | K | P | 41 kiểm J4 thật qua 40, 34, 35 và 32. Kiểm thêm cơ cấu khi đủ nguồn. |
| 53×47 + | Qua pháp chế | Menu và chi tiết bị giới hạn | K | P | 47 thử API trực tiếp, truy cập ngoài quyền và dữ liệu lân cận. |
| 53×50 + | Qua phản hồi | Lượt tự nguyện gửi | K | P | 50 chứng minh phạm vi J5 trên ca thật qua 28 và 37. |

### 4.4. ADMIN · 14 cặp

| Cặp | Màn hình chung | Component / điểm chạm | FE | AC | Nối thật, ranh giới và chỗ thiếu |
| --- | --- | --- | --- | --- | --- |
| 54×03 + | Qua cấu hình | Trạng thái model | K | – | 03 cấp adapter, 31 thử kết nối có chủ ý. Không gọi endpoint từ bản mẫu. |
| 54×06 + | Tác vụ | Tiến độ, log | K | P | 06 cấp trạng thái job. 35 nối trang tác vụ chỉ ADMIN. |
| 54×07 + | Tác vụ | Build và embedding | K | P | 07 cung cấp tiến độ và lỗi, 35 đọc qua operations. Không mở staging cho client. |
| 54×09 + | Qua chi tiết vận hành | Dấu phê duyệt | K | P | 09 cấp dấu nội dung. 35 chỉ cho xem ở 54, bước ký thuộc khu 53. |
| 54×10 | Vận hành release | Kích hoạt, rollback, lý do chặn | R | P | 10 kiểm và đổi đích, 35 nối nút, giữ active nếu lỗi. |
| 54×29 | Tài khoản | Lọc, cấp, vai trò, khóa | R | P | 29 nối biểu mẫu, lỗi và hiệu lực phiên cũ. 51 chỉ đổi chế độ. |
| 54×31 | Cấu hình | Profile, endpoint, thử | R | P | ! 31 nối thử riêng và lưu theo nhiệm vụ. 54 cần chỗ hiển thị kết quả thử đã che. |
| 54×35 | Release và Tác vụ | Thao tác ADMIN, log | R | P | Đã duyệt dùng màn hình của 53. 54 giữ lệnh vận hành và log. 35 ghép theo release_id. |
| 54×36 | Tổ chức | Cây theo ngày, liên hệ, đề xuất | R | P | 54 tạo và theo dõi một đề xuất. 36 quản lý trạng thái, kiểm cây sau kích hoạt và rollback. Cây pháp lý chỉ đọc. |
| 54×37 + | Lối vào hàng đợi của 53 | Bộ lọc mặc định | K | – | 54 mở các mục chuyển đến ADMIN. 37 kiểm quyền tại Backend. Không thêm danh sách hay số phản hồi riêng trên 54. |
| 54×38 | Audit Log | Bộ lọc, chi tiết | R | P | 38 đọc sự kiện đã che. Không thêm chỉnh sửa hay gộp với log kỹ thuật. |
| 54×41 + | Qua release | Kích hoạt | K | P | 41 dùng lại lệnh qua 35 cho bản sửa đổi thật, kiểm lại cây với 36 khi đủ mẫu cơ cấu. |
| 54×42 | Giám sát | Health, p50/p95, GPU, KV | R | P | 42 nối vết và metrics đã lọc, thiếu khác 0. 35 giữ chi tiết tác vụ. |
| 54×47 | Qua quản trị | Menu và dữ liệu hạn chế | K | P | 47 kiểm quyền thực, cách ly bí mật, endpoint và log. Không suy RBAC từ UI. |

### 4.5. Mobile · 15 cặp

| Cặp | Màn hình chung | Component / điểm chạm | FE | AC | Nối thật, ranh giới và chỗ thiếu |
| --- | --- | --- | --- | --- | --- |
| 55×01 + | Đăng nhập, tài khoản | Biểu mẫu dùng chung | D | H | 30 gắn phiên native vào 01. 55 chỉ kiểm bố cục theo kênh. |
| 55×02 | Chat | Composer, danh sách, tiến trình | D | H | 02 gửi một lần. 55 kiểm IME, bàn phím, cuộn và đổi hướng. |
| 55×04 + | Chat | Nút dừng, tải lại | R | P | 04 nối dừng và nối lại, 39 kiểm đổi kênh. 55 không có vòng retry riêng. |
| 55×11 + | Chat | Thẻ và thao tác chạm | R | P | 11 cấp Citation, 32 mở nguồn. 55 giữ vị trí đọc. |
| 55×19 + | Chat | Nhập bổ sung | K | – | 19 dùng chung ô nhập, 39 kiểm tiếp tục từ kênh khác. 55 kiểm bàn phím. |
| 55×22 | Lịch sử | Chọn và mở lại | R | P | 22 cung cấp trang và bản lưu. 55 giữ chọn khi trở lại. |
| 55×24 + | Cài đặt | Danh sách memory | K | – | 24 nối quản lý chung. 39 kiểm cùng tài khoản hai kênh. |
| 55×25 + | Lịch sử | Xác nhận xóa | K | – | 25 nối lệnh, 39 kiểm kênh kia không đọc lại. 55 chỉ đảm bảo thao tác chạm. |
| 55×28 + | Chat | Xem trước phản hồi | K | – | 28 dùng lại hộp thoại, 39 kiểm gửi đúng lượt. Không tạo hàng đợi offline. |
| 55×29 + | Tài khoản | Chế độ theo kênh | K | P | 29 kiểm quyền. 55 luôn giới hạn bề mặt Mobile kể cả ADMIN. |
| 55×30 | Toàn luồng APK | Kênh, cấu hình máy chủ | R | P | ! 30 giữ cấu hình và token native. 55 chưa nêu mẫu nhập địa chỉ. |
| 55×32 | Tra cứu và chi tiết | Lọc, chạm, trở lại | R | P | 32 nối dữ liệu dùng chung. 55 giữ bộ lọc và vị trí đọc. |
| 55×39 | Chat và lịch sử | Tiếp tục, tải lại | K | P | 39 kiểm hai thiết bị thật, ID và tác động hai chiều. Mô phỏng chỉ thuộc 55. |
| 55×47 + | Qua phiên Mobile | Trạng thái khi thoát | K | P | 47 kiểm lưu và quyền, 30 dọn phiên native. 55 không xử lý khóa. |
| 55×50 + | Qua USER Mobile | Căn cứ và đọc lại | K | P | 50 cần APK và nguồn thật, không thay bằng viewport Web. |

### 4.6. Các chỗ dễ trùng ngoài ma trận

- **51, 52, 55** dùng một khung, một danh sách gần đây và một bộ thành phần chat. 51 có drawer, tiêu đề, focus và điều hướng cấp ứng dụng. 52 chọn nội dung, trạng thái từng màn hình. 55 thay bố cục và hành vi khi chạm. ADMIN thu hẹp Web vẫn là ADMIN trên Web.
- **53, 54** cùng ghi “danh sách Graph Release” ở dòng 22 của hai ticket gốc. Tác giả đã giao màn hình chung cho 53, phần vận hành cho 54 và tích hợp J6 cho 35.
- **06–10, 33–35, 40–41** tách khai báo của 33, tệp của 40, nhận job 06, dựng 07, ánh xạ 08, kiểm và phê duyệt 09, đổi đích 10. 34 xác minh từng mục có căn cứ. 35 nối Web, 41 chứng minh trọn một lần thật. 12–13 mở rộng adapter của 06–08 trên bàn giao thật. Không viết pipeline thứ hai.
- **03, 31, 42, 48** lần lượt chứng minh gọi được model, quản lý cấu hình, quan sát và đo dưới tải. **11, 15–21, 26–27** lần lượt mở đường trực tiếp, dùng quyết định và quy tắc chung, mở rộng kiểm chứng, phân rã và trình bày thủ tục. Chỉ 21 sở hữu phần kiểm toàn bộ, không cài lại mỗi khi có một loại câu mới.
- **22–25, 28, 37, 44–46** tách bản lưu, ngữ cảnh trong hội thoại, memory qua hội thoại, xóa hội thoại, chia sẻ một lượt, xử lý hàng đợi, dọn theo hạn, sao lưu và khôi phục. Quyền đọc lịch sử không phát sinh từ quyền xử lý phản hồi. 38 đọc audit, 42 đọc vết kỹ thuật. Mỗi nơi phát sinh hành động tự ghi sự kiện cần thiết.

<a id="graph-release-web"></a>

#### Graph Release trên Web · Quyết định đã duyệt

**Một màn hình, một nguồn trạng thái.** [53](../issues/53-ui-legal-officer.md) là chủ duy nhất của danh sách, bộ lọc và chi tiết Graph Release. Lối vào từ Pháp chế và Quản trị mở cùng màn hình, dùng chung `release_id` và dữ liệu release. Không dựng lại danh sách, trang chi tiết hoặc duy trì bản trạng thái thứ hai. Hai dashboard vẫn độc lập.

- **53 · Giao diện Graph Release dùng chung.** LEGAL_OFFICER và ADMIN cùng xem, chạy Builder, theo dõi trạng thái và lỗi bản dựng, xem báo cáo, so sánh phiên bản và phê duyệt nội dung từ `Verified` sang `Approved`.
- **54 · Giao diện vận hành dành riêng cho ADMIN.** [54](../issues/54-ui-admin.md) sở hữu các component kích hoạt và rollback, phần hiển thị điều kiện vận hành và lý do chặn, trang Tác vụ Builder và embedding, log kỹ thuật đã che và màn hình giám sát tài nguyên. Chỉ ADMIN được kích hoạt, rollback và xem log kỹ thuật. 42 cung cấp số liệu giám sát. Chế độ USER của ADMIN ẩn cả Pháp chế và Quản trị, giữ nguyên quyền API.
- **35 · Integration Owner của J6.** [35](../issues/35-dieu-hanh-release-tren-web.md) nối giao diện của 53–54 với API, từ trạng thái job, báo cáo, so sánh và phê duyệt đến kích hoạt, rollback và đọc lại sau tải trang. 35 kiểm liên thông toàn bộ J6 qua Web, S1 và S2. Giữ quyền sở hữu nghiệp vụ ở 06 tiếp nhận job, 07 dựng, 08 ánh xạ quan hệ, 09 kiểm và duyệt, 10 đổi đích. Giữ quyền sở hữu giao diện ở 53–54.

**Thực hiện song song.** Sau 51, 53 và 54 có thể làm song song bằng fixture cô lập. Trước khi tích hợp, hai bên thống nhất cách truyền release đang chọn, trạng thái và vị trí gắn thao tác ADMIN. Không tự chốt API hoặc schema Backend. 35 vẫn chỉ chờ 10 theo `Blocked by`. Việc tích hợp kết quả 06–10 không thêm cạnh phụ thuộc. Sau nghiệm thu UI, 35 vẫn phải kiểm liên thông J6 với API theo Seam 1 và 2.

### 4.7. Kiểm tra ngược 171 cặp còn lại

Đếm theo **cặp ticket**, mỗi cặp chỉ tính một lần dù cùng dẫn nhiều story. Trong 250 cặp có 155 cặp chung ít nhất một story. Trong 79 cặp ở §4.1–4.5, 74 cặp chung story và 5 cặp phát hiện bằng hành vi hoặc giao diện dù không trùng số story, gồm **52×20, 52×36, 53×36, 55×04 và 55×24**. Còn **81 cặp** chung story ở cột giữa và **90 cặp** ở cột cuối. Mỗi số trong ô ghép với UI đầu dòng. Bảng này cùng năm bảng trên bao phủ cả 250 cặp.

| UI | Chung story nhưng không có thêm phần FE độc lập | Không chung story và không có giao điểm trực tiếp khác |
| --- | --- | --- |
| 51 | 04, 06, 09, 19, 22, 23, 24, 25, 28, 32, 33, 34, 35, 37, 38, 40, 41, 43, 44, 46, 49 | 03, 05, 07, 08, 10, 11, 12, 13, 14, 15, 16, 17, 18, 20, 21, 26, 27, 31, 36, 42, 45, 48, 50 |
| 52 | 05, 07, 10, 13, 37, 38, 42, 43, 44, 45, 46, 48, 49 | 06, 08, 09, 12, 15, 31, 33, 34, 35, 40 |
| 53 | 14, 22, 24, 29, 30, 38, 39, 42, 44, 46 | 01, 02, 03, 04, 05, 11, 15, 16, 17, 18, 19, 20, 21, 23, 25, 26, 27, 31, 32, 43, 45, 48, 49 |
| 54 | 13, 14, 19, 20, 22, 24, 28, 30, 33, 34, 39, 40, 44, 48, 50 | 01, 02, 04, 05, 08, 11, 12, 15, 16, 17, 18, 21, 23, 25, 26, 27, 32, 43, 45, 46, 49 |
| 55 | 03, 05, 06, 07, 09, 13, 14, 16, 17, 21, 26, 27, 33, 34, 35, 37, 40, 41, 42, 44, 48, 49 | 08, 10, 12, 15, 18, 20, 23, 31, 36, 38, 43, 45, 46 |

Đối với các cặp trong bảng này, không có màn hình hay component phải giao thêm, không có yêu cầu dựng lại, lặp nghiệp vụ hoặc lặp AC UI độc lập. Có thể cùng kiểm một ràng buộc, đi qua cùng client hoặc dùng dữ liệu do ticket kia sinh. Không cần thêm đường nối riêng. Ba trường hợp dễ hiểu nhầm gồm các nhóm sau.

- **51 với 06, 09, 33–35 và 55 với 33–35** chung quyền nghiệp vụ của ADMIN. 51 hiện lối vào trên Web, 55 phải ẩn trên Mobile. 53, 54 mới có trang thao tác. Tương tự, 53 và 54 với 30, 39 kiểm việc không có khu vực quản trị trên APK.
- **52 với 37 và 53 với 44, 46** liên kết qua bản chiếu giới hạn do 28 cung cấp. Dọn xong hoặc khôi phục bản cũ phải thử đọc lại hàng đợi, không tạo thêm UI phục hồi. **52 với 10, 45** nhận nguồn cũ thông qua 22 và 32.
- **54 với 48** dùng số đo của 42 và tình huống đổi đích của 10. **52 và 55 với 05, 48, 49** dùng lại giao thức hoặc hành vi chat để kiểm CI, tải và proxy. Các kết quả này không nghiệm thu lại bố cục. 55 kế thừa cách hiển thị câu trả lời của 52 cho các ticket AI còn lại.

<a id="thieu"></a>

## 5. Chức năng thiếu đầu mối hoặc thiếu phép kiểm

**Không tìm thấy story hoàn toàn vắng khỏi 01–50.** Có việc nằm giữa hai ticket mà chưa bên nào phải chứng minh. Dưới đây là nơi đề nghị nhận từng việc. Các trang có API đích mới ở thiết kế được tách khỏi khoảng trống hợp đồng. Không đề nghị tạo ticket mới.

### 5.1. Đối chiếu API với nơi sử dụng

[SDK sinh sẵn](../../../client/src/transport/generated/sdk.gen.ts) dòng 22–142 có 12 thao tác của 01–02. [session.ts](../../../client/src/transport/session.ts) dòng 54–123 và [chat.ts](../../../client/src/transport/chat.ts) dòng 8–55 là nơi client sử dụng. Bảng bỏ tiền tố `/api/v1`. Các hàng sau hai hàng đầu là đích thiết kế hoặc đề xuất.

| Nhóm | Màn hình hoặc consumer | Kết luận về owner và cách kiểm |
| --- | --- | --- |
| 01 · login, refresh, logout, GET /me, terms, password | Đăng nhập, đồng ý, Account và khung 51 | Đã có. Refresh chạy ngầm. Kiểm từ chối phiên cũ, lỗi hồ sơ và đổi người. Không thêm màn hình refresh. |
| 02 · GET/POST /conversations, GET/POST tin, GET run, SSE events | 52 chat và lịch sử, 55 dùng chung | 5 thao tác có đường gọi client. Riêng GET /runs/{id} có SDK dòng 131, chưa thấy client/src gọi trực tiếp ngoài mã sinh. Server dùng get_run khi mở SSE. 04 dùng để đối soát khi đã có ID, 39 kiểm liên kênh. |
| Run · cancel, clarification, feedback | 52 dừng, nhập làm rõ, gửi nhận xét | 04, 19, 28 lần lượt nối. Đã duyệt GET đối soát của 04 khi chưa biết ID. Hợp đồng cụ thể còn TBD theo §7.5. |
| Hồ sơ, lịch sử, memory | 52 Tài khoản và Lịch sử, 54 tài khoản, 55 bố cục | 29 sửa hồ sơ, 22 đổi tên và xuất, 25 xóa thread, 24 xem và xóa memory. Kiểm hai lối vào trên cùng dữ liệu. |
| GET documents, chi tiết, units theo ngày, tệp nguồn | 52 và 55 tra cứu, thẻ Citation | 32 nối API với interface tra cứu. 11 giữ tham chiếu gốc. 33 quản lý khai báo riêng. Không dùng truy vấn chat thay tra cứu. |
| Pháp chế · văn bản, xác minh, báo cáo, feedback | 53 cho LEGAL_OFFICER và ADMIN | 33, 34, 35, 37 nối tương ứng. 34 xác minh đề xuất cơ cấu do 36 quản lý. 28 giới hạn lượt chia sẻ. 37 lưu lịch sử xử lý theo quyền. 40 chờ phương án nhận tệp. |
| Quản trị · tài khoản, cấu hình, đơn vị, audit, giám sát | 54, gồm lối trở lại khu pháp chế | 29, 31, 36, 38, 42. 36 nối tạo và theo dõi đề xuất. 35 nối lệnh release và log job. Lối vào J5 mở 53 với bộ lọc chuyển ADMIN. 42 không tiếp nhận nội dung phản hồi. |
| API nội bộ, xử lý nền, vận hành | 15 dùng trong runtime, worker nhận job, 43 gọi Python, 44 dọn, 45–46 script, 48 tải, 49 proxy | Không thiếu màn hình. Kiểm ở seam hoặc bằng vận hành. Không thêm REST cho worker, giao diện sao lưu hay trang benchmark. 05 kiểm CI. |

[API_DESIGN](../../../docs/API_DESIGN.md) dòng 45–57 và 161–171 là ví dụ. Đối chiếu [CODEBASE_DESIGN](../../../docs/CODEBASE_DESIGN.md) dòng 110–114, 140–152, [FUNCTIONAL_DESIGN](../../../docs/FUNCTIONAL_DESIGN.md) dòng 190–219 và ticket 09–10, 35 trước khi giao việc.

- Dòng 55 nhóm build vào ADMIN. Quyền thực đã chốt cho cả LEGAL_OFFICER và ADMIN chạy Builder và duyệt nội dung. Chỉ ADMIN kích hoạt bản Approved hoặc rollback bản Retired còn hợp lệ. Không lấy chữ Approved ở dòng 171 áp cho cả rollback. Cùng ADMIN được thực hiện cả hai bước với hai dấu riêng.
- Mất kết nối chỉ ngừng theo dõi. Lệnh riêng mới hủy. Áp dụng API_DESIGN §4.2 và CODEBASE_DESIGN dòng 151–152 khi đọc TECH_STACK §3.2. Không tạo thêm trạng thái pháp lý “đã hủy”.
- Danh sách năm thao tác AI chưa nêu hai interface đọc đề xuất. Giao 32 nối `lookup` và 24 nối danh sách, xóa memory của chủ sở hữu. Giữ ranh giới module, không để client hoặc Backend đi vòng qua kho LangGraph hay Neo4j.

### 5.2. Khoảng trống phải giao đích danh

| Bằng chứng và khoảng trống | Đề xuất giao việc | Điều kiện để coi đã khép kín |
| --- | --- | --- |
| 52 AC1, 04 AC2–4 chỉ đủ khi biết ID hoặc còn khóa tin. Ticket gốc chưa ghi rõ chủ đối soát khi mất 201 hoặc 202 sau F5. | 04 đối soát tạo hội thoại và gửi tin. 52 sở hữu trạng thái chờ, chưa xác nhận. 29 sở hữu vòng đời phiên và khóa. Đã duyệt phân công tại §7.3. | Kiểm mất phản hồi ở từng POST, đổi người khi đang chờ, không suy từ thứ tự danh sách và không tự POST lại. |
| 51 AC5, 52 AC1,3,5 chưa phân định trạng thái cũ khi Back lúc chưa đăng nhập, khi đổi tài khoản và sau refresh. | 51 định tuyến và dọn khung. 52 cách ly dữ liệu trang. 29 phân biệt phiên đăng nhập. 47 đối soát an toàn. | Kiểm cả URL, các mục lịch sử có thể quay về, dữ liệu lưu và yêu cầu mạng. 30 lặp lại khi đổi máy chủ. |
| FUNCTIONAL_DESIGN dòng 198 có khuyến cáo và liên hệ. 52 dòng 21, 27–32 chưa buộc xem mẫu hỏi lại, giả định, kết quả từng vế và Form. | 52 bổ sung trạng thái trong cùng chat. 16–21, 26, 27 cung cấp phần dữ liệu đúng chức năng như §4.2. | Có ca nguồn lỗi, đủ một phần, không kết luận, đợi bổ sung và hết hạn, xung đột, thiếu liên hệ và Form chưa chắc chắn. Không để FE tự suy diễn. |
| 52 AC2 chỉ nêu báo sai. 28 AC1 còn đúng, thiếu căn cứ, góp ý. Có trường hợp mở lượt không đủ cặp. | 52 biểu diễn bốn lựa chọn và lý do vô hiệu hóa. 22 lấy đủ cặp. 28 kiểm message_id, 37 chỉ xử lý lượt gửi. | Xác nhận người xem trước khi gửi, hủy không lưu, không ghép nhầm vế hỏi lại. Kiểm cả mép trang và lượt đang chạy. |
| 53 AC2–4 thiếu thao tác khai báo tác động, lý do xóa mềm, chỗ chọn tệp và chạy Builder. FUNCTIONAL_DESIGN dòng 208–213 có các luồng liên quan. | 53 bổ sung trạng thái mẫu. 33 ghi nguồn, đích, ngày, lý do. 35 chạy job đã chuẩn bị. 40 nối nhận tệp khi B-06 rõ. | Hủy mẫu không ghi. Thiếu quyền hoặc sai tệp báo rõ. Dựng được từ snapshot sẵn có khi chưa có upload. Sửa khai báo không đổi active. |
| 54 AC3 và 36 AC3 dùng đề xuất và snapshot thử. Đường chuyển vào snapshot thật còn chờ cách bàn giao. | [Đã duyệt 36 điều phối](#co-cau-36). 54 tạo và theo dõi, 53 tiếp nhận, 34 xác minh cùng đề xuất. 13 đối chiếu nguồn thật, 35 nối J6, 41 kiểm thật. | 36 kiểm cây khi kích hoạt và rollback. 41 theo dõi từ căn cứ đến bản chiếu trên mẫu thật phù hợp. Thiếu mẫu phải ghi chưa kiểm. Không tự chốt đường bàn giao. |
| 37 AC3 yêu cầu chuyển lỗi hệ thống cho quản trị nhưng ticket gốc chưa nêu nơi nhận và cách kiểm sau tải lại. | [Đã duyệt phương án A](#tich-hop-j5). 37 chuyển đúng đầu mối trong hàng đợi của 53. 54 chỉ mở các mục chuyển đến ADMIN theo bộ lọc mặc định. | Sau F5, đối chiếu người xử lý, trạng thái, ghi chú, lịch sử và số chờ trên 53. 47 thử gọi thẳng API, đổi bộ lọc và truy cập ngoài quyền. |
| 54 AC4,7 có mẫu endpoint và sức khỏe. 31 AC2 yêu cầu thử kết nối không đổi assignment. 35 AC1 tách log tác vụ. | 54 chuẩn bị trạng thái thử và kết quả đã che. 31 thực hiện probe. 35 đọc job, 42 đọc sức khỏe và vết. | Phân biệt thất bại, chưa đo, giá trị 0 và thao tác lưu. Không lộ khóa. Không chuyển cloud khi local lỗi. |
| 55 loại trừ cấu hình Backend, 30 AC1 phải đổi địa chỉ không build lại. Đã có chủ chức năng, chưa rõ nơi đặt điều khiển. | 30 sở hữu cấu hình. Nếu cần biểu mẫu tương tác, giao 55 vị trí và trạng thái mẫu trong khung trước đăng nhập. 30 nối sau. | Đổi đích không mang bí mật cũ, báo lỗi đích. Không mở màn hình quản trị trên APK. |

### 5.3. Hợp đồng cần mở rộng theo lát chức năng

Bằng chứng hiện trạng ở [migration 002](../../../migrations/002_conversations.sql) dòng 12–41, [ai/public.py](../../../src/ctu_assistant/ai/public.py) dòng 9–15, [events.py](../../../src/ctu_assistant/backend/events.py) dòng 22–55 và [conversations.py](../../../src/ctu_assistant/backend/conversations.py) dòng 39–45, 156–177, 378–437. Đây là giới hạn của 02 khi đi tiếp, không phải lỗi nghiệm thu hồi tố của 02.

1. **04** mở rộng vòng đời thực thi đang giới hạn ở `running/completed/failed`, phân biệt dừng, khởi động lại và lỗi. **11** sở hữu cấu trúc kết quả đã kiểm, Citation bền vững và sự kiện có căn cứ. **16** thêm `PARTIAL` và lý do. **19** thêm `CLARIFY`, yêu cầu đang chờ và tiếp tục. Hiện status chỉ có `ANSWERED/ABSTAINED/UNAVAILABLE`. Mỗi chủ thay đổi đồng bộ ràng buộc lưu, kiểu dữ liệu, OpenAPI, SDK, SSE và bản đọc lại. 05 kiểm lệch hợp đồng.
2. **19** phải giải được ràng buộc `UNIQUE (run_id, role)` khi cùng run cần lưu nhiều đợt làm rõ. Cần định danh yêu cầu và ghép đúng từng tin hoặc bản ghi làm rõ riêng. **22** kiểm phân trang, kể cả khi trang cắt đôi lượt. **28** dùng ID tin đã lưu do server cấp, không gửi ID tạm ghép từ run và vai trò. Chưa chốt kiểu bảng hoặc migration.
3. **29** nối hồ sơ đáng tin từ phiên sang `user_context`. **18** kiểm quy tắc bằng fixture có kiểu ở S3 và [kiểm tích hợp hồ sơ qua S1](#nghiem-thu-18), gồm cả hỏi thay. **20** chọn liên hệ có căn cứ, **36** sở hữu dữ liệu vận hành. Không lấy role làm Subject, dùng hồ sơ làm căn cứ hay dùng cây đơn vị để giới hạn văn bản đã phát hành.
4. **25** từ chối đọc và tiếp tục ngay sau xóa. **28** cung cấp thao tác xóa phần chia sẻ. **44** kiểm lại hàng đợi sau xóa và dọn theo hạn, **46** thử khôi phục. Các thao tác phải giữ dấu xóa cần thiết cho phục hồi và giữ nguồn của Citation còn tham chiếu. **47** kiểm an toàn liên thông, còn 40 tự kiểm upload thật. Không dồn kiểm quyền tới cuối dự án.

### 5.4. Những nghĩa vụ phải giữ khi phân công lại

- **Policy, công cụ và câu trả lời.** 15 phân biệt nguồn bắt buộc lỗi, ngoài phạm vi, thiếu thông tin có thể hỏi người dùng và thiếu căn cứ phải tự tìm. 16 giữ Budget chung, chỉ truy vấn đã đăng ký, phân biệt `missing_data`, `unresolved_reference`, `insufficient_evidence` và `out_of_scope`. 18 giữ `conflict` khi chưa giải được. 21 ánh xạ hành động `ANSWER` và `ABSTAIN` sang trạng thái công khai `ANSWERED` và `ABSTAINED`. Chỉ phát sau H1, gắn khuyến cáo cố định khi có kết luận về quyền lợi, nghĩa vụ hoặc điều kiện hưởng. Câu chữ chính thức vẫn TBD. 26 giữ ca sai số và đúng số nhưng sai nghĩa. 47 kiểm công cụ chỉ đọc và không để chỉ thị từ dữ liệu vượt quyền.
- **Quyền riêng tư.** 01 giữ thông báo, đồng ý, kiểm phiên và giới hạn đăng nhập. 23 giữ ngữ cảnh đúng thread. 24 chỉ giữ loại được phép, lọc trường nhạy cảm, mã hóa và chặn tác vụ muộn phục hồi mục đã xóa. 44 AC1 mặc định dọn lịch sử, tóm tắt và checkpoint sau 180 ngày từ hoạt động cuối, LTM sau 365 ngày từ cập nhật, vết run 90 ngày và audit 365 ngày. Kiểm trước và sau hạn, đổi cấu hình, xóa chủ động có hiệu lực ngay. Không sử dụng hội thoại và memory làm nguồn KG, đánh giá hay huấn luyện.
- **Vận hành.** 45 AC1–4 dùng bản sao mã hóa ngoài volume, mặc định hằng ngày giữ 7 bản, tách khóa, giữ nóng hai snapshot và giữ nguồn cũ còn tham chiếu. 46 không cho mở lại nếu thiếu bằng chứng xóa mới nhất, lỗi giải mã hoặc đối soát. Cơ chế nhật ký xóa cụ thể vẫn PROPOSED. 48 đo riêng các đường hỏi với 1–5 người trong ca thử, không suy SLA. 49 chỉ mở đường thử HTTPS khi được phép riêng, tách khỏi tunnel model, kiểm giới hạn IP và tài khoản cùng `Retry-After`, đóng xong vẫn dùng được trên LAN.

<a id="danh-gia"></a>

## 6. Nghiệm thu riêng 50–55

### 6.1. Ticket 50 · Điều kiện chấp nhận nghiệp vụ thật

**Giữ 50 độc lập với B-06.** Cần bản bàn giao được phép, đủ tình huống đã đối chiếu và biết mức nhãn thực tế theo B-03, B-04, B-07–B-12, C-07 và K-18. Phải đạt các đầu vào 14, 26, 27, 36, 37, 39. Dùng S2 truy tới bản dựng, S1 đối chiếu REST/SSE, Web và APK Android với tài khoản thử, câu tự soạn và Local LLM. Chưa có bằng chứng để đánh dấu bất kỳ ca thật nào đạt trong lần rà này.

| AC gốc | Kịch bản phải có | Cách xác nhận và lý do phải trả lại |
| --- | --- | --- |
| 1 · J1, J3 | Tình huống thiếu dữ kiện, hỏi bổ sung, xét hai ngày ở hai phía lần sửa đổi hoặc chuyển tiếp. Đổi người được hỏi thay. | Chọn đúng đối tượng, đơn vị, phiên bản ở từng mốc và đoạn gốc. Phân biệt ngày sự việc với ngày hỏi. Không đủ dữ kiện hay nguồn phải nêu giới hạn, không tự kết luận. |
| 2 · J2 | Nhiều vế có phần đúng và phần thiếu, quy định riêng so với chung, xung đột chưa giải được, thủ tục có Form. | Lần từng Claim tới nguyên văn, ngày và vị trí. Đối chiếu bước, hồ sơ, trách nhiệm, hạn và hiệu lực Form. Giữ phần có căn cứ, cảnh báo phần thiếu. Nếu xung đột phải nêu căn cứ và đầu mối. |
| 3 · J5, J7 | Bắt đầu trên một kênh, theo dõi cùng run ở kênh kia, mở lại sau đổi release và hỏi tiếp. Gửi một phản hồi tự nguyện. | Không tạo lượt trùng. Bản cũ giữ nguồn cũ, lượt mới tìm lại. Kiểm đúng gợi ý liên hệ. Reviewer chỉ xem đúng lượt chia sẻ, không dùng memory hoặc kết quả cũ làm căn cứ. |
| 4 · Hồ sơ nghiệm thu | Ghi riêng từng ca, từng kênh và kết quả kiểm nguồn trong Comments của 50 khi thực hiện. | Ghi mã ca, release, ngày xét, đối tượng, model và phiên bản, kênh, nguồn và vị trí, kỳ vọng, thực tế, giới hạn đã che dữ liệu riêng. Tách đạt, sai và thiếu mẫu. Không dùng fixture, lịch sử người thật hay điểm benchmark để thay thế. |

- **03** chứng minh model local chạy. **08 và 34** thử tám câu hỏi năng lực trên fixture. **14** kiểm riêng luồng P1–P2 và điều kiện mở rộng với tập thật. Theo AC2 của 14, cần đủ 8/8 trên tập thật trước mở rộng toàn dataset. [KNOWLEDGE_GRAPH §9](../../../docs/KNOWLEDGE_GRAPH.md) dòng 345–352 bao gồm phiên bản, tác động, căn cứ, đối tượng, đơn vị phụ trách bước, quy định riêng, chuyển tiếp và chức năng đơn vị. Một lượt chat đúng không đủ thay tám phép kiểm.
- **35** chứng minh J6 trên Web với job thử. **41** khép J4 trên bản sửa đổi thật, gồm thời điểm trước và sau kích hoạt. **39** chứng minh J7 kỹ thuật. **50** kiểm nội dung J1, J2, J3, J5, J7 trên cả hai kênh, ghi rõ chiều chuyển. **47, 48 và 46** giữ phép kiểm an toàn, tải và khôi phục riêng. Không dùng 50 để miễn bất kỳ phép kiểm nào.

### 6.2. Phạm vi gốc và bằng chứng UI hiện có

| Ticket và bản ghi | Các tiêu chí gốc cần giữ | Điểm cần xử lý trước khi dựa vào kết quả |
| --- | --- | --- |
| 51 · done, 5/5 | AC1–3 khung, menu theo vai trò và hai chế độ ADMIN. AC4 drawer, focus, responsive. AC5 hồi quy chat và cách ly hai phiên. | Comments dòng 78–83 còn P2 UUID hội thoại của mục cũ và P3 tên hỗ trợ nút hồ sơ desktop. Giao 51. Kiểm khi Back, Forward, F5 và bằng bàn phím, cây accessibility cùng axe. |
| 52 · done, 6/6 được ghi | AC1 chat và mở lại. AC2 lịch sử và xem trước. AC3–4 bộ lọc và căn cứ. AC5 hồ sơ, memory. AC6 trạng thái và khôi phục. | Review sau đó có P2 và P3 ở §7. Chưa đủ bằng chứng bàn giao 52 cho 55. Không đổi trạng thái trong báo cáo. |
| 53 · ready-for-agent, 0/6 | AC1 dashboard và số liệu. AC2–4 khai báo, thời gian, quan hệ hai chiều, nguồn, xác minh và duyệt mẫu. AC5 đúng một lượt. AC6 hai vai trò nghiệp vụ. | Kiểm ba vai trò, hai phiên bản, bản lỗi và Verified. Không gọi ghi. Duyệt mẫu không đổi trạng thái. Bổ sung vị trí thiếu tại §5.2, không mở quyền audit văn bản còn PROPOSED. |
| 54 · ready-for-agent, 0/7 | AC1 điều hướng và hai chế độ. AC2 tài khoản. AC3 cây hai thời điểm. AC4 cấu hình. AC5 kích hoạt và rollback. AC6 audit. AC7 tác vụ và sức khỏe. | Hủy và tải lại giữ mẫu gốc. Không gọi model hay lưu. Kiểm khóa tài khoản, Retired không thể quay lại, log đã che, GPU thiếu số liệu. Dùng màn hình Graph Release chung của 53. |
| 55 · ready-for-agent, 0/6 | AC1 kênh theo vai trò. AC2 và 4 chọn, mở lại và gửi một lượt qua 02. AC3 IME tiếng Việt, xoay và bàn phím. AC5 chi tiết và vị trí đọc. AC6 vùng chạm. | Mô phỏng 320×640, 390×844, 844×390, safe area khác 0, tin dài, không mất nháp khi xoay, không gửi lúc ghép dấu. Kiểm Web hẹp riêng. APK thuộc 30, đổi kênh thật thuộc 39. |

Các số liệu trên phản ánh ticket gốc. Phạm vi mở rộng và cách kiểm trình bày ngay sau đây. Không dùng các dấu đã kiểm trước đây để xác nhận phần mới.

<a id="ui-mo-rong"></a>

### 6.3. Phạm vi UI First mở rộng đã duyệt cho Ticket 51–55

**Đã duyệt phương án A, đủ 28 nhóm màn hình và tương tác ở §6.4–6.8 cùng tiêu chí nghiệm thu hai mức ở §6.9.** 51 giữ khung chung. 52–55 mở rộng các trạng thái MVP trước khi xây Backend mới. Các ô nghiệm thu ở §6.2 phản ánh ticket gốc. Phê duyệt phạm vi không xác nhận UI hay nghiệp vụ Backend đã hoàn thành.

[51 · Khung](#ui-51) · [52 · USER](#ui-52) · [53 · Pháp chế](#ui-53) · [54 · Quản trị](#ui-54) · [55 · Mobile](#ui-55) · [Nghiệm thu hai mức](#ui-nghiem-thu)

**Giới hạn theo tài liệu.** Dùng [REQUIREMENTS §2–6](../../../docs/REQUIREMENTS.md) để xác định chức năng, [FUNCTIONAL_DESIGN §2–5](../../../docs/FUNCTIONAL_DESIGN.md) để xác định người dùng, hành trình và màn hình, [AI_PIPELINE §6–7 và §10](../../../docs/AI_PIPELINE.md) để xác định cách trình bày kết quả. Mỗi bảng dưới đây ghi rõ căn cứ cho nhóm màn hình. Trạng thái mạng và điều hướng của 52 theo các quyết định riêng ở §7. Giữ nguyên các yêu cầu CONFIRMED, ADR và 119 story. Không suy thêm quy tắc pháp lý, tự chọn schema hoặc biến phương án PROPOSED, TBD, DEFERRED, EXPERIMENTAL hay Could-have thành điều kiện bắt buộc.

**Một chủ cho từng phần.** 51 giữ khung, điều hướng cấp ứng dụng, nút và trạng thái dùng chung. 52 giữ nội dung, tương tác và trạng thái của từng trang cá nhân. 53 giữ trang nghiệp vụ pháp chế cho cả hai vai trò được phép. 54 giữ công cụ riêng của ADMIN. 55 giữ bố cục và tương tác riêng theo kênh Mobile. Ví dụ, 51 giữ vỏ hộp thoại, 52 giữ nội dung Feedback, 55 kiểm bàn phím và vùng chạm, 28 nối lệnh gửi thật. Khi cần thêm trường hoặc component lúc tích hợp, ticket chức năng chỉ rõ chủ UI, dùng lại thành phần có sẵn và kiểm ngay trên màn hình đó. Không mở trang thứ hai cho cùng nghiệp vụ.

**Cách xem thử và giới hạn dữ liệu**

- Chỉ bật fixture trong môi trường phát triển và kiểm thử. Hiện nhãn **Dữ liệu mẫu** xuyên suốt danh sách, chi tiết, hộp thoại và kết quả. Cho phép chọn tình huống, nhập thử, lọc, mở, quay lại, hủy và đặt lại. Tách khỏi dữ liệu của tài khoản thật. Bản build production mặc định không chứa fixture hoặc lối bật bản mẫu.
- Mô phỏng tải, trống, chờ, kết quả thành công, một phần, lỗi, không khả dụng hoặc xung đột **khi phù hợp với từng màn hình**. Có thể mở trực tiếp một ví dụ “bản mẫu đã được duyệt”. Không dùng thao tác trên bản thật để sinh thông báo “đã duyệt”. Lệnh thật chưa có API phải được ẩn hoặc vô hiệu hóa có giải thích. Không ghi dữ liệu bền vững để giả lập thành công.
- Chỉ hồi quy thật bằng 01–02 trong môi trường thử. Tiến trình thật bám SSE nhận được. Không chèn tiến trình, Citation, kết quả hoặc phản hồi mẫu vào hội thoại thật. Khi mô phỏng, không gọi API chưa có, không ghi fixture vào PostgreSQL hay Neo4j, không chạy model, Builder hoặc embedding, không đọc tệp người dùng hay xử lý dataset thật. Dùng nội dung minh họa, không tự tạo kết luận pháp lý CTU.

<a id="ui-51"></a>

### 6.4. Ticket 51 · Khung ứng dụng và điều hướng

**Giữ nguyên vai trò nền tảng.** Phụ thuộc 01 và 02. Căn cứ FR-US-01, 07, FR-AD-09, 10 và FUNCTIONAL_DESIGN §2, §5. Không chuyển trang nghiệp vụ về 51.

| Phần 51 sở hữu | Thao tác và kết quả cần nhìn thấy | Phần tiếp nhận sau UI |
| --- | --- | --- |
| Khung và thành phần dùng chung | Một header, một điều hướng chính và một vùng nội dung. Dùng lại giao diện đăng nhập, đồng ý và hồ sơ của 01. Không có tự đăng ký. Chờ xác minh, lỗi hồ sơ, từ chối truy cập, tải, trống, lỗi và thử lại có cách thoát phù hợp. | 01 giữ xác thực. 02 giữ luồng chat đã có. 52–54 cung cấp nội dung từng trang. |
| Menu, tuyến và chế độ ADMIN | Trên Web, USER thấy khu cá nhân, LEGAL_OFFICER có thêm pháp chế, ADMIN có thêm cả pháp chế và quản trị. ADMIN chuyển sang USER rồi trở lại, đúng tiêu đề, mục đang chọn và lối quay lại. Không đổi tài khoản, giả danh hay gửi yêu cầu đổi quyền. Tuyến ngoài vai trò không hiện nội dung bị chặn. | 29 kiểm quyền trên server. 47 kiểm truy cập trực tiếp. 55 phân biệt Mobile với Web hẹp. |
| Điều hướng và khả năng tiếp cận | Thu gọn sidebar, mở và đóng drawer, Tab, Escape, trả focus, tên hỗ trợ của nút hồ sơ khớp nội dung hiển thị. Đổi tài khoản rồi Back, Forward, F5 không dùng lại liên kết riêng của chủ cũ. | 51 xử lý hai ghi chú tồn tại ở §6.2. 52 giữ dữ liệu từng trang, 29 giữ phiên. |

<a id="ui-52"></a>

### 6.5. Ticket 52 · USER trên Web và nội dung dùng chung với Mobile

**Phụ thuộc 51.** Cả ba vai trò dùng cùng giao diện cá nhân. Giữ đủ AC1–6, bổ sung các tình huống sau vào màn hình hiện hữu. Căn cứ FR-QA-01–14, 16, 18–20, FR-US-01–08, FR-MM-01–03, J1–J3, J5, J7 và AI_PIPELINE §6.2–6.6, §7.4, §10.

| Màn hình hoặc component của 52 | Tình huống UI đã duyệt và cách kiểm | Ticket tích hợp sau UI |
| --- | --- | --- |
| Chat, chọn hội thoại và điều hướng | Chat mới, đang tạo, đang gửi, chưa xác nhận, đang xử lý, có kết quả, lỗi và mất kết nối. Back, Forward, F5 theo §7. Có ID thì mở đúng bản lưu. Chưa rõ kết quả thì chỉ đề nghị đọc lại. Cho xem hội thoại đã tạo nhưng chưa có câu đầu. Không tự POST lại. | 02 luồng nền. 04 đối soát, dừng và nối lại. 29 cấp lại khóa sau xác thực. |
| Tiến trình và hỏi làm rõ · J1 | Phân biệt chờ xử lý, quá tải, đứt kết nối và bị dừng. Hiện câu hỏi làm rõ, dữ kiện cần, lựa chọn nếu có, ô nhập, đang chờ bổ sung và trường hợp không thể tiếp tục. Giữ riêng câu bổ sung với một câu hỏi mới. Nút dừng thật chờ 04. | 04 vòng đời run. 19 làm rõ, hết hạn và tiếp tục. 23 hỏi nối tiếp. |
| Kết quả và các vế · J2 | Phân biệt ANSWERED, PARTIAL nêu rõ vế còn thiếu, CLARIFY chờ bổ sung, ABSTAINED chưa thể kết luận và UNAVAILABLE khi nguồn hoặc dịch vụ lỗi. Từng vế có căn cứ riêng khi có. Không phát kết luận nháp. Xung đột là lý do kèm nguồn và hướng liên hệ, không tự thêm mã trạng thái API. | 11 thẻ và kết quả trực tiếp. 16 phân biệt lý do. 21 kiểm toàn câu. 26 xử lý nhiều vế. |
| Áp dụng, liên hệ và khuyến cáo | Phân biệt chung và riêng, giả định về đối tượng, hỏi thay, mốc xét, sửa đổi, chuyển tiếp và căn cứ mâu thuẫn. Phân biệt đơn vị được giao, đầu mối gợi ý và chưa xác định. Khi thiếu thông tin thì chỉ nêu tên đơn vị đã biết. Hiện vị trí khuyến cáo F-08 nếu kết luận liên quan quyền lợi, nghĩa vụ hoặc điều kiện hưởng. Câu chữ chính thức TBD. | 17 hiệu lực. 18 áp dụng. 20 liên hệ. 21 gắn khuyến cáo. 36 duy trì đầu mối. |
| Quy trình, hồ sơ và biểu mẫu | Trình bày từng bước, căn cứ, hồ sơ và đơn vị khi có. Nêu rõ danh sách chưa đầy đủ hoặc biểu mẫu chưa xác định nguồn hay hiệu lực. Không tự bổ sung bước, thời hạn hoặc tệp tải. | 27 cung cấp nội dung. 50 đối chiếu CTU thật. |
| Tra cứu và chi tiết căn cứ · J3 | Lọc từ khóa, số hiệu, lĩnh vực, hiệu lực và ngày xét. Phân biệt chưa tải, rỗng, không khớp và lỗi nguồn. Mở từ kết quả hoặc thẻ vào cùng chi tiết, xem nguyên văn, vị trí, phiên bản, cơ quan, ngày, sửa đổi và tệp khi có. Quay lại giữ bộ lọc. Đổi ngày không thay Citation cũ. | 11 cấp Citation. 32 nối tìm, phân trang, chi tiết và tệp. 29 hỗ trợ khôi phục sau F5. |
| Lịch sử, hồ sơ và Cài đặt | Xem danh sách, lọc cục bộ trên phần đã tải, mở lại bản cũ giữ căn cứ gốc và cảnh báo khi release thay đổi. Xem thử đổi tên, xuất một hoặc tất cả, xóa và hủy. Hồ sơ, mật khẩu và đăng xuất theo 01. Mẫu đơn vị, chức danh, cách xưng hô, xem và xóa từng mục hoặc toàn bộ memory. Không thêm bộ chọn vai trò hoặc công tắc ghi nhớ. | 22 lịch sử và xuất. 24 memory. 25 xóa hội thoại. 29 hồ sơ. 39 kiểm hai kênh. |
| Feedback · J5 | Chọn đúng, sai, thiếu căn cứ hoặc góp ý. Ghi chú tùy chọn. Xem trước đúng một lượt và người được xem, đóng là bỏ ghi chú. Thiếu cặp hỏi đáp thì không cho thao tác và nêu lý do. Có mẫu kết quả tìm lại đủ, thiếu căn cứ hoặc lỗi nguồn. Không báo đã gửi khi chỉ xem trước. | 22 lấy đủ cặp. 28 gửi và tìm lại. 37 xử lý trong 53. |

Phần **trạng thái cá nhân** của 52 bao gồm bảo vệ dữ liệu trên màn hình và quản lý khóa trong RAM theo §7.6. Trong UI First chỉ kiểm điều 01–02 đã hỗ trợ và mô phỏng riêng phần chưa có. Không giữ khóa thật trong fixture hay lưu dữ liệu nhạy cảm dạng rõ để vượt qua ca F5.

<a id="ui-53"></a>

### 6.6. Ticket 53 · LEGAL_OFFICER và phần pháp chế dùng chung trên Web

**Phụ thuộc 51.** LEGAL_OFFICER và ADMIN có cùng khu vực nghiệp vụ. USER không được xem. Căn cứ FR-LO-01–05, 07–09, FR-AD-04, 09, 10, FUNCTIONAL_DESIGN §2.2–2.3, §5.2 và J4–J6.

| Màn hình hoặc component của 53 | Tình huống UI đã duyệt và cách kiểm | Ticket tích hợp sau UI |
| --- | --- | --- |
| Tổng quan pháp chế | Số văn bản, bản đang hoạt động, cảnh báo, số phản hồi chờ khớp danh sách mẫu. Mở đúng mục từ số liệu. Phân biệt chưa có release, dữ liệu trống, đang tải và lỗi. | 37 lấy số liệu và điều hướng vào hàng đợi. |
| Quản lý văn bản và tiếp nhận · J4 | Lọc, mở, xem trước khai báo mới, sửa metadata, hủy, xem lịch sử và lý do xóa mềm. Chọn từ tệp minh họa có sẵn. Xem trạng thái chờ bàn giao, có kết quả hoặc lỗi. Không mở tệp thật, không chốt trường metadata, bước chuẩn bị dữ liệu B-06 vẫn TBD. | 33 khai báo và lịch sử. 40 nhận tệp khi đủ đầu vào. 41 kiểm J4 thật. |
| Phiên bản, hiệu lực và quan hệ | Dòng thời gian, điều khoản, chuyển tiếp, thay đổi chưa phát hành so với bản đang phục vụ. Xem hai chiều, nguồn, đích, loại tác động, ngày và căn cứ. Nhập thử rồi hủy. Phân biệt thiếu đích, chưa xác minh và đã xác minh. | 33 ghi tác động. 08 dựng quan hệ. 34 nối chi tiết đã đối chiếu. |
| Đối chiếu và xác minh | Từ cảnh báo mở đúng đoạn nguồn minh họa. Kiểm trường hợp thiếu tệp hoặc nguyên văn lệch. Nhận và xem xét cùng đề xuất cơ cấu từ 54, xem trước chấp nhận có căn cứ hoặc bác có lý do. Xác minh một mục không tự duyệt cả bản. | 34 xác minh từng mục. 36 theo dõi kết quả cơ cấu. 09 giữ bước duyệt release. |
| Graph Release · J6 | 53 sở hữu duy nhất danh sách, bộ lọc, chi tiết, thao tác chạy Builder mẫu, trạng thái và lỗi dựng, báo cáo, so sánh và duyệt Verified → Approved. Nêu lý do chưa thể duyệt. Không chạy job thật. LEGAL_OFFICER không có lệnh kích hoạt hoặc rollback. | 06–10 giữ nghiệp vụ. 35 tích hợp J6 theo [phân công đã duyệt](#graph-release-web). |
| Phản hồi · J5 | Một danh sách chung có bộ lọc, chi tiết, phân loại và trạng thái xử lý. Chỉ hiện câu hỏi gốc, câu viết lại, câu trả lời, căn cứ, `release_id` và ghi chú của lượt được chia sẻ. Thử phân loại lỗi dữ liệu, lỗi truy xuất, lỗi diễn giải hoặc ngoài phạm vi. Xem mẫu chuyển đầu mối, người xử lý, ghi chú, lịch sử xử lý, hủy và đối chiếu số chờ. Không mở được lượt khác, memory hay toàn hội thoại. | 28 giới hạn dữ liệu chia sẻ. 37 nối nghiệp vụ và lưu lịch sử. 47 kiểm quyền theo [quyết định J5](#tich-hop-j5). |

Giữ FR-LO-06 ở mức Could-have theo FUNCTIONAL_DESIGN §4.2. Không mặc định cấp quyền đọc Audit Log văn bản cho LEGAL_OFFICER khi còn PROPOSED.

<a id="ui-54"></a>

### 6.7. Ticket 54 · ADMIN trên Web

**Phụ thuộc 51.** ADMIN dùng lại 53 khi làm nghiệp vụ pháp chế. Khi chuyển chế độ USER, chỉ còn giao diện cá nhân và lối quay lại. Căn cứ FR-AD-01–10, NFR-PF-01, NFR-OP-01, FUNCTIONAL_DESIGN §2, §5.2, J5 và J6.

| Màn hình hoặc component của 54 | Tình huống UI đã duyệt và cách kiểm | Ticket tích hợp sau UI |
| --- | --- | --- |
| Tổng quan quản trị và tài khoản | Đi tới từng công cụ. Lối vào phản hồi mở hàng đợi của 53, mặc định lọc mục chuyển đến ADMIN. Không hiện số phản hồi riêng trên dashboard ADMIN. Lọc theo vai trò hoặc trạng thái. Nhập thử email, mật khẩu ban đầu minh họa, vai trò USER hoặc LEGAL_OFFICER, đơn vị và chức danh. Xem lỗi, đổi vai trò, khóa, mở khóa và hủy. Không thay phiên thật. | 29 cấp tài khoản và kiểm quyền. 51 giữ điều hướng. 37 nối lối vào J5. 47 kiểm chéo. |
| Đơn vị và đầu mối | Xem cây pháp lý chỉ đọc ở hai thời điểm. Tách tên hiển thị, liên hệ và đầu mối theo chủ đề. Tạo và theo dõi đề xuất mẫu, phân biệt thiếu căn cứ và chờ xác minh. 53 xem xét cùng đề xuất. Không sửa trực tiếp cấu trúc. | 36 quản lý vòng đời, kiểm cây và kết quả qua 20. 34 xác minh. Xem [quyết định 36](#co-cau-36). |
| Cấu hình model | Chọn nhiệm vụ và profile, sửa endpoint mẫu rồi hủy. Phân biệt đầu vào lỗi, chưa thử, đang thử, kết quả thành công mẫu hoặc thất bại. Thử không đồng nghĩa đã lưu. Phân biệt local chạy chính với API model cho thử riêng. Không lộ bí mật, gọi model hoặc tự chuyển cloud. | 31 thử và lưu cấu hình. 03 cung cấp adapter. |
| Vận hành Graph Release · J6 | Gắn vào chi tiết chung của 53 theo cùng release_id. 54 sở hữu phần thao tác Approved → Active và Retired → Active. Ghi rõ người và thời điểm của từng bước trên mẫu, kể cả khi một ADMIN làm cả hai bước. Có mẫu chưa duyệt, bản trước không còn dùng được và lý do bị chặn. Không đổi active thật. | 10 chuyển đích. 35 nối Web và kiểm luồng chung. |
| Tác vụ và giám sát cơ bản | Từ tổng quan tới Builder hoặc embedding đang chạy, lỗi hoặc đã xong theo mẫu. Log kỹ thuật đã che. Xem dịch vụ, hàng đợi, p50/p95, GPU và KV cache. Phân biệt 0, chưa có số đo, dịch vụ lỗi. Không tự đặt ngưỡng SLA. | 35 nối tác vụ. 42 tổng hợp dữ liệu vận hành. 48 đo tải. |
| Audit Log | Lọc theo người, ngày và hành động. Xem đối tượng, kết quả và request_id minh họa, kể cả thao tác lỗi. Chỉ đọc. Không lộ khóa, dữ liệu riêng, chat hay memory. Tách khỏi log tác vụ. | 38 nối nhật ký. 47 kiểm phạm vi và che dữ liệu. |

Không xây màn hình sao lưu hoặc khôi phục. 45 và 46 dùng script. Không tạo dashboard pháp chế hoặc hàng đợi Feedback thứ hai trong 54.

<a id="ui-55"></a>

### 6.8. Ticket 55 · Trải nghiệm Mobile

**Phụ thuộc 51 và 52.** Dùng lại khung, trang cá nhân và kịch bản của 52. Căn cứ FR-US-01–08, FR-MM-01–03, FUNCTIONAL_DESIGN §5.1, J1–J3, J5, J7 và AI_PIPELINE §7.4. 55 kiểm cách người dùng thao tác trên Mobile, không phân nhánh nội dung câu trả lời.

| Phần riêng của 55 | Tình huống UI đã duyệt và cách kiểm | Ticket tích hợp sau UI |
| --- | --- | --- |
| Kênh và điều hướng | Cả ba vai trò vào được Chat, Lịch sử, Tra cứu và Tài khoản trên Mobile. Không hiện pháp chế và quản trị. Web hẹp vẫn theo quyền Web. Kiểm mở drawer, chọn hội thoại, quay lại và tải lại. | 30 xác định kênh và đóng gói APK. 39 kiểm cùng tài khoản hai chiều. |
| Ô nhập, bàn phím và vùng đọc | Tiếng Việt nhiều dòng, không gửi khi đang ghép dấu. Thử đang tạo, đang gửi, chờ, mất mạng, chưa xác nhận, tải lại, làm rõ và thao tác dừng mẫu. Xoay máy, mở và đóng bàn phím giữ nháp, không che nút gửi hay tin cuối. Hồi quy một lần gửi bằng 02. | 04 vòng đời run. 19 tiếp tục. 39 theo dõi cùng run trên kênh kia. |
| Đọc và tra cứu | Tái sử dụng toàn bộ tình huống trả lời của 52, kể cả nhiều vế, phần thiếu, xung đột, hướng dẫn liên hệ, quy trình và Form. Chạm thẻ, đọc nguyên văn, đổi ngày độc lập, quay lại đúng vị trí đọc và đủ bộ lọc. Kiểm cả thiếu nguồn và lỗi. | 11, 16–21, 26, 27 cung cấp kết quả. 32 nối tra cứu và nguồn. |
| Lịch sử, hồ sơ, memory và Feedback | Thử thao tác cá nhân trong §6.5 bằng cảm ứng. Hộp thoại dài vẫn đọc được nội dung chia sẻ, mở bàn phím vẫn thấy cách hủy, không giữ ghi chú của lượt khác. Không lập kho đồng bộ riêng. | 22, 24, 25, 28, 29 nối chức năng. 39 kiểm trên APK và Web. |
| Địa chỉ Backend nếu dùng biểu mẫu | Chỉ đề xuất vị trí và trạng thái nhập thử, địa chỉ không hợp lệ hoặc không kết nối được. FR-US-07 yêu cầu cấu hình được, chưa chốt có màn hình riêng. Không đổi đích thật hay xử lý token native trong 55. | 30 chọn cách cấu hình, quản lý phiên native và kiểm đổi đích. |

Kiểm riêng **320×640, 390×844 và 844×390** theo AC6 của 55. Ghi rõ giới hạn của mô phỏng cảm ứng, bàn phím và safe area. Không dùng ảnh Web thu hẹp làm bằng chứng đã chạy APK.

<a id="ui-nghiem-thu"></a>

### 6.9. Bằng chứng nghiệm thu hai mức

| Mức | Điều kiện nghiệm thu | Bằng chứng cần thu khi triển khai |
| --- | --- | --- |
| UI · từng ticket 51–55 | Đủ màn hình và trạng thái được duyệt. Tương tác mẫu, nút quay lại, hủy và thử đọc hoạt động. Bố cục thích ứng, phím Tab và Escape, focus, nhãn hỗ trợ, lỗi dễ nhận biết, chạm được khi phù hợp. Không giả thành công. | Đối chiếu từng dòng trên với vai trò, kênh, kích thước và kết quả. Ghi bằng chứng trình duyệt, kiểm mạng không có lệnh ngoài phạm vi. Kiểm bản build mặc định không chứa fixture. Tách hồi quy 01–02 khỏi xem trước. |
| Backend và Integration · ticket chức năng | Nối đúng component với API thật. Kiểm chủ sở hữu, quyền truy cập, nghiệp vụ, dữ liệu đọc lại, lỗi và luồng liên thông. Đi qua seam gốc. Kiểm thật theo yêu cầu từng ticket, giữ riêng thử cô lập và bằng chứng trên dữ liệu thật được phép. | Ghi thao tác, API và trạng thái sau mở lại, ca trái quyền, lỗi và kết quả từng seam. Sau 04 và 29 kiểm lại §7. Sau 30 và 39 kiểm hai kênh. 35 kiểm J6. 41 kiểm J4 thật. Không lấy kết quả UI để đóng phần chức năng. |

**Ticket 50** giữ nguyên cổng nghiệm thu nghiệp vụ §6.1 trên văn bản CTU được phép, model local, Web và APK Android. Mẫu UI không chứng minh tính đúng đắn của căn cứ, hiệu lực, đối tượng, quy trình hoặc biểu mẫu. Thiếu nguồn hoặc tình huống đối chiếu thì ghi chưa kiểm.

**Tình trạng hiện tại.** Đã duyệt phạm vi và tiêu chí. Chưa triển khai phần mở rộng hoặc thu bằng chứng mới trong lần rà soát này. Giữ nguyên 30 ô nghiệm thu UI gốc và 216 ô chức năng. Chỉ cập nhật tracker một lần sau khi tác giả duyệt toàn bộ bản đồ trách nhiệm.

<a id="state"></a>

## 7. Ticket 52 và thiết kế lại trạng thái

### 7.1. Đối chiếu bằng chứng

[Ticket 52](../issues/52-ui-user.md) dòng 137–162 ghi 6/6 và 65/65 Playwright, trong đó 39 ca của 52, 54/54 pytest và 5/5 navigation. [Review trước merge ngày 13/12](<C:/Users/nhan/.codex/visualizations/2026/12/13/01a26d4c-73df-75a3-8c40-7048b89b1a2e/Ticket-52-review.md>) dòng 7–25 và [7 bản ghi mạng đã ẩn ID](<C:/Users/nhan/.codex/visualizations/2026/12/13/01a26d4c-73df-75a3-8c40-7048b89b1a2e/events.jsonl>) là bằng chứng bổ sung ngoài Git trên máy tác giả. Review chạy lại bộ gốc đạt nhưng các biến thể sau không đạt. Các nhãn P2, P3 dưới đây là mức độ phát hiện của review, khác các giai đoạn dự án. Đây là đối chiếu hồ sơ có sẵn, chưa chạy lại trong lần audit.

| Sự kiện và mức | Cách tái hiện, kết quả ghi nhận | Phân loại, owner và điều kiện kiểm lại |
| --- | --- | --- |
| E1–2 · P2 · cả hai bản | Đang ở A, tạo B, giữ 201. Vào Lịch sử rồi Tài khoản. Trả 201, đợi 202 và SSE xong. Back → F5 tại Lịch sử → Back. Chỉ GET danh sách, chat rỗng. Mở tay B thấy đủ hai tin. | 52, trạng thái ứng dụng và 51, định tuyến. Phải phân biệt mục chờ tạo với chat mới. Trở lại đúng B, đọc tin B, không gửi lại. Đây là 201 đến muộn, client đã nhận. |
| E4 · P2 · bản xem trước | Back về A khi 201 chưa về. Trả 201, làm mất 202 sau khi server nhận và làm lỗi GET danh sách. Forward không có GET tin hoặc nút tải lại. Mở tay B đọc đủ hai tin. | 52 phải giữ ID đã biết và đường đọc hoặc thử lại dù danh sách lỗi. 04 chịu trách nhiệm chứng minh chính xác yêu cầu chưa nhận 202. Không tự kết luận thất bại hay thành công. |
| E3 và E6 · P2 | Đăng xuất từ Tài khoản rồi Back. Còn owner, khóa và ID ở completedCreation hoặc owner và từ khóa trong documentResults sau Back và F5. Từ khóa không hiện trên màn hình đăng nhập. | 52 ngừng ghi dữ liệu vào mục lịch sử. 51 vô hiệu hóa tham chiếu kể cả khi shell đã tháo. 29 cấp ranh giới phiên. Không được đọc hoặc hiển thị dữ liệu cũ. |
| E5 · P2 · bản xem trước | Người A nhập số hiệu, ngày và từ khóa. Đăng xuất rồi người B đăng nhập cùng tab, Back và F5 vẫn thấy số hiệu và ngày trong hash và bộ lọc. Không thấy từ khóa và không gọi API tra cứu. | 52 phải bỏ dữ liệu bộ lọc cá nhân khỏi URL và gắn cả năm giá trị với phiên. Kiểm cả mục cũ, mở lại cùng người sau đăng nhập mới và bản mặc định. |
| E7 · P3 · mô phỏng GET | Cửa sổ 200 tin cuối bắt đầu bằng câu trả lời lẻ sau 100 cặp và một câu đang chờ. Nút Báo sai đầu bật nhưng bấm không mở, nút đủ cặp hoạt động. | 52 ẩn hoặc vô hiệu hóa có lý do. 22 hỗ trợ lấy đủ cặp qua trang. 28 chỉ gửi tin đã kiểm quyền, không đoán câu hỏi. Đây là GET mô phỏng, chưa chạy 101 lượt thật. |

**Ca đối chứng.** F5 tại A trước Forward về B đã đạt, khác F5 tại Lịch sử ở E1–2. Mỗi vết E1–2 ghi một POST tạo và một POST tin. Hai phép đếm bổ sung tính cả `POST /auth/refresh` hợp lệ. Việc thiếu GET tin và 0 tin xảy ra độc lập với lỗi đếm. Bảy ca có assertion hỏng không tương đương bảy lỗi độc lập. Chưa thấy bằng chứng gửi trùng, người B đọc được nội dung chat của A hay vượt kiểm quyền API. Không hạ mức P2 về dữ liệu điều hướng chỉ vì chat vẫn được bảo vệ.

**Phần của 51.** [Ghi chú 51](../issues/51-khung-ung-dung-va-dieu-huong.md) dòng 78–83 nêu `history.state.conversation` tồn từ trước và tên hỗ trợ của `.shell-account` chưa khớp email, vai trò hiển thị. 51 xử lý hai việc này. `completedCreation`, `documentResults` và hash bộ lọc thuộc thay đổi của 52.

### 7.2. Tại sao không thể gom mọi việc vào 52

| Lớp và chủ trì | Dấu vết trực tiếp | Phạm vi đề nghị |
| --- | --- | --- |
| UI · 52 | [Chat.tsx](../../../client/src/chat/Chat.tsx) dòng 429–431, 488–492 tìm câu hỏi cùng run khi mở phản hồi. [FeedbackDialog](../../../client/src/chat/FeedbackDialog.tsx) là xem trước. | Hiện trạng thái đúng, phân biệt tải, chờ, chưa xác nhận, lỗi, chưa có tin. Vô hiệu hóa đúng lúc. Đóng hộp thoại và bỏ ghi chú khi đổi ngữ cảnh. |
| Frontend application state · 52 | Chat.tsx dòng 60–116, 147–217, 247–331 giữ liên kết trong ref và mục hiện tại. Giá trị null dễ thành chat mới. Nếu không tìm thấy ID có nhánh lấy recent[0]. Khóa retry trong RAM. | Tách lựa chọn đang xem khỏi tác vụ đã bấm Gửi. Gắn kết quả muộn với đúng thao tác. Không dùng chat mới nhất hay tiêu đề làm bằng chứng. Danh sách chỉ hỗ trợ tìm. |
| Navigation · 51 và dữ liệu trang · 52 | [main.tsx](../../../client/src/app/main.tsx) dòng 15–16, 31–49 dọn mục hiện tại. [AppShell.tsx](../../../client/src/app/AppShell.tsx) dòng 95–114, 171–175 lọc khi đã mount. [Documents.tsx](../../../client/src/documents/Documents.tsx) dòng 135–154, 169–181 dùng cả hash và history. | 51 giữ tuyến và tham chiếu ngẫu nhiên. 52 quản lý dữ liệu tra cứu, lựa chọn và kết quả tạo. Không trông đợi replaceState sửa được mọi mục đã đi qua. |
| Backend/API · 04 mở rộng 02 | [transport/chat.ts](../../../client/src/transport/chat.ts) dòng 14–30 gửi {} để tạo. [conversations.py](../../../src/ctu_assistant/backend/conversations.py) dòng 105–145 tạo ID mới mỗi lần. Dòng 378–398 chỉ dùng khóa cho POST tin. | Mất hẳn 201 không có ID để đọc. Mất 202 chưa có run_id. Giao 04 đề xuất đối soát theo khóa. Giữ nguyên bảo đảm đã có của 02. |
| Authentication/session · 29 mở rộng 01 | [identity.py](../../../src/ctu_assistant/backend/identity.py) dòng 52–53, 184–204 trả access token và thay bản ghi phiên lúc refresh. [session.ts](../../../client/src/transport/session.ts) dòng 8–18, 54–104, 113–126 kiểm chủ và phát thay đổi giữa tab. | ID người dùng không phân biệt hai lần đăng nhập cùng người. Refresh trong cùng lần đăng nhập phải còn đọc được trạng thái, đăng nhập mới thì không. Chưa thấy hợp đồng cấp lại khóa theo lần đăng nhập. |
| Integration · 04 phối hợp 29 | session.ts dòng 68–71, 94–104 giữ khóa ctu-session suốt await send khi có Web Locks. GET A có thể chờ POST B. Đây là rủi ro từ mã, chưa có phép đo riêng. | 04 kiểm tải A độc lập khi B bị giữ, giới hạn chờ và nhận diện phản hồi cũ. 29 bảo toàn kiểm chủ, tuần tự hóa xoay phiên và xác minh lại trước retry. 39 thử hai kênh, 47 thử chéo phiên. |

Giới hạn trong conversations.py dòng 40–41, 117–145, 156–177 là **100 hội thoại và 200 tin**. Thiếu một dòng trong cửa sổ đọc không chứng minh server chưa ghi. `GET /runs/{run_id}` dòng 401–424 chỉ giải quyết trường hợp biết ID và đúng chủ. Trạng thái chat đang chạy khác với kết quả pháp lý đã lưu. Nút tải lại và retry lệnh ghi phải có nghĩa riêng.

<a id="tach-52"></a>

### 7.3. Quyết định SPLIT Ticket 52 và phạm vi sau khi tách

Theo [trao đổi thiết kế ngày 13/12](codex://threads/01a26d4c-73df-75a3-8c40-7048b89b1a2e), ba lựa chọn sản phẩm đã được tác giả đồng ý. Giữ các lựa chọn này làm đầu vào cho đề xuất, chưa coi là ADR hoặc hợp đồng API đã cập nhật.

1. F5 khôi phục B và thông báo nếu chưa xác nhận câu hỏi đầu tiên. Không lưu nháp nhạy cảm để phát lại.
2. Giữ đủ năm bộ lọc và văn bản đang xem qua F5 trong cùng lần đăng nhập bằng IndexedDB mã hóa theo phiên.
3. Mỗi tab chỉ gửi một lượt tại một thời điểm. Trong cùng phiên, có thể xem A trong khi lượt đã bấm ở B tiếp tục. Sau F5 chỉ đọc lại trạng thái nghiệp vụ.

Tài liệu `ticket-52-state-redesign.md` chưa được tạo khi phiên phân tích trước dừng. Chưa thấy IndexedDB hoặc máy trạng thái tường minh cho luồng này trong client hiện tại. Nguyên tắc hai POST, một GET đối soát và cấp khóa theo phiên đã được duyệt tại §7.5–7.6. Chưa triển khai API mới.

**13/12/2026 · Tác giả đã duyệt SPLIT Ticket 52.** Giữ UI First. 52 tiếp tục sau 51, chỉ dùng API đã có của 01–02 và fixture riêng. Không thêm API, Backend hay DB trong 52, không chờ 04 hoặc 29. Giữ đủ 119 user story, yêu cầu bảo mật, các quyết định CONFIRMED và ADR. Đây là ghi nhận trong báo cáo. Chưa sửa ticket, Status hay điều kiện chặn trong tracker.

| Ticket | Trách nhiệm đã thống nhất | Ranh giới nghiệm thu |
| --- | --- | --- |
| 52 · UI và trạng thái Frontend | Toàn bộ giao diện USER. Back, Forward, F5, khôi phục khi biết ID hội thoại, trạng thái đang tạo, đang gửi, chưa xác nhận và lỗi. Cách ly dữ liệu hiển thị giữa tài khoản. Giữ bộ lọc văn bản và giao diện Feedback. | Khi biết ID và phiên hợp lệ, đọc lại đúng hội thoại bằng API hiện có. Khi chưa rõ kết quả, hiển thị đúng trạng thái, không đoán theo danh sách và không tự gửi lại POST. Chỉ kiểm phần đã làm được trên 01–02 và ghi riêng phần mô phỏng. |
| 04 · Backend và vòng đời yêu cầu | Chống trùng cả tạo hội thoại và gửi câu hỏi. Đối soát khi mất phản hồi HTTP 201 hoặc 202. Cung cấp API chỉ đọc trạng thái yêu cầu đã gửi và tìm lại run mà server đã tiếp nhận. | Giữ yêu cầu nối lại SSE, dừng, giới hạn đồng thời và kiểm quyền. Đối soát phải trả đúng hội thoại hoặc run của chủ sở hữu nếu đã ghi nhận. Không chạy lại suy luận để khôi phục. |
| 29 · Định danh và phiên đăng nhập | Quản lý định danh, vòng đời phiên và khóa mã hóa hỗ trợ IndexedDB. Phân biệt refresh với lần đăng nhập mới. Thu hồi quyền truy cập trạng thái cũ khi đổi tài khoản. | Refresh hợp lệ giữ khả năng khôi phục trong cùng lần đăng nhập. Phiên mới, kể cả cùng người đăng nhập lại, không được dùng khóa cũ. Giữ nguyên phần cấp tài khoản, hồ sơ và kiểm quyền. |

**Mốc kiểm chung.** Sau khi **cả 04 và 29 hoàn thành**, nghiệm thu lại luồng 52 với Backend và phiên thật. Mọi tình huống phụ thuộc hai phần này phải ghi là **chưa nghiệm thu tích hợp** cho đến khi có bằng chứng. Chưa chốt endpoint, schema và kỹ thuật lưu hoặc dẫn xuất khóa. Chưa có kết quả kiểm tích hợp cho phạm vi mới.

**Dự thảo tiêu chí cho hai lần kiểm để tác giả duyệt tiếp**

- **Bàn giao UI cho 55.** Dùng API 01–02 giữ hành vi gốc, gồm chọn và tải lại hội thoại đã xác định. Chặn dữ liệu cũ và thao tác sai ở E3, E5–E7. Với E1–E2 và E4, khi còn xác định được B phải mở đúng B. Khi chưa xác nhận, tuyệt đối không rơi về chat trống hoặc A như thể đã thành công. Phải có trạng thái giải thích và lựa chọn đọc lại. Kiểm đủ các nhánh bằng mẫu riêng ở nơi chưa có hợp đồng, ghi rõ những nhánh chưa thể đạt trên phiên thật.
- **Nghiệm thu khôi phục đầy đủ.** 04 kiểm lại E1–E4 và các tình huống mất hẳn phản hồi. 29 kiểm lại E3, E5–E6 qua F5, refresh và đăng nhập mới. 22 cùng 28 kiểm E7 với dữ liệu đủ lớn. Khôi phục chính xác cùng lần đăng nhập và không còn dữ liệu đọc được ở phiên khác mới đạt. Không dùng trạng thái báo lỗi an toàn hoặc dữ liệu mẫu để thay kết quả này.

### 7.4. Máy trạng thái đề xuất và nguồn sự thật

Tách ba luồng độc lập dưới đây. Chỉ là mô hình hành vi để viết AC, chưa chọn thư viện hay cách lưu.

```text
Phiên   chờ xác minh → hợp lệ → hết hiệu lực / đổi người → xóa liên kết
Xem     tuyến + mã mục → đọc đúng mục → đang tải → hiển thị / lỗi đọc
Gửi     rảnh → đang tạo B → biết B → đang gửi → biết run → theo dõi → đọc kết quả
Ngoại lệ       chưa rõ 201        chưa rõ 202        mất SSE
               → đối soát chỉ đọc theo khóa hoặc ID đã xác minh
```

- **Server** giữ quyền, hội thoại, tin, run và kết quả. Ứng dụng giữ trạng thái thao tác. Mục lịch sử giữ tuyến an toàn và mã ngẫu nhiên không tự cấp quyền. Mỗi kết quả phải khớp phiên, thao tác và đích trước khi cập nhật. Lượt B hoàn thành lúc đang xem A chỉ cập nhật B. Yêu cầu đọc cũ không được ghi đè màn hình mới.
- **IndexedDB** chỉ là kho khôi phục tối thiểu. 52 sở hữu dữ liệu điều hướng, 29 sở hữu vòng đời khóa. Đề xuất gắn bản mã với lần đăng nhập, máy chủ và mã mục. Giữ bộ lọc, vị trí và liên kết cần thiết, tránh lưu câu hỏi, câu trả lời, token và khóa giải mã. Không đưa ID nghiệp vụ, từ khóa, ngày, số hiệu, khóa đối soát vào URL hoặc history dạng rõ. Không lấy định danh người dùng hay token làm khóa. Refresh cần tiếp tục cùng phạm vi, đăng xuất, đổi mật khẩu, thu hồi, đổi chủ hoặc đổi máy chủ phải vô hiệu hóa cả kết quả về muộn và bản cũ ở các tab. Không hứa xóa được mọi mục lịch sử bằng một lần thay mục hiện tại.
- **Trường hợp lỗi** gồm kho bị chặn, hỏng, hết dung lượng, mất khóa, khóa không khớp, phiên hết hạn hoặc chưa xác minh lại. Hiển thị lỗi phục hồi phù hợp, cho phép vào màn hình sạch, không dùng lại dữ liệu ngoài phiên. 52 dọn dữ liệu client theo chính sách phiên của 29. 44 giữ phạm vi dọn dữ liệu phía server. Không biến IndexedDB thành nguồn đồng bộ Web–Android. 30 quản lý bí mật native.
- **Đồng bộ các yêu cầu mạng giữa tab** cần bảo đảm hai yêu cầu đọc không bị giữ vô hạn bởi POST chậm. Đề nghị kiểm khả năng tách đoạn xác minh, xoay phiên khỏi thời gian chờ nghiệp vụ, chỉ áp kết quả trong đúng đời phiên. Không bỏ kiểm tra chủ hoặc tự retry lệnh tạo khi không biết server đã ghi. Một lượt đang gửi mỗi tab là giới hạn thao tác phía client. 04 vẫn chống trùng nhiều tab, 19 kiểm ghi trên cùng thread.

<a id="doi-soat-04"></a>

### 7.5. Ticket 04 · Hai POST và một GET đối soát đã được duyệt

1. Giữ riêng POST tạo hội thoại và POST gửi câu hỏi. Tạo **hai khóa chống trùng khác nhau**, mỗi khóa có trước khi gửi POST tương ứng. Chấp nhận trường hợp hội thoại đã được tạo mà chưa có câu hỏi đầu tiên.
2. Trong phạm vi chủ sở hữu và thao tác tương ứng, cùng khóa và cùng payload trả lại kết quả đã ghi nhận, không sinh thêm hội thoại, tin nhắn, run hay lượt suy luận. Cùng khóa nhưng khác payload phải báo xung đột. Không dùng khóa của thao tác tạo cho thao tác gửi.
3. Khi mất 201 hoặc 202, GET chỉ đọc tìm lại `conversation_id` hoặc `run_id` đã được server ghi nhận. Xác thực và kiểm chủ trước khi trả kết quả, không tiết lộ giao dịch của tài khoản khác. GET không tạo hội thoại, gửi câu hỏi hay kích hoạt model. Nếu chưa rõ, 52 hiển thị **chưa xác nhận** và cho phép thử đọc lại, không tự POST lại.
4. Không đưa khóa đối soát vào URL, log hay `history.state` dạng rõ. 52 chỉ dùng dữ liệu được phép phục hồi trong phạm vi phiên đã xác minh. 29 quản lý vòng đời khóa mã hóa theo phiên ở §7.6. Khóa chống trùng nhận diện từng yêu cầu. Khóa mã hóa theo phiên bảo vệ dữ liệu lưu trên trình duyệt. Hai loại khóa có mục đích riêng.

**TBD trong thiết kế API của 04.** Codex sẽ đề xuất tên endpoint, schema, cách truyền và thời hạn lưu khóa đối soát, cùng các trạng thái trả về. Các tình huống dưới đây mô tả hành vi cần kiểm, chưa ấn định mã HTTP hoặc hợp đồng mới cho 52.

| Trường hợp | Với 01–02 ở nhóm A | Sau UI First, phép kiểm của 04, 29 và tích hợp |
| --- | --- | --- |
| 201 đến muộn, tab còn sống | Gắn đúng B với thao tác cũ, không đổi A. Nếu biết ID, đọc B kể cả khi danh sách lỗi. | Giữ nguyên khi GET chậm và khi đổi màn hình nhiều lần. Cùng phiên mới được tiếp tục gửi thao tác đã bấm. |
| 201 thất lạc hoàn toàn hoặc F5 trước khi nhận | Không đoán B, không tạo lần hai. Báo chưa xác nhận và cho đọc lại lịch sử. | 04 bổ sung khóa tạo riêng theo chủ. Đối soát chỉ đọc trả về đúng B nếu đã tạo, phân biệt chưa xác định và kết quả chắc chắn. Nếu chưa nhận câu hỏi, báo rõ. |
| Biết B nhưng mất 202 | GET tin B nếu có thể, không gán bừa tin cuối cho thao tác. Cho thử đọc khi lỗi. | 04 dùng khóa tin khác khóa tạo. Đối soát theo đúng chủ và B để lấy run nếu đã nhận. Cùng khóa khác nội dung phải xung đột. |
| Biết run, mất SSE | Theo AC1 của 52, tải lại bản lưu, không tự POST hoặc hủy. | 04 nối bằng Last-Event-ID nếu còn chạy và có bộ đệm. Đã xong đọc bản lưu. Hết đệm, restart, đua hủy phải cho kết quả xác định. 39 kiểm client thứ hai. |
| Đổi người, đăng nhập lại cùng người, đổi máy chủ | Dừng theo dõi, bỏ kết quả muộn, loại mọi dấu vết đọc được. Không gửi bước kế tiếp dưới phiên khác. | 29 kiểm refresh so với login mới và thu hồi. 04 từ chối đối soát khác chủ, 30 đổi endpoint, 47 kiểm đa tab và lộ lọt. |

**Ranh giới với 02.** GET trạng thái run hiện có đòi hỏi biết `run_id`. GET đối soát của 04 cần tìm lại ID khi mất phản hồi. Không suy từ danh sách hội thoại gần nhất, không khôi phục bằng cách chạy lại model.

**Cách kiểm lại sau khi được phép triển khai.** Chạy ca gốc và biến thể E1–E7, cả mặc định và preview khi phù hợp. Bổ sung mất hẳn 201 trước và sau khi server ghi, F5 tại từng bước, danh sách hơn 100, trang 200 tin khuyết cặp, GET A khi POST B đang chờ, nhiều tab và hết phiên. Đối chiếu URL an toàn, nội dung, dòng được chọn, GET đúng ID, số POST tạo và POST tin riêng, số lần chạy model và dữ liệu còn lại sau thoát. Tách refresh xác thực khỏi phép đếm. [user.spec.ts](../../../client/tests/user.spec.ts) dòng 92–95, 138, 205–219, 248–274 và 483 có kiểm tra gắn với trạng thái hoặc URL hiện tại. Khi thay thiết kế, ưu tiên kết quả nhìn thấy và yêu cầu mạng, vẫn kiểm riêng rằng không lưu dữ liệu nhạy cảm. Không lấy tên trường nội bộ làm điều kiện duy nhất.

<a id="phien-29"></a>

### 7.6. Ticket 29 · Phiên đăng nhập và khóa mã hóa đã được duyệt

- **29 quản lý trên Backend.** `login_session_id` đại diện cho một lần đăng nhập, tách khỏi refresh token. Xoay refresh token không tạo lần đăng nhập mới và không đổi phạm vi khóa. Đăng nhập mới tạo phạm vi phiên và khóa riêng, kể cả khi cùng tài khoản. Backend cấp, quản lý và thu hồi quyền nhận khóa.
- **52 quản lý trong trình duyệt.** Khóa giải mã chỉ ở RAM. Không ghi khóa dạng rõ vào IndexedDB, localStorage, sessionStorage hay `history.state`. 52 đọc và ghi dữ liệu đã mã hóa trong phạm vi phiên. Sau F5 phải xác thực phiên thành công trước khi yêu cầu cấp lại khóa. Nếu mất mạng, chưa xác minh được phiên hoặc kho lỗi, báo giới hạn khôi phục và cho phép thử lại. Không bỏ qua kiểm tra bảo mật hay dùng bản rõ thay thế.
- **Đăng xuất và nhiều tab.** Xóa khóa trong RAM, thông báo thay đổi phiên cho các tab và dọn dữ liệu phiên theo chính sách. Không truyền khóa qua BroadcastChannel. Không áp kết quả về muộn của phiên cũ. Mã hóa IndexedDB không thay thế các biện pháp phòng chống XSS.
- **01 giữ cơ chế hiện có.** Chỉ đề xuất điều chỉnh cơ chế xác thực hoặc xoay refresh token nếu 29 chứng minh cần thiết. Tại thời điểm audit, chi tiết kỹ thuật còn TBD. Tác giả sau đó duyệt [D1 và E1](../../../docs/adr/0006-khoi-phuc-phien-web.md). Chỉ bản mã tối thiểu của khóa chống trùng được ghi trước POST. Bản rõ và khóa giải mã chỉ ở RAM.

**Giới hạn UI First.** Màn hình 52 có thể cho xem mẫu đang xác minh, chưa khôi phục được và thử lại. Việc nhận khóa thật qua phiên đã xác thực, thu hồi, kiểm tra nhiều tab và đọc lại dữ liệu mã hóa thuộc lần nghiệm thu tích hợp sau 04 và 29. Không thêm endpoint hoặc cấp khóa tạm để đóng 52.

<a id="dieu-chinh"></a>

## 8. Phân loại điều chỉnh

| Khuyến nghị | Số lượng | Ticket | Ý nghĩa |
| --- | --- | --- | --- |
| KEEP | 17 | 01, 02, 03, 05, 08, 10, 15, 17, 20, 23, 26, 27, 43, 45, 46, 48, 49 | Giữ phạm vi, AC và phụ thuộc. |
| CLARIFY | 30 | 04, 06, 07, 09, 11, 16, 18, 19, 21, 22, 24, 25, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 42, 44, 47, 51, 53, 55 | Làm rõ nơi nối, dữ liệu hoặc cách kiểm. |
| SPLIT | 1 | 52 | Tách trách nhiệm vào các số đã có. |
| MERGE | 1 | 54 | Gộp một phần màn hình, giữ nguyên cả hai số. |
| REORDER | 0 | — | Giữ nguyên mọi phụ thuộc cứng. 18 chỉ làm rõ điều kiện nghiệm thu S1. |
| NEEDS_INFO | 6 | 12, 13, 14, 40, 41, 50 | Giữ chờ đầu vào, không tự chốt hợp đồng. |

**38 ticket có đề xuất hoặc thông tin cần bổ sung.** Một nhãn chính mỗi ticket. Số AC tính từ 1 theo thứ tự ô trong tệp gốc. Đây là AC chịu ảnh hưởng, không phải danh sách thay thế. Giữ cả 246 ô hiện có, kể cả trường hợp phải phân rõ phần kiểm bổ sung ở ticket khác. Số sau “Giữ” trong cột cuối là toàn bộ phụ thuộc trực tiếp hiện tại. Vế sau mô tả nơi phối hợp, không tự thêm cạnh.

### 8.1. Hạ tầng, Builder và câu trả lời

| Ticket | Hiện tại | Vấn đề | Đề xuất | AC | Blocked by và mối nối |
| --- | --- | --- | --- | --- | --- |
| 04 · CLARIFY | Chống trùng tin, nối, hủy run. | Chưa giải quyết mất ID khi tạo hoặc gửi. | Theo §7.5, giữ hai POST có khóa riêng, kiểm xung đột và thêm GET đối soát chỉ đọc có kiểm chủ. Kiểm mất 201, 202, GET lỗi, nhiều tab, đua hủy. | 2–5 và ca mới | Giữ 02. Phối hợp 29 khi kiểm phiên. Không bắt 52 chờ API mới. |
| 06 · CLARIFY | Job kiểm snapshot thử. | Cùng có trạng thái ở 53 và 54. | Một ID job và bộ lý do. 35 nối trạng thái pháp chế và log kỹ thuật theo quyền, 12 đổi đầu vào. | 1–5 | Giữ 01. Cấp cho 07, 12 và sau đó 35. |
| 07 · CLARIFY | GraphPlan, writer và readback. | Có thể để 35 tự suy tiến độ hoặc lặp phát hiện lỗi ở 09. | 07 xuất kết quả dựng và lỗi có nguồn qua registry. 09 kết luận toàn vẹn, 35 chỉ đọc. | 3–5 | Giữ 06. 08 và 09 cùng dùng đầu ra. |
| 09 · CLARIFY | Kiểm, diff và xác nhận. | Dễ nhầm xác minh mục ở 34, phê duyệt ở 35 và kích hoạt ở 10. | 09 giữ Verified → Approved. Ghi riêng ca chưa kiểm, chạy đủ truy vấn khi có 08, 34 đối chiếu lại. | 2–5 | Giữ 07. Không ép chờ 08 ở bước đầu. 34 hội tụ cả hai. |
| 11 · CLARIFY | Trực tiếp, H1, lưu Citation. | Thẻ mẫu 52 chưa phải dữ liệu SSE và bản lưu. | Ràng buộc thẻ thật, phần đã kiểm, ID, thời điểm, phiên bản, nguyên văn và nguồn khi tải lại. 32 mở chi tiết. | 1, 3–5 | Giữ 10. Chuyển dữ liệu cho 22 và 32 qua giao diện chung. |
| 12 · NEEDS_INFO | Nhận bàn giao thật. | Thiếu mẫu, phiên bản, manifest, hash và khai báo quyền. | Chờ B-01 và cách biểu diễn K-19. Chứng minh adapter và lỗi loại bản ghi. Không chốt định dạng. | 1–4 | Giữ 06. Không đợi B-06 hoặc 40. |
| 13 · NEEDS_INFO | Ánh xạ phiên bản, nguồn và tổ chức. | B-08 đã chốt nguồn chuẩn. Thiếu mẫu và quy ước chi tiết theo nhóm B, C-07. | Đối chiếu định danh, đánh số lại, tác động, hash, `org_id` và lịch sử trên nguồn thật. Tách phần chưa có mẫu của luồng 36. | 1–5 | Giữ 08, 12. Không phụ thuộc upload. |
| 14 · NEEDS_INFO | Nghiệm thu luồng thật và tám truy vấn. | Thiếu tập đa dạng được phép. Hai kết quả dễ bị gộp. | Giữ hai kết luận riêng, ghi nguồn, phần chưa kiểm và mốc C-08. Không mở rộng trước 8/8. | 1–5 | Giữ 03, 11, 13. Đầu vào 50. Không đợi P3–P4 hay 41. |
| 16 · CLARIFY | Tìm bổ sung và áp dụng Policy. | PARTIAL và lý do chưa nằm trong hợp đồng 02. | Nối kết quả theo §5.3. Kiểm thiếu căn cứ khác nguồn lỗi qua SSE, lịch sử và mẫu cảnh báo 52. | 3–5 | Giữ 08, 11, 15. 21 dùng kết quả, không tự định nghĩa lại. |
| 18 · CLARIFY | S3 kiểm quy tắc, S1 hỏi qua hai tài khoản. | 02 mới truyền ID. Fixture hồ sơ không chứng minh được luồng từ phiên. | [Phương án B đã duyệt](#nghiem-thu-18). S3 dùng fixture có kiểu. Khi có 29, kiểm S1 qua hai phiên có hồ sơ khác nhau, gồm hỏi thay. | 1–3 và seam. Giữ 4–5. | Giữ 15, 17. 29 chỉ cung cấp đầu vào cho S1. Chưa đạt S1 thì chưa được `done`. |
| 19 · CLARIFY | Làm rõ rồi resume cùng run. | Chưa rõ UI chờ, định danh mỗi đợt, lưu nhiều tin cùng vai trò. | Nối cùng ô chat với yêu cầu đang chờ. Kiểm resume một lần, ID tăng, đổi đích, hết hạn và hủy. | 1–5 | Giữ 04, 18. 39 dùng lại trên hai kênh. 04 giữ lệnh hủy. |
| 21 · CLARIFY | Kiểm toàn bộ Claim và mẫu trả lời. | Dễ lặp 11 hoặc bỏ khuyến cáo khi hiển thị từng vế. | Mở rộng cùng Verifier. Đối chiếu bản đã lưu và thẻ, cảnh báo, xưng hô, F-08. Không phát nháp. | 1–6 | Giữ 16, 18. 26–28 tiêu thụ kết quả. 18 phải đạt S1 trước khi mở 21. |

### 8.2. Hội thoại và tích hợp ứng dụng

| Ticket | Hiện tại | Vấn đề | Đề xuất | AC | Blocked by và mối nối |
| --- | --- | --- | --- | --- | --- |
| 22 · CLARIFY | Lịch sử, tìm, đổi tên và xuất. | 52 chỉ lọc cục bộ. 02 có giới hạn 100 và 200. | Dùng chung Lịch sử và Cài đặt. Thử phân trang qua ranh giới cặp, xuất đủ trang, bản cũ giữ Citation, cảnh báo đúng release. | 1–4 | Giữ 11. 28 cần ID tin bền vững. Không chờ 25 để làm phần đọc. |
| 24 · CLARIFY | Memory tự động và xóa cá nhân. | Dễ làm thêm trang riêng hoặc gộp xóa hội thoại. | Nối thao tác tại Cài đặt 52 vào interface memory. Giữ lọc dữ liệu và kiểm xóa không trở lại khi ghi muộn. | 1–5 | Giữ 19, 21. 25 dùng dấu xóa theo phạm vi, 45 kiểm bản sao. |
| 25 · CLARIFY | Xóa từ hai lối, hủy, dọn checkpoint. | Có thể bỏ sót phần chia sẻ hoặc xóa nhầm memory. | Một lệnh có kiểm chủ cho cả hai lối. Kiểm xóa ngay, kết quả về muộn, xóa lại an toàn và dấu bền vững theo phương án J-03. | 1–4 | Giữ 22, 23, 24. 44 hội tụ với 28. Không chờ 37. |
| 28 · CLARIFY | Nhận phản hồi, tìm lại, danh sách giới hạn. | Hộp thoại mẫu chưa có đủ loại, 37 cũng nói hàng đợi. | 28 sở hữu gửi và bản chiếu đọc. Dùng message_id thật, bốn lựa chọn, xác nhận trước gửi. 37 tiếp nhận phân loại và xử lý trên cùng dữ liệu. | 1–5 | Giữ 20, 21. 44 kiểm với 25. Kiểm mép trang cùng 22. |
| 29 · CLARIFY | Hồ sơ cá nhân, cấp tài khoản và khóa. | Trải trên 51, 52, 54. Chưa có ranh giới khóa qua reload. | Giao identity cấp hồ sơ server. Nối hai form riêng. Theo §7.6, kiểm login_session_id, refresh, đổi người, cấp lại và thu hồi quyền nhận khóa. Chế độ USER giữ quyền API. | 1–4 và ca mới | Giữ 01. Cấp `user_context` cho S1 của 18, không chặn S3. Ghép 04 tại S1. |
| 30 · CLARIFY | Đóng gói APK, địa chỉ, phiên. | Nhầm nghiệm thu với Web hẹp. Vị trí đổi đích chưa rõ. | Dùng UI chung 55. Kiểm cài và mở lại APK, đổi máy chủ, ẩn quản trị, không mang token hoặc dữ liệu phiên cũ. | 1–3 | Giữ 02. 39 thử hai chiều. Không bắt 55 xây native. |
| 31 · CLARIFY | Cấu hình theo nhiệm vụ và thử. | Nhầm thử kết nối với lưu hoặc đo sức khỏe. | Nối form 54, thử không đổi assignment. Kiểm đổi profile chỉ tác động run mới, embedding theo release, tách cloud. | 1–4 | Giữ 03. 47 liên thông đổi release. 42 chỉ đo. |
| 32 · CLARIFY | Tra cứu và mở nguồn. | Dễ dựng hai trang chi tiết hoặc dùng ngày mới cho Citation cũ. | Dùng cùng chi tiết 52 với hai ngữ cảnh. Kiểm mọi vai, năm bộ lọc, nguồn sai hash và ngày đã ghim. | 1–4 | Giữ 17. Không cần 40 để tra từ nguồn đã bàn giao. |
| 33 · CLARIFY | Khai báo và sửa văn bản. | Thiếu trạng thái mẫu cho tác động, bản ghi mới, lý do xóa. Dễ lấn upload. | Gắn vào form 53. Lưu lịch sử, audit, kiểm hash và phân biệt chờ phát hành với bản active. Không quyết schema cuối. | 1–4 | Giữ 01. 34 đọc và 40 nối tệp khi đủ điều kiện. |
| 34 · CLARIFY | Đối chiếu và xác minh từng mục. | Có thể ghi thẳng staging hoặc bị xem là đã duyệt bản dựng. | Dùng dữ liệu qua registry và files trong 53. Kiểm nguồn, chấp nhận hoặc bác từng mục và ghi người xử lý. Trả kết quả cho cùng đề xuất của 36. Kiểm ảnh hưởng ở bản kế. | 1–5 | Giữ 08, 09, 33. Giữ song song với 35. 41 kiểm thật. |
| 35 · CLARIFY | Thao tác Web J6. | Cả 53 và 54 gốc đều nêu danh sách. | 35 nối màn hình 53, phần vận hành 54 và trang Tác vụ với nghiệp vụ 06–10. Kiểm hai dấu, lý do chặn và kết quả sau tải lại. | 1–3 | Giữ 10. Không đợi 40. 41 dùng luồng này. |
| 36 · CLARIFY | Cây theo ngày, đầu mối và đề xuất. | Có thể lặp đề xuất giữa hai vai trò hoặc bỏ sót bước kiểm cây. | [Đã duyệt 36 tích hợp](#co-cau-36). 36 theo dõi một đề xuất từ 54 qua xác minh 34 trên 53, kiểm gợi ý qua 20 và kiểm cây sau kích hoạt hoặc rollback. | 1–3 | Giữ 20. 35 nối J6. 13 đối chiếu thật và 41 kiểm liên thông khi đủ nguồn. |
| 37 · CLARIFY | Tổng quan pháp chế và xử lý phản hồi. | Ticket gốc thiếu nơi nhận lỗi hệ thống và cách đọc lại lịch sử xử lý. | [J5 đã duyệt](#tich-hop-j5). Dùng dữ liệu giới hạn của 28 trong 53. Tiếp nhận phân loại, chuyển tới đầu mối, lưu trạng thái, người xử lý, ghi chú và lịch sử. Kiểm quyền từng thao tác và đọc lại sau F5. | 1–3, bổ sung lịch sử xử lý | Giữ 28. 44 kiểm sau xóa, 47 kiểm quyền. Không đợi 42. |
| 38 · CLARIFY | Đọc audit từ operations. | Dễ lẫn log tác vụ và vết run hoặc giao hết việc ghi cho 38. | Chỉ nối lọc và chi tiết đã che vào 54. Từng lệnh tự ghi. Kiểm thiếu quyền và không có thao tác sửa xóa. | 1–3 | Giữ 29. 47 đối chiếu cả các lệnh hoàn thành sau 38. |
| 39 · CLARIFY | Mở lại cùng trạng thái trên hai kênh. | Dễ lấy trình duyệt mô phỏng hoặc cache làm bằng chứng đồng bộ. | Hai phiên độc lập cùng tài khoản, thêm tài khoản đối chứng. Kiểm cả hai chiều, một run, tiếp tục, hủy, xuất và xóa. | 1–3 | Giữ 25, 28, 29, 30, 32. 04, 19 tới qua phụ thuộc bắc cầu. 50 kiểm nghiệp vụ. |

### 8.3. Dữ liệu thật, vận hành, nghiệm thu và UI

| Ticket | Hiện tại | Vấn đề | Đề xuất | AC | Blocked by và mối nối |
| --- | --- | --- | --- | --- | --- |
| 40 · NEEDS_INFO | Nhận tệp và kết quả bàn giao. | B-06, khai báo quyền, quy tắc tệp và chỗ chọn tệp chưa đủ. | Chờ xác nhận. Nối biểu mẫu 53 vào files và khai báo 33. Kiểm loại, tên, kích thước, đường dẫn, quyền và hash, không tự OCR. | 1–3 | Giữ 33. Tách nhận tệp khỏi 12 và 35. |
| 41 · NEEDS_INFO | J4 sửa đổi thật. | Chưa có đầu ra B-06 và mẫu hai mốc B-12, K-18. | Chờ đủ nguồn. Lần theo từ tệp tới bản dựng, trước và sau kích hoạt, thử sai hash và tra bằng tài khoản khác. | 1–3 | Giữ 13, 32, 34, 35, 40. Độc lập với 50. Kiểm liên thông cơ cấu khi đủ nguồn, không tự thêm mẫu. |
| 42 · CLARIFY | Giám sát trên vết thực tế. | Dễ nhầm log 35, probe 31 và số liệu 54. Mốc C-08 chưa kích hoạt. | Chỉ nối số liệu vận hành đã lọc, phân biệt thiếu với 0. Không tiếp nhận nội dung phản hồi. Kiểm đủ các đường đang có, cảnh báo theo phương án đề xuất, không chốt SLA. | 1–5 | Giữ 26. Chỉ xét thay 26 bằng 04 và 21 khi thỏa C-08. |
| 44 · CLARIFY | Dọn định kỳ và xóa phần chia sẻ. | Dễ tạo lệnh xóa riêng hoặc bỏ nội dung sau khi 37 đã xử lý. | Gọi lệnh 24, 25 và phần của 28. Thử xóa, hết hạn, chạy lại và kiểm API rà soát sau khi đã phân loại. | 1–4 | Giữ 25, 28. Ghép kiểm với 37 khi có. 46 chờ cả 44 và 45. |
| 47 · CLARIFY | Kiểm quyền xuyên module. | Menu ẩn không chứng minh phân quyền. Rủi ro thiếu ca mới từ 52 và sau đổi phiên. | Bổ sung kiểm đổi chủ, đăng nhập lại, ID cũ, dữ liệu cục bộ và kênh. Thử trực tiếp API đọc và xử lý J5 khi đổi ID hoặc bỏ bộ lọc. Giữ kiểm chỉ thị không tin cậy, audit, embedding và dữ liệu cá nhân. | 1–6 | Giữ 05, 31, 34, 35, 36, 37, 38, 39, 42. Không chờ 40. 40 chịu kiểm upload riêng. |
| 50 · NEEDS_INFO | Nghiệm thu nghiệp vụ trên nguồn thật. | Thiếu ca đối chiếu được phép và có khả năng bị thay bằng UI hoặc 14. | Chờ B-03, B-04, B-07–12, C-07, K-18. Dùng ma trận §6.1, ghi giới hạn từng ca và bằng chứng hai kênh. | 1–4 | Giữ 14, 26, 27, 36, 37, 39. Không ràng buộc 40 hay 41. |
| 51 · CLARIFY | Shell đã nghiệm thu. Hai follow-up có từ 51. | UUID cũ còn trong lịch sử và tên hỗ trợ chưa khớp. | 51 nhận định tuyến an toàn và tên nút, kiểm nhiều mục, phiên khác, focus. Không đổi auth và chat. | 4–5 | Giữ 01, 02. 52 nhận hợp đồng khung, 55 dùng lại. |
| 52 · SPLIT | UI USER có luồng thật 01–02 và bản xem trước. | Phản hồi muộn và mất phản hồi bị gộp. Lẫn việc UI, lưu trạng thái, phiên và API. | Đã duyệt §7.3. Mở rộng trạng thái USER theo §6.5. 04 đối soát, 29 quản lý phiên và khóa. Phần lấy đủ cặp và gửi thật vẫn theo phạm vi 22, 28. Chưa chốt thiết kế API. | 1–3, 5–6. Giữ 4 khi hồi quy | Giữ 51. 55 nhận sau kiểm UI. Không thêm 04 hoặc 29 làm tiền đề UI. |
| 53 · CLARIFY | Pháp chế, báo cáo, xác minh và phản hồi. | Thiếu trạng thái mẫu §5 và trùng danh sách 54. | 53 giữ màn hình chung, chạy và duyệt mẫu theo §6.6. Bổ sung chỗ khai báo, lý do, chọn tệp, hàng đợi J5. Dùng lại chỗ xác minh cho đề xuất cơ cấu. Không chạy job. | 1–6 | Giữ 51. Độc lập 54. 35 nối J6, 37 nối J5. |
| 54 · MERGE | Quản trị có cả danh sách Graph Release. | Trùng danh sách 53. Dễ lẫn xác nhận với kích hoạt, log với audit. | Dùng chung danh sách và chi tiết release của 53. Mở hàng đợi 53 với bộ lọc chuyển ADMIN, không thêm số phản hồi riêng. Tạo và theo dõi đề xuất cơ cấu. Giữ phần vận hành, thử cấu hình mẫu, tác vụ, audit và sức khỏe riêng theo §6.7. | 1, 3–7 | Giữ 51. Không chặn bằng 53. 35 kiểm J6, 37 kiểm lối vào J5. |
| 55 · CLARIFY | Mobile bằng UI dùng chung. | Web hẹp không tương đương kênh APK. Có thể kế thừa lỗi 52. | Dùng lại mọi trạng thái USER cần thiết theo §6.8, kiểm kênh, bàn phím, vị trí đọc, không POST lặp. Nếu cần, dành vị trí cấu hình mẫu cho 30. | 1–6 | Giữ 51, 52. 30 và 39 nhận kiểm thật sau UI. |

**Giới hạn của nhãn.** Với 04 và 29, CLARIFY xác định chủ trách nhiệm. Phân công đối soát cho 04 và vòng đời khóa cho 29 đã được duyệt. Chi tiết kỹ thuật còn TBD. Chờ duyệt bản đồ trước khi sửa tiêu chí. MERGE đã được duyệt cho phần màn hình Graph Release dùng chung. Không xóa số 54, bỏ story hay gộp quyền. NEEDS_INFO ở đây là nhãn rà soát, còn `needs-info` trong tệp là trạng thái hiện có.

<a id="phu-thuoc"></a>

## 9. Sơ đồ phụ thuộc đề xuất

### 9.1. Giữ UI First và 102 phụ thuộc cứng

Mũi tên đi từ ticket phải hoàn tất tới ticket được mở. Dấu `+` nối các tiền đề cùng bắt buộc. Sơ đồ rút gọn các nhánh hội tụ. Bảng bên dưới liệt kê đủ `Blocked by` của 55 ticket. [Điều kiện nghiệm thu S1 của 18](#nghiem-thu-18) được ghi riêng.

```text
01 → 02      01 + 02 → 51 → 52     51 + 52 → 55
                       51 → 53     51 → 54
                 Hoàn tất 51–55 mới mở phần còn lại

06 → 07 → 09 → 10 → 11 → 17 → 18 ← 15
     07 → 08       10 → 35     17 → 32
06 → 12      08 + 12 → 13      03 + 11 + 13 → 14
33 → 40      08 + 09 + 33 → 34
             13 + 32 + 34 + 35 + 40 → 41

08 + 11 + 15 → 16      04 + 18 → 19      16 + 18 → 20, 21
19 + 21 → 23, 24       19 + 20 + 21 → 26, 27
11 → 22                20 + 21 → 28 → 37       20 → 36
22 + 23 + 24 → 25      25 + 28 + 29 + 30 + 32 → 39

22 + 24 → 45     25 + 28 → 44     44 + 45 → 46
03 → 31          29 → 38          04 → 49
26 → 42 → 43     03 + 42 → 48
05 + 31 + 34 + 35 + 36 + 37 + 38 + 39 + 42 → 47
14 + 26 + 27 + 36 + 37 + 39 → 50
```

| Ticket | Chờ | Ticket | Chờ | Ticket | Chờ |
| --- | --- | --- | --- | --- | --- |
| 01 | — | 20 | 16, 18 | 39 | 25, 28, 29, 30, 32 |
| 02 | 01 | 21 | 16, 18 | 40 | 33 |
| 03 | 02 | 22 | 11 | 41 | 13, 32, 34, 35, 40 |
| 04 | 02 | 23 | 19, 21 | 42 | 26 |
| 05 | 02 | 24 | 19, 21 | 43 | 42 |
| 06 | 01 | 25 | 22, 23, 24 | 44 | 25, 28 |
| 07 | 06 | 26 | 19, 20, 21 | 45 | 22, 24 |
| 08 | 07 | 27 | 19, 20, 21 | 46 | 44, 45 |
| 09 | 07 | 28 | 20, 21 | 47 | 05, 31, 34, 35, 36, 37, 38, 39, 42 |
| 10 | 02, 09 | 29 | 01 | 48 | 03, 42 |
| 11 | 10 | 30 | 02 | 49 | 04 |
| 12 | 06 | 31 | 03 | 50 | 14, 26, 27, 36, 37, 39 |
| 13 | 08, 12 | 32 | 17 | 51 | 01, 02 |
| 14 | 03, 11, 13 | 33 | 01 | 52 | 51 |
| 15 | — | 34 | 08, 09, 33 | 53 | 51 |
| 16 | 08, 11, 15 | 35 | 10 | 54 | 51 |
| 17 | 08, 11 | 36 | 20 | 55 | 51, 52 |
| 18 | 15, 17 | 37 | 28 | — | — |
| 19 | 04, 18 | 38 | 29 | — | — |

**Kết quả tính lại.** Giữ 55 đỉnh và 102 cạnh trực tiếp, không có chu trình. Sau 01–02 và mốc hoàn tất UI First, 03–50 có độ sâu lý thuyết 12 đợt. Mốc UI First, thời điểm bàn giao dữ liệu và điều kiện nghiệm thu không làm tăng số cạnh trong DAG.

<a id="nghiem-thu-18"></a>

### 9.2. Ticket 18 · Phương án B đã duyệt

**Điều kiện bắt đầu.** Giữ `Blocked by: 15, 17` của [18](../issues/18-doi-tuong-va-xung-dot.md). Sau UI First, khi 15 và 17 đã `done`, 18 được triển khai ngay cả khi [29](../issues/29-cap-va-quan-ly-tai-khoan.md) còn đang làm. Không thêm cạnh 29 → 18 vào DAG.

**S3 · Kiểm quy tắc độc lập.** 18 dùng fixture hồ sơ có kiểu dữ liệu rõ ràng, thay đổi đối tượng, đơn vị, chức danh, mốc xét và thẩm quyền trong cùng tình huống. Kết quả S3 chỉ chứng minh cách xử lý đầu vào. Không dùng fixture hồ sơ làm bằng chứng tích hợp phiên.

**S1 · Kiểm tích hợp bắt buộc.** 29 chịu trách nhiệm tạo `user_context` đáng tin cậy từ phiên đăng nhập trên Backend, gồm định danh, đơn vị và chức danh. 18 chỉ được nghiệm thu S1 khi đã nhận ngữ cảnh qua đường này. Khi 29 hoàn thành và 18 sẵn sàng, 18 phải kiểm qua REST/SSE bằng hai tài khoản đăng nhập riêng có hồ sơ khác nhau, kể cả khi đã thử trên bản tạm.

1. Hỏi cùng tình huống bằng cả hai tài khoản. Kiểm đúng hồ sơ của từng phiên, không lẫn dữ liệu. Nếu hồ sơ ảnh hưởng kết luận, câu trả lời phải nêu giả định.
2. Hỏi thay đồng nghiệp thuộc nhóm khác với nhóm gợi ý từ hồ sơ. Đối tượng nêu rõ trong câu hỏi được ưu tiên. Vai trò phần mềm không quyết định `Subject`. Hồ sơ và memory không phải căn cứ pháp lý. Giữ quyền tra cứu mọi văn bản đã phát hành theo ADR-0002.
3. Giữ release fixture và adapter mô hình giả gợi ý sai quy định theo [seam của 18](../issues/18-doi-tuong-va-xung-dot.md). Phần phải chạy thật ở S1 là xác thực, lấy hồ sơ từ phiên và truyền sang AI. Không tiêm hồ sơ từ client hoặc thay bước này bằng fixture. 50 vẫn nghiệm thu nghiệp vụ trên nguồn thật.

**Điều kiện hoàn tất.** Ghi riêng bằng chứng S3 và S1 trong Comments khi triển khai. Khi S3 đạt nhưng chưa thể chạy S1 vì thiếu hồ sơ từ 29, ghi “S1 chưa kiểm”. Nếu S1 chưa kiểm hoặc chưa đạt, không chuyển 18 sang `done`. 19, 20 và 21 vẫn chờ 18 theo phụ thuộc hiện có. Quyết định này chưa xác nhận kết quả kiểm thử nào.

**Căn cứ hiện tại.** [CODEBASE_DESIGN dòng 130](../../../docs/CODEBASE_DESIGN.md) và [API_DESIGN dòng 167](../../../docs/API_DESIGN.md) quy định Backend tạo ngữ cảnh từ phiên. [ai/public.py dòng 14–15](../../../src/ctu_assistant/ai/public.py) và [conversations.py dòng 394](../../../src/ctu_assistant/backend/conversations.py) hiện chỉ truyền `user_id`. [29 dòng 15, 21–23](../issues/29-cap-va-quan-ly-tai-khoan.md) sở hữu phần hồ sơ còn thiếu.

### 9.3. Quan hệ nên giữ và các lần kiểm chung

- **51 → 52, 53, 54 và 51 + 52 → 55** giữ nguyên. 53 và 54 thực hiện song song theo [phân công Graph Release](#graph-release-web). 35 giữ tiền đề duy nhất là 10. Không đặt 04 hay 29 trước 52 vì sẽ có vòng với quy tắc UI First.
- **04 và 29** đều có thể bắt đầu sau UI. Chốt hợp đồng trước khi ghép. 04 chịu bằng chứng đối soát giao dịch và 29 chịu bằng chứng khóa phiên. Nghiệm thu tích hợp lại với 52 sau khi 04 và 29 hoàn thành. 47 kiểm chéo quyền. Không tạo cặp chặn nhau.
- **08 và 09** cùng chờ 07. Theo AC2 của 09, phải công khai ca chưa kiểm nếu chưa đủ truy vấn. 34 chờ cả hai và đối chiếu đủ tám trên thử, 14 đối chiếu trên thật. 10 chỉ cần 02 và 09. Không buộc 11 chờ 03 vì dùng port giả ở S1. 14 mới cần cả hai.
- **18 → 19, 20, 21** giữ chiều hiện tại. 18 trả trạng thái và lý do xung đột, 19 xử lý hỏi làm rõ, 20 bổ sung liên hệ. 21 dùng khuyến cáo hệ thống. 26–28 kiểm chung sau đó. Không ép 18 đợi 20. 36 dùng 20 để chứng minh ưu tiên căn cứ, không buộc 20 đợi màn hình quản trị. [Phối hợp giữa 36 và 34](#co-cau-36) không thêm phụ thuộc cứng.
- **25 và 28 → 44** giữ hai nhánh xóa và chia sẻ độc lập, 44 phải kiểm hàng đợi sau xóa. Khi 37 đã lưu xử lý, kiểm lại cả trạng thái đó. 45 kiểm riêng giữ nguồn, 46 hội tụ 44 và 45. Không thêm 37 → 44 hoặc 44 → 45 chỉ vì cùng dùng dữ liệu.
- **39** đã nhận 04 và 19 qua 25. **42** đo đường lookup trong runtime của 11, không cần chờ màn hình 32. **47** kiểm toàn hệ thống qua các nhánh hội tụ, 40 giữ kiểm upload riêng. Không suy rằng 47 đã bao gồm phép kiểm tệp thật, phục hồi hoặc mọi hành trình nghiệp vụ.
- **12–14 và 50** có thể dùng bản bàn giao trực tiếp. **40–41** cần B-06. Không xếp 40 trước 12 hoặc thêm 41 → 50. 50 không thay nghiệm thu J4. Kết luận sẵn sàng toàn dự án phải đối chiếu cả các nhánh kết thúc độc lập **41, 43, 46, 47, 48, 49, 50**.

<a id="lo-trinh"></a>

## 10. Lộ trình triển khai sau UI First

**Trước khi mở nhóm B.** Giữ 01 và 02 làm nền. Xử lý phần còn lại của 51 và 52 theo ranh giới đã duyệt, kiểm lại các biến thể §7. Làm 53 và 54 song song. 55 nhận phần UI của 52 đã đủ bằng chứng, không phải chờ hai khu vực Web. Chỉ tiếp tục 03–50 khi 51–55 hoàn tất theo quy tắc tracker. Không đưa model, dữ liệu thật, nghiệp vụ, API mới hoặc thay đổi DB vào nhóm A.

**Sau UI.** Mỗi hàng ghi thời điểm sớm nhất nếu một ticket tốn một đơn vị và đủ đầu vào. Với ticket không còn tiền đề, đợt là 1. Các ticket còn lại lấy đợt lớn nhất của các tiền đề cộng một. Không chờ cả hàng. Bảng có đủ 48 ticket 03–50, gồm 42 không cần dataset thật và 6 cần đầu vào thật. Không cần dataset vẫn có thể cần model local, APK, quyền thử và môi trường riêng.

| Đợt sớm nhất | Không đòi dataset thật | Cần đầu vào thật | Kết quả cần ưu tiên |
| --- | --- | --- | --- |
| 1 | 03, 04, 05, 06, 15, 29, 30, 33 | — | Ưu tiên 03 gọi model nhỏ và 06 nhận job. Song song 04 vòng đời run, 05 CI, 15 policy, 29 hồ sơ, 30 APK, 33 khai báo. |
| 2 | 07, 31, 38, 49 | 12, 40 | Dựng staging. Nếu có bàn giao thì nhận riêng ở 12. Mở nhánh upload 40 chỉ khi đủ B-06. |
| 3 | 08, 09 | — | Dùng chung 07 cho quan hệ và kiểm release. Báo cáo ghi đúng truy vấn chưa kiểm. |
| 4 | 10, 34 | 13 | Đổi đích an toàn, xác minh mục trên thử. 13 đối chiếu bản thật khi có quy ước. |
| 5 | 11, 35 | — | Có Citation đầu tiên trên fixture. Ghép lệnh vận hành vào hai khu vực Web. |
| 6 | 16, 17, 22 | 14 | Ưu tiên P1–P2 thật và báo riêng kết quả schema. Có thể tiếp tục tìm, hiệu lực và lịch sử trên thử nếu thiếu bàn giao. |
| 7 | 18, 32 | — | 18 bắt đầu S3 sau 15, 17. Kiểm S1 với 29 theo [§9.2](#nghiem-thu-18). 32 nối tra cứu theo ngày và nguồn độc lập với S1 của 18. |
| 8 | 19, 20, 21 | 41 | 19–21 chỉ bắt đầu khi 18 đã `done` và đủ các tiền đề còn lại. 41 kiểm J4 thật độc lập. |
| 9 | 23, 24, 26, 27, 28, 36 | — | Phân biệt STM và LTM, xử lý nhiều vế, thủ tục, phản hồi và đầu mối. |
| 10 | 25, 37, 42, 45 | — | Xóa đúng phạm vi, xử lý hàng đợi, giám sát và thử bản sao. |
| 11 | 39, 43, 44, 48 | — | Đồng bộ, gọi độc lập, dọn và thử tải. Tách số đo local khỏi adapter giả. |
| 12 | 46, 47 | 50 | Khôi phục cô lập, kiểm chéo quyền và nghiệm thu CTU hai kênh. Tổng kết riêng từng nhánh. |

**Đường găng theo số bước.** Từ 06 → 07 → 09 → 10 → 11 → 17 → 18, các nhánh 19 và 21 hội tụ ở 23 và 24. Đợi thêm 22 để tới 25. Ba đuôi cùng độ sâu là 25 → 44 → 46, 25 → 39 → 47, 25 → 39 → 50. Nếu 29 chậm cung cấp hồ sơ, 18 vẫn làm được S3 nhưng việc hoàn tất 18 và mở 19–21 có thể trễ. Bàn giao nguồn thật cũng có thể làm đổi đường găng. Ưu tiên tháo đầu vào thật cho 12–14 mà không chờ 40.

**Điều kiện giữ phạm vi.** Theo [FUNCTIONAL_DESIGN §4.3](../../../docs/FUNCTIONAL_DESIGN.md#43-điều-kiện-giữ-phạm-vi-must-have), khoảng **15/01/2027** đối chiếu kết quả P1–P2 thật của 14. Chỉ nếu chưa có luồng thật mới áp dụng thứ tự C-08 hạ dần xuống Should, từ FR-QA-12 tới xử lý riêng FR-QA-07, điều kiện FR-QA-06, rồi UI phụ cho hàng đợi, audit và giám sát. Chỉ khi FR-QA-12 đã hạ mới xét thay tiền đề 26 của 42 bằng 04 và 21. Khi đó cần đối chiếu lại cả 47, 48 và 50, giữ phép kiểm phù hợp, không âm thầm bỏ story. Hiện giữ nguyên Must tối thiểu, bảo mật, căn cứ, kiểm chứng, audit và quy tắc dữ liệu. Chưa chọn biến thể EXPERIMENTAL, SLA, mốc benchmark hay mở rộng ngoài P1–P6.

<a id="duyet"></a>

## 11. Các quyết định đã duyệt và phần còn chờ

**Đã duyệt trong quá trình rà soát**

1. [Tách Ticket 52](#tach-52). Giữ UI First, không bắt 52 chờ 04 hoặc 29. Nghiệm thu tích hợp lại khi cả hai hoàn thành.
2. [Ticket 04](#doi-soat-04). Hai POST độc lập có khóa chống trùng riêng và một GET đối soát chỉ đọc, kiểm chủ. Hợp đồng chi tiết để thiết kế 04 đề xuất.
3. [Ticket 29](#phien-29). Khóa mã hóa theo từng lần đăng nhập, 52 giữ khóa trong RAM và chỉ nhận lại sau xác thực. Giữ 01 như hiện tại trừ khi 29 chứng minh cần điều chỉnh.
4. [UI First mở rộng](#ui-mo-rong). Đã duyệt 28 nhóm giao diện 51–55 và [nghiệm thu hai mức](#ui-nghiem-thu). 50 vẫn kiểm nghiệp vụ trên nguồn thật, Local LLM, Web và Android.
5. [Graph Release trên Web](#graph-release-web). 53 sở hữu màn hình chung, 54 phụ trách vận hành ADMIN, 35 tích hợp toàn bộ J6. Giữ nguyên nghiệp vụ 06–10 và phụ thuộc hiện tại của 53, 54, 35.
6. [Nghiệm thu Ticket 18](#nghiem-thu-18). Đã chọn B. Giữ `Blocked by: 15, 17`. S3 dùng fixture có kiểu. S1 cần `user_context` từ 29 và hai tài khoản có hồ sơ khác nhau, gồm cả hỏi thay. Chưa đạt S1 thì chưa được `done`.
7. [Hàng đợi phản hồi J5](#tich-hop-j5). Đã chọn A. 53 sở hữu giao diện chung, 54 mở bộ lọc chuyển ADMIN. 28 giới hạn dữ liệu chia sẻ, 37 xử lý và tích hợp, 42 giám sát kỹ thuật, 47 kiểm quyền.
8. [Cơ cấu tổ chức](#co-cau-36). Đã chọn A. 36 điều phối từ đề xuất đến cây đơn vị, 54 tạo và theo dõi, 53 tiếp nhận và xem xét, 34 xác minh, 13 đối chiếu ánh xạ thật, 35 nối Web và 41 kiểm thật khi đủ dữ liệu.

<a id="tich-hop-j5"></a>

### Hàng đợi phản hồi J5 · Phương án A đã duyệt

**Một hàng đợi trên Web.** [53](../issues/53-ui-legal-officer.md) sở hữu danh sách, bộ lọc, chi tiết, phân loại và trạng thái xử lý cho LEGAL_OFFICER và ADMIN theo quyền. [54](../issues/54-ui-admin.md) chỉ cung cấp lối vào cho ADMIN. Mở từ 54 thì mặc định lọc các mục đã chuyển đến ADMIN. Giữ số chờ trên tổng quan pháp chế của 53. Không xây hàng đợi thứ hai. Chưa thêm số liệu phản hồi riêng trên dashboard ADMIN. Có thể xem xét lại khi có nhu cầu thực tế.

- **28 · Tiếp nhận và giới hạn dữ liệu.** [28](../issues/28-phan-hoi-va-tim-lai-can-cu.md) nối hộp thoại của 52 với API, kiểm chủ sở hữu, lưu đúng lượt người dùng chọn và tìm lại căn cứ khi báo sai. Theo [C-05 và G-04](../../../docs/FUNCTIONAL_DESIGN.md), người xử lý chỉ được xem câu hỏi gốc, câu hỏi viết lại, câu trả lời, căn cứ, `release_id` và ghi chú của lượt đã chia sẻ. Không sao chép lượt khác, toàn hội thoại, memory hay checkpoint vào hàng đợi.
- **37 · Nghiệp vụ và tích hợp.** [37](../issues/37-phan-loai-phan-hoi.md) dùng dữ liệu giới hạn của 28, tiếp nhận kết quả phân loại và chuyển phản hồi đến đúng đầu mối. Giữ bốn nhóm gồm lỗi dữ liệu, lỗi truy xuất, lỗi diễn giải và ngoài phạm vi. Chuyển ADMIN là hướng xử lý lỗi hệ thống. Lỗi dữ liệu đi theo quy trình 33–34 cho bản sau. 37 quản lý trạng thái, người xử lý, ghi chú và lịch sử xử lý. Sau F5 phải đọc lại đúng các thông tin này, kết quả phân loại và nơi nhận. Đối chiếu số chờ trên 53 với danh sách được phép xem.
- **42 · Giám sát kỹ thuật.** [42](../issues/42-giam-sat-tu-vet-run.md) chỉ nhận số liệu vận hành đã lọc. Không tiếp nhận nội dung phản hồi. Không đưa nội dung vào log, vết run hoặc hệ thống ngoài.
- **47 · Kiểm quyền và cách ly dữ liệu.** Backend của 28 và 37 phải kiểm quyền theo phiên, vai trò, mục được yêu cầu và thao tác đọc hoặc ghi. Bộ lọc mặc định chỉ chọn cách hiển thị. USER không được đọc hoặc sửa hàng đợi. LEGAL_OFFICER và ADMIN chỉ truy cập phần được phép. Quyền xử lý và lịch sử xử lý không mở quyền đọc lịch sử hội thoại. [47](../issues/47-kiem-tra-quyen-va-an-toan.md) kiểm cả API trực tiếp khi đổi ID, đổi tài khoản hoặc bỏ bộ lọc.

**Ca kiểm đề xuất.** [AI_PIPELINE dòng 112](../../../docs/AI_PIPELINE.md) cho phép dùng ngữ cảnh cũ để viết lại câu hỏi. Kiểm bản xem trước của 28 khớp dữ liệu đọc qua 37, kể cả câu viết lại. Dùng dấu nhận biết giả ở lượt khác và memory để kiểm rò rỉ. 25, 44 và 46 kiểm nội dung đã xóa không còn đọc được qua hàng đợi, ghi chú, lịch sử xử lý hoặc bản khôi phục theo [MEMORY §9–10](../../../docs/MEMORY.md).

**Phạm vi duyệt.** Giữ UI First với fixture cô lập cho 52–54 và giữ nguyên `Blocked by`, gồm 37 chờ 28 và 42 chờ 26. Chưa nghiệm thu tích hợp, chưa chốt thêm schema, API hay quy tắc phân quyền mới.

### Các bước duyệt tiếp theo

| Khi nào cần chốt | Đề nghị | Đánh đổi và phương án còn lại |
| --- | --- | --- |
| Lần duyệt này · [47 ticket 03–49](#owner) | Duyệt bốn cột chủ trách nhiệm và điều kiện dữ liệu từng dòng. Giữ một chủ cho từng thao tác, nghiệm thu tại ticket thực hiện và kiểm lại tại các mốc liên thông. | Giữ nguyên `Blocked by`. 42 ticket có thể dùng dữ liệu thử, 5 ticket chờ nguồn thật. Phê duyệt phân công không đồng nghĩa có bằng chứng đạt. |
| Khi đủ bàn giao · 12–14, 40–41, 50 | Xác định đầu vào được phép, quy ước còn mở và cách đưa đề xuất có nguồn vào snapshot thật. Tách đường trực tiếp và đường upload B-06. | Giữ chủ đã duyệt cho cơ cấu. Không mở lại nguồn chuẩn B-08, không tự chốt định dạng, ID hoặc biên hiệu lực. Thiếu mẫu ghi chưa kiểm. 50 nghiệm thu riêng. |

**Giới hạn thay đổi.** Lần này chỉ cập nhật đề xuất trong báo cáo này. Sau khi tác giả duyệt toàn bộ bản đồ trách nhiệm mới cập nhật tracker một lần. Giữ nguyên nguồn, test, dataset, 55 ticket, Status, README tracker và các ADR. Không xóa story, giảm yêu cầu bảo mật hoặc dùng kết quả fixture thay nghiệm thu nghiệp vụ thật.
