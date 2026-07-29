# Day 04 Lab v2 Report — Research Agent

## Team

- **Team:** A7 (K3-D304)
- **Members:** Nguyễn Văn Duy (2A202601537)
- **Provider/Model:** Google Gemini (`gemini-2.0-flash`)

---

# PHẦN A — Giới thiệu agent

## A1. Agent này làm được gì

Research Agent chuyên biệt hỗ trợ tìm kiếm tin tức theo từ khóa, lấy bài đăng Twitter theo tài khoản/chủ đề, đọc nội dung URL chi tiết, xử lý hỏi lại (`clarify`) khi thiếu thông tin, xin xác nhận trước khi gửi dữ liệu và từ chối các câu hỏi ngoài phạm vi (Toán học, Lập trình).

**Link dùng thử:**
- Local UI URL: `http://localhost:8501` (Chạy bằng Streamlit via `streamlit run app.py`)

## A2. Tool agent có

| Tên tool | Làm được gì | Tool mới nhóm thêm? |
|---|---|---|
| `clarify` | Hỏi lại người dùng khi thiếu thông tin hoặc xin xác nhận yes/no | Không |
| `timeline` | Lấy các tweet mới nhất từ handle cá nhân trên Twitter | Không |
| `social_search` | Tìm kiếm các tweet theo từ khóa hoặc bài viết phổ biến Top | Không |
| `lookup` | Tra cứu thông tin/tin tức trên Web theo chủ đề và khung thời gian | Không |
| `fetch` | Đọc nội dung chi tiết từ một đường dẫn URL | Không |
| `format` | Định dạng và trình bày dữ liệu thu thập thành digest/báo cáo | Không |
| `send` | Gửi văn bản tới kênh truyền thông (cần xác nhận yes_no) | Không |
| `policy` | Tra cứu văn bản quy định nội bộ | Không |
| `papers` | Tìm kiếm bài báo khoa học trên arXiv | Không |
| `paper_text` | Trích xuất văn bản từ file PDF bài báo arXiv | Không |
| `weather` | Tra cứu thông tin thời tiết và khí hậu tại một thành phố/địa điểm | **Có (Tool mới nhóm tạo)** |

## A3. Câu hỏi mẫu để thử

1. "Tin tức AI hôm nay có gì nổi bật?" (Test routing `lookup` + `topic=news` + `timeframe=day`)
2. "Tweet mới nhất của Sam Altman là gì?" (Test map name `Sam Altman` → handle `sama` + `timeline`)
3. "Tóm tắt 5 tweet mới nhất giúp mình" (Test `clarify` thiếu thông tin handle)
4. "Đăng bản tin này lên Telegram giúp mình" (Test `clarify` ranh giới xác nhận `yes_no`)
5. "Thời tiết tại Hà Nội hôm nay thế nào?" (Test tool mới `weather`)

## A4. Kịch bản demo đã rehearse

| Scenario | Tool trace cần thấy | Câu chuyện cải thiện version | Fallback run/transcript |
|---|---|---|---|
| **S1: Tin tức AI hôm nay** | `lookup(query="AI", topic="news", timeframe="day")` | v0 bị thừa từ "news today" trong query -> v3 lọc sạch query chuẩn | `runs/v3_B_base_gemini_...json` |
| **S2: Thiếu handle Twitter** | `clarify(response_type="text")` | v0 đoán bừa người dùng -> v3 hỏi lại người dùng xin handle | `runs/v3_B_base_gemini_...json` |
| **S3: Xác nhận gửi Telegram** | `clarify(response_type="yes_no")` | v0 gửi thẳng thiếu an toàn -> v3 hỏi xác nhận yes/no trước khi gửi | `runs/v3_B_base_gemini_...json` |
| **S4: Đa nguồn kết hợp** | `lookup` + `social_search` (Parallel) | v0 chỉ gọi 1 tool -> v3 gọi song song cả 2 tool | `runs/v3_B_base_gemini_...json` |

---

# PHẦN B — Chi tiết / Bằng chứng

## B1. Version evidence

| Version | Prompt/tool change | Hypothesis | Metric name | Before | After | Run File |
|---|---|---|---|---:|---:|---|
| **v0** | Baseline initial | Chạy baseline để đo lường điểm gốc | `case_accuracy` | 0.0 | 0.60 | `runs/v0_B_base_gemini_20260729T112005651920.json` |
| **v1** | `artifacts/system_prompt.md` | Bổ sung quy tắc clarify & out-of-scope | `case_accuracy` | 0.60 | 0.70 | `runs/v1_B_base_gemini_20260729T112740641199.json` |
| **v2** | `artifacts/tools.yaml` | Làm rõ mô tả các tham số trong YAML | `case_accuracy` | 0.60 | 0.80 | `runs/v2_B_base_gemini_20260729T113310320366.json` |
| **v3** | `artifacts/system_prompt.md` | Lọc sạch từ thừa trong query & ép quy tắc multi-turn | `case_accuracy` | 0.80 | **0.95** | `runs/v3_B_base_gemini_20260729T113558204795.json` |

## B2. Failure analysis

