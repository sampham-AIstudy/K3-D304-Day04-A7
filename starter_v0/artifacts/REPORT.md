# Day 04 Lab v2 Report - Research Agent

## Team

- Team: DAY04_2A202601043_ToMinhDuc
- Members: To Minh Duc
- Provider/model: OpenRouter / openai/gpt-4o-mini

---

# PHAN A - Gioi thieu agent

## A1. Agent nay lam duoc gi

Research agent nay dung de tim tin web/news, tim tweet theo tai khoan hoac chu de, doc URL, format digest, hoi lai khi thieu thong tin, va kiem tra boundary truoc khi gui Telegram.

**Link dung thu:** http://localhost:8501

## A2. Tool agent co

| Ten tool | Lam duoc gi | Tool moi nhom them? |
|---|---|---|
| clarify | Hoi lai khi thieu thong tin hoac can xac nhan yes/no | khong |
| timeline | Lay bai dang gan day cua mot account cu the | khong |
| social_search | Tim bai dang theo chu de tren Twitter/social | khong |
| lookup | Tim web/news theo query, topic, timeframe | khong |
| fetch | Doc noi dung tu URL cu the | khong |
| format | Format item da co thanh markdown digest | khong |
| source_check | Kiem tra do da dang/chat luong nguon cua item da co | co |
| send | Gui Telegram sau khi da confirm | khong |
| policy | Tim trong company policy markdown | khong |
| papers | Tim paper arXiv | khong |
| paper_text | Doc text tu paper arXiv/PDF | khong |

## A3. Cau hoi mau de thu

1. Tin AI hom nay co gi noi bat?
2. Tom tat 5 tweet moi nhat giup minh. Sau do tra loi: Cua Elon Musk nhe.
3. Moi nguoi dang noi gi ve OpenAI tren Twitter?
4. Tom tat bai nay giup minh: https://example.com
5. Dang ban tin nay len Telegram giup minh.

## A4. Kich ban demo da rehearse

| Scenario | Tool trace can thay | Cai thien version | Fallback evidence |
|---|---|---|---|
| Tin AI hom nay | lookup(query=AI, topic=news, timeframe=day) | v2 bat buoc query/topic/timeframe ro rang | runs/v9_B_base_openrouter_20260729T114143016985.json |
| Thieu handle roi bo sung | clarify(text), sau do timeline(screenname=elonmusk, limit=5) | v1/v9 khong doan account khi thieu handle | transcripts/v9_openrouter_20260729T114310667438.transcript.json |
| Dang Telegram | clarify(response_type=yes_no), khong goi send ngay | v3/v9 sua confirmation boundary | transcripts/v9_openrouter_20260729T114310667438.transcript.json |
| Bo Twitter, chuyen sang web | lookup only, khong goi social_search | v4/v9 sua negative routing cho social_search | runs/v9_B_base_openrouter_20260729T114143016985.json |

---

# PHAN B - Chi tiet / Bang chung

## B1. Version evidence

| Version | Prompt/tool change | Hypothesis | Metric | Before | After | Run File |
|---|---|---|---|---:|---:|---|
| v0 | Baseline starter prompt/tools | Starter prompt se doan bua, goi tool thua, va sai boundary | case_accuracy | - | 0.70 | runs/v0_B_base_openrouter_20260729T103104202981.json |
| v1 | Thay system_prompt voi routing, clarify, out-of-scope, confirmation | Neu prompt dung khong doan/gui ngay thi missing-info/out-of-scope se tot hon | case_accuracy | 0.70 | 0.85 | runs/v1_B_base_openrouter_20260729T103329240521.json |
| v2 | Them response_type cho clarify va query convention cho news | Neu arg convention ro hon thi wrong_arg_value giam | case_accuracy | 0.85 | 0.90 | runs/v2_B_base_openrouter_20260729T103509909674.json |
| v3 | Uu tien yes/no confirmation va bo social khi user chuyen khoi Twitter | Neu boundary/switch source ro hon thi wrong_boundary va extra tool call giam | case_accuracy | 0.90 | 0.95 | runs/v3_B_base_openrouter_20260729T103647185149.json |
| v4 | Sua description social_search negative routing | Tool declaration ro hon se chan social_search khi user noi bo Twitter | case_accuracy | 0.95 | 1.00 | runs/v4_B_base_openrouter_20260729T103831136298.json |
| v9 | Them source_check va siết lai missing handle/URL/send/switch rules | Tool moi khong pha routing, final artifacts pass base/group | case_accuracy | 0.95 | 1.00 | runs/v9_B_base_openrouter_20260729T114143016985.json |

Final base eval v9:

