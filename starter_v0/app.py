from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
import streamlit as st

from chat import (
    ROOT,
    ARTIFACTS_DIR,
    build_artifact_version,
    execute_tool_call,
    load_tool_declarations,
    make_provider,
    now_iso,
    run_model_tool_loop,
    to_openai_tools,
    trim_history,
    write_transcript,
)

st.set_page_config(
    page_title="Research Agent Lab v2",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    .main .block-container { padding-top: 2rem; padding-bottom: 3rem; }
    .stBadge { font-weight: 600; }
    .tool-card {
        background-color: #1e293b;
        border-radius: 8px;
        padding: 12px;
        margin-bottom: 10px;
        border: 1px solid #334155;
    }
</style>
""", unsafe_allow_html=True)

st.title("🤖 Research Agent — Interactive UI (Day 04)")
st.caption("Evidence-Driven Agent Evaluation & Live Execution Environment")

# Sidebar Configuration
st.sidebar.header("⚙️ Configuration")

provider_name = st.sidebar.selectbox("Model Provider", options=["gemini", "openrouter", "openai"], index=0)
version_label = st.sidebar.text_input("Artifact Version Label", value="v3")
history_window = st.sidebar.slider("History Window Turns", min_value=1, max_value=10, value=5)
max_tool_rounds = st.sidebar.slider("Max Tool Rounds", min_value=1, max_value=8, value=4)

system_prompt_path = ARTIFACTS_DIR / "system_prompt.md"
tools_path = ARTIFACTS_DIR / "tools.yaml"

system_prompt_content = system_prompt_path.read_text(encoding="utf-8") if system_prompt_path.exists() else ""
tool_declarations = load_tool_declarations(tools_path) if tools_path.exists() else []

artifact_version = build_artifact_version(version_label, system_prompt_path, tools_path)

st.sidebar.markdown("---")
st.sidebar.subheader("📌 Artifact Metadata")
st.sidebar.code(f"Artifact Version: {artifact_version.artifact_version}\nPrompt Hash: {artifact_version.prompt_hash[:12]}\nTools Hash: {artifact_version.tools_hash[:12]}", language="text")

with st.sidebar.expander("📄 View System Prompt"):
    st.text_area("System Prompt", system_prompt_content, height=200, disabled=True)

with st.sidebar.expander("🛠️ Active Tools"):
    st.json([t["name"] for t in tool_declarations])

# Session state initialization
if "messages" not in st.session_state:
    st.session_state.messages = []
if "turns_history" not in st.session_state:
    st.session_state.turns_history = []
if "transcript_id" not in st.session_state:
    st.session_state.transcript_id = f"{version_label}_{provider_name}_{datetime.now().strftime('%Y%m%dT%H%M%S')}"

# Render chat history
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if "tool_events" in msg and msg["tool_events"]:
            with st.expander(f"🛠️ Executed Tools ({len(msg['tool_events'])})"):
                for event in msg["tool_events"]:
                    st.json(event)

# User input
if user_input := st.chat_input("Ask Research Agent a question..."):
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    openai_tools = to_openai_tools(tool_declarations)
    
    with st.chat_message("assistant"):
        with st.spinner("Agent is reasoning and executing tools..."):
            try:
                provider = make_provider(provider_name)
                formatted_messages = [
                    {"role": "system", "content": system_prompt_content},
                    *trim_history(st.session_state.turns_history, history_window),
                    {"role": "user", "content": user_input},
                ]
                
                result = run_model_tool_loop(
                    provider=provider,
                    messages=formatted_messages,
                    tools=openai_tools,
                    model=None,
                    max_tool_rounds=max_tool_rounds,
                )

                assistant_text = result.get("assistant_text", "")
                st.markdown(assistant_text)

                tool_events = result.get("tool_events", [])
                if tool_events:
                    with st.expander(f"🛠️ Executed Tools Trace ({len(tool_events)})"):
                        for idx, event in enumerate(tool_events, 1):
                            st.markdown(f"**Call #{idx}: `{event.get('tool')}`**")
                            st.caption(f"Arguments: `{json.dumps(event.get('args', {}), ensure_ascii=False)}`")
                            st.json(event.get("result", {}))

                st.session_state.messages.append({
                    "role": "assistant",
                    "content": assistant_text,
                    "tool_events": tool_events,
                })
                
                st.session_state.turns_history.append({"role": "user", "content": user_input})
                st.session_state.turns_history.append({"role": "assistant", "content": assistant_text})

                # Save transcript
                transcripts_dir = ROOT / "transcripts"
                transcript_path = transcripts_dir / f"{st.session_state.transcript_id}.transcript.json"
                transcript_data = {
                    "transcript_id": st.session_state.transcript_id,
                    "artifact_version": artifact_version.artifact_version,
                    "provider": provider_name,
                    "history_window": history_window,
                    "created_at": now_iso(),
                    "updated_at": now_iso(),
                    "messages": st.session_state.messages,
                }
                write_transcript(transcript_path, transcript_data)
                st.toast(f"Transcript saved to {transcript_path.name}", icon="💾")

            except Exception as exc:
                st.error(f"Execution Error: {type(exc).__name__} - {str(exc)}")
