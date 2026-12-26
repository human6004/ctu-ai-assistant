# CTU AI Assistant · Thứ tự triển khai MVP P1–P6

**14/12/2026 · 55 ticket · 119 user story · 246 tiêu chí gốc · 102 cạnh cứng.** Bản đồ đã được tác giả duyệt theo [báo cáo ownership](reviews/ticket-ownership-audit.md#owner). Báo cáo giữ nguyên mốc rà soát trước phê duyệt. Dùng Status trong từng ticket để điều hành. Xem [kiểm kê file và bằng chứng](reviews/repository-file-audit.md).

[UI First](#ui-only) · [Backend và tích hợp](#integration) · [Nghiệm thu](#acceptance) · [Ownership Map](#ownership-map) · [DAG và lộ trình](#dag) · [Dữ liệu](#dataset-gates) · [01–50](#functional) · [Yêu cầu](#đối-chiếu-yêu-cầu)

| Trạng thái tại lần đồng bộ | Số lượng | Phạm vi |
|---|---:|---|
| done | 22 | 01, 02, [04](issues/04-noi-lai-va-huy.md#comments), [05](issues/05-ci-luot-hoi.md#comments), [06](issues/06-kiem-tra-snapshot-thu.md#comments), [07](issues/07-dung-dieu-khoan-tren-staging.md#comments), [08](issues/08-doi-chieu-quan-he-phap-ly.md#comments), [09](issues/09-xac-minh-va-phe-duyet-release.md#comments), [10](issues/10-kich-hoat-va-rollback-release.md#comments), [11](issues/11-tra-truc-tiep-co-trich-dan.md#comments), [15](issues/15-quyet-dinh-khi-thieu-can-cu.md#comments), [16](issues/16-tim-bo-sung-bon-kenh.md#comments), [17](issues/17-hieu-luc-va-chuyen-tiep.md#comments), [18](issues/18-doi-tuong-va-xung-dot.md#comments), [29](issues/29-cap-va-quan-ly-tai-khoan.md#comments), [30](issues/30-hoi-dap-tren-apk.md#comments), [38](issues/38-tra-cuu-audit.md#comments) và phạm vi UI của 51–55. |
| ready-for-agent | 27 | 03–50 trừ 04, 05, 06, 07, 08, 09, 10, 11, 15, 16, 17, 18, 29, 30, 38 và sáu ticket thiếu đầu vào. Kiểm điều kiện theo DAG. |
| needs-info | 6 | 12, 13, 14, 40, 41, 50 còn chờ đầu vào thật. |
| needs-triage, ready-for-human, wontfix, in-progress | 0 | Không có ticket ở bốn trạng thái này. |

01–50 giữ 216 tiêu chí và 95 cạnh. 51–55 giữ 30 tiêu chí và 7 cạnh. Các nhóm UI, ranh giới tích hợp và điều kiện nghiệm thu diễn giải phạm vi đã duyệt. Không thêm hay đánh số lại ô nghiệm thu.

## Thứ tự ưu tiên

1. [01 · Đăng nhập Web](issues/01-dang-nhap-web.md) và [02 · Hỏi đáp Web](issues/02-hoi-dap-dau-tien.md) **đã hoàn thành trên `master`**. Tái sử dụng phiên, hồ sơ, chat REST/SSE và lịch sử đã có.
2. **UI First đạt Gate trên bản đã review.** 51–55 đã merge vào `master` đến `876135c`. [Bản tổng nghiệm thu](reviews/ui-first-final-acceptance.md) đã vào `master` qua PR #9 tại `aedc71e`, chính thức đóng UI First và chuyển sang Backend.
3. **Chỉ mở Backend và tiếp tục 03–50 khi hoàn tất UI First.** Từng ticket 51–55 phải đạt [UI Acceptance](#acceptance) cho toàn bộ phạm vi đã duyệt và có đủ bằng chứng trong `Comments`. Mọi lỗi P2 chặn UI Acceptance phải được xử lý và kiểm lại hoặc có quyết định ngoại lệ do tác giả phê duyệt, ghi rõ trong ticket. Giữ nguyên `Blocked by` và điều kiện dữ liệu của từng ticket chức năng.

**Status `done`** ghi nhận phạm vi đã nghiệm thu. UI Acceptance trên bản nghiệm thu đạt **30/30 tiêu chí, 28/28 nhóm**. Đã kiểm lại [51](issues/51-khung-ung-dung-va-dieu-huong.md#follow-up-51) sau sửa UUID và tên nút hồ sơ, cùng [điều hướng 52](issues/52-ui-user.md#final-52) và các luồng 53–55. [Mất phản hồi refresh khi F5](issues/01-dang-nhap-web.md#refresh-f5) đã được tác giả chấp nhận là giới hạn trải nghiệm, 29 đã đánh giá và giữ yêu cầu đăng nhập lại nếu không xác minh được cookie. Đối soát lượt hỏi và khóa phiên vẫn thuộc 04 và 29. [Bằng chứng APK của 30](evidence/30/README.md) tách riêng với Web. Đồng bộ hai chiều thuộc 39. Xem [chạy Web](../../README.md#chạy-web-trên-windows) và [xem trước Mobile](../../README.md#xem-trước-web-và-mobile).

**Functional Acceptance** được kiểm riêng tại ticket chức năng tương ứng và có thể ở mức `DEFERRED` cho đến khi Backend hoàn thành. UI Acceptance không thay thế nghiệm thu chức năng.

### Sơ đồ phụ thuộc UI First

Nét liền biểu diễn `Blocked by`. Nét đứt đánh dấu thời điểm tiếp tục nhóm chức năng khi cả ba nhánh UI đã hoàn tất.

```mermaid
flowchart LR
    A["01 · Đăng nhập"] --> B["02 · Hỏi đáp"]
    A --> C["51 · Khung chung"]
    B --> C
    C --> D["52 · USER"]
    C --> E["53 · LEGAL_OFFICER"]
    C --> F["54 · ADMIN"]
    C --> G["55 · Mobile"]
    D --> G
    E -.-> H["03–50 · Chức năng"]
    F -.-> H
    G -.-> H
```

## UI-only

**28 nhóm UI First.** Chọn ticket để xem tình huống, tương tác và nơi nối chức năng theo [§6.3–6.9](reviews/ticket-ownership-audit.md#ui-mo-rong).

| Ticket | Chờ | Nhóm | Giao diện phụ trách | Đối chiếu chức năng |
|---|---|---:|---|---|
| [51 · Khung ứng dụng và điều hướng](issues/51-khung-ung-dung-va-dieu-huong.md) | 01, 02 | 3 | Khung và thành phần dùng chung. Menu, tuyến và chế độ ADMIN. Điều hướng và khả năng tiếp cận. | 01, 02, 29, 30, 39, 47 |
| [52 · Giao diện USER](issues/52-ui-user.md) | 51 | 8 | Chat, chọn hội thoại và điều hướng. Tiến trình và hỏi làm rõ · J1. Kết quả và các vế · J2. Áp dụng, liên hệ và khuyến cáo. Quy trình, hồ sơ và biểu mẫu. Tra cứu và chi tiết căn cứ · J3. Lịch sử, hồ sơ và Cài đặt. Feedback · J5. | 01, 02, 03, 04, 11, 14, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 32, 36, 39, 41, 47, 50 |
| [53 · Giao diện LEGAL_OFFICER](issues/53-ui-legal-officer.md) | 51 | 6 | Tổng quan pháp chế. Quản lý văn bản và tiếp nhận · J4. Phiên bản, hiệu lực và quan hệ. Đối chiếu và xác minh. Graph Release · J6. Phản hồi · J5. | 06, 07, 08, 09, 10, 12, 13, 28, 33, 34, 35, 36, 37, 40, 41, 47, 50 |
| [54 · Giao diện ADMIN](issues/54-ui-admin.md) | 51 | 6 | Tổng quan quản trị và tài khoản. Đơn vị và đầu mối. Cấu hình model. Vận hành Graph Release · J6. Tác vụ và giám sát cơ bản. Audit Log. | 03, 06, 07, 09, 10, 29, 31, 35, 36, 37, 38, 41, 42, 47 |
| [55 · Giao diện Mobile](issues/55-ui-mobile.md) | 51, 52 | 5 | Kênh và điều hướng. Ô nhập, bàn phím và vùng đọc. Đọc và tra cứu. Lịch sử, hồ sơ, memory và Feedback. Địa chỉ Backend nếu dùng biểu mẫu. | 01, 02, 04, 11, 19, 22, 24, 25, 28, 29, 30, 32, 39, 47, 50 |

### Quy ước chung cho 51–55

- Dùng React + TypeScript và component sẵn có trong [client](../../client/src/). Giữ [logo CTU](../../client/public/ctu.png), Be Vietnam Pro và bảng màu xanh dương, trắng, cyan, vàng trong [tokens.css](../../client/src/app/tokens.css). Ưu tiên bố cục đơn giản, đồng nhất, dễ bảo trì. Chỉ thêm dependency khi thực sự cần.
- Giữ các API đã có của 01–02. Màn hình chưa có API dùng fixture riêng ở client trong môi trường phát triển hoặc kiểm thử, ghi rõ **Dữ liệu mẫu**. Tách khỏi dữ liệu người dùng và bản chạy thật. Cho phép lọc, điều hướng, nhập thử và hủy. Ẩn hoặc vô hiệu hóa thao tác chưa nối Backend, giải thích lý do và không báo thành công giả.
- Không xây Backend, sửa phân quyền phía server, tích hợp LLM local, gọi Cloud API, kết nối Neo4j hay đọc, sửa, chuẩn hóa dataset. Không chốt hợp đồng dữ liệu hoặc thay đổi kiến trúc. Tuân theo [ma trận quyền](../../docs/FUNCTIONAL_DESIGN.md#2-phân-quyền). Chế độ USER của ADMIN chỉ đổi giao diện.
- Theo [quy ước dự án](../../AGENTS.md), khi triển khai phải kiểm trên trình duyệt và ghi bằng chứng vào `## Comments`. Nêu thao tác, kích thước và kết quả, tách kiểm tra fixture khỏi hồi quy 01–02. **Hoàn thành UI không thay thế bất kỳ tiêu chí nghiệm thu nào của ticket chức năng.** Các seam của [spec](spec.md#testing-decisions) giữ nguyên. APK và kho token native thuộc [30](issues/30-hoi-dap-tren-apk.md).

- Mô phỏng tải, trống, chờ, thành công mẫu, một phần, lỗi, không khả dụng và xung đột khi phù hợp. Cho chọn tình huống, nhập, lọc, quay lại, hủy và đặt lại. Giữ nhãn mẫu cả ở chi tiết và hộp thoại. Không ghi bền vững, đọc tệp người dùng hoặc chạy Builder, embedding, model thật cho mẫu. Bản production mặc định không chứa fixture hay lối bật. Chỉ hồi quy thật trên 01–02 ở môi trường thử, không trộn mẫu vào SSE, Citation, hội thoại hoặc tài khoản thật.

<a id="integration"></a>

## Backend và tích hợp

Sau khi [hoàn tất UI First](#thứ-tự-ưu-tiên), mở 03–49 theo DAG. Ticket chức năng nối từng thao tác vào đúng component đã có, kiểm quyền, chờ, lỗi và kết quả sau tải lại. Khi chưa có UI, kiểm qua interface, job hoặc script. 50 nghiệm thu nghiệp vụ trên nguồn thật khi đủ điều kiện.

| Luồng | UI | Nghiệp vụ và tích hợp |
|---|---|---|
| [Khôi phục giao dịch](reviews/ticket-ownership-audit.md#tach-52) | 51 giữ tuyến. 52 giữ trạng thái trang, Back, Forward, F5, năm bộ lọc, đọc đúng ID đã biết và báo chưa xác nhận. 55 giữ tương tác Mobile. | 04 chống trùng hai POST bằng hai khóa riêng, một GET chỉ đọc có kiểm chủ khi mất 201/202. 29 giữ `login_session_id` qua refresh, cấp và thu hồi khóa theo lần đăng nhập. 52 chỉ giữ **bản rõ** khóa chống trùng trong RAM. 29 lưu bản mã tối thiểu trước POST và chỉ mở lại sau xác thực đúng phiên. [Hợp đồng 04](../../docs/API_DESIGN.md#42-vòng-đời-một-lượt-hỏi) đã duyệt. Xem [ADR-0006](../../docs/adr/0006-khoi-phuc-phien-web.md). |
| [J5 · Phản hồi](reviews/ticket-ownership-audit.md#tich-hop-j5) | 52 xem trước và gửi. 53 giữ duy nhất hàng đợi và số chờ. 54 mở hàng đợi đó, mặc định lọc mục chuyển ADMIN. | 28 tiếp nhận và giới hạn một lượt theo C-05, G-04 của OPEN_QUESTIONS. 37 tích hợp xử lý, phân loại dữ liệu, truy xuất, diễn giải hoặc ngoài phạm vi, chuyển tiếp, trạng thái, người xử lý và lịch sử. 42 chỉ giám sát kỹ thuật. 47 kiểm quyền và cách ly. Không chép hội thoại hay Memory vào log. |
| [J6 · Graph Release](reviews/ticket-ownership-audit.md#graph-release-web) | 53 giữ một danh sách, bộ lọc, chi tiết, chạy Builder, báo cáo, so sánh và phê duyệt nội dung cho LEGAL_OFFICER và ADMIN. 54 gắn điều kiện vận hành, kích hoạt, rollback dành riêng cho ADMIN, giữ trang tác vụ, log kỹ thuật và giám sát. | 35 nối toàn bộ J6 Web vào 06–10. Hai lối vào cùng release_id và nguồn trạng thái. Kiểm hai dấu riêng, quyền, lý do chặn và đọc lại sau tải trang. Chỉ 10 chặn 35. |
| [Cơ cấu tổ chức](reviews/ticket-ownership-audit.md#co-cau-36) | 54 tạo và theo dõi đề xuất có nguồn. 53 xem xét, xác minh cùng đề xuất. Cây pháp lý chỉ đọc. | 36 điều phối vòng đời, kiểm cây sau kích hoạt và rollback. 34 xác minh từng mục, 13 đối chiếu org_id và lịch sử thật, 35 tích hợp phát hành, 41 kiểm nguồn thật. Không ghi trực tiếp Neo4j. |

<a id="acceptance"></a>

## Nghiệm thu và Acceptance Gate

- **UI Acceptance** ở 51–55. Đối chiếu từng nhóm trên trình duyệt, ghi vai trò, kênh, kích thước, trạng thái, tương tác, điều hướng, responsive, accessibility, phím Tab, Escape, focus và cảm ứng khi phù hợp. Kiểm mạng, hủy, thử lại, bản build mặc định và không báo thành công giả. Tách fixture khỏi hồi quy 01–02.
- **Functional Acceptance** ở ticket chức năng. Qua seam gốc, kiểm API, database thật, nghiệp vụ, quyền, AI/KG và liên thông theo phạm vi, kể cả truy cập trái quyền, lỗi và đọc lại sau F5. Tách dữ liệu thử khỏi bằng chứng nguồn thật. Ghi vào Comments của nơi nghiệm thu. Không dùng UI Acceptance thay thế.
- **[18 · Phương án B](issues/18-doi-tuong-va-xung-dot.md)** chỉ chờ 15, 17 để bắt đầu S3 với hồ sơ fixture có kiểu. S1 bắt buộc dùng `user_context` thật do Backend của 29 lấy từ hai phiên có hồ sơ khác nhau, gồm hỏi thay. Frontend không quyết quyền hoặc đối tượng. Thiếu hoặc trượt S1 thì 18 chưa được done, 19–21 tiếp tục chờ.
- **52** không chờ 04 hoặc 29 để làm UI. Đã kiểm đối soát, phục hồi, nhiều tab, refresh và đăng nhập mới trên phiên thử thật ở [29](evidence/29/README.md). 22 và 28 kiểm cặp tin cắt trang. 30 và 39 kiểm APK và hai kênh.
- **14, 41, 50** tách bằng chứng P1–P2 thật và 8/8 trước mở rộng, J4 thật và nghiệp vụ J1/J2/J3/J5/J7. 50 dùng Local LLM, Web và Android, đối chiếu từng Claim với căn cứ, hiệu lực, đối tượng, quy trình và Form đã xác minh. Thiếu mẫu phải ghi chưa kiểm. 46, 47, 48 vẫn kiểm riêng khôi phục, an toàn và tải.

## Ownership Map

Mỗi hàng theo [§3 của audit](reviews/ticket-ownership-audit.md#owner). B là Backend/Domain, K là AI/KG, I là tích hợp, O là nghiệm thu hoặc vận hành. Dấu — ở UI nghĩa là không có màn hình riêng. Khi một ô nêu nhiều ticket, từng số gắn với thao tác của mình. Ticket đứng đầu cột Integration Owner chịu trách nhiệm ghép luồng. Acceptance Owner ghi bằng chứng, kể cả khi có lần kiểm liên thông sau đó. Riêng 15 nghiệm thu S3, 16 đưa Policy vào runtime.

### 01–14

| Ticket | Lớp | UI Owner | Backend/Domain Owner | Integration Owner | Acceptance Owner |
|---|---|---|---|---|---|
| [01](issues/01-dang-nhap-web.md) | B | 01 đăng nhập, 51 lối vào, 52 Tài khoản | 01 phiên Web | 01 đăng nhập → app | 01 · S1 + Web, phiên cũ bị từ chối |
| [02](issues/02-hoi-dap-dau-tien.md) | I | 52 chat, 51 khung | 02 hội thoại và run P1 | 02 chat → REST/SSE | 02 · S1 + Web, một run, lưu rồi phát |
| [03](issues/03-mo-hinh-local.md) | K | 52 chat, 54 cấu hình qua 31 | 03 adapter model và kiểm tra kết nối | 03 nối endpoint local vào luồng hỏi 02 | 03 · S1 + Web, engine, phiên bản và số lần gọi thật |
| [04](issues/04-noi-lai-va-huy.md) | B | 52 dừng và khôi phục, 55 thao tác chạm | 04 chống trùng hai POST, đối soát, hàng đợi và vòng đời run | 04 nối REST, SSE, dừng và [đối soát 201/202](reviews/ticket-ownership-audit.md#doi-soat-04) | 04 · S1 hai client, mất phản hồi, hủy, nối lại không chạy lặp |
| [05](issues/05-ci-luot-hoi.md) | O | — | 05 quy trình CI, không thêm API | 05 nối OpenAPI, client, kiểm phụ thuộc và build | 05 · S1, thử phá hợp đồng. Bổ sung S2/S3 khi có |
| [06](issues/06-kiem-tra-snapshot-thu.md) | I | 53 job, 54 tác vụ qua 35 | 06 releases, registry và tiếp nhận snapshot | 06 nối API với worker qua job PostgreSQL | 06 · S1+S2, tranh job, loại bản ghi sai quyền |
| [07](issues/07-dung-dieu-khoan-tren-staging.md) | K | 53 đối chiếu, 54 tiến độ | 07 Builder lập kế hoạch, ghi staging | 07 nối đầu vào đã kiểm với ghi và đọc lại | 07 · S2, chạy lại ổn định, sai chiều vector phải dừng |
| [08](issues/08-doi-chieu-quan-he-phap-ly.md) | K | 53 quan hệ qua 34 | 08 ánh xạ quan hệ, mẫu đọc đăng ký | 08 nối quan hệ, truy vấn và báo cáo staging | 08 · S2, tám tác động, tám truy vấn, nguồn |
| [09](issues/09-xac-minh-va-phe-duyet-release.md) | K | 53 báo cáo và duyệt, 54 xem dấu duyệt | 09 kiểm toàn vẹn, diff, duyệt nội dung | 09 nối báo cáo Builder với REST duyệt | 09 · S2+S1, quyền, lỗi, ghi rõ truy vấn chưa kiểm |
| [10](issues/10-kich-hoat-va-rollback-release.md) | B | 54 lệnh ADMIN, 53 danh sách chung | 10 con trỏ release, giữ đích và bản chiếu | 10 nối registry với run, đổi đích và rollback | 10 · S1+S2, run cũ giữ đích, bản chiếu đổi đúng |
| [11](issues/11-tra-truc-tiep-co-trich-dan.md) | K | 52 thẻ căn cứ, 55 chạm | 11 tra trực tiếp và tạo Citation | 11 nối kết quả đã kiểm với SSE, thẻ và tin lưu | 11 · S1, chặn sai số, sai nghĩa và sai phiên bản |
| [12](issues/12-tiep-nhan-snapshot-that.md) | I | 53 xem báo cáo qua 35 | 12 adapter tiếp nhận qua files | 12 đưa bàn giao thật qua cùng job 06 | 12 · S2, đối chiếu quyền, hash, lỗi từng bản ghi |
| [13](issues/13-anh-xa-van-ban-that.md) | K | 53 đối chiếu qua 34 | 13 ánh xạ, định danh và lịch sử đơn vị | 13 nối adapter với kế hoạch dựng và nguồn | 13 · S2, đánh số lại, nguyên văn, hash, `org_id` và lịch sử |
| [14](issues/14-nghiem-thu-p2-tren-tap-that.md) | O | 52 hỏi và xem căn cứ | 03 model, 06–10 release, 11 trả lời, 13 ánh xạ | 14 kiểm chuỗi thật P1–P2 từ Builder tới client | 14 · S2+S1, tách kết quả luồng và điều kiện mở rộng 8/8 |

### 15–28

| Ticket | Lớp | UI Owner | Backend/Domain Owner | Integration Owner | Acceptance Owner |
|---|---|---|---|---|---|
| [15](issues/15-quyet-dinh-khi-thieu-can-cu.md) | K | — | 15 Decision Policy, bảng hành động | 16 đưa Policy vào runtime lần đầu | 15 · S3, ưu tiên tín hiệu, thiếu căn cứ, hết Budget |
| [16](issues/16-tim-bo-sung-bon-kenh.md) | K | 52 kết quả và lý do | 16 truy xuất bốn kênh và Budget | 16 nối 15 với truy xuất, câu trả lời và SSE | 16 · S1, cạn hạn mức, thiếu nguồn, PARTIAL |
| [17](issues/17-hieu-luc-va-chuyen-tiep.md) | K | 52 ngày và căn cứ | 17 hiệu lực, phiên bản và chuyển tiếp | 17 nối ngày xét với Citation và cảnh báo | 17 · S3+S1, hai mốc, biên chưa rõ, đọc lại |
| [18](issues/18-doi-tuong-va-xung-dot.md) | K | 52 giả định áp dụng | 18 xét đối tượng và thẩm quyền, 29 cấp ngữ cảnh | 18 nối ngữ cảnh phiên với quy tắc và giải thích | 18 · S3, [S1 bắt buộc](reviews/ticket-ownership-audit.md#nghiem-thu-18) hai tài khoản, có hỏi thay |
| [19](issues/19-hoi-lam-ro-va-tiep-tuc.md) | I | 52 nhập bổ sung, 55 bàn phím | 19 yêu cầu làm rõ và checkpoint, 04 hủy | 19 nối ô chat với resume cùng run | 19 · S1, đua resume, hủy và hết hạn nhả đích |
| [20](issues/20-don-vi-phu-trach-va-lien-he.md) | K | 52 liên hệ | 20 xác định đơn vị theo căn cứ, 36 dữ liệu vận hành | 20 đưa liên hệ và loại hướng dẫn vào kết quả lưu | 20 · S1, căn cứ trước gợi ý, thiếu thì không đoán |
| [21](issues/21-kiem-chung-toan-bo-cau-tra-loi.md) | K | 52 câu trả lời và cảnh báo | 21 kiểm toàn bộ Claim, mẫu trả lời | 21 nối Verifier với tin lưu, lịch sử và SSE | 21 · S1+S3, sai số, đúng số sai nghĩa, không lộ nháp |
| [22](issues/22-lich-su-va-xuat-hoi-thoai.md) | B | 52 lịch sử và tài khoản, 55 chọn lại | 22 lịch sử, đổi tên, tìm và xuất | 22 nối REST vào hai lối mở lịch sử và xuất | 22 · S1, đủ trang, giữ nguyên Citation, không sinh lại |
| [23](issues/23-hoi-noi-tiep-va-tom-tat.md) | K | 52 hỏi nối tiếp | 23 ngữ cảnh trong thread và tóm tắt | 23 nối lịch sử đã kiểm quyền vào lượt mới | 23 · S1, vượt cửa sổ, đổi release, truy xuất lại |
| [24](issues/24-ghi-nho-va-xoa-giua-hoi-thoai.md) | K | 52 cài đặt, 55 chạm | 24 memory qua hội thoại, REST cá nhân và dấu xóa | 24 nối cài đặt qua Backend tới bộ nhớ của chủ | 24 · S1, lọc nhạy cảm, xóa, chặn ghi muộn |
| [25](issues/25-xoa-hoi-thoai-va-checkpoint.md) | B | 52 xác nhận xóa, 55 chạm | 25 xóa hội thoại, sự kiện và checkpoint | 25 nối hai lối xóa với cùng lệnh và hủy run | 25 · S1, mất ngay, không resume, giữ memory dài hạn |
| [26](issues/26-cau-hoi-nhieu-ve.md) | K | 52 kết quả theo vế | 26 lập và kiểm kế hoạch nhiều vế | 26 kiểm J2 từ job Builder qua phê duyệt tới SSE | 26 · S2→S1, sai số và sai nghĩa, giữ Claim đúng |
| [27](issues/27-quy-trinh-ho-so-bieu-mau.md) | K | 52 các bước, hồ sơ và biểu mẫu | 27 quy trình và hiệu lực biểu mẫu | 27 nối căn cứ từng bước và cảnh báo vào chat | 27 · S1, thiếu bước, mẫu bị thay, hiệu lực chưa rõ |
| [28](issues/28-phan-hoi-va-tim-lai-can-cu.md) | B | 52 gửi, 55 chạm, 53 xem qua 37 | 28 nhận, giới hạn một lượt và tìm lại | 28 nối hộp thoại với API phản hồi và SSE khi báo sai | 28 · S1, đúng chủ và lượt, hủy, nguồn lỗi. 37 kiểm xử lý |

### 29–41

| Ticket | Lớp | UI Owner | Backend/Domain Owner | Integration Owner | Acceptance Owner |
|---|---|---|---|---|---|
| [29](issues/29-cap-va-quan-ly-tai-khoan.md) | B | 54 cấp, 52 sửa, 51 chế độ, 55 Mobile | 29 identity, hồ sơ, quyền, phiên và khóa | 29 nối hai form, cấp lại khóa và cấp ngữ cảnh phiên | 29 · S1 + Web, lưu rồi tải lại, phiên cũ, khóa và thu hồi |
| [30](issues/30-hoi-dap-tren-apk.md) | I | 51 khung, 52 chat, 55 cấu hình và chạm | 01 xác thực, 02 chat, 30 cấu hình và phiên Android | 30 nối Capacitor với REST/SSE của 01–02 | 30 · S1 + APK, đổi máy chủ, không chuyển bí mật cũ |
| [31](issues/31-cau-hinh-model.md) | B | 54 cấu hình model | 31 lưu profile, gán nhiệm vụ và thử kết nối | 31 nối form với health và adapter 03 | 31 · S1, thử không đổi cấu hình, không tự chuyển cloud |
| [32](issues/32-tra-cuu-va-mo-nguon.md) | I | 52 tra cứu và chi tiết, 55 chạm | 32 documents và tệp, 17 chọn phiên bản | 32 nối tra cứu và thẻ đến cùng chi tiết nguồn | 32 · S1, ba vai, đổi đích khi đọc, sai hash |
| [33](issues/33-khai-bao-van-ban.md) | B | 53 quản lý văn bản | 33 khai báo, tác động, quyền và lịch sử | 33 nối form vào registry, đọc lại bản khai và audit | 33 · S1 + Web, F5, xóa mềm, không đổi active |
| [34](issues/34-doi-chieu-va-xac-minh.md) | I | 53 đối chiếu và xác minh | 34 căn cứ, người xử lý và kết quả từng đề xuất | 34 nối báo cáo, đoạn nguồn và xác minh trên 53 | 34 · S1+S2, tám truy vấn, nhận hoặc bác, không sửa staging |
| [35](issues/35-dieu-hanh-release-tren-web.md) | I | 53 màn hình chung, 54 vận hành | 06 job, 07 dựng, 08 quan hệ, 09 duyệt, 10 đổi đích | 35 nối toàn bộ [J6 trên Web](reviews/ticket-ownership-audit.md#graph-release-web) với API và tác vụ | 35 · S1+S2 + Web, hai dấu, rollback, tải lại |
| [36](issues/36-co-cau-va-dau-moi.md) | B | 54 tạo và theo dõi, 53 xác minh, 52 liên hệ | 36 vòng đời đề xuất, trạng thái, dữ liệu vận hành. 34 xác minh | 36 [điều phối đề xuất](reviews/ticket-ownership-audit.md#co-cau-36), kiểm cây sau kích hoạt và rollback | 36 · S1+S2, một đề xuất, hai mốc, kiểm gợi ý qua 20 |
| [37](issues/37-phan-loai-phan-hoi.md) | B | 53 hàng đợi chung, 54 lối vào lọc sẵn | 37 tổng quan pháp chế, phân công và lịch sử xử lý | 37 nối [J5](reviews/ticket-ownership-audit.md#tich-hop-j5) với dữ liệu giới hạn của 28 | 37 · S1 + Web, quyền, trạng thái, ghi chú, số chờ và lịch sử sau F5 |
| [38](issues/38-tra-cuu-audit.md) | B | 54 Audit Log | 38 truy vấn qua operations. Mỗi lệnh tự ghi audit | 38 nối bộ lọc, phân trang và chi tiết chỉ đọc | 38 · S1, che dữ liệu, cấm sửa hoặc đọc trái quyền |
| [39](issues/39-dong-bo-web-android.md) | I | 51 khung, 52 chức năng, 55 chạm | 02 run, 04 nối lại, 19 làm rõ, 22–25 dữ liệu, 28 phản hồi, 29 phiên, 32 tra cứu | 39 nối J7 hai chiều Web và APK qua cùng API | 39 · S1 + Web và APK, một run, đọc lại thay đổi, đổi người |
| [40](issues/40-tai-tep-theo-b06.md) | B | 53 chọn tệp và theo dõi bàn giao | 40 tiếp nhận, kiểm tệp và quyền. 33 khai báo | 40 nối upload với files, khai báo và kết quả bàn giao | 40 · S1 + Web, tệp sai, quyền, hash và lỗi |
| [41](issues/41-phat-hanh-sua-doi-that.md) | I | 53 sửa và kiểm, 54 kích hoạt, 52 tra | 40 tệp, 13 ánh xạ, 34 xác minh, 09–10 release, 32 đọc | 41 kiểm J4 trên Web qua 35 và tra lại bằng tài khoản khác | 41 · S2→S1, hai mốc sửa đổi. Kiểm liên thông cơ cấu khi đủ mẫu |

### 42–50

| Ticket | Lớp | UI Owner | Backend/Domain Owner | Integration Owner | Acceptance Owner |
|---|---|---|---|---|---|
| [42](issues/42-giam-sat-tu-vet-run.md) | O | 54 giám sát | 42 tổng hợp vết, health và metrics | 42 nối số liệu đã lọc vào trang giám sát | 42 · S1, vết khớp SSE, thiếu số liệu khác 0, không lộ nội dung |
| [43](issues/43-hoi-doc-lap-co-dinh-release.md) | I | — | 43 interface Python gọi runtime | 43 ghép câu hỏi độc lập với đích và cấu hình cố định | 43 · S1+S2 và gọi Python, không phát sinh dữ liệu cá nhân |
| [44](issues/44-don-du-lieu-het-han.md) | O | — | 44 lịch dọn và tham chiếu, 24–25 xóa, 28 lượt chia sẻ | 44 nối dọn với API lịch sử, hàng đợi và resume | 44 · S1, sát hạn, lặp an toàn, đúng chủ, không đọc lại |
| [45](issues/45-sao-luu-va-giu-nguon.md) | O | — | 45 sao lưu, mã hóa và thu hồi bản lưu | 45 nối registry, tệp nguồn, kho lưu và dấu xóa | 45 · S1+S2, giải mã, so hash, giữ nguồn cũ qua nhiều vòng |
| [46](issues/46-khoi-phuc-sau-khi-xoa.md) | O | — | 46 khôi phục, 44 dọn, 45 bản lưu | 46 nối restore, dựng lại, dọn rồi mở truy cập | 46 · S2+S1, dừng khi lỗi, không hồi sinh dữ liệu đã xóa |
| [47](issues/47-kiem-tra-quyen-va-an-toan.md) | O | 51 khung, 52 USER, 53 pháp chế, 54 ADMIN, 55 Mobile | 29 quyền, 16 công cụ, 21 đầu ra, 28/37 phản hồi. Từng API kiểm quyền | 47 kiểm quyền xuyên module và kênh, không thêm API | 47 · S1+S2, ba vai, hai chủ, hai kênh, log sạch, đổi embedding |
| [48](issues/48-thu-tai-khi-doi-release.md) | O | — | 04 hàng đợi, 10 giữ đích, 42 số đo | 48 nối tải qua proxy với dựng, đổi đích và đo | 48 · S1+S2, hủy, quá tải, giữ nguồn và tách số đo |
| [49](issues/49-truy-cap-thu-qua-https.md) | O | — | 49 proxy và giới hạn, 01 xác thực, 04 nối lại | 49 nối HTTPS vào Web và Public API qua proxy | 49 · S1, SSE, 429, đóng tunnel, LAN còn dùng được |
| [50](issues/50-doi-chieu-nghiep-vu-tren-tap-that.md) | O | 52 hỏi, 55 cảm ứng, 53 rà soát | 19 làm rõ, 26 vế, 27 thủ tục, 32 nguồn, 37 xử lý phản hồi | 50 nghiệm thu thật J1/2/3/5/7 | 50 · S1+S2 + Web và APK, từng Claim |

### 51–55

| Ticket | Lớp | UI Owner | Backend/Domain Owner | Integration Owner | Acceptance Owner |
|---|---|---|---|---|---|
| [51](issues/51-khung-ung-dung-va-dieu-huong.md) | UI | 51 khung, route, token thiết kế | 01 và 02 có sẵn | 51 ghép khung, 29 quyền, 47 kiểm chéo | 51 · Web + hồi quy S1, 3 vai, 2 chế độ |
| [52](issues/52-ui-user.md) | UI | 52 giao diện USER và trạng thái Frontend | 01 và 02 có sẵn | 52 giữ 01–02. Nối mới theo [§4.2](reviews/ticket-ownership-audit.md#42-user--27-cặp), gồm 04 đến 32 theo từng thao tác | 52 · Web + hồi quy S1, 6 tiêu chí và [§7](reviews/ticket-ownership-audit.md#state) |
| [53](issues/53-ui-legal-officer.md) | UI | 53 pháp chế, hàng đợi J5 và màn hình Graph Release chung | 01 phiên có sẵn | 33 khai báo, 34 xác minh cả đề xuất từ 36, 35 J6, 37 phản hồi, 40 upload | 53 · Web, ba vai, hủy, tải lại, không ghi |
| [54](issues/54-ui-admin.md) | UI | 54 thao tác ADMIN, tác vụ, log và giám sát | 01 phiên có sẵn | 29 tài khoản, 31 model, 35 lệnh, 36 cây và đề xuất, 37 lối vào J5, 38 audit, 42 đo | 54 · Web, chế độ USER, không ghi hoặc thử kết nối |
| [55](issues/55-ui-mobile.md) | UI | 55 bố cục Mobile | 01 và 02 có sẵn | 30 APK, 39 liên thông | 55 · Web cảm ứng + hồi quy S1, tách bằng chứng APK |

### Đầu mối của 119 user story

Mỗi story có một đầu mối chính. Giữ mọi tham chiếu bổ trợ và mức ưu tiên của [spec](spec.md#user-stories).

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

- ᵖ là PROPOSED. 6 nêu ngày trong mọi câu trả lời, 40 cách xử lý khi bị phản bác, 43 khung bên và 85 quyền xem audit văn bản của `LEGAL_OFFICER`. ᶜ là Could-have. 86 tóm tắt/thống kê văn bản vẫn thuộc FR-LO-06 CONFIRMED. 104 là thông báo trong ứng dụng. Không biến sáu mục này thành điều kiện đóng MVP. Vẫn phải lưu ngày xét và tìm lại khi báo sai.

<a id="dag"></a>

## Phụ thuộc và lộ trình

Các cột chờ của bảng chức năng 01–50 và bảng UI 51–55 liệt kê 102 cạnh trực tiếp. Trong từng ticket, xem các liên kết hai chiều tới tiền đề và ticket phụ thuộc trực tiếp. Chỉ mở công việc khi đủ mọi tiền đề và đúng giai đoạn. Liên kết phối hợp, điều kiện dữ liệu, mốc UI First và Acceptance Gate không phải cạnh cứng. Không có chu trình. [Bảng đối chiếu DAG](reviews/ticket-ownership-audit.md#phu-thuoc).

### Đường găng và khả năng chạy song song

Sau UI First, ưu tiên **03** để kiểm LLM local. Có thể chạy **06 → 07 → 09** song song, làm 08 cùng 09, rồi **10 → 11** cho trích dẫn trên fixture. Khi có bản bàn giao được phép và 06 đã xong, mở **12**. Ticket **13** chờ 08 và 12. Ticket **14** chờ 03, 11 và 13. Kiểm riêng luồng thật và tám câu hỏi năng lực trước khi mở rộng dataset. Không cần chờ upload.

Bảng dưới chỉ xét **48 ticket chức năng còn lại** sau khi 01, 02 và nhóm UI đã xong. Mỗi dòng là đợt sớm nhất theo `Blocked by` khi đủ đầu vào. Không phải đợi cả đợt trước. Cột cuối còn chờ dữ liệu. Nếu mỗi ticket tốn một đơn vị thời gian, độ sâu còn 12 đợt, không dùng để dự báo ngày hoàn tất.

| Đợt sau UI | Không cần dataset thật | Chờ điều kiện dữ liệu |
|---|---|---|
| 1 | 03, 04, 05, 06, 15, 29, 30, 33 | — |
| 2 | 07, 31, 38, 49 | 12, 40 |
| 3 | 08, 09 | — |
| 4 | 10, 34 | 13 |
| 5 | 11, 35 | — |
| 6 | 16, 17, 22 | 14 |
| 7 | 18, 32 | — |
| 8 | 19, 20, 21 | 41 |
| 9 | 23, 24, 26, 27, 28, 36 | — |
| 10 | 25, 37, 42, 45 | — |
| 11 | 39, 43, 44, 48 | — |
| 12 | 46, 47 | 50 |

Chuỗi dài nhất còn lại đi qua **06 → 07 → 09 → 10 → 11 → 17 → 18**, rồi 19 và 21 để mở 23 và 24. Chờ cả 22, 23, 24 để làm 25. Ba nhánh cuối đồng hạng là **25 → 44 → 46**, **25 → 39 → 47** và **25 → 39 → 50**. Dữ liệu bàn giao chậm có thể kéo dài các nhánh qua 12–14 hoặc 40–41.

Tiếp tục P3 và P4 với release thử. Triển khai P5 theo từng hợp đồng đã có. Mỗi phần lưu dữ liệu phải ghi vết, kiểm quyền và xử lý yêu cầu xóa phù hợp. Dùng P6 để kiểm liên thông. Các nhánh kết thúc ở **41, 43, 46, 47, 48, 49, 50**.

<a id="dataset-gates"></a>

## Sáu ticket chờ dữ liệu

| Ticket | Đầu vào thật cần có | Phạm vi |
|---|---|---|
| [12](issues/12-tiep-nhan-snapshot-that.md) | B-01, K-19, bản bàn giao được phép. Độc lập B-06. | 12 · S2, đối chiếu quyền, hash, lỗi từng bản ghi |
| [13](issues/13-anh-xa-van-ban-that.md) | Mẫu và quy ước đã bàn giao. Có thể giả lập embedding. | 13 · S2, đánh số lại, nguyên văn, hash, `org_id` và lịch sử |
| [14](issues/14-nghiem-thu-p2-tren-tap-that.md) | B-12, K-18, LLM local và embedding CPU thật. | 14 · S2+S1, tách kết quả luồng và điều kiện mở rộng 8/8 |
| [40](issues/40-tai-tep-theo-b06.md) | B-06, tệp được phép và quy ước nhận tệp. | 40 · S1 + Web, tệp sai, quyền, hash và lỗi |
| [41](issues/41-phat-hanh-sua-doi-that.md) | Đầu ra B-06, bản sửa đổi B-12/K-18, nguồn đối chiếu. | 41 · S2→S1, hai mốc sửa đổi. Kiểm liên thông cơ cấu khi đủ mẫu |
| [50](issues/50-doi-chieu-nghiep-vu-tren-tap-that.md) | Nguồn CTU đã xác minh và Local LLM. Độc lập B-06. | 50 · S1+S2 + Web và APK, từng Claim |

12–14 và 50 có thể dùng bản bàn giao trực tiếp, độc lập upload. 13 chờ quy ước nhóm B và C-07. 40–41 chờ tác giả chốt B-06. 50 cần đủ tình huống, mức nhãn và phạm vi thực tế B-03, B-04, B-07–B-12, C-07 và K-18. Giữ `needs-info` đến khi đủ đầu vào tương ứng.

**B-08** đã CONFIRMED theo [OPEN_QUESTIONS](../../docs/OPEN_QUESTIONS.md) và [FR-AD-03](../../docs/REQUIREMENTS.md). Nguồn chuẩn là dataset và văn bản đã xác minh. [KG_BUILDER §10](../../docs/KG_BUILDER.md#10-phụ-thuộc-dataset) vẫn ghi nguồn cơ cấu TBD. Chưa sửa tài liệu kiến trúc. Cách đưa đề xuất vào snapshot thật còn mở.

Không tự đặt định dạng, trường, cách sinh ID, biên `effective_to` hay thiết kế pipeline dataset. Không thu thập, OCR, parse, đọc hoặc sửa thư mục dataset. Khi có mẫu được phép, chỉ dùng bản bàn giao riêng. Ghi thiếu mẫu là chưa kiểm được.

## Cách đọc ticket

Theo [quy ước tracker](../../docs/agents/issue-tracker.md), `ready-for-agent` nghĩa là đã đủ mô tả. Chỉ bắt đầu khi đến lượt theo UI First và mọi ticket trong `Blocked by` đã `done`. `None` nghĩa là không có ticket chặn. `needs-info` còn thiếu đầu vào. `needs-triage` cần đánh giá lại trước khi tiếp tục. Chuyển sang `in-progress` khi bắt đầu, chỉ chuyển `done` sau khi đạt tiêu chí và ghi bằng chứng vào `## Comments`.

Số story theo [User Stories](spec.md#user-stories). Giữ trạng thái [spec](spec.md) và các nhãn CONFIRMED, PROPOSED, TBD, DEFERRED, EXPERIMENTAL theo [README](../../README.md), [ADR](../../docs/adr/) và tài liệu chuyên đề. Cách chia P1–P6 dưới đây vẫn là PROPOSED.

<a id="functional"></a>

## Ticket chức năng 01–50

### P1 · Lượt hỏi đầu tiên (5)

| Ticket | Chờ ticket | Kết quả có thể kiểm |
|---|---|---|
| [01 · Đăng nhập Web bằng tài khoản cấp sẵn và quản lý phiên](issues/01-dang-nhap-web.md) | — | Có ADMIN đầu tiên, thông báo lần đầu và phiên có thể thu hồi. |
| [02 · Hỏi Trợ lý làm được gì và nhận tiến trình thật trên Web](issues/02-hoi-dap-dau-tien.md) | 01 | Hỏi phi pháp lý qua REST + SSE, tải lại kết quả từ lịch sử. |
| [03 · Chạy lượt hỏi đầu tiên bằng model local nhỏ](issues/03-mo-hinh-local.md) | 02 | Đổi endpoint và kiểm luồng với model local thật, không chuyển cloud. |
| [04 · Gửi lại, nối lại và dừng một lượt mà không chạy hai lần](issues/04-noi-lai-va-huy.md) | 02 | Đối soát mất 201/202, chống trùng từng POST, nối lại SSE và dừng an toàn. |
| [05 · Phát hiện thay đổi làm hỏng lượt hỏi ngay trong CI](issues/05-ci-luot-hoi.md) | 02 | Phát hiện lỗi hành vi, hợp đồng, import, build và dependency trên push/PR. |

### P2 · Từ snapshot tới trích dẫn (9)

| Ticket | Chờ ticket | Kết quả có thể kiểm |
|---|---|---|
| [06 · Gửi snapshot thử và nhận báo cáo tiếp nhận](issues/06-kiem-tra-snapshot-thu.md) | 01 | Biết bản ghi lỗi hoặc bị loại trước khi ghi đồ thị. |
| [07 · Dựng lại điều khoản trên staging và đối chiếu với tệp nguồn](issues/07-dung-dieu-khoan-tren-staging.md) | 06 | Lần về đoạn nguồn và dựng lại mà không nhân đôi dữ liệu. |
| [08 · Lần theo tác động và phát hiện quan hệ chưa xác minh](issues/08-doi-chieu-quan-he-phap-ly.md) | 07 | Kiểm quan hệ, tác động, đối tượng, quy trình và tám truy vấn năng lực. |
| [09 · Xem chênh lệch và xác nhận Graph Release đã kiểm tra](issues/09-xac-minh-va-phe-duyet-release.md) | 07 | Xem diff và chỉ duyệt khi kiểm tra bắt buộc đạt. |
| [10 · Đổi Graph Release và rollback khi vẫn có lượt đang chạy](issues/10-kich-hoat-va-rollback-release.md) | 02, 09 | Lượt cũ giữ đích, lượt mới dùng bản vừa kích hoạt. |
| [11 · Tra điều khoản và hỏi ngắn có trích dẫn từ Graph Release thử](issues/11-tra-truc-tiep-co-trich-dan.md) | 10 | Tra Exact hoặc Vector, chỉ nhận nội dung và Citation đã kiểm. |
| [12 · Tiếp nhận snapshot thật theo cách bàn giao của tác giả](issues/12-tiep-nhan-snapshot-that.md) | 06 | Đọc bản bàn giao được phép, trả lỗi theo bản ghi. |
| [13 · Đối chiếu phiên bản, định danh và quan hệ trên văn bản thật](issues/13-anh-xa-van-ban-that.md) | 08, 12 | Đối chiếu ánh xạ và nguyên văn qua các lần sửa đổi. |
| [14 · Nghiệm thu hỏi đáp trực tiếp trên tập văn bản thật](issues/14-nghiem-thu-p2-tren-tap-that.md) | 03, 11, 13 | Xác nhận riêng đường hỏi thật và điều kiện mở rộng schema. |

### P3 · Kiểm hiệu lực, áp dụng và hỏi lại (7)

| Ticket | Chờ ticket | Kết quả có thể kiểm |
|---|---|---|
| [15 · Chọn hành động khi thiếu dữ kiện, thiếu căn cứ hoặc lỗi nguồn](issues/15-quyet-dinh-khi-thieu-can-cu.md) | — | Phân biệt hỏi lại, tìm thêm, kết luận, thiếu căn cứ và lỗi nguồn. |
| [16 · Tìm thêm căn cứ theo bốn kênh và giải thích dẫn chiếu còn thiếu](issues/16-tim-bo-sung-bon-kenh.md) | 08, 11, 15 | Tìm bổ sung đúng phần thiếu, dừng trong hạn mức. |
| [17 · Tra đúng phiên bản khi quy định thay đổi hoặc có chuyển tiếp](issues/17-hieu-luc-va-chuyen-tiep.md) | 08, 11 | Chọn phiên bản tại ngày xét, cảnh báo khi khớp từ cũ. |
| [18 · Đối chiếu đối tượng và phân biệt quy định chung, riêng, xung đột](issues/18-doi-tuong-va-xung-dot.md) | 15, 17 | Kiểm S3 rồi S1 qua phiên thật của 29 trước khi đóng. |
| [19 · Hỏi đúng dữ kiện thiếu và tiếp tục lượt đang chờ](issues/19-hoi-lam-ro-va-tiep-tuc.md) | 04, 18 | Tiếp tục đúng một lần trên cùng release, nhả đích khi hết hạn. |
| [20 · Tra đơn vị phụ trách và hướng dẫn liên hệ có căn cứ](issues/20-don-vi-phu-trach-va-lien-he.md) | 16, 18 | Phân biệt đơn vị được giao với nơi liên hệ gợi ý. |
| [21 · Trả lời tình huống sau khi kiểm chứng toàn bộ nhận định](issues/21-kiem-chung-toan-bo-cau-tra-loi.md) | 16, 18 | Kiểm số, ngày và nghĩa trước khi phát, gắn khuyến cáo đúng trường hợp. |

### P4 · Hội thoại, memory, nhiều vế và thủ tục (7)

| Ticket | Chờ ticket | Kết quả có thể kiểm |
|---|---|---|
| [22 · Tìm, đổi tên và xuất hội thoại với trích dẫn gốc](issues/22-lich-su-va-xuat-hoi-thoai.md) | 11 | Mở lại bản đã lưu và cảnh báo khi dữ liệu đổi. |
| [23 · Hỏi nối tiếp sau khi hội thoại dài hoặc đổi Graph Release](issues/23-hoi-noi-tiep-va-tom-tat.md) | 19, 21 | Giữ dữ kiện, viết lại câu hỏi, tìm lại căn cứ trên bản hiện hành. |
| [24 · Tự ghi nhớ có giới hạn và cho chủ tài khoản xem, xóa](issues/24-ghi-nho-va-xoa-giua-hoi-thoai.md) | 19, 21 | Chỉ ghi loại được phép, xóa có hiệu lực cả khi resume. |
| [25 · Xóa ngay hội thoại và ngăn tiếp tục lượt đã xóa](issues/25-xoa-hoi-thoai-va-checkpoint.md) | 22, 23, 24 | Ngừng lượt đang chạy, xóa lịch sử và checkpoint. |
| [26 · Trả lời từng vế và chỉ rõ phần thiếu căn cứ](issues/26-cau-hoi-nhieu-ve.md) | 19, 20, 21 | Kiểm Template Planner, H1 và hai ca sai số, sai nghĩa riêng biệt. |
| [27 · Hướng dẫn thủ tục, hồ sơ và biểu mẫu theo căn cứ](issues/27-quy-trinh-ho-so-bieu-mau.md) | 19, 20, 21 | Nêu bước có nguồn, cảnh báo hồ sơ thiếu hoặc mẫu chưa rõ. |
| [28 · Báo sai, tìm lại căn cứ và chỉ chia sẻ lượt được chọn](issues/28-phan-hoi-va-tim-lai-can-cu.md) | 20, 21 | Báo trước phạm vi chia sẻ, tìm lại và chỉ chuyển đúng lượt. |

### P5 · Web, Android và vận hành nghiệp vụ (13)

| Ticket | Chờ ticket | Kết quả có thể kiểm |
|---|---|---|
| [29 · Cấp tài khoản và kiểm tra quyền sau khi đổi hồ sơ](issues/29-cap-va-quan-ly-tai-khoan.md) | 01 | Cấp tài khoản, hồ sơ, quyền, phiên đăng nhập và khóa cho IndexedDB mã hóa. |
| [30 · Đăng nhập và gửi câu hỏi từ APK Android](issues/30-hoi-dap-tren-apk.md) | 02 | APK đổi được Backend, giữ phiên trong kho bảo mật. |
| [31 · Đổi model theo nhiệm vụ và thử kết nối trong đúng môi trường](issues/31-cau-hinh-model.md) | 03 | Chọn local hoặc API model thử riêng, ghi profile thực dùng. |
| [32 · Tìm văn bản theo ngày và mở đúng nguồn trích dẫn](issues/32-tra-cuu-va-mo-nguon.md) | 17 | Từ tìm kiếm hoặc Citation, mở đúng phiên bản và tệp nguồn. |
| [33 · Sửa khai báo văn bản và xem lại lịch sử trước phát hành](issues/33-khai-bao-van-ban.md) | 01 | Xem khai báo, tác động và lịch sử chỉnh sửa chưa phát hành. |
| [34 · Đối chiếu bản dựng với tệp gốc và xử lý đề xuất chưa xác minh](issues/34-doi-chieu-va-xac-minh.md) | 08, 09, 33 | Xử lý cảnh báo và đề xuất qua báo cáo, không đọc staging từ API. |
| [35 · Dựng, phê duyệt và đổi Graph Release từ Web](issues/35-dieu-hanh-release-tren-web.md) | 10 | Ghép toàn bộ J6 Web trên một nguồn trạng thái, kiểm hai dấu và rollback. |
| [36 · Tra cây đơn vị và đổi đầu mối gợi ý cho câu hỏi](issues/36-co-cau-va-dau-moi.md) | 20 | Theo dõi đề xuất có nguồn, kiểm cây sau phát hành và rollback, kiểm liên hệ. |
| [37 · Đi từ tổng quan pháp chế tới xử lý một phản hồi](issues/37-phan-loai-phan-hoi.md) | 28 | Phân loại, chuyển tiếp, đối chiếu người xử lý, lịch sử và số chờ sau F5. |
| [38 · Tra lại ai đã thay đổi tài khoản và cấu hình](issues/38-tra-cuu-audit.md) | 29 | Đối chiếu sự kiện có kết quả và mã yêu cầu, không lộ nội dung. |
| [39 · Tiếp tục cùng hội thoại và memory giữa Android và Web](issues/39-dong-bo-web-android.md) | 25, 28, 29, 30, 32 | Mở lại kênh kia thấy cùng run, lịch sử và memory. |
| [40 · Tải tệp nguồn và nhận kết quả bàn giao theo B-06](issues/40-tai-tep-theo-b06.md) | 33 | Kiểm tệp thật và nhận trạng thái bàn giao theo B-06. |
| [41 · Phát hành một văn bản sửa đổi từ tệp thật và tra lại bản cũ](issues/41-phat-hanh-sua-doi-that.md) | 13, 32, 34, 35, 40 | Khép kín J4 và kiểm điều khoản trước, sau ngày sửa đổi. |

### P6 · Kiểm tra tích hợp và vận hành (9)

| Ticket | Chờ ticket | Kết quả có thể kiểm |
|---|---|---|
| [42 · Phát hiện lượt chậm hoặc lỗi trên trang giám sát](issues/42-giam-sat-tu-vet-run.md) | 26 | Xem sức khỏe, hàng đợi và độ trễ từ vết không chứa nội dung. |
| [43 · Chạy một câu hỏi độc lập trên release và cấu hình cố định](issues/43-hoi-doc-lap-co-dinh-release.md) | 42 | Gọi lại runtime không qua tài khoản hay memory cá nhân. |
| [44 · Dọn đúng hạn và loại phản hồi khi chủ sở hữu xóa hội thoại](issues/44-don-du-lieu-het-han.md) | 25, 28 | Xóa đúng phạm vi theo yêu cầu và thời hạn cấu hình. |
| [45 · Sao lưu mã hóa và giữ nguồn của trích dẫn cũ](issues/45-sao-luu-va-giu-nguon.md) | 22, 24 | Giữ nguồn được tham chiếu ngoài vòng bảy bản sao. |
| [46 · Khôi phục bản cũ mà không làm sống lại dữ liệu đã xóa](issues/46-khoi-phuc-sau-khi-xoa.md) | 44, 45 | Khôi phục cô lập và từ chối mở nếu không đối soát được yêu cầu xóa. |
| [47 · Kiểm quyền và bảo vệ dữ liệu khi có chỉ thị không đáng tin](issues/47-kiem-tra-quyen-va-an-toan.md) | 05, 31, 34, 35, 36, 37, 38, 39, 42 | Kiểm cả ba lớp quyền, giới hạn công cụ và rò rỉ dữ liệu. |
| [48 · Kiểm tải khi vừa hỏi, vừa dựng và đổi release](issues/48-thu-tai-khi-doi-release.md) | 03, 42 | Đo từng đường hỏi và kiểm hành vi quá tải, không áp SLA. |
| [49 · Mở và đóng đường dùng thử HTTPS qua reverse proxy](issues/49-truy-cap-thu-qua-https.md) | 04 | Chỉ mở proxy trong phiên thử, đóng xong vẫn dùng nội bộ. |
| [50 · Đối chiếu câu trả lời tình huống và thủ tục trên nguồn thật](issues/50-doi-chieu-nghiep-vu-tren-tap-that.md) | 14, 26, 27, 36, 37, 39 | Đối chiếu từng Claim trên nguồn thật với Local LLM, Web và APK Android. |

## Đối chiếu yêu cầu

Tra mã theo [REQUIREMENTS](../../docs/REQUIREMENTS.md), mức ưu tiên và J1–J7 theo [FUNCTIONAL_DESIGN](../../docs/FUNCTIONAL_DESIGN.md). Cột cuối chỉ nơi kiểm chính. Một yêu cầu có thể đi qua nhiều ticket.

| Phạm vi | Mã yêu cầu | Ticket |
|---|---|---|
| Hai chế độ model, giới hạn cloud | C-01 đến C-04 | 03, 31, 47 |
| Phạm vi, hai tiến trình, hai kênh | C-05 đến C-09 | 02, 05, 06, 12–14, 21, 30, 39 |
| Tiếng Việt, hội thoại và tìm căn cứ | FR-QA-01 đến FR-QA-04 | 02, 11, 16, 23 |
| Hiệu lực, áp dụng và thủ tục | FR-QA-05 đến FR-QA-07, FR-QA-16 | 08, 17–19, 27, 50 |
| Trích dẫn, hỏi lại, trả lời một phần, H1 | FR-QA-08 đến FR-QA-10, FR-QA-20 | 11, 15–16, 19, 21, 26 |
| Đường trực tiếp, nhiều vế, hạn mức, SSE | FR-QA-11 đến FR-QA-14 | 02, 04, 11, 16, 26 |
| Xung đột và liên hệ | FR-QA-18, FR-QA-19 | 18, 20, 36 |
| Tài khoản, lịch sử, xem và tìm văn bản | FR-US-01 đến FR-US-04 | 01, 22, 25, 29, 32 |
| Memory, phản hồi và đồng bộ | FR-US-05 đến FR-US-08, FR-MM-01 đến FR-MM-03 | 19, 23–25, 28, 30, 37, 39 |
| Quản lý và xác minh văn bản | FR-LO-01 đến FR-LO-05, FR-LO-07, FR-AD-04 | 08–09, 33–34, 40–41 |
| Hàng đợi, phê duyệt và phát hành | FR-LO-08, FR-LO-09, FR-AD-06, FR-AD-10 | 06, 09–10, 28, 34–35, 37, 47 |
| Tài khoản, đơn vị, model | FR-AD-01 đến FR-AD-03, FR-AD-05 | 29, 31, 36 |
| Giám sát, phục hồi, quyền riêng tư | FR-AD-07 đến FR-AD-09 | 38, 42, 44–47 |
| Hiệu năng, bảo trì, vận hành | NFR-PF-01, NFR-PF-02, NFR-MT-01, NFR-OP-01 | 02–05, 10, 31, 42, 45–49 |
| Bảo mật, dữ liệu cá nhân | NFR-SC-01 đến NFR-SC-04, NFR-PR-01 | 01, 04, 16, 24–25, 28, 31, 38, 40, 44–47, 49 |
| Lịch sử, nguồn và phạm vi đồ thị | NFR-DT-01 đến NFR-DT-04 | 06–14, 22, 32–34, 41, 45 |
| J1 hỏi lại, J2 nhiều vế, J3 xem căn cứ | J1 / J2 / J3 | 19 / 26 / 32, kiểm nguồn thật ở 50 |
| J4 cập nhật, J5 phản hồi | J4 / J5 | 33–35 và 40–41 / 28, 37, 44 |
| J6 phát hành, J7 đổi kênh | J6 / J7 | 06–10, 35 / 04, 30, 39 |

### Giới hạn nghiệm thu

- **CONFIRMED** theo [spec](spec.md#testing-decisions) và [CODEBASE_DESIGN §8](../../docs/CODEBASE_DESIGN.md#8-ba-seam-kiểm-thử). Seam 1 quan sát Public API REST + SSE. Seam 2 kiểm job Builder, registry, staging và báo cáo. Seam 3 kiểm bảng quyết định và Legal Rules có phiên bản, không I/O. Kiểm build, APK, import, tải và phục hồi là kiểm tra bổ trợ.
- Dùng pytest, PostgreSQL và Neo4j thật qua testcontainers khi cần, File Storage tạm, cấu hình và kết nối riêng. Thay model tại `ChatModelPort`, `EmbeddingPort`, `RerankerPort` khi áp dụng. Không mock DB, toàn bộ AI, Policy hoặc Verifier. Không thêm chế độ model thứ ba. Ca **26** chạy xuyên Builder → duyệt → kích hoạt → hỏi nhiều vế → kiểm sai số và sai nghĩa → SSE và lịch sử. Hủy môi trường sau test. Không đưa fixture vào môi trường phục vụ, bản lưu vận hành hoặc dùng để kết luận pháp lý. Quyền dùng fixture nội bộ không cho phép gửi lên Cloud API.
- **PROPOSED** gồm chi tiết ghép module và thư viện trong [CODEBASE_DESIGN](../../docs/CODEBASE_DESIGN.md), tự động hóa giao diện, FR-QA-17 (story 6), phản bác khi căn cứ không đổi (40), khung bên (43) và quyền xem audit văn bản của LEGAL_OFFICER (85). Không dùng bốn story này để chặn MVP. FR-LO-06 (86) là yêu cầu CONFIRMED ở mức Could-have. Thông báo trong ứng dụng (104) cũng là Could-have. Các số này xuất hiện trong ticket để tra cứu. FR-QA-15 đã bỏ theo ADR-0002. NFR-OP-02 thuộc giai đoạn triển khai tại trường.
- **TBD** theo [OPEN_QUESTIONS](../../docs/OPEN_QUESTIONS.md) và spec, gồm phần chưa chốt của nhóm B, C-07, mốc biên hiệu lực, giá trị Budget, thời gian giữ SSE và chờ làm rõ, nội dung thông báo và khuyến cáo, schema vật lý, cấu hình index cuối, ranh giới Specialist, công cụ thử tải, engine production và J-01. Dùng tham số thử cho ca kỹ thuật.
- **EXPERIMENTAL** giữ nguyên phương pháp kiểm ngữ nghĩa, Evidence Judge, LLM Planner, reranker, H3, biến thể full-text, mã hóa điều kiện và các thử nghiệm khác. Chỉ kiểm cờ của phần đã triển khai. H1, Template Planner và Answer Verifier vẫn bắt buộc. H2 ngoài luận văn. Không kéo P7 vào P1–P6.
- **DEFERRED** gồm F-02, H-03, I-01 đến I-04, K-10 và K-12. NFR-EV-01 vẫn PROPOSED. MVP chỉ có vết và interface 42–43. Không làm bộ đánh giá, công cụ chấm, benchmark, S0–S4, ablation, SLA hay ngưỡng điểm phát hành. Không lấy hội thoại và memory cá nhân làm dữ liệu đánh giá hoặc huấn luyện.

### Mốc C-08

Khoảng **15/01/2027**, xem bằng chứng luồng P1–P2 trên dữ liệu thật ở 03 và 14. Nếu chưa đạt, hạ dần xuống Should theo thứ tự FR-QA-12 (26), FR-QA-07 (phần xử lý riêng ở 27), FR-QA-06 (phần điều kiện ở 18), sau đó giao diện phụ của hàng đợi, audit và giám sát. Khi đó rà lại cạnh phụ thuộc của các phần bị hạ, giữ các kiểm tra an toàn, ghi vết và nghiệp vụ còn bắt buộc. Chưa áp dụng hạ mức trong danh sách này.