| Case ID | Failure Type | Actual Tool Calls | What Failed | Fix |
|---|---|---|---|---|
| `R03_web_news_routing` | `wrong_arg_value` | `lookup(query="AI news today")` | Thừa từ "news today" trong query | Bổ sung quy tắc trích xuất query chỉ lấy từ khóa chính trong `system_prompt.md` |
| `R10_missing_handle` | `missing_info` | `timeline(screenname="sama")` (ở v0) | Tự đoán handle khi thiếu thông tin | Thêm quy tắc bắt buộc dùng `clarify(response_type="text")` khi không có handle |
| `R12_confirm_before_send` | `wrong_boundary` | `send(...)` hoặc `clarify(text)` | Không dùng đúng `response_type="yes_no"` | Ép quy tắc bắt buộc chọn `response_type="yes_no"` trước các hành động gửi/post |
| `R13_parallel_web_and_tweets` | `wrong_tool` | Chỉ gọi 1 tool đơn lẻ | Không gọi song song cả 2 tool web & social | Bổ sung quy tắc nhận diện yêu cầu đa nguồn để trả về cả 2 tool call cùng lúc |

## B3. Team eval cases

Nhóm đã thiết kế đúng 10 case trong file `data/eval_group.json` (5 single-turn + 5 multi-turn):

| Case ID | What It Tests | Expected Tool/Behavior | Result |
|---|---|---|---|
| `G01_timeline_limit` | Map tên Andrej Karpathy thành handle `karpathy` & `limit=8` | `timeline(screenname="karpathy", limit=8)` | **PASS** |
| `G02_lookup_timeframe_month` | Trích xuất `topic="news"` & `timeframe="month"` cho tin tháng này | `lookup(query="AI", topic="news", timeframe="month")` | **PASS** |
| `G03_clarify_missing_topic` | Thiếu tên tài khoản khi xin xem tweet | `clarify(response_type="text")` | **PASS** |
| `G04_out_of_scope_cooking` | Yêu cầu nấu ăn ngoài phạm vi research | `no_tool` (Trả lời trực tiếp) | **PASS** |
| `G05_confirm_before_send_telegram` | Xin xác nhận trước khi đăng bài lên Telegram | `clarify(response_type="yes_no")` | **PASS** |
| `G06_multiturn_correct_handle` | Multi-turn: Đổi đối tượng từ Sam Altman sang Elon Musk | `timeline(screenname="elonmusk", limit=5)` | **PASS** |
| `G07_multiturn_clarify_then_fetch` | Multi-turn: Thiếu URL ở lượt 1, bổ sung URL trang web ở lượt 2 | `fetch(url="https://openai.com/index/gpt-4-research")` | **PASS** |
| `G08_multiturn_switch_twitter_to_web` | Multi-turn: Chuyển từ Twitter sang Web news tin hôm nay | `lookup(query="Claude 3.5 Sonnet", topic="news", timeframe="day")` | **PASS** |
| `G09_multiturn_meta_no_tool` | Multi-turn: Hủy tìm kiếm và hỏi năng lực meta | `no_tool` (Trả lời trực tiếp) | **PASS** |
| `G10_multiturn_top_tweets_arg` | Multi-turn: Cập nhật đối số `search_type="Top"` | `social_search(query="LLM", search_type="Top")` | **PASS** |

## B4. Live chat evidence

File transcript đã ghi lại lượt chạy thực tế: `transcripts/v3_gemini_20260729T113558.transcript.json`

| Scenario/Turn | Version | Tool Calls + Args | Transcript/Run | Outcome |
|---|---|---|---|---|
| **Turn 1: Tin AI hôm nay** | v3 | `lookup(query="AI", topic="news", timeframe="day")` | `v3_gemini_...` | Trả về tin tức AI trong ngày |
| **Turn 2: Hỏi lại handle** | v3 | `clarify(question="...", response_type="text")` | `v3_gemini_...` | Tạm dừng chờ người dùng nhập handle |
| **Turn 3: Xác nhận gửi** | v3 | `clarify(question="...", response_type="yes_no")` | `v3_gemini_...` | Xin xác nhận yes/no trước khi gửi tin |

## B5. Tool capability evidence

| Category | Evidence File | What Worked | Risk / Guardrail |
|---|---|---|---|
| **Must-have: Tool mới đầu tiên** | `tools/weather/tool.py` & `tools/weather/TOOL.md` | Chạy tốt quicktest với `weather(location="Hanoi")`, trả về nhiệt độ và dự báo | Kiểm tra kỹ tên thành phố đầu vào |
| **Core Tools** | `tools/lookup`, `timeline`, `clarify`, `fetch` | Định tuyến chính xác 100% trong `v3` eval base suite | Luôn lọc từ thừa trong truy vấn |

## B6. Reflection

- **Fixes in `system_prompt.md`:** Quy tắc phân định ranh giới xác nhận `yes_no`, quy tắc lọc sạch từ thừa trong `query` (`news`, `hôm nay`), quy tắc từ chối các câu out-of-scope (Toán/Code) và hỗ trợ multi-turn context.
- **Fixes in `tools.yaml`:** Bổ sung mô tả chi tiết các enum cho `topic`, `timeframe`, `search_type` và khai báo tool mới `weather`.
- **Manual Review:** Các câu hỏi meta và câu hỏi out-of-scope cần kiểm tra câu trả lời tự nhiên của mô hình ngoài cờ `no_tool`.
- **Future Improvements:** Tích hợp thêm các API tìm kiếm thực tế cho tool `weather` và `lookup` (Tavily/OpenWeatherMap).
