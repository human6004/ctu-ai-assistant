# CTU AI Assistant · Thứ tự triển khai MVP P1–P6

**UI First · 55 ticket** gồm 50 ticket chức năng (01–50, P1–P6) và 5 ticket [UI-only](#ui-only) (51–55). Nhóm chức năng giữ nguyên 216 tiêu chí và 95 phụ thuộc trực tiếp. Nhóm UI thêm 30 tiêu chí và 7 phụ thuộc trực tiếp.

## Thứ tự ưu tiên

1. [01 · Đăng nhập Web](issues/01-dang-nhap-web.md) và [02 · Hỏi đáp Web](issues/02-hoi-dap-dau-tien.md) **đã hoàn thành trên `master`**. Tái sử dụng phiên, hồ sơ, chat REST/SSE và lịch sử đã có.
2. **Làm 51 trước.** Khi 51 `done`, có thể làm 52, 53 và 54 song song. Mở 55 khi cả 51 và 52 `done`, không cần chờ 53 hoặc 54. Nếu làm tuần tự, đi theo **51 → 52 → 53 → 54 → 55**.
3. **Chờ cả 51–55 `done`** rồi mới tiếp tục 03–50, gồm Backend, LLM local và tích hợp dữ liệu thật khi đủ điều kiện. Đây là thứ tự thực hiện của dự án. Giữ nguyên `Blocked by` và tiêu chí nghiệm thu từng ticket chức năng.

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

| Ticket | Chờ ticket | Kết quả kiểm trên trình duyệt | Ticket chức năng liên quan |
|---|---|---|---|
| [51 · Khung ứng dụng và điều hướng](issues/51-khung-ung-dung-va-dieu-huong.md) | 01, 02 | Khung chung responsive, menu theo vai trò, ADMIN chuyển sang chế độ USER và trở lại. | 01, 02, 29, 47 |
| [52 · Giao diện USER](issues/52-ui-user.md) | 51 | Chat hiện có, lịch sử, tra cứu, chi tiết căn cứ, hồ sơ và cài đặt. | 01, 02, 04, 11, 22, 24, 25, 28, 29, 32 |
| [53 · Giao diện LEGAL_OFFICER](issues/53-ui-legal-officer.md) | 51 | Tổng quan, văn bản, quan hệ, xác minh, phê duyệt nội dung và phản hồi. | 08, 09, 28, 33–35, 37, 40–41 |
| [54 · Giao diện ADMIN](issues/54-ui-admin.md) | 51 | Tài khoản, đơn vị, đầu mối, model, phát hành, Audit Log và giám sát. | 10, 29, 31, 35, 36, 38, 42, 47 |
| [55 · Giao diện Mobile](issues/55-ui-mobile.md) | 51, 52 | Chat, lịch sử, tra cứu và căn cứ trên màn hình nhỏ, bàn phím và safe area. | 02, 22, 30, 32, 39 |

### Quy ước chung cho 51–55

- Dùng React + TypeScript và component sẵn có trong [client](../../client/src/). Giữ [logo CTU](../../client/public/ctu.png), Be Vietnam Pro và bảng màu xanh dương, trắng, cyan, vàng trong [tokens.css](../../client/src/app/tokens.css). Ưu tiên bố cục đơn giản, đồng nhất, dễ bảo trì. Chỉ thêm dependency khi thực sự cần.
- Giữ các API đã có của 01–02. Màn hình chưa có API dùng fixture riêng ở client trong môi trường phát triển hoặc kiểm thử, ghi rõ **Dữ liệu mẫu**. Tách khỏi dữ liệu người dùng và bản chạy thật. Cho phép lọc, điều hướng, nhập thử và hủy. Ẩn hoặc vô hiệu hóa thao tác chưa nối Backend, giải thích lý do và không báo thành công giả.
- Không xây Backend, sửa phân quyền phía server, tích hợp LLM local, gọi Cloud API, kết nối Neo4j hay đọc, sửa, chuẩn hóa dataset. Không chốt hợp đồng dữ liệu hoặc thay đổi kiến trúc. Tuân theo [ma trận quyền](../../docs/FUNCTIONAL_DESIGN.md#2-phân-quyền). Chế độ USER của ADMIN chỉ đổi giao diện.
- Theo [quy ước dự án](../../AGENTS.md), khi triển khai phải kiểm trên trình duyệt và ghi bằng chứng vào `## Comments`. Nêu thao tác, kích thước và kết quả, tách kiểm tra fixture khỏi hồi quy 01–02. **Hoàn thành UI không thay thế bất kỳ tiêu chí nghiệm thu nào của ticket chức năng.** Các seam của [spec](spec.md#testing-decisions) giữ nguyên. APK và kho token native thuộc [30](issues/30-hoi-dap-tren-apk.md).

## Đường găng và khả năng chạy song song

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

## Sáu ticket chờ dữ liệu

- **12–14** cần lần lượt cách bàn giao và quyền sử dụng (B-01, K-19), mẫu ánh xạ và định danh theo nhóm B, tập thử được phép theo B-12 và K-18.
- **40–41** cần tác giả xác định đường đi của tệp và hiệu chỉnh tới dữ liệu có cấu trúc (B-06), sau đó mới khép kín J4 trên bản sửa đổi thật.
- **50** cần nguồn và tình huống đã xác minh để kiểm hành vi nghiệp vụ trên hai kênh. Có thể dùng bản bàn giao trực tiếp, độc lập với 40–41.

Không tự đặt định dạng, trường, cách sinh ID, biên `effective_to` hay thiết kế pipeline dataset. Không thu thập, OCR, parse, đọc hoặc sửa thư mục dataset. Khi có mẫu được phép, chỉ dùng bản bàn giao riêng. Ghi thiếu mẫu là chưa kiểm được.

## Cách đọc ticket

Theo [quy ước tracker](../../docs/agents/issue-tracker.md), `ready-for-agent` nghĩa là đã đủ mô tả. Chỉ bắt đầu khi đến lượt theo UI First và mọi ticket trong `Blocked by` đã `done`. `None` nghĩa là không có ticket chặn. `needs-info` còn thiếu đầu vào. Chuyển sang `in-progress` khi bắt đầu, chỉ chuyển `done` sau khi đạt tiêu chí và ghi bằng chứng vào `## Comments`.

Số story theo [User Stories](spec.md#user-stories). Giữ trạng thái [spec](spec.md) và các nhãn CONFIRMED, PROPOSED, TBD, DEFERRED, EXPERIMENTAL theo [README](../../README.md), [ADR](../../docs/adr/) và tài liệu chuyên đề. Cách chia P1–P6 dưới đây vẫn là PROPOSED.

## Ticket chức năng 01–50

### P1 · Lượt hỏi đầu tiên (5)

| Ticket | Chờ ticket | Kết quả có thể kiểm |
|---|---|---|
| [01 · Đăng nhập Web bằng tài khoản cấp sẵn và quản lý phiên](issues/01-dang-nhap-web.md) | — | Có ADMIN đầu tiên, thông báo lần đầu và phiên có thể thu hồi. |
| [02 · Hỏi Trợ lý làm được gì và nhận tiến trình thật trên Web](issues/02-hoi-dap-dau-tien.md) | 01 | Hỏi phi pháp lý qua REST + SSE, tải lại kết quả từ lịch sử. |
| [03 · Chạy lượt hỏi đầu tiên bằng model local nhỏ](issues/03-mo-hinh-local.md) | 02 | Đổi endpoint và kiểm luồng với model local thật, không chuyển cloud. |
| [04 · Gửi lại, nối lại và dừng một lượt mà không chạy hai lần](issues/04-noi-lai-va-huy.md) | 02 | Đứt mạng không chạy lại, người dùng dừng được cả lượt đang chờ. |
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
| [12 · Tiếp nhận snapshot thật theo cách bàn giao của tác giả](issues/12-tiep-nhan-snapshot-that.md) | 06 + dữ liệu | Đọc bản bàn giao được phép, trả lỗi theo bản ghi. |
| [13 · Đối chiếu phiên bản, định danh và quan hệ trên văn bản thật](issues/13-anh-xa-van-ban-that.md) | 08, 12 + dữ liệu | Đối chiếu ánh xạ và nguyên văn qua các lần sửa đổi. |
| [14 · Nghiệm thu hỏi đáp trực tiếp trên tập văn bản thật](issues/14-nghiem-thu-p2-tren-tap-that.md) | 03, 11, 13 + dữ liệu | Xác nhận riêng đường hỏi thật và điều kiện mở rộng schema. |

### P3 · Kiểm hiệu lực, áp dụng và hỏi lại (7)

| Ticket | Chờ ticket | Kết quả có thể kiểm |
|---|---|---|
| [15 · Chọn hành động khi thiếu dữ kiện, thiếu căn cứ hoặc lỗi nguồn](issues/15-quyet-dinh-khi-thieu-can-cu.md) | — | Phân biệt hỏi lại, tìm thêm, kết luận, thiếu căn cứ và lỗi nguồn. |
| [16 · Tìm thêm căn cứ theo bốn kênh và giải thích dẫn chiếu còn thiếu](issues/16-tim-bo-sung-bon-kenh.md) | 08, 11, 15 | Tìm bổ sung đúng phần thiếu, dừng trong hạn mức. |
| [17 · Tra đúng phiên bản khi quy định thay đổi hoặc có chuyển tiếp](issues/17-hieu-luc-va-chuyen-tiep.md) | 08, 11 | Chọn phiên bản tại ngày xét, cảnh báo khi khớp từ cũ. |
| [18 · Đối chiếu đối tượng và phân biệt quy định chung, riêng, xung đột](issues/18-doi-tuong-va-xung-dot.md) | 15, 17 | Phân biệt quy định bổ sung với xung đột cần giải thích. |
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
| [29 · Cấp tài khoản và kiểm tra quyền sau khi đổi hồ sơ](issues/29-cap-va-quan-ly-tai-khoan.md) | 01 | ADMIN cấp, khóa, đổi vai trò. Chủ tài khoản sửa hồ sơ. |
| [30 · Đăng nhập và gửi câu hỏi từ APK Android](issues/30-hoi-dap-tren-apk.md) | 02 | APK đổi được Backend, giữ phiên trong kho bảo mật. |
| [31 · Đổi model theo nhiệm vụ và thử kết nối trong đúng môi trường](issues/31-cau-hinh-model.md) | 03 | Chọn local hoặc API model thử riêng, ghi profile thực dùng. |
| [32 · Tìm văn bản theo ngày và mở đúng nguồn trích dẫn](issues/32-tra-cuu-va-mo-nguon.md) | 17 | Từ tìm kiếm hoặc Citation, mở đúng phiên bản và tệp nguồn. |
| [33 · Sửa khai báo văn bản và xem lại lịch sử trước phát hành](issues/33-khai-bao-van-ban.md) | 01 | Xem khai báo, tác động và lịch sử chỉnh sửa chưa phát hành. |
| [34 · Đối chiếu bản dựng với tệp gốc và xử lý đề xuất chưa xác minh](issues/34-doi-chieu-va-xac-minh.md) | 08, 09, 33 | Xử lý cảnh báo và đề xuất qua báo cáo, không đọc staging từ API. |
| [35 · Dựng, phê duyệt và đổi Graph Release từ Web](issues/35-dieu-hanh-release-tren-web.md) | 10 | Pháp chế duyệt trên Web, ADMIN kích hoạt hoặc rollback. |
| [36 · Tra cây đơn vị và đổi đầu mối gợi ý cho câu hỏi](issues/36-co-cau-va-dau-moi.md) | 20 | Sửa liên hệ vận hành, đề xuất thay đổi pháp lý kèm nguồn. |
| [37 · Đi từ tổng quan pháp chế tới xử lý một phản hồi](issues/37-phan-loai-phan-hoi.md) | 28 | Chỉ xem lượt được gửi, phân loại và lưu ghi chú xử lý. |
| [38 · Tra lại ai đã thay đổi tài khoản và cấu hình](issues/38-tra-cuu-audit.md) | 29 | Đối chiếu sự kiện có kết quả và mã yêu cầu, không lộ nội dung. |
| [39 · Tiếp tục cùng hội thoại và memory giữa Android và Web](issues/39-dong-bo-web-android.md) | 25, 28, 29, 30, 32 | Mở lại kênh kia thấy cùng run, lịch sử và memory. |
| [40 · Tải tệp nguồn và nhận kết quả bàn giao theo B-06](issues/40-tai-tep-theo-b06.md) | 33 + dữ liệu | Kiểm tệp thật và nhận trạng thái bàn giao theo B-06. |
| [41 · Phát hành một văn bản sửa đổi từ tệp thật và tra lại bản cũ](issues/41-phat-hanh-sua-doi-that.md) | 13, 32, 34, 35, 40 + dữ liệu | Khép kín J4 và kiểm điều khoản trước, sau ngày sửa đổi. |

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
| [50 · Đối chiếu câu trả lời tình huống và thủ tục trên nguồn thật](issues/50-doi-chieu-nghiep-vu-tren-tap-that.md) | 14, 26, 27, 36, 37, 39 + dữ liệu | Kiểm tình huống nhiều lượt, nhiều vế và thủ tục với nguồn đã xác minh. |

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
