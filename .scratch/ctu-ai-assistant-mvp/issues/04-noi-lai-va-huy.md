# 04: Gửi lại, nối lại và dừng một lượt mà không chạy hai lần

Status: done

Blocked by: 02

Giai đoạn: P1

User story: 14, 32, 33, 34, 50, 58

**Mục tiêu.** Người dùng mất mạng vẫn theo dõi tiếp được. Chỉ lệnh dừng chủ động mới hủy suy luận đang chạy.

**Phạm vi.** API_DESIGN §4.2 và CODEBASE_DESIGN §4. Giữ sự kiện tạm trong RAM trong run và mặc định 30 giây sau khi xong, cấu hình được. Đối soát khi khởi động theo quyết định đã duyệt trong Comments.

**Chủ trì và giao diện.** `conversations` sở hữu tác vụ và ID sự kiện, `transport` nối lại bằng `Last-Event-ID`, `chat` có nút dừng gọi REST → `cancel_run`. Giữ phần ghi lịch sử độc lập với kết nối HTTP.

**Seam kiểm thử.** Seam 1. Hai client HTTP đọc SSE thật, dùng adapter giả biết chờ, đếm lần gọi, nhận hủy và trả kết quả muộn. Kiểm cả trường hợp đổi tài khoản.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 52 dừng và khôi phục, 55 thao tác chạm |
| Backend/Domain Owner | 04 chống trùng hai POST, đối soát, hàng đợi và vòng đời run |
| Integration Owner | 04 nối REST, SSE, dừng và [đối soát 201/202](../reviews/ticket-ownership-audit.md#doi-soat-04) |
| Acceptance Owner | 04 · S1 hai client, mất phản hồi, hủy, nối lại không chạy lặp |
| Dữ liệu và điều kiện kiểm | **Thử** · SSE thật, adapter chờ. 29 kiểm lại phần phiên. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [02](02-hoi-dap-dau-tien.md).
- Ticket phụ thuộc trực tiếp gồm [19](19-hoi-lam-ro-va-tiep-tuc.md), [49](49-truy-cap-thu-qua-https.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [52](52-ui-user.md), [55](55-ui-mobile.md).
- Phối hợp ngoài DAG với [29](29-cap-va-quan-ly-tai-khoan.md).

### Đối soát khi mất HTTP 201 hoặc 202

1. Giữ hai POST độc lập. Tạo khóa chống trùng riêng trước từng POST tạo hội thoại và gửi câu hỏi. Một hội thoại đã tạo có thể chưa có câu đầu.
2. Theo đúng chủ và thao tác, cùng khóa và cùng payload trả lại kết quả đã ghi nhận. Cùng khóa khác payload báo xung đột. Không tạo thêm hội thoại, tin nhắn, run hay lần suy luận.
3. Một GET đối soát chỉ đọc cho cả hai giao dịch. Xác thực, kiểm chủ rồi tra trạng thái yêu cầu và khôi phục `conversation_id` khi mất 201 hoặc `run_id` khi mất 202 nếu đã ghi nhận. Không tiết lộ giao dịch khác chủ, tạo dữ liệu hay gọi model. GET run hiện có chỉ dùng khi biết ID.
4. 52 hiển thị **chưa xác nhận** khi chưa rõ kết quả, cho đọc lại và không tự gửi lại. Không lộ khóa đối soát trong URL, log hay `history.state`. Khóa mã hóa của 29 có mục đích riêng.

Giữ SSE, nối lại, hủy, giới hạn đồng thời và mọi tiêu chí gốc. Kiểm hai client, mất phản hồi trước/sau khi ghi, F5, GET lỗi và hủy đua hoàn tất. Đếm riêng hai POST và lần gọi model, tách refresh. Kiểm lại với 52 sau khi có phiên của 29. Hợp đồng đối soát đã duyệt tại [API_DESIGN §4.2](../../../docs/API_DESIGN.md#42-vòng-đời-một-lượt-hỏi). Tác giả duyệt giữ bản băm khóa theo vòng đời dữ liệu tương ứng.

## Tiêu chí nghiệm thu

- [x] NFR-PF-02. Giới hạn số lượt suy luận đồng thời. Hàng đợi hữu hạn và giới hạn chờ là PROPOSED, giá trị cấu hình TBD. Đầy hoặc chờ quá hạn trả `UNAVAILABLE` kèm thông báo bận, khác `429` do rate limit. Hủy khi đang chờ không chạy model.

- [x] Gửi đồng thời cùng tài khoản, hội thoại, khóa và nội dung nhận cùng run, một tin nhắn và một lần xử lý. Cùng khóa khác nội dung báo xung đột. Không chia sẻ khóa xuyên tài khoản.
- [x] Mất mạng không hủy run. Nối lại lúc có sự kiện mới chỉ nhận ID lớn hơn mốc, không hụt hay nhân đôi. Mở thêm tab không làm tăng số lần gọi model.
- [x] Khi đã xong, tải lại đọc tin nhắn, trạng thái và trích dẫn nếu có từ lịch sử, kể cả sau khi bộ đệm hết hạn. Không lưu SSE dài hạn. Khởi động lại báo gián đoạn với run mất tác vụ, không tự chạy lại.
- [x] Hủy lặp an toàn, truyền hủy đến suy luận, nhả tài nguyên và lưu trạng thái thực thi. Khi hủy đua với hoàn tất chỉ một kết quả cuối thắng, chặn kết quả muộn. Không thêm trạng thái quyết định pháp lý. Người khác không hủy hoặc nối lại được.

## Comments

- Bắt đầu trên `codex/backend-04-run-lifecycle` từ `origin/master` tại `aedc71e` sau PR #9. 02 đã done. 29 phối hợp ngoài DAG.
- Tác giả duyệt bắt buộc hai khóa, GET đối soát qua header và hai kết quả `recorded` / `unknown`. Client 02 tạo hội thoại phải bổ sung khóa. Giữ bản băm theo vòng đời dữ liệu.
- Đã duyệt [kế hoạch](../evidence/04/plan.md). Giữ 202 khi quá tải, lưu UNAVAILABLE. Mặc định demo một lượt chạy, bốn chờ, chờ tối đa 30 giây, giữ đệm SSE thêm 30 giây. Hết đệm trả 410, restart ghi interrupted, hủy ghi cancelled. Không đặt SLA. Giữ nguyên văn năm tiêu chí gốc bên trên để đối chiếu.

### Functional Acceptance 04 · Đạt 5/5

[Bằng chứng, lệnh chạy và review](../evidence/04/results.md) · [Baseline](../evidence/04/baseline.md) · [Dừng và F5](../evidence/04/04-stopped.png)

1. Đầy và quá hạn đều giữ 202, lưu thông báo bận. Hủy khi chờ không gọi model, kể cả lúc nhả slot.
2. Hai HTTP client cùng khóa chỉ ghi một lần. Đối soát trong giao dịch trả unknown, sau commit trả đúng ID. Không đọc chéo chủ hoặc dùng chéo thao tác.
3. SSE thật nối từ ID 2, không thiếu hoặc lặp, không chạy model lần nữa.
4. Hết đệm và restart vẫn đọc đúng bản lưu. Đã kiểm rollback, lỗi ghi trạng thái và đối soát lỗi của 02. Chưa có căn cứ thật trong luồng 02.
5. REST Dừng hoạt động trên Web và giao diện Mobile. Chỉ một kết quả cuối khi đua commit, chặn adapter trả muộn.

Node 19/19, pytest 67/67, Playwright Compose 178/178. Production 5/5 Shell, 2/2 kiểm bản mẫu và 9/9 kiểm riêng giao dịch, điều hướng và phiên. Standards và Spec đã kiểm lại các lỗi đã sửa. Không còn Blocking, Major hoặc P2 đã biết thuộc 04.

Không nghiệm thu toàn hệ thống. Sau 29 kiểm lại khôi phục khóa qua F5 trong cùng phiên, refresh, đăng nhập mới cùng chủ, đổi tài khoản, đa tab và thu hồi khóa. Không thêm phụ thuộc 29. Chưa kiểm APK, trích dẫn nguồn thật hay lấy đủ cặp qua phân trang.

### Nghiệm thu độc lập trước merge

[Review, test hồi quy và migration 003](../evidence/04/results.md#nghiệm-thu-độc-lập-trước-merge). Standards và Spec đã kiểm lại sau sửa. Không còn Blocking, Major hay P2 đã biết. Giữ nguyên năm tiêu chí. Đạt 5/5 trong phạm vi 04.

Pytest 68/68, Node 19/19. Preview 182/182 và 1/1 ca chuyển trang khi thử lại. Production thử 5/5 Shell, 2/2 kiểm kênh và 9/9 giao dịch, phiên. 03 còn ready-for-agent. [Bốn nhóm kiểm sau 29](29-cap-va-quan-ly-tai-khoan.md#comments) còn mở, gồm khôi phục cùng phiên, thu hồi và đổi phiên, lỗi kho và riêng tư, năm bộ lọc của 52.

### Tích hợp Ticket 29 · 22/12/2026

Bàn giao đối soát cho 29 theo D1 và E1. Khóa chống trùng dạng rõ chỉ ở RAM. Trước mỗi POST, Web đợi IndexedDB hoàn tất ghi bản mã tối thiểu. F5 cùng phiên có thể mở lại sau xác thực. Khi mất 201 hoặc 202 chỉ GET đối soát, không tự POST. Giữ API và quyền theo chủ của 04. Xem [kết quả 29](../evidence/29/README.md) và [ADR-0006](../../../docs/adr/0006-khoi-phuc-phien-web.md).
