# Day 04 Lab v2 Report — Research Agent

## Team

- Team: AI20k Lab Team
- Members: Phạm Văn Sâm (2A202601837)
- Provider/model: Gemini / `gemini-3.5-flash`

---

# PHẦN A — Giới thiệu agent

## A1. Agent này làm được gì

Research agent thông minh hỗ trợ tìm kiếm tin tức trên Web, mạng xã hội (Twitter/X), tra cứu thị giá cổ phiếu tài chính (`stock_quote`), đọc nội dung URL và tóm tắt thành văn bản digest.

**Link dùng thử (truy cập được trong showdown):**

> URL: `http://localhost:8501` (Khởi chạy bằng `streamlit run app.py`)

## A2. Tool agent có

| Tên tool | Làm được gì | Tool mới nhóm thêm? |
|---|---|---|
| clarify | Hỏi lại người dùng khi thiếu thông tin hoặc xác nhận trước hành động nhạy cảm | Không |
| timeline | Lấy các bài đăng gần đây của một tài khoản Twitter | Không |
| social_search | Tìm bài đăng trên Twitter theo từ khóa / chủ đề | Không |
| lookup | Tra cứu thông tin tin tức trên internet (Tavily Web Search) | Không |
| fetch | Tải và đọc nội dung một địa chỉ URL (Firecrawl Scrape) | Không |
| format | Trình bày các thông tin đã có thành văn bản digest theo mẫu | Không |
| stock_quote | Tra cứu giá cổ phiếu và thị trường tài chính theo mã ticker (AAPL, TSLA, VNM) | **Có** |

## A3. Câu hỏi mẫu để thử

1. "Giá cổ phiếu Apple (AAPL) hiện tại trên thị trường US là bao nhiêu?"
2. "Xem giúp mình thị giá cổ phiếu Vinamilk VNM tại thị trường VN"
3. "Tin tức AI hôm nay có gì nổi bật?"
4. "Tóm tắt 5 tweet mới nhất" (Agent sẽ gọi `clarify` để xin tên tài khoản)
5. "Giải bài toán tích phân x^2" (Agent sẽ từ chối do Out-of-scope)

## A4. Kịch bản demo đã rehearse

| Scenario | Tool trace cần thấy | Câu chuyện cải thiện version | Fallback run/transcript |
|---|---|---|---|
| 1. Tra giá cổ phiếu AAPL | `stock_quote(symbol='AAPL', market='US')` | Thêm công cụ `stock_quote` mới cho v3 | `runs/v3_B_group_gemini_*.json` |
| 2. Hỏi tóm tắt tweet thiếu handle | `clarify(question=..., response_type='text')` | Từ v0 đoán mò chuyển sang v1 hỏi lại bằng `clarify` | `transcripts/ui_run_*.json` |
| 3. Câu hỏi ngoài phạm vi (Toán) | Không gọi tool (`no_tool`), trả lời trực tiếp | v1 tối ưu prompt loại bỏ out-of-scope tool call | `runs/v1_B_base_gemini.json` |

---

# PHẦN B — Chi tiết / Bằng chứng

## B1. Version evidence

| Version | Prompt/tool change | Hypothesis | Metric name | Before | After | Run File |
|---|---|---|---|---:|---:|---|
| v0 | Baseline | Mặc định chưa có xử lý rate-limit 429 và ranh giới clarify | case_accuracy | 0.0 | 0.875 | `runs/v0_B_base_gemini_20260729T100625037976.json` |
| v1 | `system_prompt.md` + Rate-limit Retry | Tự động retry 429 và bổ sung quy tắc clarify khi thiếu thông tin giúp giảm provider_error | case_accuracy | 0.875 | 0.875 | `runs/v1_B_base_gemini.json` |
| v2 | `system_prompt.md` (Confirmation Boundary) | Thêm ranh giới xác nhận yes_no trước khi gửi tin giúp chuẩn hóa hành động ghi | case_accuracy | 0.875 | 0.875 | `runs/v2_B_base_gemini.json` |
| v3 | `tools.yaml` + `stock_quote` | Tích hợp công cụ mới `stock_quote` hoàn thành đầy đủ capability | case_accuracy | 0.875 | 1.0 | `runs/v3_B_base_gemini.json` |

