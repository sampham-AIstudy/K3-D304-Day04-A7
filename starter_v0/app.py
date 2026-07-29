from __future__ import annotations

import json
import io
import time
from datetime import datetime
from pathlib import Path
from typing import Any
import streamlit as st

from env_loader import load_lab_env
from providers import make_provider
from chat import run_model_tool_loop, trim_history, write_transcript
from tools import load_tool_declarations, to_openai_tools
from versioning import build_artifact_version, artifact_version_dict

ROOT = Path(__file__).parent
ARTIFACTS_DIR = ROOT / "artifacts"
TRANSCRIPTS_DIR = ROOT / "transcripts"
load_lab_env(ROOT)

# Auto Model Fallback Sequence
FALLBACK_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.6-flash",
    "gemini-3.1-pro",
]

# Helper function to extract actual text content from uploaded files (PDF, TXT, Code, etc.)
def _extract_file_content(file_name: str, file_type: str, file_bytes: bytes) -> str:
    if file_name.endswith(('.txt', '.md', '.py', '.json', '.csv', '.yaml', '.yml', '.log', '.html', '.css', '.js')):
        try:
            return file_bytes.decode('utf-8', errors='ignore')
        except Exception:
            return ""

    if file_name.endswith('.pdf') or file_type == 'application/pdf':
        try:
            import pypdf
            reader = pypdf.PdfReader(io.BytesIO(file_bytes))
            extracted_pages = []
            for i, page in enumerate(reader.pages):
                txt = page.extract_text()
                if txt and txt.strip():
                    extracted_pages.append(f"[Trang {i+1}]\n{txt.strip()}")
            return "\n\n".join(extracted_pages) if extracted_pages else "(Tệp PDF dạng hình ảnh hoặc không chứa lớp văn bản)"
        except Exception as exc:
            return f"(Không thể trích xuất PDF: {exc})"

    if file_type.startswith("image/"):
        return f"[Tệp hình ảnh đính kèm: {file_name} ({round(len(file_bytes)/1024, 1)} KB)]"

    return ""

