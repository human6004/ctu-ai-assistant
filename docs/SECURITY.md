# Bảo mật và quyền riêng tư

Trạng thái: **DRAFT** · Nhãn trạng thái theo [README](../README.md#quy-ước-trạng-thái-quyết-định).

## 1. Tài sản và ranh giới tin cậy

| Tài sản | Rủi ro chính |
|---|---|
| Hội thoại và dữ liệu cá nhân của cán bộ | Lộ, bị đọc trái phép, bị đưa vào nơi dùng chung |
| Knowledge Graph và release | Bị sửa trái phép, kích hoạt release sai |
| Tài khoản và phiên đăng nhập | Chiếm quyền, leo thang vai trò |
| Hạ tầng suy luận | Bị lạm dụng làm cạn tài nguyên |

```mermaid
flowchart LR
    subgraph PUB["Vùng không tin cậy"]
        CL["Mobile / Web"]
    end
    subgraph DMZ["Vùng biên"]
        RP["Reverse proxy<br/>TLS, rate limit"]
    end
    subgraph APP["Mạng ứng dụng"]
        BE["Tiến trình API<br/>(module backend + module AI)"]
    end
    subgraph INT["Mạng nội bộ"]
        KB["Builder worker"]
        LLM["Model servers"]
        PG[("PostgreSQL")]
        NEO[("Neo4j")]
    end
    CL --> RP --> BE
    BE --> PG
    BE --> LLM
    BE -- "read-only" --> NEO
    KB --> NEO
    KB --> PG
    KB --> LLM
```

Mọi dữ liệu từ client, từ văn bản và từ output của LLM đều được coi là không tin cậy.

## 2. Xác thực

| Mục | Đề xuất | Trạng thái |
|---|---|---|
| Phương thức | Tài khoản riêng của hệ thống; không có chức năng tự đăng ký; tài khoản ADMIN đầu tiên tạo sẵn khi cài đặt; ADMIN tạo tài khoản USER, LEGAL_OFFICER trên giao diện quản trị. SSO của CTU để giai đoạn triển khai tại trường ([SCOPE §5](SCOPE.md#5-giai-đoạn-dự-án-và-triển-khai)) | CONFIRMED (C-03) |
| Mật khẩu (nếu tự quản lý) | Băm bằng Argon2id theo [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) | PROPOSED |
| Phiên | Access token thời hạn ngắn; refresh token xoay vòng, lưu dạng băm, thu hồi được | PROPOSED |
| Bảo vệ đăng nhập | Giới hạn số lần thử, khóa tạm thời, ghi audit | PROPOSED |
| Tài khoản đặc quyền | Xác thực đa yếu tố cho LEGAL_OFFICER và ADMIN để giai đoạn triển khai tại trường | CONFIRMED (không làm ở giai đoạn luận văn) |
| Android | Plugin nội bộ giữ refresh token ở native, dùng Android Keystore. Access token và khóa khôi phục chỉ ở RAM | Tác giả duyệt phương án A trong [ADR-0007](adr/0007-phien-android.md) |
| Web | Refresh token trong cookie `HttpOnly`, `Secure`, `SameSite`; access token chỉ giữ trong bộ nhớ trang; chống CSRF cho endpoint dùng cookie | PROPOSED |

**Android trong Ticket 30.** Khóa AES-256 không xuất được nằm trong [Android Keystore](https://developer.android.com/privacy-and-security/keystore). Preferences riêng chỉ giữ origin, IV và bản mã GCM gắn với origin. Mất khóa hoặc sai xác thực thì bỏ bản mã. Khi máy chủ cũ ngoại tuyến, đổi đích xóa bí mật trên máy nhưng không thể thu hồi từ xa. Mất phản hồi sau xoay có thể buộc đăng nhập lại. Không ghi header phiên vào log. Không dùng cookie Web cho Android.

WebView chỉ mở trang trong gói. Plugin xác minh máy chủ qua HTTPS trước khi đổi và từ chối redirect. [Cấu hình mạng Android](https://developer.android.com/privacy-and-security/security-config) cấm cleartext. Chỉ bản debug có tệp CA thử mới dùng CA đó cho đúng `localhost`. Bản release dùng kho tin cậy hệ thống.

**Web trong Ticket 01 (PROPOSED).** Cookie làm mới dùng một lần. Các tab cùng nguồn dùng Web Locks để tuần tự hóa xác thực, xoay cookie, xác minh `GET /me` và gửi lại thao tác tối đa một lần. Token tạm chỉ dùng để lấy hồ sơ. Khi đăng nhập, Web so khớp email đã chuẩn hóa. Khi khôi phục một thao tác, Web so khớp UUID của chính lần đăng nhập, đã gắn với chủ hồ sơ, trước khi dùng token cho thao tác đó. Nếu không xác minh được, ẩn hồ sơ cũ và yêu cầu thử lại. Không tự gửi lại thao tác sau lỗi mạng.

BroadcastChannel chỉ gửi `signed-in`, `signed-out` hoặc `password-changed`. Đăng nhập bằng tài khoản khác cũng phát `signed-in`. Mỗi tab xóa phiên trong bộ nhớ và tự lấy hồ sơ mới khi nhận sự kiện đăng nhập. Nếu trình duyệt thiếu một trong hai API, kiểm tra chủ sở hữu và cơ chế từ chối token cũ vẫn áp dụng, nhưng việc phối hợp tức thời giữa các tab có thể bị hạn chế.

**Thu hồi và phục hồi trong Ticket 29.** [ADR-0006](adr/0006-khoi-phuc-phien-web.md) mô tả khóa và dữ liệu cục bộ. Đăng xuất thu hồi một phiên. Đổi mật khẩu, đổi vai trò hoặc khóa thu hồi mọi phiên của đích cùng giao dịch. Mở khóa không phục hồi phiên. Backend kiểm trạng thái phiên trước khi ghi giao dịch hội thoại và khi phát từng sự kiện SSE, kể cả heartbeat. Thu hồi không hủy run đã nhận. Tab kiểm lại khi hiện trang, quay lại từ nền, nối mạng và theo lịch 60 giây. Trình duyệt có thể trì hoãn bộ hẹn giờ. Tab khác có thể còn dữ liệu đã đọc trong thời gian chưa nhận tín hiệu hoặc đang ngoại tuyến. Phiên không còn hiệu lực không được cấp lại khóa.

**Điều kiện hỏi đáp.** Khi gắn các tuyến REST và SSE của Ticket 02, dùng `Depends(identity.require_consent)` để lấy hồ sơ từ phiên. Thiếu xác thực trả `401`, chưa có `terms_accepted_at` trả `403` cho mọi vai trò trước khi tạo lượt hoặc mở luồng. Điều kiện này không áp dụng cho API hồ sơ, đồng ý, đổi mật khẩu và đăng xuất. Trên Web, lần đầu chỉ hiện thông báo với hai lựa chọn đồng ý hoặc đăng xuất. Ticket 01 kiểm tra điều kiện qua một tuyến chỉ có trong kiểm thử.

## 3. Phân quyền

**Phân quyền theo vai trò** (RBAC) cho chức năng; không phân quyền theo từng văn bản ([ADR-0002](adr/0002-khong-phan-quyen-van-ban.md)). Quyền sử dụng chức năng, quyền phê duyệt nghiệp vụ và quyền truy cập dữ liệu cá nhân được tách riêng; ma trận đầy đủ ở [FUNCTIONAL_DESIGN.md §2](FUNCTIONAL_DESIGN.md#2-phân-quyền).

### 3.1. Vai trò

| Vai trò | Được phép | Không được phép | Trạng thái |
|---|---|---|---|
| USER | Hỏi đáp và tra cứu trên web và mobile; quản lý hội thoại và memory của mình; xem nguồn; gửi phản hồi | Mọi chức năng quản lý | CONFIRMED |
| LEGAL_OFFICER | Như USER; quản lý, kiểm tra, cập nhật văn bản, metadata, phiên bản, hiệu lực, quan hệ; xem phản hồi được gửi; chạy Builder và xác nhận nội dung release | Quản trị hệ thống, quản lý tài khoản, cấu hình AI | CONFIRMED |
| ADMIN | Đầy đủ chức năng: mọi chức năng của LEGAL_OFFICER cùng quản lý tài khoản, vai trò, đơn vị; vận hành build và release; cấu hình hệ thống và model profile; giám sát, sao lưu, audit | Đọc hội thoại hoặc dữ liệu cá nhân khi không có chính sách kiểm soát | CONFIRMED |

Quyền phê duyệt và phát hành release (CONFIRMED): LEGAL_OFFICER hoặc ADMIN xác nhận nội dung; chỉ ADMIN kích hoạt và rollback; một người được làm cả hai bước ở giai đoạn luận văn ([FUNCTIONAL_DESIGN.md §2.2](FUNCTIONAL_DESIGN.md#22-quyền-phê-duyệt-nghiệp-vụ)).

### 3.2. Quyền xem văn bản

CONFIRMED ([ADR-0002](adr/0002-khong-phan-quyen-van-ban.md)): mọi người dùng đã đăng nhập xem được mọi văn bản đã phát hành, nên không có mức truy cập theo văn bản. Tiền đề: chỉ tài liệu được phép phổ biến cho toàn bộ người dùng hệ thống mới vào Graph Release (gồm cả tài liệu nội bộ được phép phổ biến). Tài liệu bị hạn chế hoặc chưa xác định quyền sử dụng bị Builder loại ở bước tiếp nhận; metadata chỉ hiển thị nếu được phép công bố (CONFIRMED 11/12/2026, K-19).

### 3.3. Quyền với dữ liệu cá nhân, hội thoại và memory

Xem [MEMORY.md §8](MEMORY.md#8-quyền-truy-cập-dữ-liệu-cá-nhân). Tóm tắt: chỉ chủ sở hữu đọc được hội thoại và memory của mình; ADMIN không đọc mặc định; không có truy cập ngoại lệ trong phiên bản đầu (CONFIRMED hướng, G-04).

## 4. Ngữ cảnh người dùng gửi sang AI Service

PROPOSED (theo [ADR-0004](adr/0004-hai-tien-trinh-ung-dung.md), module AI chạy chung tiến trình với module backend):

1. Module backend tạo `user_context` (định danh người dùng, đơn vị, chức danh) từ phiên đăng nhập đã xác thực và truyền cho module AI trong tiến trình. Không nhận định danh người dùng từ body của client; không cần ký.
2. Module AI dùng `user_context` để cách ly checkpoint và memory theo người dùng và làm gợi ý phạm vi áp dụng. `user_context` không dùng để lọc văn bản.
3. Kiểm thử tự động: một tài khoản không đọc được hội thoại, checkpoint hoặc memory của tài khoản khác (xem [EVALUATION.md](EVALUATION.md)).

## 5. Bảo mật dịch vụ và dữ liệu

| Biện pháp | Mô tả | Trạng thái |
|---|---|---|
| Phân vùng mạng | Chỉ reverse proxy lộ ra ngoài; Builder, model server, cơ sở dữ liệu ở mạng nội bộ. Module AI chung tiến trình API nên không cách ly mạng với phần nhận request; bù bằng kỷ luật module (kiểm tra import trong CI) và truy vấn Neo4j đã đăng ký ([ADR-0004](adr/0004-hai-tien-trinh-ung-dung.md)) | PROPOSED |
| Chặn egress | Khi triển khai tại trường, container `api` và Builder không truy cập Internet (chỉ nhận kết nối vào qua reverse proxy); bảo đảm không gửi dữ liệu ra cloud | PROPOSED |
| TLS | Bắt buộc ở biên; nội bộ TBD theo hạ tầng | PROPOSED |
| Secret | Không đưa vào image hoặc repo; dùng Docker secrets hoặc biến môi trường được bảo vệ | PROPOSED |
| PostgreSQL | Mỗi tiến trình một role (API, Builder); trong tiến trình API, module backend và module AI tách schema (`app`, `ai`) và chỉ truy cập qua repository của mình | PROPOSED |
| Neo4j | Neo4j Community không có phân quyền theo vai trò chi tiết (tính năng của Enterprise). AI Service chỉ chạy truy vấn trong giao dịch đọc (read transaction), chỉ dùng mẫu truy vấn đã đăng ký; với chiến lược release R1' ([ADR-0005](adr/0005-release-hai-instance-neo4j.md)), AI chỉ kết nối tới instance đang active, Builder ghi vào instance staging | PROPOSED |
| Mã hóa lúc lưu | Mã hóa ổ đĩa hoặc volume (PROPOSED); nội dung tin nhắn, giá trị memory và checkpoint mã hóa ở mức ứng dụng ([MEMORY §7](MEMORY.md#7-thông-tin-nhạy-cảm-và-mã-hóa)) | PROPOSED (volume), CONFIRMED hướng (mức ứng dụng, G-01) |
| Sao lưu | Bản sao lưu mã hóa bằng `age`, lưu ngoài volume đang chạy; khóa riêng không nằm cùng dữ liệu và không commit (J-03). Áp dụng lại yêu cầu xóa trước khi mở truy cập theo [DEPLOYMENT §4](DEPLOYMENT.md#4-sao-lưu-và-khôi-phục) | CONFIRMED |

## 6. An toàn LLM và agent

Đối chiếu với [OWASP Top 10 for LLM Applications 2025](https://genai.owasp.org/llm-top-10/):

| Rủi ro OWASP | Áp dụng cho hệ thống | Biện pháp đề xuất |
|---|---|---|
| LLM01 Prompt Injection | Câu hỏi người dùng; nội dung văn bản trong ngữ cảnh (gián tiếp) | Tách rõ chỉ thị hệ thống và dữ liệu; căn cứ đặt trong khối dữ liệu có đánh dấu; công cụ chỉ đọc; quyết định quan trọng do code; kiểm tra output |
| LLM02 Sensitive Information Disclosure | Lộ hội thoại, memory của người khác | Thread và memory tách theo người dùng (§4); che dữ liệu trong log |
| LLM03 Supply Chain | Trọng số mô hình, image, thư viện | Chỉ tải mô hình từ nguồn chính thức, ghi checksum và giấy phép; ghim phiên bản; quét dependency |
| LLM04 Data and Model Poisoning | Văn bản sai hoặc bị sửa đi vào KG | Kiểm tra snapshot, kiểm tra nội dung bởi LEGAL_OFFICER hoặc ADMIN, release bất biến, diff trước kích hoạt |
| LLM05 Improper Output Handling | Output LLM được render hoặc dùng làm tham số | Render dạng văn bản an toàn (escape Markdown/HTML); không thực thi output; validate structured output bằng schema |
| LLM06 Excessive Agency | Agent có công cụ ghi hoặc truy vấn tự do | Mọi công cụ chỉ đọc; không sinh Cypher tự do; allowlist; hạn mức |
| LLM07 System Prompt Leakage | Prompt chứa thông tin cấu hình | Không đặt secret, quy tắc phân quyền hay dữ liệu nhạy cảm trong prompt |
| LLM08 Vector and Embedding Weaknesses | Dữ liệu cá nhân lẫn vào index dùng chung | Index chỉ chứa văn bản đã phát hành; không trộn dữ liệu cá nhân |
| LLM09 Misinformation | Trả lời sai, trích dẫn không tồn tại | Kiểm chứng trước khi hiển thị, kiểm xác định, ABSTAIN khi thiếu căn cứ, trích dẫn do hệ thống gắn |
| LLM10 Unbounded Consumption | Câu hỏi rất dài, vòng lặp, spam | Rate limit, giới hạn độ dài đầu vào, hạn mức token và thời gian, hàng đợi có giới hạn |

Bộ kiểm thử prompt injection (trực tiếp và gián tiếp) là một phần của đánh giá (PROPOSED).

## 7. Audit log

Trong Ticket 01, `actor` là ID đã xác thực hoặc `anonymous`. Khi đăng nhập thất bại, tài khoản được thử chỉ là `target` nếu nhận diện được, nếu không ghi `account`. Khi đổi mật khẩu của chính mình, `actor` và `target` cùng là ID người dùng, kể cả lỗi kiểm tra đầu vào có phiên hợp lệ. Không ghi email, mật khẩu hoặc token vào các trường này.

Ghi bất biến (chỉ thêm) cho các hành động (PROPOSED): đăng nhập, đổi mật khẩu; thay đổi tài khoản và vai trò; thay đổi văn bản và metadata; tạo build, phê duyệt, kích hoạt, rollback release; thay đổi cấu hình hệ thống và model profile. Phiên bản đầu không có truy cập ngoại lệ vào dữ liệu hội thoại (G-04); nếu sau này bổ sung thì mọi lần truy cập phải ghi audit. Mỗi bản ghi gồm: ai, khi nào, hành động, đối tượng, kết quả, `request_id`. Audit log không chứa nội dung hội thoại.

## 8. Dữ liệu cá nhân

### 8.1. Căn cứ pháp lý

| Văn bản | Ghi chú |
|---|---|
| Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15 | Hiệu lực từ 01/01/2026 |
| Nghị định 356/2025/NĐ-CP | Quy định chi tiết Luật Bảo vệ dữ liệu cá nhân |

Hệ thống chỉ hiện thực **thông báo và xin đồng ý ở mức cần thiết** theo các văn bản trên, không xây module Consent Management riêng (CONFIRMED 12/12/2026, G-01).

### 8.2. Biện pháp trong hệ thống

CONFIRMED (12/12/2026, G-01): ưu tiên tự động hóa; tận dụng thư viện có sẵn.

| Nguyên tắc | Biện pháp | Trạng thái |
|---|---|---|
| Tối thiểu hóa | Chỉ lưu thông tin tài khoản cần thiết; LTM chỉ ghi loại trong danh sách được phép ([MEMORY §6.2](MEMORY.md#62-phạm-vi-ghi-nhớ-g-07)) | CONFIRMED |
| Minh bạch | Thông báo xử lý dữ liệu khi đăng nhập lần đầu (mục đích, loại dữ liệu, thời hạn, quyền xem/xuất/xóa); ghi nhận đã chấp nhận trên hồ sơ tài khoản | CONFIRMED hướng |
| Memory tự động | STM và LTM tự chạy; không xác nhận từng lần ghi nhớ; không module Memory Control | CONFIRMED |
| Quyền dữ liệu | Xem, xuất, xóa lịch sử hội thoại; xem và xóa memory — nằm trong **Cài đặt tài khoản**, không giao diện quyền riêng tư riêng | CONFIRMED |
| Thời hạn lưu | Job backend dọn theo cấu hình ([MEMORY §10](MEMORY.md#10-thời-hạn-lưu-trữ-và-dọn-dữ-liệu)) | CONFIRMED hướng |
| Mã hóa và cách ly | Mã hóa nội dung hội thoại/memory/checkpoint khi lưu; TLS khi truyền; mọi truy vấn lọc theo `user_id` | CONFIRMED hướng |
| Che log/trace | Tự động che mẫu nhạy cảm; vết run không chứa nội dung hội thoại | CONFIRMED hướng |
| Audit | Audit log ở backend cho hành động tài khoản và quản trị; không chứa nội dung hội thoại | CONFIRMED |
| ADMIN | Không mặc định đọc nội dung hội thoại/memory | CONFIRMED |
| Cloud API | Chỉ dùng bộ dữ liệu thử nghiệm riêng được phép gửi ra ngoài (A-06, K-17, K-19) | CONFIRMED |
| Không đưa vào KG | Hội thoại, memory, dữ liệu cá nhân không vào Knowledge Graph | CONFIRMED |
| Không dùng cho đánh giá, huấn luyện | Hội thoại phát sinh trên hệ thống và Memory cá nhân không vào tập đánh giá hay dữ liệu huấn luyện; chỉ thu chỉ số vận hành không chứa nội dung ([MEMORY §7](MEMORY.md#7-thông-tin-nhạy-cảm-và-mã-hóa)) | CONFIRMED (G-05) |
| Xử lý tại chỗ | Chạy chính bằng mô hình local | CONFIRMED (local-first) |

## 9. Bảo mật trong phát triển

- Chỉ test Cloud API với bộ dữ liệu thử nghiệm riêng được phép gửi ra ngoài, gồm cả nội dung lấy từ retrieval và ngữ cảnh. Không nối cấu hình này với nguồn đang phục vụ, dữ liệu tài khoản, hội thoại hay memory thật. Không suy quyền gửi từ quyền phổ biến nội bộ. Dùng cấu hình và kho thử riêng, không thêm module phân quyền ([ADR-0001](adr/0001-hai-che-do-mo-hinh.md), CONFIRMED).
- Không commit secret; dùng file mẫu cấu hình.
- Quét dependency trong GitHub Actions bằng Dependabot, `pip-audit` và `npm audit`. Workflow mặc định kiểm tra image build được, không chạy LLM lớn (J-04).

## 10. TBD

- Nội dung cụ thể của thông báo lần đầu (câu chữ).
- Chuyển audit log hết hạn sang lưu trữ lạnh khi có hạ tầng.
