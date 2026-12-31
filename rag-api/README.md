# RAG API

Copy `.env.example` to `.env`, add `OPENAI_API_KEY`, then run:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs`. Upload `.txt`, `.md` or `.pdf` to `POST /documents`, then ask with `POST /chat`.

## Phân tích BIM/PCCC có dẫn nguồn

1. Sao chép `.env.example` thành `.env`, sau đó điền `OPENAI_API_KEY` của bạn.
2. Nạp tài liệu PCCC đã được người có thẩm quyền duyệt vào `POST /pccc/knowledge-documents`, kèm `approved=true`, `jurisdiction`, `version` và `source_name`.
3. Tải mô hình vào `POST /pccc/bim/inspect`. API nhận IFC, GLB/GLTF, PDF, PNG và JPG; tệp RVT cần xuất sang IFC hoặc GLB/GLTF trước.
4. Gửi hồ sơ BIM chuẩn hóa trả về từ bước trước tới `POST /pccc/analyses`. Kết quả chứa vị trí, annotation nháp, bằng chứng BIM/tài liệu và cờ `requires_engineer_verification`.

Hệ thống chỉ hỗ trợ rà soát: không thẩm duyệt PCCC, không xác nhận công trình đạt/không đạt, và không tự chốt số lượng, thông số hoặc vị trí thi công thiết bị. Mọi khuyến nghị cần kỹ sư PCCC có thẩm quyền xác minh.

## Cấu hình v2 (adapter cho BE)

Các biến môi trường mới (xem `.env.example`): `ENVIRONMENT`, `AI_API_KEY` (bắt buộc khi `ENVIRONMENT=production`), `DATABASE_URL`,
`KNOWLEDGE_DATABASE_URL`, `LLM_PROVIDER`, `GEMINI_API_KEY`, `GEMINI_CHAT_MODEL`, `GEMINI_EMBEDDING_MODEL`, `LLM_TIMEOUT_SECONDS`,
`MAX_OUTPUT_TOKENS`, `REQUEST_STALE_SECONDS`, `RECOVERY_INTERVAL_SECONDS`, `SOURCE_MAX_BYTES`, `SOURCE_FETCH_TIMEOUT_SECONDS`,
`EMBED_ITEMS_PER_MINUTE` (mặc định 80), `EMBED_TOKENS_PER_MINUTE` (20000, ước lượng ký tự/2,5), `EMBED_BATCH_SIZE` (20),
`SOURCE_RETRY_SECONDS` (300).

Tách nhà cung cấp trả lời và embedding (tuỳ chọn): đặt `CHAT_PROVIDER=openai_compat`, `CHAT_BASE_URL` (ví dụ
`https://gateway.example/v1`), `CHAT_API_KEY`, `CHAT_MODEL` thì câu trả lời đi qua cổng chat completions đó, còn
`LLM_PROVIDER` vẫn embed (vector cũ không phải tạo lại). Nhiều cổng bỏ qua `response_format`, nên JSON Schema được đưa vào
system prompt và câu trả lời được đọc JSON có khoan dung (bỏ ``` và chữ thừa); `CHAT_REASONING_EFFORT` (mặc định `low`, để
trống để không gửi) giảm token "suy nghĩ". Câu hỏi và đoạn tài liệu được gửi tới cổng này. `CHAT_ANSWER_REASONING_EFFORT` (tuỳ chọn) đặt riêng mức này cho câu trả lời
(Answer, TraineeAnswer, trả lời chung), bản nháp kịch bản vẫn dùng `CHAT_REASONING_EFFORT`; đo 18/11/2026 trên vibi
`gemini-3.6-flash`, độ trễ của cổng (12–45 s) dao động nhiều hơn mức chênh do `none`/`minimal`/`low`, nên chưa bật.

Chạy không cần Google AI Studio (AI#32): `CHAT_PROVIDER=openai_compat` (vibi) trả lời và `EMBED_PROVIDER=local` embed,
khi đó `LLM_PROVIDER`/`GEMINI_API_KEY` không được dùng và có thể bỏ. Cổng không áp structured output nên JSON Schema nằm
trong prompt; câu trả lời thiếu trường bắt buộc, sai kiểu hoặc bị cắt được hỏi lại **một lần** kèm lỗi (token của cả hai
lượt được tính), lượt hỏi lại lỗi thì giữ câu trả lời đầu. HTTP 429 được thử lại 2 lần (2 s, 5 s; theo `Retry-After`, tối đa
10 s); vẫn 429 mà chưa có lượt gọi nào tính phí thì trả 503 để BE gửi lại.

Nguồn tri thức (AI#24, AI#27): `sourceUri` phải trỏ tới **tệp tĩnh có bytes cố định** (PDF, TXT, MD). Trang HTML động
(luatvietnam.vn, nfpa.org…) đổi bytes mỗi lần tải nên luôn `AI_SOURCE_HASH_MISMATCH`; băm theo nội dung chữ cần đổi contract
với BE. Nguồn lỗi (403, hết giờ, lệch hash) chỉ bị bỏ qua kèm limitation, thông báo lỗi ghi `Source <document_id>: …`; trình
tải tự xưng `FET3D-SourceFetcher/1.0` và không giả trình duyệt, nên nhà xuất bản chặn client tự động (redcross.org trả 403)
phải được thay bằng tệp tổ chức tự lưu trữ. Nguồn lệch hash chờ `SOURCE_MISMATCH_RETRY_SECONDS` (mặc định 6 giờ) mới tải
lại, thay vì `SOURCE_RETRY_SECONDS`, vì tải lại cùng trang động vẫn lệch.

Trả lời chung (tuỳ chọn): `GENERAL_ANSWERS=true` — khi Hỏi đáp không có nguồn đã duyệt phù hợp, AI gọi model thêm một lần
với prompt giới hạn phạm vi (`app/answering/general.py`): chào hỏi, cách dùng FET3D và kiến thức PCCC phổ thông; câu ngoài chủ đề
nhận câu từ chối cố định; không nêu số liệu/điều khoản quy chuẩn, không chứng nhận. Safety gate vẫn chạy trước, kết quả vẫn là
`InsufficientEvidence` (BE chỉ nhận `Answered` khi có trích dẫn) kèm limitation "không dựa trên tài liệu đã duyệt". Không áp
dụng cho ScenarioDraft.

Embedding tại chỗ (tuỳ chọn): `EMBED_PROVIDER=local` dùng `intfloat/multilingual-e5-small` bản int8 (ONNX qua
`fastembed`, khoảng 130 MB đĩa, 0,5 GB RAM, đọc tới 512 token) trong `LOCAL_MODEL_DIR`, không quota và không gửi dữ liệu ra
ngoài. Vector lưu với model `local:multilingual-e5-small-q8`; tài liệu đã embed bằng model khác được warmer embed lại. Khi chạy
máy CPU, đặt `EMBED_ITEMS_PER_MINUTE`/`EMBED_TOKENS_PER_MINUTE` cao (giới hạn đó dành cho quota nhà cung cấp).

### Chuẩn bị knowledge source (embed chạy nền)

Câu hỏi không chờ embed. Nguồn `KnowledgeSource` đã embed đủ thì dùng ngay; nguồn chưa có thì bị bỏ qua cho câu đó (ghi
`limitations` "Nguồn X đang được chuẩn bị…") và được xếp vào hàng đợi. Một luồng nền tải, cắt đoạn và embed theo lô
`EMBED_BATCH_SIZE`, không quá `EMBED_ITEMS_PER_MINUTE` đoạn và `EMBED_TOKENS_PER_MINUTE` token ước lượng mỗi phút (gói miễn
phí của Gemini giới hạn cả số đoạn lẫn token mỗi phút; phần còn lại để dành cho câu hỏi). Gặp 429, luồng nền chờ đúng `retryDelay` Gemini trả về rồi chạy tiếp. Lô nào embed xong thì lưu ngay vào
`knowledge_chunks`; khởi động lại, nguồn đang dở được xếp hàng lại và chỉ embed các đoạn còn thiếu.

- Câu hỏi chỉ thất bại khi không còn nguồn nào dùng được (kể cả nguồn inline): `503 AI_SOURCES_PREPARING` khi còn nguồn đang
  chuẩn bị (BE tự gửi lại theo `OrganizationAi__MaxAttempts`/`BackoffSeconds`), hoặc lỗi của nguồn hỏng (`422
  AI_SOURCE_UNAVAILABLE`, `AI_SOURCE_HASH_MISMATCH`). Nguồn lỗi được thử lại sau `SOURCE_RETRY_SECONDS`.
- `POST /v2/sources/warm` (Bearer `AI_API_KEY`), body `{"sources": [SourcePin, ...]}` (1–100): xếp hàng embed trước khi có
  câu hỏi, trả `202 {"sources": [{"document_id", "state": "ready" | "queued" | "failed", "code"?}]}`. Gọi lại để xem tiến độ.
- Index chỉ bền khi `KNOWLEDGE_DATABASE_URL` trỏ tới PostgreSQL có pgvector; index trong bộ nhớ (chỉ `development`) mất khi
  khởi động lại.
Schema và fixture hợp đồng với BE nằm trong `contracts/` (xem `contracts/README.md`).

`ENVIRONMENT` mặc định là `development` để chạy local tiện (SQLite, index trong bộ nhớ). **Production phải đặt
`ENVIRONMENT=production`.** Ngoài `development`, app từ chối khởi động nếu thiếu `AI_API_KEY`, thiếu `KNOWLEDGE_DATABASE_URL`
hoặc `DATABASE_URL` vẫn là SQLite (request store phải là PostgreSQL).

### Tính token theo yêu cầu của BE (`accounting.version=1`)

Ba route v2 nhận `accounting` khi BE đã giữ token. Riêng Organization Answer và ScenarioDraft nhận thêm
`supplement` do BE dựng từ hồ sơ được phép dùng và tối đa một cặp hỏi đáp. BE kiểm tra quyền, công trình và phiên bản
trước khi gửi. AI chỉ đọc các trường cho phép. Dữ liệu khai báo, thay đổi giả định và lịch sử được đưa vào phần dữ liệu
của câu hỏi. Chỉ các đoạn trích từ nguồn hiện tại mới được dùng làm dẫn chứng.

**Cấu hình mặc định chưa bật.** Dùng `CHAT_PROVIDER=openai_compat` và `EMBED_PROVIDER=local`. Chỉ cấu hình các biến
dưới đây sau khi kiểm tra gateway không thu phụ phí ngoài token và không tự gọi lại mô hình.

| Biến trên dịch vụ AI | Cách kiểm tra |
| --- | --- |
| `METERED_MODEL` | Trùng `CHAT_MODEL`, `accounting.model` và tên thực trên biên nhận của gateway. |
| `METERED_TOKENIZER_FILE` | File `tokenizer.json` cục bộ của đúng bản model chat. Bộ tách token của E5 chỉ dành cho tìm kiếm. |
| `METERED_FRAMING_TOKENS` | Số token cố định gateway thêm vào hai tin nhắn system và user, bao gồm vai trò, dấu phân cách và phần đầu câu trả lời. Phải đo và đối chiếu với gateway trước khi dùng. |

Nếu gateway không công bố tokenizer tương thích, có chi phí ngoài token hoặc không xác minh được phần đóng gói cố định,
giữ trống cấu hình. Khởi động lại dịch vụ khi đổi file tokenizer. Yêu cầu có hợp đồng mới nhưng thiếu cấu hình
bị từ chối trước khi gọi bằng `AI_CONTEXT_UNAVAILABLE`. Giữ chính sách cũ tại BE đến khi kiểm thử xong từng thao tác.

1. AI chừa trước `max_output_tokens`, đếm cả hướng dẫn, schema, nguồn, BIM, nhãn và nội dung bổ sung. AI kiểm tra trần
   chi phí theo đơn giá VND trên một triệu token. BE làm tròn và quyết toán theo số liệu thực.
2. Mỗi phần bổ sung có trần riêng tối đa 500 token. Nếu thiếu chỗ, bỏ dần đoạn trích ít liên quan và giữ ít nhất một
   đoạn. Nếu dữ liệu bắt buộc vẫn quá lớn, trả `AI_CONTEXT_TOO_LARGE`. Khi lịch sử không vừa, bỏ cả cặp. AI dùng
   dấu hiệu ngôn ngữ và độ dài câu hỏi để phát hiện câu hỏi nối tiếp và yêu cầu viết lại bằng `AI_HISTORY_RESTATE`.
3. Chỉ gửi một lần. Gateway phải trả ID, model, `prompt_tokens`, `completion_tokens`, `total_tokens` và
   `prompt_tokens_details.cached_tokens` kể cả khi cache bằng 0. Token ngữ cảnh, lịch sử và cache đã nằm trong đầu vào.
   POST thành công và GET theo ID trả cùng `usage`, gồm `accounting_version`, `calls`, `context_tokens`,
   `history_tokens` và `history_pairs`.
4. Timeout, thiếu biên nhận hoặc số token khác phép đếm khiến kết quả chưa xác định. Tra cứu
   `GET /v2/requests/{request_id}`. Nếu vẫn 202, đối soát ở BE, không gửi lại với ID mới. Khi dịch vụ bị ngắt sau
   khi đã lưu biên nhận nhưng trước khi lưu câu trả lời, tiến trình khôi phục trả `InsufficientEvidence` cùng biên nhận đó.
   Dữ liệu nằm trong các cột JSON đã có. Không cần migration. Trước khi hạ phiên bản, xử lý hết yêu cầu đang chờ vì
   bản cũ không hiểu dấu nhận diện của yêu cầu đã tính token.

Chạy `python -m pytest -q tests/v2/test_metered.py` cùng PostgreSQL thử nghiệm như hướng dẫn bên dưới. Test dùng HTTP
giả lập và tokenizer thử nghiệm. Trước khi bật trên production, kiểm tra riêng cơ chế đếm token, cache, lỗi timeout và
biên nhận thực của gateway trên môi trường thử nghiệm. Nếu có sai lệch, dừng gửi yêu cầu mới có `accounting` từ BE
và giữ dịch vụ AI v2 để tra cứu yêu cầu cũ.

### Hạn mức token cũ (`quota_unit=tokens` khi thiếu `accounting`)

Service ước lượng token input bảo thủ: `ceil(số ký tự / 2.5) + 300` (tiếng Việt ~2,5 ký tự/token; 300 token cố định cho system
prompt/schema structured output), và chỉ dùng 85% phần còn lại sau output: ngân sách input =
`floor((max_units − MAX_OUTPUT_TOKENS) × 0.85)`; chunk ít liên quan bị cắt bớt cho tới khi vừa. Nếu không còn chỗ, trả
`InsufficientEvidence` mà không gọi provider. Vì vậy `reserveUnits` phía BE nên tối thiểu `MAX_OUTPUT_TOKENS + 1000`
(mặc định 1500 → ≥ 2500); thấp hơn thì hầu hết câu hỏi sẽ bị từ chối vì hạn mức. Tỉ lệ này là ước lượng: trước khi chốt
provider, đo `input_tokens`/`output_tokens` thật bằng `python -m evals.run_eval --provider openai|gemini` và chỉnh nếu cần.

## Route legacy (demo FE/Mobile)

Các route cũ `/documents`, `/chat`, `/pccc/*` và CORS mặc định TẮT. Đặt `LEGACY_ROUTES_ENABLED=true` để bật cho demo FE/Mobile;
`VectorStore` (Chroma) chỉ được khởi tạo khi route legacy được gọi lần đầu. `/health` luôn có.

## Test và eval

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m evals.run_eval --provider fake --out evals/reports/local
```

Test pgvector chỉ chạy khi đặt `FIRE3D_AI_TEST_PG_DSN` tới một PostgreSQL có pgvector; nếu không, chúng tự bỏ qua, kể cả khi máy có Docker; chỉ đặt `FIRE3D_AI_TEST_PG_DOCKER=1` khi muốn tự khởi chạy container pgvector. Eval `fake` chạy hoàn toàn offline (xem `evals/README.md`); `--provider openai|gemini` cần khoá API tương ứng (`OPENAI_API_KEY`, `GEMINI_API_KEY`).

Biến môi trường chính: xem mục "Cấu hình v2" và `.env.example`. Dự án không dùng Docker; hướng dẫn triển khai (AWS EC2, đang chạy) ở `../docs/deploy-aws.md`.