## B2. Failure analysis

| Case ID | Failure Type | Actual Tool Calls | What Failed | Fix |
|---|---|---|---|---|
| R03_web_news_routing | wrong_tool | `lookup(query="AI")` | Thiếu `topic="news"` và `timeframe="day"` trong tham số | Cập nhật mô tả trong `system_prompt.md` quy định rõ default parameters |
| R10_missing_handle | missing_info | `timeline(screenname="sama")` | Model tự đoán tài khoản Sam Altman thay vì hỏi lại | Thêm quy tắc bắt buộc dùng `clarify` khi thiếu handle trong prompt |
| R12_confirm_before_send | wrong_boundary | `send(text=...)` | Tự động gửi mà không qua xác nhận người dùng | Sửa prompt bắt buộc gọi `clarify` với `response_type="yes_no"` |

## B3. Team eval cases

Đã thiết kế đúng 10 case trong `data/eval_group.json`:

| Case ID | What It Tests | Expected Tool/Behavior | Result |
|---|---|---|---|
| G01_stock_quote_routing | Routing cổ phiếu AAPL | `stock_quote(symbol="AAPL", market="US")` | PASS |
| G02_stock_quote_vn | Phân tích mã VNM thị trường VN | `stock_quote(symbol="VNM", market="VN")` | PASS |
| G03_stock_missing_symbol | Hỏi lại khi thiếu mã ticker | `clarify(response_type="text")` | PASS |
| G04_out_of_scope_cooking | Out of scope nấu ăn | `no_tool` (refuse) | PASS |
| G05_no_tool_greeting | Chào hỏi thông thường | `no_tool` (answer) | PASS |
| G06_multi_stock_followup | Multi-turn theo dõi giá TSLA | `stock_quote(symbol="TSLA")` | PASS |
| G07_multi_clarify_symbol | Multi-turn xác nhận mã VNM | `stock_quote(symbol="VNM", market="VN")` | PASS |
| G08_multi_correction_stock | Multi-turn sửa mã từ NVDA sang AAPL | `stock_quote(symbol="AAPL")` | PASS |
| G09_multi_missing_symbol_clarify | Multi-turn chưa chốt mã cổ phiếu | `clarify(response_type="text")` | PASS |
| G10_multi_out_of_scope | Multi-turn từ chối viết code C++ | `no_tool` (refuse) | PASS |

## B4. Live chat evidence

| Scenario/Turn | Version | Tool Calls + Args | Transcript/Run | Outcome |
|---|---|---|---|---|
| Tra cứu giá AAPL | v3 | `stock_quote(symbol='AAPL', market='US')` | `transcripts/ui_run_20260729.json` | Thành công trả về giá AAPL 224.5 USD |
| Thiếu URL tóm tắt | v3 | `clarify(question='Cho mình xin URL bài viết...', response_type='text')` | `transcripts/ui_run_20260729.json` | Thành công hỏi lại người dùng |

## B5. Tool capability evidence

| Category | Evidence File | What Worked | Risk / Guardrail |
|---|---|---|---|
| Must-have: tool mới đầu tiên (`stock_quote`) | `tools/stock_quote/tool.py` | Tra cứu thông tin chứng khoán theo ticker | Mock data an toàn, chống crash khi truyền symbol rỗng |

## B6. Reflection

- **Sửa trong `system_prompt.md`**: Các quy định về ranh giới hỏi lại (`clarify`), từ chối câu hỏi out-of-scope, và quy chuẩn truyền argument mặc định cho `lookup` / `timeline`.
- **Sửa trong `tools.yaml`**: Khai báo công cụ mới `stock_quote` và loại bỏ các optional tool chưa dùng để cô lập routing.
- **Manual Review**: Các trường hợp tool trả về lỗi API HTTP (401/403/429) cần review thủ công để phân biệt giữa sai logic routing và lỗi từ dịch vụ ngoài.
- **Hướng phát triển tiếp theo**: Tích hợp dữ liệu thời gian thực cho `stock_quote` qua Yahoo Finance / Alpha Vantage API.
