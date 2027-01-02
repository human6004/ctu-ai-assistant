# Vận hành và kiểm thử

## Khởi động và nâng cấp

Làm theo [hướng dẫn chạy Web](../README.md#chạy-web-trên-windows) từ gốc repo. [Script khởi động](../deploy/start.ps1) tạo bí mật cho bản cài mới và gọi Compose. Khi đã có dữ liệu, script dừng nếu thiếu tệp khóa tương ứng. Hãy khôi phục đúng bộ khóa trước khi chạy lại. Compose chỉ công bố cổng HTTPS của [Caddy](../deploy/Caddyfile) trên `127.0.0.1` với tên `localhost`. Script không cài CA vào Windows. Để đối chiếu chứng chỉ, xuất riêng chứng chỉ gốc công khai của project đang chạy.

```powershell
docker compose -f deploy/compose.yaml cp proxy:/data/caddy/pki/authorities/local/root.crt .secrets/ctu-local.crt
```

Chỉ tin cậy CA sau khi xác minh đúng môi trường. Không chia sẻ khóa riêng. Khi nâng cấp, sao lưu trước rồi chạy lại `deploy/start.ps1` với đúng project, volume và thư mục bí mật. Các worktree dùng cùng tên project mặc định `ctu-ai-assistant`. Muốn cài độc lập, đặt riêng tên project, cổng và thư mục bí mật trước lần chạy đầu.

- Dùng `pwsh -File .\deploy\start.ps1 -Ollama` cho Ollama cục bộ trên cổng 11434 hoặc `-AI` khi tự quản lý máy chủ model. Có thể thêm `-NoBuild` nếu image đúng phiên bản đã có sẵn. Đã có `.secrets/ai.env` hoặc volume Neo4j thì script tự bật AI. Đặt `CTU_PORT` trong `ai.env` để giữ cổng HTTPS riêng, biến trong PowerShell có ưu tiên cao hơn.
- Nếu có bộ volume đã chuyển mang tiền tố `<project>_daily_`, script tự ghép [daily.yaml](../deploy/daily.yaml) và chỉ dùng đúng sáu volume ngoài Compose. Không đổi tên hay xóa volume cũ. Dùng cùng bộ tệp Compose và `--env-file` khi thao tác thủ công.
- Giữ `pg_password` và `api_password` khớp cơ sở dữ liệu. `admin_password` chỉ dùng khi tạo ADMIN đầu tiên. Không đưa `.secrets/` vào Git.
- Khi nâng cấp, setup áp dụng migration 017–019. Với `-AI`, lưu riêng `model_key` để giải mã cấu hình model trong PostgreSQL. Mất `message_key` làm mất khả năng giải mã dữ liệu cũ, gồm tin nhắn và checkpoint. Mất `session_key` làm mất khả năng đọc trạng thái Web đã mã hóa. Không để script tạo khóa khác cho một kho dữ liệu cũ.
- Giữ cả ba volume `pgdata`, `deletions` và `certs`. Khi dừng, không dùng `--volumes` vì tùy chọn này xóa cả dữ liệu của project. Nếu khởi động lỗi, xem `docker compose -f deploy/compose.yaml ps -a` và kiểm tra `setup` trước API. `setup` phải kết thúc thành công.

## Cấu hình hiện tại

Đặt biến trong PowerShell trước khi chạy script. Giá trị dưới đây lấy từ [Compose](../deploy/compose.yaml). Thời gian tính bằng giây.

| Biến | Mặc định và ý nghĩa |
| --- | --- |
| `CTU_PORT`, `CTU_SECRET_DIR`, `ADMIN_EMAIL` | `8443`, `../.secrets` tính từ `deploy/`, `admin@example.org` |
| `IP_LIMIT`, `ACCOUNT_LIMIT`, `WINDOW_SECONDS` | 120 yêu cầu mỗi IP và 60 mỗi tài khoản trong 60 giây. Đăng xuất vẫn kiểm IP và CSRF trên Web. |
| `FAILED_LIMIT`, `LOCK_SECONDS` | 5 lần sai mật khẩu trong 300 giây sẽ khóa tạm 300 giây tính từ lần sai thứ năm. |
| `RUN_CONCURRENCY`, `RUN_QUEUE_SIZE`, `RUN_QUEUE_SECONDS` | 1 lượt đang xử lý, 4 lượt chờ, chờ tối đa 30 giây. Một câu hỏi tối đa 2.000 ký tự. |
| `SSE_HEARTBEAT_SECONDS`, `SSE_KEEP_SECONDS` | Gửi tín hiệu sau 5 giây im lặng, giữ tạm sự kiện 30 giây sau khi kết thúc. |
| `MODEL_TIMEOUT_SECONDS`, `CLARIFY_TIMEOUT_SECONDS`, `APP_TIMEZONE` | Chờ model 30 giây, chờ bổ sung dữ kiện 300 giây, múi giờ `Asia/Ho_Chi_Minh`. |

## Phiên, quyền và dữ liệu riêng

- [Backend](../src/ctu_assistant/backend/identity.py) kiểm phiên, đồng ý xử lý dữ liệu, chủ sở hữu và quyền. Mật khẩu mới dài 15–256 ký tự. Các API trong `/knowledge` dùng bộ đếm riêng theo IP và tài khoản, cùng ngưỡng với phần còn lại. Đọc trang và theo dõi tiến độ không tiêu hết lượt xác minh phiên. Access token có hạn 10 phút, refresh token 7 ngày và được xoay khi làm mới. Đăng xuất kết thúc phiên hiện tại. Đổi mật khẩu, đổi vai trò hoặc khóa tài khoản sẽ thu hồi mọi phiên của tài khoản đó.
- Web máy tính hỗ trợ cả ba vai trò. Android và Web điện thoại chỉ cấp phiên USER. API ràng buộc kênh vào token, kiểm vai trò khi đăng nhập, xoay phiên và truy cập. Web kết hợp tín hiệu nền tảng, cảm ứng, Client Hints và User-Agent. Trình duyệt che hoặc giả toàn bộ tín hiệu có thể được nhận là máy tính. Thu hẹp cửa sổ chỉ đổi bố cục.
- Web dùng cookie refresh `HttpOnly`, `Secure`, `SameSite=Strict` và kiểm nguồn yêu cầu. [IndexedDB](../client/src/transport/sessionVault.ts) giữ biên nhận chống trùng đã mã hóa theo phiên. Khóa giải mã chỉ ở RAM. Nếu lưu biên nhận thất bại, sửa quyền lưu trước khi gửi. Mất phản hồi xoay cookie có thể buộc đăng nhập lại.
- [Plugin Android](../client/android/app/src/main/java/vn/edu/ctu/assistant/) giữ refresh token ở native, mã hóa bằng khóa trong Android Keystore và gắn với máy chủ. Không chuyển refresh token cho JavaScript. Đăng xuất trước khi đổi máy chủ.
- Chỉ chủ tài khoản được đọc, đổi tên, xóa và xuất hội thoại của mình. Xóa mục nhớ không xóa hội thoại gốc. Quyền pháp chế hay ADMIN không cho phép đọc hội thoại riêng của người khác. Hồ sơ tự khai hỗ trợ xét điều kiện, không cấp quyền. Quyền duyệt và đổi bản nằm trong [quy trình phát hành](KNOWLEDGE_GRAPH.md#dựng-và-phát-hành-an-toàn).
- Dùng `X-Request-ID` để tra sự cố. ADMIN có thể lọc **Nhật ký hoạt động** theo mã yêu cầu, người thao tác, đối tượng, hành động, kết quả và ngày Việt Nam. Không ghi token, câu hỏi, prompt hay nội dung riêng vào log kỹ thuật. Không dùng hội thoại thật để huấn luyện hoặc làm dữ liệu thử. Báo sai chỉ chia sẻ lượt đã chọn, ghi chú và căn cứ theo bản tri thức gắn với lượt. Pháp chế nhận lỗi nội dung và căn cứ. ADMIN nhận thêm lỗi hệ thống và góp ý khác.

## Model và kho tri thức

### Chạy trên laptop

Cần Docker Desktop chạy Linux containers, [Ollama](https://docs.ollama.com/faq), PowerShell và `uv` cho tiện ích phát hành. Giữ một thư mục chạy ổn định cùng bộ bí mật và volume. Nhánh AI giữ hai Neo4j chạy đồng thời. Đảm bảo đủ RAM, dung lượng và kiểm tra cổng trống. Để dùng CPU, chạy Ollama trên máy không có GPU hoặc đặt `CUDA_VISIBLE_DEVICES=-1` trước khi khởi động Ollama trên máy NVIDIA.

Nếu chưa có server Ollama riêng, mở một cửa sổ PowerShell và chạy như sau. Nếu đã có server, dùng cổng của nó và đảm bảo chỉ dùng model cục bộ, tắt cloud. Không công bố Ollama ra mạng.

```powershell
$env:OLLAMA_NO_CLOUD='1'
$env:OLLAMA_HOST='127.0.0.1:11434'
$env:OLLAMA_CONTEXT_LENGTH='8192'
ollama serve
```

Trong cửa sổ khác, từ gốc repo, giữ cùng các biến và `$dc` cho mọi thao tác. Khi dùng cổng Ollama khác, sửa cả hai URL trong `.secrets/ai.env` và đặt `OLLAMA_HOST` tương ứng trước khi tải model.

```powershell
ollama pull qwen3.5:4b
ollama pull qwen3-embedding:0.6b
New-Item -ItemType Directory -Force -Path .secrets | Out-Null
if (-not (Test-Path -LiteralPath .secrets/ai.env)) {
    Copy-Item -LiteralPath deploy/ai.env.example -Destination .secrets/ai.env
}
# Dừng ở đây để duyệt đích theo hướng dẫn bên dưới trước khi chạy lần đầu.
$dc=@('compose','-f','deploy/compose.yaml','-f','deploy/ai.yaml','--env-file','.secrets/ai.env')
if (docker volume ls -q --filter name=^ctu-ai-assistant_daily_pgdata$) { $dc += @('-f','deploy/daily.yaml') }
& .\deploy\start.ps1 -AI
docker @dc ps -a
docker @dc cp proxy:/data/caddy/pki/authorities/local/root.crt .secrets/ctu-local.crt
```

File mẫu khóa gửi dữ liệu. Nếu đã xác minh cả hai model chạy trên máy của mình, không chuyển tiếp, đặt `LLM_ACCESS=trusted@http://host.docker.internal:11434/v1` và `EMBEDDING_ACCESS=trusted@http://host.docker.internal:11434/v1` trước khi khởi động. Thay cổng theo máy cho cả URL và quyền. Nếu dùng file cũ, đối chiếu lại các dòng `*_ACCESS` và `LLM_REASONING_EFFORT` với mẫu. Các biến nhà cung cấp và danh sách hash cũ không cấp quyền. Nếu chưa cấp quyền, Agent không gọi LLM và Builder không gửi bản trích.

Kiểm tra `setup` kết thúc mã 0 và worker đang chạy. Đăng nhập Web theo URL script in ra, xác minh CA và hoàn tất đồng ý xử lý dữ liệu. Để nhập tài liệu, vào **Quản trị → Quản lý tri thức** trên máy tính và làm theo [luồng biên tập và phát hành](KNOWLEDGE_GRAPH.md). PostgreSQL và volume `sources` phải được sao lưu cùng nhau để giữ bản gốc và lịch sử.

Nếu dùng bản trích mẫu qua CLI, sau khi đối chiếu [nguồn và quyền](KNOWLEDGE_GRAPH.md#hiện-có), đăng ký bản trích từ máy quản trị. Chỉ chạy bước nhập một lần cho mỗi snapshot muốn tạo.

```powershell
$OutputEncoding=[Text.UTF8Encoding]::new($false)
Get-Content -LiteralPath examples/bo-luat-lao-dong.json -Raw -Encoding UTF8 |
    docker @dc run --rm -T --no-deps setup python -m ctu_assistant.worker register
```

Thay từng mã bên dưới bằng UUID nhận được ở bước trước. [Tiện ích phát hành](../deploy/release.py) dùng HTTPS và CA vừa xuất, hỏi mật khẩu ẩn, hỗ trợ `--email`. Chỉ nhấn Enter nếu ADMIN vẫn dùng mật khẩu ban đầu. Kiểm tra từng phản hồi trước khi chạy lệnh tiếp theo.

```powershell
uv run --locked python deploy/release.py build SNAPSHOT_ID
uv run --locked python deploy/release.py status JOB_ID
```

Nếu đích còn giữ bản dự phòng, chỉ thêm `--replace-backup RELEASE_ID` vào lệnh build khi chấp nhận phải dựng lại bản đó từ snapshot để khôi phục. Chờ `Verified`, đọc báo cáo, kiểm hash, thay đổi, model, hai vector và các phép kiểm. Dùng `staging.release_id` để duyệt. Chỉ ADMIN được kích hoạt sau khi có `Approved`.

```powershell
uv run --locked python deploy/release.py approve RELEASE_ID
uv run --locked python deploy/release.py activate RELEASE_ID
```

Khi `Active`, thử “Trích nguyên văn Điều 110 của Bộ luật Lao động 45/2019/QH14” rồi hỏi bằng cách diễn đạt khác trong hội thoại mới. Mở đoạn nguồn, tải lại và đối chiếu lại. Xem các bước tìm bằng `docker @dc logs api | Select-String -SimpleMatch '"tool":'`. Khi cần, dùng `rollback RELEASE_ID` với bản cũ còn nguyên đích và đã kiểm. Dừng bằng `docker @dc down`. Giữ cả volume `sources`, `blue`, `green` và các khóa tương ứng. API không cần Docker socket.

API dùng `EXPLAIN` để chuẩn bị truy vấn nguồn, liên kết và hiệu lực khi khởi động với hai graph, trước khi kích hoạt và khi khôi phục. Bước này không lưu kết quả. Nếu Neo4j khởi động lại riêng, câu đầu vẫn có thể chậm.

### Đổi model hoặc nơi chạy

Khởi tạo từ [ai.env.example](../deploy/ai.env.example) trong `.secrets/ai.env`. ADMIN vào **Quản lý AI**, chọn đích được phép, kiểm tra rồi áp dụng. Từng mục đã lưu dùng bản mã hóa trong PostgreSQL thay cho giá trị khởi tạo. API và worker dùng cấu hình mới từ lượt hoặc việc tiếp theo. Sao chép chatbot sang phân tích tài liệu là sao chép một lần, cần quyền riêng ở `DOCUMENT_LLM_ACCESS`. Khi đổi URL phải nhập lại khóa hoặc chọn không dùng khóa.

Quyền gửi dữ liệu vẫn do máy chủ quản lý. Mỗi biến `*_ACCESS` có thể liệt kê nhiều đích cách nhau bằng khoảng trắng. Khi thay quyền, chờ xử lý xong và chạy lại `deploy/start.ps1 -AI` để nạp môi trường. Chế độ thử công khai chỉ kiểm danh mục model khi lưu. Với đích tin cậy, chatbot phải gọi được công cụ và trả đúng JSON Schema. Tesseract kiểm ngôn ngữ và phân vùng trên ảnh thử.

 Giao thức chung là OpenAI-compatible. Ollama, vLLM, llama.cpp hay dịch vụ ngoài đều cần kiểm đúng model và tính năng. Không có lựa chọn nhà cung cấp dự phòng.

| Cấu hình | Cách đặt |
| --- | --- |
| `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY` | Gốc API thường kết thúc bằng `/v1`, ID chính xác, khóa Bearer nếu cần. Bỏ trống URL để tắt LLM. |
| `EMBEDDING_BASE_URL`, `EMBEDDING_MODEL`, `EMBEDDING_API_KEY`, `EMBEDDING_DIMENSION` | Endpoint tự vận hành riêng, hỗ trợ `/embeddings`. Kiểm ID, số chiều, giá trị hữu hạn và chuẩn hóa L2. |
| `LLM_ACCESS`, `EMBEDDING_ACCESS` | Duyệt riêng từng đích theo các chế độ bên dưới. URL phải khớp URL cấu hình, không có dấu gạch chéo cuối. Đổi URL mà chưa duyệt lại sẽ chặn gửi. |
| `MODEL_TIMEOUT_SECONDS`, `LLM_REASONING_EFFORT` | Ngân sách thời gian mỗi lượt, mẫu 90 giây. Chỉ đặt effort khi model hỗ trợ. Mẫu dùng `none` cho model đã thử, xóa giá trị khi đổi model. |

- **Môi trường riêng.** Chỉ dùng `trusted@URL` với máy tự vận hành đã kiểm đường xử lý và được phép nhận toàn bộ dữ liệu tương ứng. Builder chỉ gửi văn bản tới đích embedding tin cậy. Được để trống khóa nếu máy chủ nội bộ không yêu cầu. Địa chỉ loopback hoặc `host.docker.internal` cho phép dùng HTTP trong máy, không xác nhận nơi xử lý. Các địa chỉ khác cần HTTPS. Không đặt quyền tin cậy cho proxy chỉ vì proxy ở localhost.
- **Thử công khai.** Dùng project riêng chỉ chứa câu hỏi tự tạo và nguồn đã cho phép gửi. Đặt `LLM_ACCESS=public-test@URL`, khóa riêng và `AI_PUBLIC_RELEASE` bằng UUID bản đã duyệt. Khai báo từng câu được phép gửi trong `AI_PUBLIC_INPUTS='["Giờ làm việc ban đêm tính từ mấy giờ?"]'`. Kiểm khớp cả câu hỏi và từng câu bổ sung. Mặc định danh sách rỗng sẽ chặn gửi. Giữ embedding trên laptop. Quyền bao gồm câu hỏi hiện tại, bổ sung trong lượt, ngày xét, nhãn nguồn cùng bản, truy vấn do model sinh, kết quả và nhận định cần kiểm. Không chuyển hồ sơ, nội dung hội thoại cũ hoặc bộ nhớ tài khoản. Không nhập dữ liệu riêng vào môi trường này. Hệ thống không tự phân loại thông tin cá nhân trong câu mới.
- **Bí mật.** Giữ cả ba dòng `*_API_KEY=` kể cả khi rỗng. Soạn trực tiếp trong file, dùng nháy đơn nếu khóa có ký tự nội suy. Kiểm tra biến shell ghi đè trước khi đổi đích và bỏ khóa cũ. [Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/) cấp tệp cho dịch vụ cần dùng. Không in môi trường, ghi khóa vào URL, lệnh, log hoặc notebook. Hạn chế quyền đọc thư mục bí mật và Docker.

Đổi ID, số chiều hoặc chuẩn hóa cần dựng, kiểm, duyệt rồi kích hoạt bản mới. Không tái dùng cùng ID cho trọng số khác. Khi cấu hình không khớp bản đang đọc, Agent bỏ vector và vẫn có thể dùng các kênh khác.

Thử `GET /models` nếu có, sau đó hỏi một câu tự tạo cần tìm nguồn. Xem log tên tool và kết quả đã kiểm. Model cần `POST /chat/completions`, một lệnh hàm mỗi bước, nhận lại kết quả vai trò `tool` và hỗ trợ `response_format=json_schema` cho verifier. Kiểm tra HTTP 401/403 ở khóa và quyền, 400 ở tham số hoặc schema. Thiếu `tool_calls` hoặc không xác minh được thì báo không khả dụng. Không tự chuyển model hay dùng văn bản tự do thay kết quả kiểm. Tra nguyên văn rõ số hiệu và điều khoản vẫn hoạt động khi nguồn còn đủ.

### Cấu hình nhập tài liệu

Khi nâng cấp, thêm `DOCUMENT_LLM_API_KEY=` vào `.secrets/ai.env` kể cả khi để trống. Xem [mẫu](../deploy/ai.env.example). Dựng lại với `-AI` để cài libvips, Tesseract, dữ liệu tiếng Việt và phông xem Word. `OCR_LANGUAGE=vie`, `OCR_PSM=6` là mặc định. Có thể đổi sang ngôn ngữ đã cài và chế độ phân vùng khác. Cache OCR dùng ảnh trang, ngôn ngữ và chế độ phân vùng. Khi thay trọng số cùng tên cần vô hiệu hóa cache tương ứng.

Worker dùng `DOCUMENT_LLM_BASE_URL`, `DOCUMENT_LLM_MODEL`, `DOCUMENT_LLM_ACCESS`, `DOCUMENT_LLM_API_KEY` và `DOCUMENT_LLM_REASONING_EFFORT` riêng. Để dùng laptop, sao chép URL, tên model, effort và quyền `trusted@URL` của LLM tự vận hành đã kiểm. Để trống URL sẽ tắt đề xuất. Model cần hỗ trợ JSON Schema. Lỗi model vẫn giữ nháp để đối chiếu thủ công. Không tự đổi đích. Với API ngoài chỉ thử nội dung công khai qua `public-test@URL`, khóa, bản đang phục vụ trong `AI_PUBLIC_RELEASE` và từng khối gửi đi trong `AI_PUBLIC_INPUTS`. Embedding vẫn dùng đích nội bộ.

Khi đổi bộ OCR, thay phần đọc ảnh trong [pdf.py](../src/ctu_assistant/pdf.py) và đổi phiên bản khóa cache. Giữ thứ tự khối, `text`, `page` và `bounds`. Worker tạo Markdown từ chữ gốc, gửi bản đang biên tập theo ID khối và dựng nguyên văn từ nội dung đã bỏ định dạng. Cache đề xuất phụ thuộc nhóm nội dung, endpoint, model, chế độ suy luận, chỉ dẫn và schema.

Xem [cách nhập nhiều tệp, xuất và nhập JSON](KNOWLEDGE_GRAPH.md#từ-tệp-gốc-đến-nội-dung-đã-duyệt). API nhận từng tệp qua `POST /api/v1/knowledge/upload?name=...` với thân nhị phân `application/octet-stream`, trả 202. Xem hàng đợi qua `GET /api/v1/knowledge`. Chỉ thử lại tệp lỗi qua `POST /api/v1/knowledge/imports/{job}/retry`.

### Colab và GPU riêng

**Phiên terminal thử nghiệm với [Colab managed](https://research.google.com/colaboratory/faq.html?hl=en)**

Để thử trích xuất qua XGrammar, thêm một chuỗi bắt đầu bằng `/document ` vào danh sách đầu vào công khai, mỗi dòng tiếp theo là một mục. Chọn chuỗi đó ở terminal để nhận đề xuất, tối đa 512 token, không tự lưu hay duyệt. Chỉ vận hành tương tác trên T4 miễn phí. Không dùng cho Web, mở cổng hay tạo runtime. Cần WSL có `uvx` và `docker.exe`, cùng project Docker `-AI` cô lập ở trên. [Colab CLI](https://github.com/googlecolab/google-colab-cli) gắn vào kernel Jupyter hiện có. Không cần gcloud hoặc Runtime API v1beta.

1. Trong `.secrets/ai.env`, đặt `AI_PUBLIC_RELEASE` đúng UUID Active và `AI_PUBLIC_INPUTS` theo mục thử công khai. Chỉ duyệt bản có **toàn bộ nguồn được phép gửi**. Dùng embedding trên laptop với `EMBEDDING_ACCESS=trusted@URL` đã xác minh. Chạy `docker @dc up -d --build --no-deps --force-recreate --wait api` khi hết lượt đang chạy. Lấy tên container bằng `docker @dc ps --format "{{.Name}}" api`.
2. Trong notebook tin cậy, chọn T4 trống, chạy ô tạm dưới đây. Không lưu kết quả ô vào notebook công khai.

```python
import secrets, torch
from transformers import AutoModelForCausalLM, AutoTokenizer
llm_id = "Qwen/Qwen3-4B-Instruct-2507"
assert "T4" in torch.cuda.get_device_name() and torch.cuda.mem_get_info()[0] > 10 * 2**30
tok = AutoTokenizer.from_pretrained(llm_id, token=False)
llm = AutoModelForCausalLM.from_pretrained(
    llm_id, token=False, dtype=torch.float16, device_map={"": "cuda:0"}, use_safetensors=True
).eval()
_ctu_lab_marker = secrets.token_hex(8)
print(_ctu_lab_marker, llm_id, llm.device)
```

3. Từ gốc repo trong WSL, thay `TEN_CONTAINER` bằng tên vừa lấy. Nhập mã nhận diện ô, chọn đúng tài khoản Google đang giữ T4, chỉ nhập mã OAuth trong terminal. XGrammar cài ở kernel. Chọn số câu hỏi trong danh sách. Mỗi lượt dùng Agent thật với ngữ cảnh nguồn của câu trước, không đọc hay ghi lịch sử Web.

```bash
uvx --from google-colab-cli==0.8.1 python -B deploy/colab.py TEN_CONTAINER Qwen/Qwen3-4B-Instruct-2507
```

Dùng `/reconnect` khi kernel cùng phiên đang rảnh, `/exit` để đóng kết nối. Timeout hoặc đứt mạng có thể để GPU chạy nốt. Đợi kernel rảnh rồi chạy lại lệnh, xác thực lại và tự quyết định có gửi câu mới. Không phát lại tự động. Nếu mất kernel, chạy lại ô và dùng mã mới. Đổi model bằng cách thay cả `llm_id` và đối số cuối trên kernel trống, cần chat template tương thích Qwen, đủ VRAM và tokenizer được XGrammar hỗ trợ. Không có bảo đảm thời lượng GPU.

**Các môi trường khác**

- [Local runtime](https://research.google.com/colaboratory/local-runtimes.html) dùng phần cứng của máy chạy kernel. Giao diện Colab không cấp thêm GPU Google cho máy này. [Notebook thử](../deploy/colab.ipynb) dùng vLLM trên loopback. Chọn model, kiểm bộ nhớ, kiểm công cụ và dừng tiến trình sau khi thử.
- Để laptop gọi model tự chạy trên GPU Google, phương án trực tiếp là [VM GPU Compute Engine](https://docs.cloud.google.com/compute/docs/gpus/create-vm-with-gpus) được cấp phép. Có thể dùng máy Linux GPU riêng tương tự. Giữ API trên loopback của VM, kiểm dấu vân tay SSH rồi chuyển cổng từ laptop bằng lệnh bên dưới. Chỉ dùng trên máy chủ mình được quản trị. [Cloud Run GPU với vLLM](https://docs.cloud.google.com/run/docs/tutorials/autoscale-vllm-with-gpu-metrics) là phương án dịch vụ có tính phí, cần cấu hình IAM và xác thực phù hợp. API LLM thuê ngoài do nhà cung cấp vận hành. Các phương án đó không sử dụng hạn mức Colab Free.

```powershell
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:18001:127.0.0.1:8001 -L 127.0.0.1:18002:127.0.0.1:8002 user@host
```

Từ Docker Desktop, thử `http://host.docker.internal:18001/v1` và cổng 18002 nếu có embedding. Cấp quyền theo nơi xử lý thật. Chưa thử đường GPU từ xa này. Không mở firewall hoặc công bố dịch vụ lên Internet.

## Khi gián đoạn hỏi đáp

Các đường dẫn sau có tiền tố `/api/v1`. SDK được sinh từ [OpenAPI của FastAPI](../src/export_openapi.py). Tạo hội thoại bằng `POST /conversations`, gửi câu hỏi bằng `POST /conversations/{conversation_id}/messages`. Mã `202` cho biết máy chủ đã nhận lượt, chưa đảm bảo có câu trả lời.

| Triệu chứng | Xử lý |
| --- | --- |
| Mất phản hồi tạo hội thoại (`201`) hoặc gửi câu (`202`) | Dùng `GET /requests/reconcile` với `Idempotency-Key` cũ và `X-Operation` là `create_conversation` hoặc `send_message`. Chỉ gửi `X-Conversation-ID` khi đối soát câu hỏi. Không tự gửi lại bằng khóa mới. |
| SSE đứt | Nối `GET /runs/{run_id}/events` với Bearer và `Last-Event-ID`. Nếu `410`, đọc `GET /runs/{run_id}` và `GET /conversations/{conversation_id}/messages`. |
| `run.completed` với `CLARIFY` | Luồng SSE đã đóng, lượt vẫn chờ. Chủ hội thoại gửi `clarification_id` và `answer` một lần đến `POST /runs/{run_id}/clarification` trước hạn. Khi nhận `202`, nối lại SSE với `Last-Event-ID` bằng `last_event_id` vừa nhận. |
| Muốn dừng | Gửi `POST /runs/{run_id}/cancel`. Khi đang chờ làm rõ, thêm `?clarification_id={id}` để chỉ hủy đúng yêu cầu đó. Nếu gặp `409` khi hủy hoặc trả lời, đọc lại trạng thái lượt. |
| Quá tải hoặc lỗi nguồn | Với `429`, chờ theo `Retry-After`. Lượt đã nhận `202` vẫn có thể hết hạn chờ. Khi `UNAVAILABLE`, kiểm bản đang phục vụ, kết nối Neo4j, cấu hình embedding và bước kiểm bắt buộc. |

## Sao lưu và phục hồi

**Đã có** nhật ký xóa hội thoại và mục nhớ ở `/var/lib/ctu-deletions/memory.jsonl` trên volume `deletions`, tách khỏi bản sao PostgreSQL. Khi kho đã có `ai.store` mà thiếu nhật ký, bootstrap dừng với lỗi `Thiếu nhật ký xóa bộ nhớ hiện hành.` Không tạo tệp rỗng để bỏ qua lỗi.

**Mục tiêu vận hành chưa tự động hóa.** Sao lưu PostgreSQL bằng `pg_dump -Fc` mỗi ngày, giữ 7 bản mã hóa ngoài volume đang chạy và bảo quản khóa riêng biệt. Giữ snapshot, tệp nguồn, bản trích, cấu hình và hash của các bản còn được hội thoại tham chiếu, kể cả khi đã qua vòng 7 bản. Dựng lại Neo4j từ các nguồn này.

Khi phục hồi, dừng nhận yêu cầu và dừng worker. Phục hồi vào cơ sở dữ liệu cô lập, giữ nhật ký xóa mới nhất và dùng đúng khóa. Chạy [`replay_deletions(dsn, message_key, journal)`](../src/ctu_assistant/ai/long_term.py) trước khi mở truy cập. Chạy migration trước khi phát lại. Dấu xóa hội thoại áp dụng cho tin nhắn, lượt, checkpoint, phản hồi và mục nhớ liên quan. Nếu thiếu nhật ký hoặc không xác minh được phạm vi xóa, tiếp tục cách ly. Kiểm dữ liệu đã xóa, quyền, hash nguồn và khả năng dựng lại trước khi cho phép sử dụng.

Xóa hội thoại đã bao gồm checkpoint. Chưa có lịch tự dọn. Các mốc 180 ngày cho hội thoại và checkpoint, 365 ngày cho mục nhớ, 90 ngày cho vết lượt hỏi và 365 ngày cho audit mới là mốc thiết kế.

### Diễn tập với bản sao nguội

Dùng [backup.py](../deploy/backup.py) cho stack AI chạy bằng Compose với Python 3.12, cùng phiên bản PostgreSQL, Neo4j và mã nguồn. Dừng nhận yêu cầu, chờ hết lượt hỏi, nhập liệu và dựng đồ thị. Dùng `stop` với đúng project và tệp Compose. Giữ cả bảy container, kể cả setup. Script kiểm tra nơi gắn volume và tệp bí mật, từ chối sao lưu nếu dịch vụ chưa dừng hoặc PostgreSQL, Neo4j thoát với mã khác 0. Chạy từ gốc repo, thay đường dẫn bằng ổ **đã mã hóa, giới hạn quyền đọc**, ngoài Git.

```powershell
python deploy/backup.py ctu-ai-assistant D:/secure/ctu-copy .secrets
if ($LASTEXITCODE) { throw 'Sao lưu chưa hoàn tất' }
```

Lệnh tạo thư mục mới, lưu sáu volume, khóa, mật khẩu và `ai.env`. Kho chứng chỉ gồm cả khóa riêng. Tệp không được mã hóa thêm. Bảo vệ bản sao và lưu manifest SHA-256 ở nơi tin cậy riêng. Sao lưu riêng các biến ghi đè, API key cấp qua môi trường và cấu hình ngoài Compose. Có thể khởi động lại nguồn sau khi sao lưu. Khi phục hồi cần lấy **nhật ký hiện hành sau lần xóa cuối**, dừng ghi trước khi sao chép. Khớp tiền tố không chứng minh được nhật ký là bản mới nhất.

```powershell
docker cp ctu-ai-assistant-api-1:/var/lib/ctu-deletions/memory.jsonl D:/secure/latest.jsonl
if ($LASTEXITCODE) { throw 'Thiếu nhật ký mới nhất' }
python deploy/backup.py ctu-restore-lab D:/secure/ctu-copy .secrets/lab --restore D:/secure/latest.jsonl
if ($LASTEXITCODE) { throw 'Giữ cô lập, kiểm tra bản sao và nhật ký' }
```

Chỉ dùng project mới có tiền tố `ctu-restore-`, cổng riêng và thư mục con mới của `.secrets`. Nếu có lỗi, không dùng bản phục hồi dở dang. Chạy phần sau trong PowerShell riêng. Kiểm tra `ai.env`, quyền gửi dữ liệu và địa chỉ model trước khi chạy. Không mở proxy, API phục vụ hoặc worker trước khi phát lại thành công. Lệnh xóa phiên dưới đây chỉ tác động lên bản phục hồi, buộc đăng nhập lại.

```powershell
$env:COMPOSE_PROJECT_NAME = 'ctu-restore-lab'
$env:CTU_PORT = '9955'
$env:CTU_SECRET_DIR = '../.secrets/lab'
$dc = @('compose','-p','ctu-restore-lab','-f','deploy/compose.yaml','-f','deploy/ai.yaml','-f','deploy/daily.yaml','--env-file','.secrets/lab/ai.env')
docker @dc build api proxy
if ($LASTEXITCODE) { throw 'Lỗi build' }
docker @dc up -d --wait postgres neo4j-blue neo4j-green
if ($LASTEXITCODE) { throw 'Kiểm tra volume và phiên bản' }
docker @dc run --rm --no-deps -T setup
if ($LASTEXITCODE) { throw 'Lỗi migration' }
@'
from pathlib import Path
from base64 import b64decode
import psycopg
from psycopg.conninfo import make_conninfo
from ctu_assistant.ai.long_term import replay_deletions
root=Path('/run/secrets')
dsn=make_conninfo(host='postgres',dbname='ctu',user='ctu_api',password=(root/'api_password').read_text().strip())
key=b64decode((root/'message_key').read_bytes().strip(),validate=True)
replay_deletions(dsn,key,Path('/var/lib/ctu-deletions/memory.jsonl'))
with psycopg.connect(dsn) as db:
    db.execute('DELETE FROM app.sessions')
print('Replay OK')
'@ | docker @dc run --rm --no-deps -T api python -
if ($LASTEXITCODE) { throw 'Phát lại thất bại, không mở dịch vụ' }
```

Kiểm tra dấu xóa trên bản cô lập, phiên cũ, quyền truy cập và đường dẫn trước khi chạy `docker @dc up --no-build -d --wait` cho nhóm thử. Đối chiếu bản đang dùng, hash tệp và nguồn của câu trả lời cũ. Thử dựng từ snapshot đã duyệt, đổi bản và quay lại. Dừng nếu có sai lệch. Không trỏ project chính vào volume diễn tập.

## Phát triển và kiểm thử

Cần uv, Python 3.12, Node.js 24 và npm. Các bài tích hợp dùng Docker và Testcontainers. Từ gốc repo, chuẩn bị môi trường và sinh lại SDK trước khi build Web ngoài Docker. Lặp lại hai lệnh sinh hợp đồng và SDK khi đổi API.

```powershell
uv sync --locked --python 3.12
npm --prefix client ci --no-audit
uv run --locked python src/export_openapi.py
npm --prefix client run generate
npm --prefix client run build
```

Chạy `uv run --locked pytest -q tests/rules` để kiểm luật thuần. Thay `tests/rules` bằng `tests/api/test_conversations.py` để kiểm REST/SSE, `tests/builder` để kiểm staging hoặc `tests/ci` để kiểm ranh giới import và image.

[CI](../.github/workflows/ci.yml) chạy trên pull request và khi đẩy vào `master`, gồm Ruff, mypy, lint, sinh SDK, build, Node, ba nhóm pytest và kiểm dependency. Playwright và APK chạy riêng.

### Kiểm Web

[Script kiểm Web](../deploy/test-web.ps1) dùng bản Web production, project và dữ liệu tạm trên cổng 9443. Lần đầu dùng adapter AI thử để kiểm hội thoại và các tình huống lỗi. Lần sau dùng API mặc định để kiểm phiên, điều hướng và quản trị. Kiểm model thật riêng trong project `-AI`.

```powershell
$env:PLAYWRIGHT_SKIP_BROWSER_GC = '1'
npm --prefix client exec -- playwright install chromium --only-shell
powershell -NoProfile -ExecutionPolicy Bypass -File .\deploy\test-web.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\deploy\test-web.ps1 -Production
```

### Android

Trên Windows, dùng thư mục build có đường dẫn không dấu nếu Gradle từ chối đường dẫn Unicode. Sau khi sinh SDK, chuẩn bị JDK và Android SDK theo [môi trường đã thử](../.scratch/ctu-ai-assistant-mvp/evidence/30/build.md). Chạy `npm --prefix client run android:sync`, vào `client/android` rồi chạy `.\gradlew.bat :app:assembleDebug`. Bản debug ở `app/build/outputs/apk/debug/app-debug.apk` tính từ thư mục đó.

Khi dùng CA nội bộ, trước khi build debug hãy chép chứng chỉ gốc công khai đã xác minh vào `client/android/app/src/dev/res/raw/ctu_debug_ca.pem`. Cài APK bằng `adb -e install -r app/build/outputs/apk/debug/app-debug.apk` từ `client/android` với một giả lập đang chạy. Từ gốc repo, chạy `pwsh -File .\deploy\start.ps1 -Ollama -Android -NoBuild`. Script tìm SDK theo `ANDROID_HOME` hoặc thư mục Android SDK mặc định trên Windows, mở AVD duy nhất nếu cần, nối cổng HTTPS và mở ứng dụng. Dùng `-Avd TEN_AVD` để chọn khi có nhiều AVD đã cài.

Nhập địa chỉ HTTPS của máy chủ không kèm đường dẫn. `localhost` trên Android là chính thiết bị. Khi thử qua USB hoặc giả lập cần chuyển tiếp cổng và cấu hình CA đúng cho bản debug. Giữ xác minh TLS. [Kết quả trên giả lập](../.scratch/ctu-ai-assistant-mvp/evidence/30/README.md) ghi rõ phạm vi đã kiểm.
