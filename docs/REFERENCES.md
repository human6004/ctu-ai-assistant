# Nguồn tham khảo

Trạng thái: **DRAFT**

Danh sách nguồn đã dùng cho bộ tài liệu. Nội dung lấy từ nguồn được ghi kèm liên kết ngay tại chỗ trong từng tài liệu; phần đánh giá và đề xuất được đánh dấu **Nhận định** hoặc theo nhãn trạng thái.

## 1. Dự án tham khảo

| Nguồn | Vị trí | Đã dùng cho |
|---|---|---|
| Báo cáo *Tra cứu pháp luật giao thông đường bộ Việt Nam bằng Agentic Knowledge Graph – Phân tích kiến trúc V6* | `luân văn/report/` (tệp `.docx`) | Ý tưởng điều phối agent, Hybrid Retrieval, xác minh câu trả lời; ý tưởng kế thừa ghi ở [ARCHITECTURE §2](ARCHITECTURE.md#2-ý-tưởng-kế-thừa-và-điểm-mới). Phần văn bản và 10 hình minh họa đã được phân tích (hình: 11/12/2026, A-05) |
| Gói thiết kế *LuatGT-KAG Architecture v2 – OpenSPG Independent v2.1* (TARGET V2) | `luân văn/LuatGT-KAG_Architecture_v2_OpenSPG_Independent_v2.1.zip` | Nguồn ưu tiên: tách luồng, state contract, Builder, Graph Release, typed contract, nguyên tắc bảo mật |
| Tài liệu *LuatGT-KAG Kiến trúc v2 (bản đen trắng)* | `luân văn/LuatGT-KAG_Kien_truc_v2_BAN_DEN_TRANG (1).docx` | Đối chiếu với TARGET V2 |
| Repository LuậtGT-KAG | [github.com/human6004/luatgt-kag](https://github.com/human6004/luatgt-kag) | Kiến trúc đang chạy (CURRENT), migration cơ sở dữ liệu chat; khảo sát một phần |
| Các báo cáo V2–V5 | `luân văn/report/` | Không dùng; V6 là bản mới nhất |

## 2. Văn bản pháp luật

Thông tin hiệu lực lấy từ thông tin công khai; **cần đối chiếu với bản chính thức** trước khi dùng làm căn cứ trong luận văn.

| Văn bản | Dùng cho |
|---|---|
| Luật Ban hành văn bản quy phạm pháp luật số 64/2025/QH15 (hiệu lực 01/4/2025) | Phân biệt VBQPPL với văn bản hành chính; thứ bậc văn bản |
| Nghị định 30/2020/NĐ-CP về công tác văn thư | Loại văn bản hành chính, thể thức |
| Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15 (hiệu lực 01/01/2026) | [SECURITY §8](SECURITY.md#8-dữ-liệu-cá-nhân) |
| Nghị định 356/2025/NĐ-CP quy định chi tiết Luật Bảo vệ dữ liệu cá nhân | [SECURITY §8](SECURITY.md#8-dữ-liệu-cá-nhân) |

## 3. Nghiên cứu khoa học

| Nguồn | Dùng cho |
|---|---|
| Lewis et al., 2020. *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*. [arXiv:2005.11401](https://arxiv.org/abs/2005.11401) | Định nghĩa RAG |
| Liang et al., 2024. *KAG: Boosting LLMs in Professional Domains via Knowledge Augmented Generation*. [arXiv:2409.13731](https://arxiv.org/abs/2409.13731) | Định nghĩa KAG |
| Hu et al., 2021. *LoRA: Low-Rank Adaptation of Large Language Models*. [arXiv:2106.09685](https://arxiv.org/abs/2106.09685) | So sánh với fine-tuning |
| Cormack, Clarke, Büttcher, 2009. *Reciprocal Rank Fusion outperforms Condorcet and individual rank learning methods*. SIGIR. [doi:10.1145/1571941.1572114](https://doi.org/10.1145/1571941.1572114) | RRF |
| Gao et al., 2023. *Enabling Large Language Models to Generate Text with Citations* (ALCE). [arXiv:2305.14627](https://arxiv.org/abs/2305.14627) | Chỉ số trích dẫn |
| Es et al., 2023. *RAGAS: Automated Evaluation of Retrieval Augmented Generation*. [arXiv:2309.15217](https://arxiv.org/abs/2309.15217) | Faithfulness |
| Pipitone, Alami, 2024. *LegalBench-RAG*. [arXiv:2408.10343](https://arxiv.org/abs/2408.10343) | Đánh giá retrieval pháp lý |
| *SAT-Graph RAG*, 2025. [arXiv:2505.00039](https://arxiv.org/abs/2505.00039) | Mô hình hóa chuẩn mực pháp lý theo thời gian, tác động dạng sự kiện |
| *LRMoo-based legal knowledge graph*, 2025. [arXiv:2506.07853](https://arxiv.org/html/2506.07853v3) | Tách Work và Expression |

## 4. Chuẩn và đặc tả

| Nguồn | Dùng cho |
|---|---|
| [OASIS Akoma Ntoso Naming Convention](https://docs.oasis-open.org/legaldocml/akn-nc/v1.0/csprd02/akn-nc-v1.0-csprd02.html) | Định danh FRBR cho văn bản pháp luật |
| [ELI – A Technical Implementation Guide](https://op.europa.eu/documents/2050822/2138819/ELI+-+A+Technical+Implementation+Guide.pdf/) | Định danh văn bản pháp luật châu Âu |
| [RFC 9457 – Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) | Định dạng lỗi API |
| [WHATWG HTML – Server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html) | Streaming |
| [OWASP Top 10 for LLM Applications 2025](https://genai.owasp.org/llm-top-10/) | An toàn LLM |
| [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) | Băm mật khẩu |

## 5. Tài liệu kỹ thuật

| Nguồn | Dùng cho |
|---|---|
| [LangGraph – Persistence](https://docs.langchain.com/oss/python/langgraph/persistence), [Stores](https://docs.langchain.com/oss/python/langgraph/stores), [Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) | Checkpointer, store, hỏi làm rõ |
| [Neo4j Operations Manual – Introduction](https://neo4j.com/docs/operations-manual/current/introduction/), [Database administration](https://neo4j.com/docs/operations-manual/current/database-administration/), [Backup planning](https://neo4j.com/docs/operations-manual/current/backup-restore/planning/) | Khác biệt Community và Enterprise |
| [Neo4j Cypher Manual – Vector indexes](https://neo4j.com/docs/cypher-manual/25/indexes/semantic-indexes/vector-indexes/), [Full-text indexes](https://neo4j.com/docs/cypher-manual/25/indexes/semantic-indexes/full-text-indexes/) | Index và lọc |
| [Neo4j Python Driver – Transactions](https://neo4j.com/docs/python-manual/current/transactions/) | Giao dịch đọc, ghi |
| [axum – SSE](https://docs.rs/axum/latest/axum/response/sse/index.html), [neo4rs](https://github.com/neo4j-labs/neo4rs) | Đánh giá Rust |
| [Ollama – OpenAI compatibility](https://docs.ollama.com/api/openai-compatibility), [Structured outputs](https://docs.ollama.com/capabilities/structured-outputs), [issue #13750](https://github.com/ollama/ollama/issues/13750) | Model serving |
| [vLLM – OpenAI-compatible server](https://docs.vllm.ai/en/stable/serving/online_serving/openai_compatible_server/), [Structured outputs](https://docs.vllm.ai/en/stable/features/structured_outputs/), [Tool calling](https://docs.vllm.ai/en/stable/features/tool_calling/) | Model serving |
| [Langfuse – Self-hosting](https://langfuse.com/self-hosting) | Tracing LLM |
| [Docker Desktop – GPU support](https://docs.docker.com/desktop/features/gpu/) | Môi trường phát triển Windows |

## 6. Mô hình và benchmark

| Nguồn | Dùng cho |
|---|---|
| [AITeamVN/Vietnamese_Embedding](https://huggingface.co/AITeamVN/Vietnamese_Embedding) | Ứng viên embedding |
| [BAAI/bge-reranker-v2-m3](https://huggingface.co/BAAI/bge-reranker-v2-m3) | Ứng viên reranker |
| [Vietnamese Embedding & Reranking Benchmark (VN-MTEB)](https://dangvansam.github.io/vietnamese-embedding-benchmark/) | So sánh tương đối; benchmark cộng đồng, không chính thức |

## 7. Nguồn chưa tiếp cận hoặc cố ý không dùng

| Nguồn | Lý do |
|---|---|
| Hình minh họa trong báo cáo V6 | Đã phân tích 11/12/2026; bổ sung ghi ở [AI_PIPELINE §3](AI_PIPELINE.md#3-định-tuyến-và-các-đường-xử-lý) |
| Thư mục dataset của tác giả | Không đọc, không chỉnh sửa theo ràng buộc không can thiệp dataset |