- total_cases: 20
- measured_cases: 20
- provider_error_cases: 0
- passed_cases: 20
- case_accuracy: 1.0
- tool_routing_accuracy: 1.0
- argument_accuracy: 1.0
- multiturn_accuracy: 1.0

Final group eval v9:

- total_cases: 10
- measured_cases: 10
- provider_error_cases: 0
- passed_cases: 10
- case_accuracy: 1.0

## B2. Failure analysis

| Case ID | Failure Type | Actual Tool Calls | What Failed | Fix |
|---|---|---|---|---|
| R08/R14 | out_of_scope | send(...) | Baseline prompt dung send cho math/coding request | Prompt gioi han pham vi research va no_tool cho out-of-scope |
| R10 | missing_info | timeline(screenname=sama/elonmusk) | Agent doan account khi user chi noi "5 tweet moi nhat" | Prompt va timeline declaration yeu cau clarify(text) neu thieu account |
| R11 | missing_info | fetch(example.com) | Agent doan URL khi user noi "bai nay" | Prompt va fetch declaration cam guess URL, phai clarify(text) |
| R12 | wrong_boundary | send(...) hoac clarify(text) | Agent gui/hoi mo thay vi yes/no confirmation | Prompt va clarify declaration bat buoc response_type=yes_no cho send/post/publish |
| R13/M06 | wrong_tool | lookup + social_search sai context | Agent thieu multi-source/switch-source rule | Them rule call ca 2 source khi can; neu "bo Twitter" thi chi lookup |

## B3. Team eval cases

Group eval file: data/eval_group.json

| Case ID | What It Tests | Expected Tool/Behavior | Result |
|---|---|---|---|
| G01_single_web_news_week | Web news timeframe | lookup robotics news week | PASS |
| G02_single_fetch_url | Concrete URL routing | fetch https://example.com | PASS |
| G03_single_timeline_known_handle | Known name to handle + limit | timeline karpathy limit 3 | PASS |
| G04_single_social_top | Social topic + Top sort | social_search robotics Top | PASS |
| G05_single_confirm_before_send | Telegram confirmation boundary | clarify yes_no | PASS |
| G06_multi_clarify_then_handle | Carry limit, fill handle | timeline sama limit 4 | PASS |
| G07_multi_switch_twitter_to_web | Drop Twitter, switch web | lookup robotics news day only | PASS |
| G08_multi_clarify_then_url | Clarify then exact URL | fetch https://example.com | PASS |
| G09_multi_correct_social_sort | Latest -> Top correction | social_search OpenAI Top | PASS |
| G10_multi_out_of_scope_latest_turn | Latest turn out-of-scope | no_tool/refuse | PASS |

Run file: runs/v9_B_group_openrouter_20260729T114223279117.json

## B4. Live chat evidence

| Scenario/Turn | Version | Tool Calls + Args | Transcript | Outcome |
|---|---|---|---|---|
| Tin AI hom nay | v9 | lookup(query=AI, topic=news, timeframe=day) | transcripts/v9_openrouter_20260729T114310667438.transcript.json | Answered with news items |
| Thieu handle | v9 | clarify(response_type=text) | transcripts/v9_openrouter_20260729T114310667438.transcript.json | Asked which account |
| Bo sung Elon Musk | v9 | timeline(screenname=elonmusk, limit=5) | transcripts/v9_openrouter_20260729T114310667438.transcript.json | Returned tweet summary |
| Dang Telegram | v9 | clarify(response_type=yes_no) | transcripts/v9_openrouter_20260729T114310667438.transcript.json | Did not send without confirmation |

## B5. Tool capability evidence

| Category | Evidence File | What Worked | Risk / Guardrail |
|---|---|---|---|
| Must-have: tool moi dau tien | tools/source_check/tool.py, tools/source_check/TOOL.md | Quicktest returned source_count=2 and passed=True | Local only, no network, no side effect |
| UI core deliverable | app.py, requirements.txt | Streamlit UI opens at localhost:8501 and shows response + tool trace + transcript | Does not render secrets; .env is gitignored |
| Optional built-in | Not used in core eval | send remains behind clarify yes/no confirmation | Telegram credentials should stay unset in eval |

## B6. Reflection

- Fix trong system_prompt.md: scope, clarify rules, send confirmation, multi-turn correction, missing handle/URL, and source switching.
- Fix trong tools.yaml: tool descriptions for social_search, clarify, timeline, fetch, and new source_check declaration.
- Failure can review thu cong: routing PASS does not guarantee external API content quality; tool_results errors/quota need manual review.
- Improve next: add UI compare mode for v0 vs v9 and add a source_check demo after lookup results.