# Helper function to sanitize any object (especially raw bytes) for JSON serialization
def _make_json_safe(obj: Any) -> Any:
    if isinstance(obj, bytes):
        return f"<binary data: {len(obj)} bytes>"
    if isinstance(obj, dict):
        return {k: _make_json_safe(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_make_json_safe(x) for x in obj]
    return obj

# Smart Fallback Engine: Tự động chuyển đổi model khi gặp lỗi hoặc 429 Rate Limit
def _run_with_model_fallback(provider_name: str, messages: list, tools: list, user_selected_model: str, max_tool_rounds: int) -> dict[str, Any]:
    if user_selected_model == "Auto (Smart Switch)":
        candidates = FALLBACK_MODELS
    else:
        candidates = [user_selected_model] + [m for m in FALLBACK_MODELS if m != user_selected_model]

    last_err = None
    for model_name in candidates:
        try:
            provider = make_provider(provider_name)
            res = run_model_tool_loop(
                provider=provider,
                messages=messages,
                tools=tools,
                model=model_name,
                max_tool_rounds=max_tool_rounds,
            )
            res["actual_model_used"] = model_name
            return res
        except Exception as exc:
            last_err = exc
            print(f"⚠️ Model {model_name} failed: {exc}. Trying fallback model...")

    raise last_err or RuntimeError("Tất cả các model dự phòng đều gặp sự cố kết nối.")

# ---------------------------------------------------------
# Page Configuration
# ---------------------------------------------------------
st.set_page_config(
    page_title="ChatGPT - AI Studio",
    page_icon="💬",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------
# Session State Initialization
# ---------------------------------------------------------
if "messages" not in st.session_state:
    st.session_state.messages = []
if "history" not in st.session_state:
    st.session_state.history = []
if "conversations" not in st.session_state:
    st.session_state.conversations = {}
if "active_conv_id" not in st.session_state:
    st.session_state.active_conv_id = "default"
    st.session_state.conversations["default"] = {
        "title": "Cuộc trò chuyện mới",
        "pinned": False,
        "created_at": datetime.now().strftime("%H:%M - %d/%m/%Y"),
    }
if "selected_model" not in st.session_state:
    st.session_state.selected_model = "Auto (Smart Switch)"
if "pending_prompt" not in st.session_state:
    st.session_state.pending_prompt = None
if "file_key" not in st.session_state:
    st.session_state.file_key = 0

# ---------------------------------------------------------
# CSS Theme & Ultra-Minimalist Injection (Pixel-Perfect)
# ---------------------------------------------------------
st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');

    html, body, [class*="css"], .stApp {
        font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif !important;
        font-size: 15px !important;
        background-color: #0b0f17 !important;
        color: #e2e8f0 !important;
    }

    header[data-testid="stHeader"] {
        background: transparent !important;
        z-index: 100 !important;
    }

    [data-testid="stSidebar"] {
        background-color: #111622 !important;
        border-right: 1px solid #1e2638 !important;
    }
    [data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 {
        color: #f8fafc !important;
        font-weight: 600 !important;
    }

    .block-container {
        padding-top: 3.8rem !important;
        padding-bottom: 7.5rem !important;
        max-width: 900px !important;
    }

    div[data-testid="stChatMessage"] {
        background: #161c2b !important;
        border: 1px solid #232d42 !important;
        border-radius: 16px !important;
        padding: 16px 20px !important;
        margin-bottom: 14px !important;
        box-shadow: 0 4px 16px rgba(0, 0, 0, 0.2) !important;
    }
    div[data-testid="stChatMessage"]:hover {
        border-color: #6366f1 !important;
    }

    .stButton>button {
        border-radius: 10px !important;
        background-color: #161c2b !important;
        color: #e2e8f0 !important;
        border: 1px solid #232d42 !important;
        font-weight: 500 !important;
        transition: all 0.2s ease !important;
    }
    .stButton>button:hover {
        background-color: #6366f1 !important;
        color: #ffffff !important;
        border-color: #6366f1 !important;
    }

    /* Single Unified Bottom Bar Form (Fixed Height Capsule - Pixel Perfect) */
    div[data-testid="stForm"] {
        position: fixed !important;
        bottom: 20px !important;
        left: 50% !important;
        transform: translateX(-50%) !important;
        width: 90% !important;
        max-width: 880px !important;
        height: 54px !important;
        max-height: 54px !important;
        border-radius: 28px !important;
        background: rgba(22, 28, 43, 0.95) !important;
        border: 1px solid rgba(99, 102, 241, 0.4) !important;
        padding: 4px 12px !important;
        box-shadow: 0 8px 32px rgba(0, 0, 0, 0.45), 0 0 16px rgba(99, 102, 241, 0.15) !important;
        backdrop-filter: blur(20px) !important;
        z-index: 9999 !important;
        display: flex !important;
        align-items: center !important;
        overflow: visible !important;
    }

    div[data-testid="stForm"] > div {
        width: 100% !important;
        height: 100% !important;
        display: flex !important;
        align-items: center !important;
    }

    div[data-testid="column"] {
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
    }

    div[data-testid="stPopover"] > button {
        background: rgba(255, 255, 255, 0.08) !important;
        border: 1px solid rgba(255, 255, 255, 0.15) !important;
        color: #cbd5e1 !important;
        border-radius: 50% !important;
        width: 36px !important;
        height: 36px !important;
        min-width: 36px !important;
        min-height: 36px !important;
        padding: 0px !important;
        font-size: 16px !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        margin: 0 !important;
    }
    div[data-testid="stPopover"] > button:hover {
        background: #6366f1 !important;
        color: #ffffff !important;
        border-color: #6366f1 !important;
    }

    div[data-testid="stForm"] div[data-baseweb="input"] {
        background: transparent !important;
        border: none !important;
    }
    div[data-testid="stForm"] input {
        color: #ffffff !important;
        font-size: 15px !important;
        padding: 0 8px !important;
    }

    /* Model Selectbox (Sát bên phải) - 36px height aligned */
    div[data-testid="stForm"] div[data-baseweb="select"] > div {
        background-color: rgba(99, 102, 241, 0.15) !important;
        border: 1px solid rgba(99, 102, 241, 0.35) !important;
        border-radius: 18px !important;
        color: #a5b4fc !important;
        font-size: 12px !important;
        font-weight: 600 !important;
        height: 36px !important;
        min-height: 36px !important;
        padding: 0 10px !important;
        display: flex !important;
        align-items: center !important;
    }

    div[data-testid="stForm"] .stButton > button {
        background: linear-gradient(135deg, #6366f1 0%, #4f46e5 100%) !important;
        color: #ffffff !important;
        border-radius: 50% !important;
        width: 36px !important;
        height: 36px !important;
        min-width: 36px !important;
        min-height: 36px !important;
        padding: 0px !important;
        font-size: 16px !important;
        border: none !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        margin: 0 !important;
    }

    code, pre {
        font-family: 'JetBrains Mono', monospace !important;
        border-radius: 8px !important;
    }

    .online-dot {
        width: 8px;
        height: 8px;
        background-color: #10b981;
        border-radius: 50%;
        display: inline-block;
        box-shadow: 0 0 8px #10b981;
    }
    .model-badge {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 4px 12px;
        border-radius: 20px;
        background: rgba(99, 102, 241, 0.15);
        border: 1px solid rgba(99, 102, 241, 0.3);
        color: #818cf8;
        font-size: 12px;
        font-weight: 600;
    }
    </style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------
# Load Artifacts & Model Declarations
# ---------------------------------------------------------
system_prompt_path = ARTIFACTS_DIR / "system_prompt.md"
tools_path = ARTIFACTS_DIR / "tools.yaml"

system_prompt_base = system_prompt_path.read_text(encoding="utf-8") if system_prompt_path.exists() else "You are a helpful research assistant."
declarations = load_tool_declarations(tools_path) if tools_path.exists() else []
openai_tools = to_openai_tools(declarations)

# Dynamically inject current real-time clock context into system prompt
now_realtime_str = datetime.now().strftime("%d/%m/%Y (%A) - %H:%M:%S")
system_prompt = f"Current Real-Time System Clock: {now_realtime_str}\nToday's Date: {datetime.now().strftime('%d/%m/%Y')}\n\n" + system_prompt_base

version = "v3"
artifact_version_obj = build_artifact_version(version, system_prompt_path, tools_path)
artifact_ver_str = artifact_version_obj.artifact_version
ver_dict = artifact_version_dict(artifact_version_obj)

# ---------------------------------------------------------
# SIDEBAR (Minimalist Navigation)
# ---------------------------------------------------------
with st.sidebar:
    st.markdown("""
        <div style='display: flex; align-items: center; justify-content: space-between; margin-bottom: 16px;'>
            <div style='font-size: 18px; font-weight: 700; color: #f8fafc;'>💬 ChatGPT / AI</div>
            <div><span class='online-dot'></span> <span style='font-size: 11px; color: #10b981;'>Online</span></div>
        </div>
    """, unsafe_allow_html=True)

    if st.button("➕ Đoạn chat mới", use_container_width=True):
        st.session_state.messages = []
        st.session_state.history = []
        new_id = f"chat_{int(time.time())}"
        st.session_state.conversations[new_id] = {
            "title": "Cuộc trò chuyện mới",
            "pinned": False,
            "created_at": datetime.now().strftime("%H:%M"),
        }
        st.session_state.active_conv_id = new_id
        st.rerun()

    st.markdown("---")

    search_q = st.text_input("🔍 Tìm kiếm cuộc trò chuyện...", key="search_history", placeholder="Nhập từ khóa...")

    st.markdown("##### 📜 Lịch sử hội thoại")
    
    conv_items = list(st.session_state.conversations.items())
    if search_q.strip():
        conv_items = [(cid, c) for cid, c in conv_items if search_q.lower() in c.get("title", "").lower()]

    pinned_convs = [(cid, c) for cid, c in conv_items if c.get("pinned", False)]
    recent_convs = [(cid, c) for cid, c in conv_items if not c.get("pinned", False)]

    if pinned_convs:
        st.caption("📌 ĐÃ GHIM")
        for cid, cinfo in pinned_convs:
            col_t, col_act = st.columns([0.8, 0.2])
            with col_t:
                if st.button(f"📌 {cinfo['title'][:18]}", key=f"btn_{cid}", use_container_width=True):
                    st.session_state.active_conv_id = cid
                    st.rerun()
            with col_act:
                with st.popover("⚙️"):
                    if st.button("Unpin 📌", key=f"unpin_{cid}"):
                        st.session_state.conversations[cid]["pinned"] = False
                        st.rerun()
                    if st.button("Xóa 🗑️", key=f"del_{cid}"):
                        del st.session_state.conversations[cid]
                        if st.session_state.active_conv_id == cid:
                            st.session_state.messages = []
                            st.session_state.history = []
                        st.rerun()

    st.caption("🕒 GẦN ĐÂY")
    if recent_convs:
        for cid, cinfo in recent_convs:
            col_t, col_act = st.columns([0.8, 0.2])
            with col_t:
                if st.button(f"💬 {cinfo['title'][:18]}", key=f"btn_{cid}", use_container_width=True):
                    st.session_state.active_conv_id = cid
                    st.rerun()
            with col_act:
                with st.popover("⚙️"):
                    if st.button("Pin 📌", key=f"pin_{cid}"):
                        st.session_state.conversations[cid]["pinned"] = True
                        st.rerun()
                    if st.button("Xóa 🗑️", key=f"del_{cid}"):
                        del st.session_state.conversations[cid]
                        if st.session_state.active_conv_id == cid:
                            st.session_state.messages = []
                            st.session_state.history = []
                        st.rerun()
    else:
        st.caption("Chưa có lịch sử.")

    st.markdown("---")
    st.markdown("""
        <div style='display: flex; align-items: center; gap: 10px; padding: 6px;'>
            <div style='width: 32px; height: 32px; border-radius: 50%; background: linear-gradient(135deg, #6366f1, #a855f7); display: flex; align-items: center; justify-content: center; font-weight: bold; color: white; font-size: 12px;'>US</div>
            <div>
                <div style='font-size: 13px; font-weight: 600; color: #f1f5f9;'>VinAI Developer</div>
                <div style='font-size: 11px; color: #94a3b8;'>Auto Fallback Enabled</div>
            </div>
        </div>
    """, unsafe_allow_html=True)

# ---------------------------------------------------------
# MAIN CHAT HEADER (Fully Visible Top Navbar)
# ---------------------------------------------------------
col_h1, col_h2 = st.columns([0.7, 0.3])
with col_h1:
    st.markdown(f"""
        <div style='display: flex; align-items: center; gap: 10px;'>
            <h3 style='margin: 0; font-weight: 700; color: #f8fafc; font-size: 20px;'>{st.session_state.selected_model}</h3>
            <span class='model-badge'><span class='online-dot'></span> Auto Switcher</span>
        </div>
    """, unsafe_allow_html=True)

with col_h2:
    h_col1, h_col2 = st.columns([0.5, 0.5])
    with h_col1:
        if st.button("🗑️ Xóa chat", help="Xóa sạch hội thoại"):
            st.session_state.messages = []
            st.session_state.history = []
            st.rerun()
    with h_col2:
        if st.session_state.messages:
            json_safe_messages = _make_json_safe(st.session_state.messages)
            chat_export_str = json.dumps(json_safe_messages, ensure_ascii=False, indent=2)
            st.download_button("📥 Export", data=chat_export_str, file_name="chat_export.json", mime="application/json")

# ---------------------------------------------------------
# WELCOME SCREEN
# ---------------------------------------------------------
if not st.session_state.messages:
    st.markdown("""
        <div style='text-align: center; padding: 40px 20px 20px 20px;'>
            <div style='font-size: 40px; margin-bottom: 12px;'>⚡</div>
            <h2 style='font-weight: 700; color: #f8fafc; margin-bottom: 10px;'>Chúng ta nên bắt đầu từ đâu hôm nay?</h2>
            <p style='color: #94a3b8; max-width: 520px; margin: 0 auto 32px auto; font-size: 14px; line-height: 1.6;'>
                Hệ thống AI tự động xoay vòng Model (Auto Switch) sẵn sàng hỗ trợ bạn lập trình, nghiên cứu và giải quyết vấn đề.
            </p>
        </div>
    """, unsafe_allow_html=True)

    sc1, sc2, sc3 = st.columns(3)
    with sc1:
        if st.button("💡 Thuật toán Python\nTối ưu danh sách & dữ liệu", use_container_width=True):
            st.session_state.pending_prompt = "Hãy giúp tôi viết thuật toán Python tối ưu xử lý dữ liệu."
            st.rerun()
    with sc2:
        if st.button("📊 Phân tích dữ liệu\nBiểu đồ và chiến lược", use_container_width=True):
            st.session_state.pending_prompt = "Hãy giúp tôi phân tích chiến lược xử lý dữ liệu."
            st.rerun()
    with sc3:
        if st.button("🛠️ Debug & Refactor\nKiểm tra tối ưu mã nguồn", use_container_width=True):
            st.session_state.pending_prompt = "Hãy hướng dẫn tôi refactor và debug mã nguồn Python."
            st.rerun()

# ---------------------------------------------------------
# RENDER MESSAGES STREAM
# ---------------------------------------------------------
for idx, msg in enumerate(st.session_state.messages):
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        
        if "attached_file" in msg and msg["attached_file"]:
            finfo = msg["attached_file"]
            if finfo["type"].startswith("image/"):
                st.image(finfo["data"], caption=finfo["name"], use_container_width=True)
            else:
                st.caption(f"📁 File đính kèm: {finfo['name']}")

        if msg["role"] == "assistant" and "rounds" in msg and msg["rounds"]:
            with st.expander("🧠 Execution Trace & Tools", expanded=False):
                for r in msg["rounds"]:
                    st.markdown(f"**Round {r['round']}**")
                    for call in r.get("tool_calls", []):
                        st.code(f"Tool Call: {call['name']}({json.dumps(call['args'], ensure_ascii=False)})")
                    for res in r.get("tool_results", []):
                        tool_name = res.get("tool", "")
                        result_data = res.get("result", {})
                        st.json(result_data)

        if msg["role"] == "assistant":
            m_col1, m_col2, m_col3, _ = st.columns([0.08, 0.08, 0.08, 0.76])
            with m_col1:
                liked = msg.get("liked", False)
                if st.button("👍" if not liked else "💚", key=f"like_{idx}"):
                    st.session_state.messages[idx]["liked"] = True
                    st.session_state.messages[idx]["disliked"] = False
                    st.rerun()
            with m_col2:
                disliked = msg.get("disliked", False)
                if st.button("👎" if not disliked else "💔", key=f"dislike_{idx}"):
                    st.session_state.messages[idx]["disliked"] = True
                    st.session_state.messages[idx]["liked"] = False
                    st.rerun()
            with m_col3:
                st.download_button("📥", data=msg["content"], file_name=f"response_{idx}.md", mime="text/markdown", key=f"dl_{idx}")

# ---------------------------------------------------------
# SINGLE UNIFIED PILL CAPSULE FORM & HORIZONTAL FILE PREVIEW BUBBLE
# ---------------------------------------------------------
default_input_val = st.session_state.pop("pending_prompt", "")
current_uploader_file = st.session_state.get(f"file_uploader_{st.session_state.file_key}")

if current_uploader_file is not None:
    st.markdown(f"""
        <div style='display: inline-flex; align-items: center; gap: 8px; padding: 6px 14px; background: linear-gradient(135deg, rgba(99, 102, 241, 0.2) 0%, rgba(168, 85, 247, 0.15) 100%); border: 1px solid rgba(99, 102, 241, 0.4); border-radius: 20px; color: #a5b4fc; font-size: 13px; font-weight: 500; margin-bottom: 8px; box-shadow: 0 2px 10px rgba(99, 102, 241, 0.15);'>
            <span>📄 <b>{current_uploader_file.name}</b> ({round(len(current_uploader_file.getvalue()) / 1024, 1)} KB)</span>
        </div>
    """, unsafe_allow_html=True)

with st.form("unified_chat_capsule", clear_on_submit=True):
    col_attach, col_text, col_model, col_send = st.columns([0.06, 0.60, 0.28, 0.06])
    
    with col_attach:
        with st.popover("📎", help="Đính kèm file hoặc hình ảnh"):
            st.file_uploader("Upload", type=["png", "jpg", "jpeg", "txt", "pdf", "py", "json", "md", "csv"], key=f"file_uploader_{st.session_state.file_key}", label_visibility="collapsed")
            
    with col_text:
        user_input = st.text_input("Message ChatGPT...", value=default_input_val, placeholder="Hỏi bất kỳ điều gì với ChatGPT...", label_visibility="collapsed")
        
    with col_model:
        model_opts = ["Auto (Smart Switch)", "gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.1-pro"]
        curr_idx = model_opts.index(st.session_state.selected_model) if st.session_state.selected_model in model_opts else 0
        selected_model = st.selectbox(
            "Model",
            options=model_opts,
            index=curr_idx,
            label_visibility="collapsed"
        )
        st.session_state.selected_model = selected_model
        
    with col_send:
        submitted = st.form_submit_button("⬆")

# ---------------------------------------------------------
# RESPONSE GENERATION & STREAMING EXECUTION (WITH SMART FALLBACK)
# ---------------------------------------------------------
if submitted and user_input.strip():
    attached_info = None
    file_content_extracted = ""

    if current_uploader_file is not None:
        file_bytes = current_uploader_file.getvalue()
        file_name = current_uploader_file.name
        file_type = current_uploader_file.type
        
        attached_info = {"name": file_name, "type": file_type, "data": file_bytes}
        file_content_extracted = _extract_file_content(file_name, file_type, file_bytes)

    if file_content_extracted:
        final_user_content = f"--- NỘI DUNG TỆP ĐÍNCH KÈM ({current_uploader_file.name}) ---\n{file_content_extracted}\n--- KẾT THÚC TỆP ---\n\nCâu hỏi: {user_input.strip()}"
    else:
        final_user_content = user_input.strip()

    st.session_state.messages.append({
        "role": "user",
        "content": user_input.strip(),
        "attached_file": attached_info,
        "timestamp": datetime.now().strftime("%H:%M")
    })
    st.session_state.history.append({"role": "user", "content": final_user_content})

    active_cid = st.session_state.active_conv_id
    if active_cid in st.session_state.conversations and st.session_state.conversations[active_cid]["title"] == "Cuộc trò chuyện mới":
        st.session_state.conversations[active_cid]["title"] = user_input.strip()[:24]

    provider_name = "gemini"
    user_selected_model = st.session_state.selected_model

    # Clear attached file key after submission so file is never duplicated!
    st.session_state.file_key += 1

    with st.chat_message("user"):
        st.markdown(user_input.strip())
        if attached_info:
            if attached_info["type"].startswith("image/"):
                st.image(attached_info["data"], caption=attached_info["name"], use_container_width=True)
            else:
                st.caption(f"📁 File đính kèm: {attached_info['name']}")

    with st.chat_message("assistant"):
        with st.spinner("🧠 AI đang phân tích và tự động điều phối Model (Auto Fallback)..."):
            try:
                trimmed = trim_history(st.session_state.history, window=5)
                full_messages = [{"role": "system", "content": system_prompt}, *trimmed]
                
                # Execute with Smart Auto Fallback engine
                loop_result = _run_with_model_fallback(
                    provider_name=provider_name,
                    messages=full_messages,
                    tools=openai_tools,
                    user_selected_model=user_selected_model,
                    max_tool_rounds=5,
                )
                
                response_text = loop_result.get("assistant_text", "")
                rounds = loop_result.get("rounds", [])
                actual_model = loop_result.get("actual_model_used", user_selected_model)

                def stream_data():
                    words = response_text.split(" ")
                    for word in words:
                        yield word + " "
                        time.sleep(0.02)

                st.write_stream(stream_data)

                if rounds:
                    with st.expander("🧠 Execution Trace & Tools", expanded=True):
                        st.caption(f"🤖 Model thực tế đã xử lý: **{actual_model}**")
                        for r in rounds:
                            st.markdown(f"**Round {r['round']}**")
                            for call in r.get("tool_calls", []):
                                st.code(f"Tool Call: {call['name']}({json.dumps(call['args'], ensure_ascii=False)})")
                            for res in r.get("tool_results", []):
                                tool_name = res.get("tool", "")
                                result_data = res.get("result", {})
                                st.json(result_data)

                st.session_state.messages.append({
                    "role": "assistant",
                    "content": response_text,
                    "rounds": rounds,
                    "timestamp": datetime.now().strftime("%H:%M")
                })
                st.session_state.history.append({
                    "role": "assistant",
                    "content": response_text
                })

                session_id = f"ui_run_{datetime.now().strftime('%Y%m%dT%H%M%S')}"
                transcript_data = {
                    "session_id": session_id,
                    "artifact_version": artifact_ver_str,
                    "prompt_hash": ver_dict["prompt_hash"],
                    "tools_hash": ver_dict["tools_hash"],
                    "provider": provider_name,
                    "model": actual_model,
                    "rounds": rounds,
                }
                write_transcript(TRANSCRIPTS_DIR / f"{session_id}.json", _make_json_safe(transcript_data))

            except Exception as exc:
                st.error(f"Lỗi kết nối Provider/Model: {exc}")
    
    st.rerun()
