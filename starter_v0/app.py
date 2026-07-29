from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
import streamlit as st

from env_loader import load_lab_env
from providers import make_provider
from chat import run_model_tool_loop, trim_history, write_transcript, json_text
from tools import load_tool_declarations, to_openai_tools
from versioning import build_artifact_version, artifact_version_dict

ROOT = Path(__file__).parent
ARTIFACTS_DIR = ROOT / "artifacts"
TRANSCRIPTS_DIR = ROOT / "transcripts"
load_lab_env(ROOT)

st.set_page_config(
    page_title="Research Agent UI & Trace Inspector",
    page_icon="🤖",
    layout="wide",
)

st.title("🤖 Research Agent UI & Execution Trace")

# Sidebar Configuration
st.sidebar.header("⚙️ Configuration")
provider_name = st.sidebar.selectbox("Provider", ["gemini", "openrouter", "openai", "anthropic"], index=0)
version = st.sidebar.text_input("Version Label", "v3")

system_prompt_path = ARTIFACTS_DIR / "system_prompt.md"
tools_path = ARTIFACTS_DIR / "tools.yaml"

if system_prompt_path.exists():
    system_prompt = system_prompt_path.read_text(encoding="utf-8")
else:
    system_prompt = "You are a research assistant."

if tools_path.exists():
    declarations = load_tool_declarations(tools_path)
else:
    declarations = []

openai_tools = to_openai_tools(declarations)
artifact_version_obj = build_artifact_version(version, system_prompt_path, tools_path)
artifact_ver_str = artifact_version_obj.artifact_version
ver_dict = artifact_version_dict(artifact_version_obj)


st.sidebar.markdown("---")
st.sidebar.markdown(f"**Artifact Version:** `{artifact_ver_str}`")
st.sidebar.markdown(f"**Prompt Hash:** `{ver_dict['prompt_hash'][:12]}`")
st.sidebar.markdown(f"**Tools Hash:** `{ver_dict['tools_hash'][:12]}`")

with st.sidebar.expander("📄 View System Prompt"):
    st.code(system_prompt, language="markdown")

with st.sidebar.expander("🛠️ View Loaded Tools"):
    st.json(declarations)

# Session State Initialization
if "messages" not in st.session_state:
    st.session_state.messages = []
if "history" not in st.session_state:
    st.session_state.history = []
if "transcripts" not in st.session_state:
    st.session_state.transcripts = []

# Tabs for Chat & Transcript Analysis
tab_chat, tab_transcripts = st.tabs(["💬 Live Agent Chat & Trace", "📜 Run Transcripts"])

with tab_chat:
    # Display Chat History
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if "rounds" in msg and msg["rounds"]:
                with st.expander("🔍 View Execution Trace & Tool Events"):
                    for r in msg["rounds"]:
                        st.markdown(f"**Round {r['round']}**")
                        for call in r.get("tool_calls", []):
                            st.code(f"Tool Call: {call['name']}({json.dumps(call['args'], ensure_ascii=False)})")
                        for res in r.get("tool_results", []):
                            tool_name = res.get("tool", "")
                            result_data = res.get("result", {})
                            if isinstance(result_data, dict) and "error" in result_data:
                                st.error(f"Error ({tool_name}): {result_data.get('message')}")
                            else:
                                st.success(f"Result ({tool_name}):")
                                st.json(result_data)

    # Chat Input
    if user_input := st.chat_input("Nhập câu hỏi nghiên cứu hoặc yêu cầu tra cứu..."):
        # Append User Message
        st.session_state.messages.append({"role": "user", "content": user_input})
        st.session_state.history.append({"role": "user", "content": user_input})

        with st.chat_message("user"):
            st.markdown(user_input)

        # Execute Agent Loop
        with st.chat_message("assistant"):
            with st.spinner("Agent đang xử lý và gọi tools..."):
                try:
                    provider = make_provider(provider_name)
                    trimmed = trim_history(st.session_state.history, window=5)
                    full_messages = [{"role": "system", "content": system_prompt}, *trimmed]
                    
                    loop_result = run_model_tool_loop(
                        provider=provider,
                        messages=full_messages,
                        tools=openai_tools,
                        model=None,
                        max_tool_rounds=5,
                    )
                    
                    response_text = loop_result.get("assistant_text", "")
                    rounds = loop_result.get("rounds", [])

                    st.markdown(response_text)
                    if rounds:
                        with st.expander("🔍 View Execution Trace & Tool Events", expanded=True):
                            for r in rounds:
                                st.markdown(f"**Round {r['round']}**")
                                for call in r.get("tool_calls", []):
                                    st.code(f"Tool Call: {call['name']}({json.dumps(call['args'], ensure_ascii=False)})")
                                for res in r.get("tool_results", []):
                                    tool_name = res.get("tool", "")
                                    result_data = res.get("result", {})
                                    if isinstance(result_data, dict) and "error" in result_data:
                                        st.error(f"Error ({tool_name}): {result_data.get('message')}")
                                    else:
                                        st.success(f"Result ({tool_name}):")
                                        st.json(result_data)

                    # Store Assistant Response in Chat State
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": response_text,
                        "rounds": rounds
                    })
                    st.session_state.history.append({
                        "role": "assistant",
                        "content": response_text
                    })

                    # Save Transcript
                    session_id = f"ui_run_{datetime.now().strftime('%Y%m%dT%H%M%S')}"
                    transcript_data = {
                        "session_id": session_id,
                        "artifact_version": artifact_ver_str,
                        "prompt_hash": ver_dict["prompt_hash"],
                        "tools_hash": ver_dict["tools_hash"],
                        "provider": provider_name,
                        "rounds": rounds,
                    }
                    write_transcript(TRANSCRIPTS_DIR / f"{session_id}.json", transcript_data)

                except Exception as exc:
                    st.error(f"Lỗi thực thi Provider: {exc}")

with tab_transcripts:
    st.subheader("📜 Transcript Inspector")
    transcript_files = list(TRANSCRIPTS_DIR.glob("*.json")) if TRANSCRIPTS_DIR.exists() else []
    if transcript_files:
        selected_file = st.selectbox("Chọn Transcript File", transcript_files, format_func=lambda p: p.name)
        if selected_file:
            data = json.loads(selected_file.read_text(encoding="utf-8"))
            st.json(data)
    else:
        st.info("Chưa có file transcript nào được lưu.")
