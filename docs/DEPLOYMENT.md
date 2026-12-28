# Triển khai và vận hành

Trạng thái: **DRAFT** · Nhãn trạng thái theo [README](../README.md#quy-ước-trạng-thái-quyết-định).

Nội dung là PROPOSED trừ các mục ghi CONFIRMED. Hạ tầng của trường chưa được xác định (TBD); không giả định cấu hình phần cứng.

Giai đoạn luận văn chỉ xây dựng nguyên mẫu; triển khai tại trường thực hiện sau, khi hệ thống chạy ổn định (CONFIRMED, [SCOPE §5](SCOPE.md#5-giai-đoạn-dự-án-và-triển-khai)). Môi trường `production` và các hạng mục SSO, MFA, diễn tập khôi phục định kỳ, giám sát đầy đủ, SLA thuộc giai đoạn đó. Chính sách sao lưu hằng ngày nằm ở §4.

## 1. Mô hình triển khai

### 1.1. Giai đoạn luận văn (CONFIRMED 11/12/2026)

- **Laptop của tác giả** (Windows, Docker Desktop với WSL 2) chạy bằng Docker Compose: reverse proxy, web, `api` (module backend và module AI), `kg-builder`, PostgreSQL, Neo4j, embedding ([ADR-0004](adr/0004-hai-tien-trinh-ung-dung.md)).
- **Google Colab Pro** chỉ chạy `llm-server` (giao diện tương thích OpenAI), mở ra ngoài qua tunnel (ví dụ cloudflared).
- Khi phát triển, có thể thử luồng bằng API model chỉ với bộ dữ liệu thử nghiệm riêng được phép gửi ra ngoài ([ADR-0001](adr/0001-hai-che-do-mo-hinh.md)). Chỉ bật Colab khi chạy đánh giá và demo bằng local model.
- Truy cập: mặc định trên laptop hoặc trong LAN khi demo. Khi cần cho cán bộ dùng thử từ xa, mở tunnel HTTPS tạm thời tới reverse proxy rồi đóng sau đợt thử. Điều kiện khi mở: bắt buộc đăng nhập, rate limit ở reverse proxy, chỉ mở reverse proxy, không mở cổng Neo4j, PostgreSQL, embedding ra ngoài.
- Địa chỉ endpoint LLM nằm trong cấu hình vì đổi sau mỗi phiên Colab. Chuyển sang máy chủ trường chỉ cần đổi địa chỉ này.

Giới hạn của Colab (phiên ngắn, đổi URL, tải lại trọng số, điều khoản sử dụng): xem rủi ro K-20 trong [OPEN_QUESTIONS](OPEN_QUESTIONS.md). Dự phòng khi Colab trục trặc lúc demo: thuê VPS có GPU theo giờ (PROPOSED).

```mermaid
flowchart LR
    subgraph LAP["Laptop (Docker Compose)"]
        RP["reverse-proxy"] --> WEB["web"]
        RP --> AI["api<br/>(backend + AI)"]
        AI --> EMB["embedding"]
        AI --> PG[("postgres")]
        AI --> NEO[("neo4j blue/green")]
        KB["kg-builder"] --> NEO
        KB --> PG
        KB --> EMB
    end
    subgraph COLAB["Colab Pro"]
        LLM["llm-server"]
    end
    API["API model (chỉ test luồng)"]
    AI -- "tunnel" --> LLM
    AI -.-> API
```

### 1.2. Giai đoạn triển khai tại trường

Đề xuất **Docker Compose trên một hoặc vài máy chủ của trường**. Kubernetes không cần thiết ở quy mô này và tăng chi phí vận hành; chỉ cân nhắc nếu trường đã có cụm sẵn.

```mermaid
flowchart TB
    subgraph HOST["Máy chủ của trường"]
        subgraph EDGE["network: edge"]
            RP["reverse-proxy<br/>(Caddy / Nginx)"]
        end
        subgraph APPN["network: app"]
            AI["api (backend + AI)"]
            WEB["web (static)"]
        end
        subgraph INTN["network: internal (không ra Internet)"]
            KB["kg-builder"]
            LLM["llm-server"]
            EMB["embedding-server"]
            PG[("postgres")]
            NA[("neo4j-blue")]
            NB[("neo4j-green")]
            OBS["observability<br/>(metrics, traces)"]
        end
    end
    U["Người dùng"] --> RP
    RP --> WEB
    RP --> AI
    AI --> LLM
    AI --> EMB
    AI --> NA
    AI --> NB
    AI --> PG
    KB --> EMB
    KB --> NA
    KB --> NB
    KB --> PG
```

| Service | Ghi chú |
|---|---|
| `reverse-proxy` | TLS, rate limit, phục vụ web tĩnh hoặc chuyển tiếp |
| `api` | Python/FastAPI: module backend và module AI (LangGraph) chung tiến trình ([ADR-0003](adr/0003-backend-python-fastapi.md), [ADR-0004](adr/0004-hai-tien-trinh-ung-dung.md)) |
| `kg-builder` | Python; lấy job từ bảng job PostgreSQL |
| `llm-server` | vLLM, Ollama hoặc llama.cpp server; cần GPU (TBD) |
| `embedding-server` | Embedding và reranker |
| `postgres` | Chat DB, tài khoản, audit, checkpoint, registry; role theo tiến trình, schema theo module |
| `neo4j-blue`, `neo4j-green` | Hai instance Neo4j Community cho chiến lược release R1'; instance rảnh tắt khi không build |
| `observability` | Chỉ ở giai đoạn triển khai tại trường: OpenTelemetry Collector, Prometheus, Grafana; Langfuse (EXPERIMENTAL). Giai đoạn luận văn không có container này ([PERFORMANCE §6](PERFORMANCE.md#6-đo-lường)) |

## 2. Kích hoạt release với hai instance Neo4j (R1', [ADR-0005](adr/0005-release-hai-instance-neo4j.md))

1. Khởi động instance **không active** (bình thường tắt); Builder ghi release mới vào đó.
2. Builder xác minh tính hợp lệ, toàn vẹn và nhất quán của đồ thị (bắt buộc, [KG_BUILDER §4](KG_BUILDER.md#4-thành-phần)); LEGAL_OFFICER hoặc ADMIN xác nhận nội dung ([FUNCTIONAL_DESIGN §2.2](FUNCTIONAL_DESIGN.md#22-quyền-phê-duyệt-nghiệp-vụ)). Benchmark chưa là điều kiện chặn kích hoạt ([EVALUATION.md §7](EVALUATION.md#7-cổng-kiểm-tra-release)).
3. Kích hoạt: cập nhật con trỏ release active trong registry PostgreSQL.
4. AI Service đọc con trỏ khi bắt đầu mỗi run; run đang chạy giữ instance đã chọn đến khi xong.
5. Sau khi release mới chạy ổn, tắt instance cũ để tiết kiệm RAM (vẫn giữ volume).
6. Rollback: khởi động instance cũ rồi trỏ lại, miễn là instance đó chưa bị ghi đè.

Hệ quả: chỉ giữ được **một** release trước để rollback nhanh (vài giây); release cũ hơn phải dựng lại từ bản lưu snapshot (Neo4j không dump riêng, J-03). Chi tiết và các phương án khác ở [KG_BUILDER.md §6](KG_BUILDER.md#6-chiến-lược-graph-release).

## 3. Môi trường

| Môi trường | Mục đích | Mô hình |
|---|---|---|
| `development` | Laptop | API model chỉ với bộ thử riêng được phép gửi ra ngoài. Dùng local model trên Colab khi cần, chọn bằng cấu hình |
| `staging` | Kiểm thử tích hợp, đánh giá, demo | Local model trên Colab Pro qua tunnel |
| `production` | Vận hành tại trường (sau luận văn) | Chỉ local model, endpoint nội bộ; chặn egress |

Cấu hình qua biến môi trường và file cấu hình theo môi trường; secret không nằm trong repo hoặc image.

Kiểm thử đầu-cuối dùng môi trường tạm với PostgreSQL, Neo4j, registry và File Storage riêng. Không dùng chung volume, con trỏ active, thông tin kết nối hay bản sao lưu với môi trường phục vụ người dùng. Hủy môi trường sau test. CI mặc định dùng adapter mô hình giả, không gọi Cloud API.

Ghi chú cho máy phát triển Windows: chạy container có GPU NVIDIA cần Docker Desktop với backend WSL 2 và driver hỗ trợ ([Docker docs – GPU support](https://docs.docker.com/desktop/features/gpu/)).

## 4. Sao lưu và khôi phục

CONFIRMED (12/12/2026, J-03). Không dùng WAL. Không có module hay màn hình quản lý sao lưu. Script trong repo gọi công cụ có sẵn.

| Dữ liệu | Cách sao lưu | Khôi phục |
|---|---|---|
| PostgreSQL | `pg_dump -Fc` mỗi ngày, giữ 7 bản gần nhất. Mặc định này đổi được bằng cấu hình | Phục hồi cô lập từ bản đã giải mã, áp dụng lại yêu cầu xóa rồi mới mở truy cập |
| Snapshot và tệp nguồn của release cũ | Nén, mã hóa, lưu riêng. Không dùng vòng 7 bản hằng ngày. Giữ khi còn hội thoại trỏ tới `release_id`. Xóa khỏi vùng đang chạy chỉ sau khi bản lưu mở được (E-07) | Builder dựng lại Graph Release từ bản lưu |
| Neo4j | Không dump riêng. Vùng đang chạy giữ hai release gần nhất | Dựng lại từ snapshot |
| Trọng số mô hình | Giữ bản cục bộ kèm checksum | Không nằm trong lịch dump hằng ngày |
| Cấu hình không bí mật | Git | — |

- Script `backup` và `restore` dùng chung cho dump PostgreSQL và bản lưu snapshot. Không có màn hình quản lý. Job dọn dữ liệu hết hạn xóa bản lưu snapshot khi không còn hội thoại tham chiếu. Chi tiết lệnh để khi triển khai.
- Bản sao lưu được mã hóa bằng `age`, ghi ra thư mục hoặc ổ **ngoài** volume dữ liệu đang chạy.
- Khóa riêng của `age` không nằm trong volume PostgreSQL và không commit. Có một bản sao khóa ở nơi khác để giải mã khi khôi phục.

### Giữ hiệu lực yêu cầu xóa

**CONFIRMED (J-03).** Khôi phục từ bản sao cũ không được làm dữ liệu người dùng đã yêu cầu xóa xuất hiện trở lại. Dùng luồng xóa hiện có và hai script `backup`, `restore`. Không thêm module, tiến trình hay màn hình.

**Cách làm đề xuất (PROPOSED).** Dùng một nhật ký xóa chỉ ghi thêm ở vùng lưu trữ bền vững bên ngoài volume đang chạy và độc lập với các bản dump. Khởi tạo nhật ký rỗng lúc cài đặt, không tự tạo lại khi phục hồi. Giới hạn quyền đọc/ghi, mã hóa bản lưu. Nhật ký không chứa nội dung đã xóa.

1. **Khi xóa**, backend ghi bền vững định danh nội bộ của chủ sở hữu, phạm vi (hội thoại, một mục memory hoặc toàn bộ memory), định danh đích nếu cần và mốc xóa. Dùng ID hội thoại không tái sử dụng hoặc khóa loại memory ổn định trong namespace tài khoản. Ghi mốc xóa và thời điểm cập nhật memory theo cùng đồng hồ PostgreSQL. Xóa ngay theo [MEMORY §10](MEMORY.md#10-thời-hạn-lưu-trữ-và-dọn-dữ-liệu). Chỉ xác nhận thành công khi cả ghi dấu và xóa đều thành công. Thử lại an toàn nếu bị gián đoạn. Không đợi lần sao lưu kế tiếp mới ghi dấu.
2. **Khi sao lưu**, `backup` kiểm tra nhật ký và giữ nó ngoài vòng thay thế bản dump. Chỉ dọn dấu khi không còn bản sao nào có thể khôi phục dữ liệu tương ứng. Bản sao cũ có thể còn dữ liệu mã hóa cho tới khi hết hạn. Không chỉnh từng tệp dump.
3. **Khi khôi phục**, dừng API và worker để không có lượt đọc hoặc ghi mới. Dùng [`pg_restore --exit-on-error`](https://www.postgresql.org/docs/current/app-pgrestore.html) vào PostgreSQL cô lập. Không ghi đè nhật ký hiện hành bằng bản cũ. Áp dụng toàn bộ dấu còn giữ bằng thao tác xóa sẵn có, kể cả xóa checkpoint và dữ liệu phụ thuộc. Mục đã vắng thì bỏ qua. Với memory, chỉ xóa đúng chủ sở hữu và phạm vi có lần cập nhật không sau mốc xóa, giữ mục được tạo lại sau đó. Chạy tác vụ dọn dữ liệu hết hạn.
4. **Trước khi mở lại**, đối soát không còn dữ liệu thuộc phạm vi phải xóa. Thiếu, hỏng hoặc không xác nhận được nhật ký mới nhất, lỗi xóa hay đối soát sai đều phải dừng. Không mở truy cập cho tới khi xử lý xong.

**Ca kiểm tra.** Sao lưu hai tài khoản, xóa một hội thoại và các mục memory của một tài khoản sau lần sao lưu. Phục hồi bản cũ, chạy lại bước dọn hai lần. Kiểm tra không đọc, xuất hoặc resume được dữ liệu đã xóa, dữ liệu còn lại và tài khoản kia nguyên vẹn. Thử cả xóa toàn bộ memory rồi tạo lại cùng khóa trước một bản sao mới. Phục hồi bản mới phải giữ giá trị mới. Bỏ nhật ký phải khiến script dừng trước khi mở truy cập.

## 5. Vận hành

- **Health check** cho mọi service; `api` báo trạng thái model server, embedding server, Neo4j active.
- **Cảnh báo** khi: model server không phản hồi; hàng đợi đầy; tỷ lệ `UNAVAILABLE` tăng; đĩa gần đầy; build thất bại.
- **Cập nhật mô hình**: thêm model profile mới, đánh giá trên staging, đổi assignment; đổi model embedding kéo theo build release mới.
- **Cập nhật ứng dụng**: image có tag phiên bản; migration PostgreSQL chạy có kiểm soát; giữ image cũ để rollback.

## 6. CI

CONFIRMED (12/12/2026, J-04, cập nhật phạm vi ngày 28/12/2026). Dùng GitHub Actions, không có máy chủ CI riêng, không có Continuous Deployment. Triển khai làm thủ công.

[Workflow CI](../.github/workflows/ci.yml) chạy khi mở, mở lại hoặc cập nhật bất kỳ pull request nào và khi push vào `master`. Push lên nhánh khác hoặc tag không kích hoạt thêm lượt CI. Commit mới hủy lượt cũ trên cùng PR hoặc trên `master`. Mỗi lượt chạy đủ các bước dưới đây.

| Bước | Công cụ |
|---|---|
| Lint và kiểu | `ruff`, `mypy`; ESLint cho web |
| Test | `pytest`, kể cả fixture đầu-cuối cô lập và adapter mô hình giả |
| Kiểm tra build | `docker build` các image của hệ thống, không đẩy registry |
| Quét dependency | Dependabot của GitHub; `pip-audit` và `npm audit` trong workflow |

Workflow này không tải và không chạy LLM lớn. Bài kiểm tra cần model hoặc benchmark chạy bằng workflow riêng, kích hoạt khi cần, không nằm trong CI thường.

## 7. TBD

- Máy chủ, GPU, hệ điều hành, mạng của trường; có cho phép Docker hay không.
- Tên miền, chứng chỉ TLS, có truy cập từ ngoài mạng trường hay chỉ nội bộ hoặc VPN.
- Ai vận hành hệ thống sau khi bàn giao.

Phân phối mobile đã chốt (J-02): Android APK cài trực tiếp; chưa phát hành CH Play hoặc App Store; iOS để sau; địa chỉ Backend là cấu hình. Ký ứng dụng và cập nhật phiên bản xử lý ở giai đoạn triển khai ([TECH_STACK §7](TECH_STACK.md#7-mobile)).
