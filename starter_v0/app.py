from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import streamlit as st

from chat import (
    ARTIFACTS_DIR,
    ROOT,
    now_iso,
    run_model_tool_loop,
    safe_slug,
    trim_history,
    write_transcript,
)
from env_loader import load_lab_env
from providers import make_provider
from tools import load_tool_declarations, to_openai_tools
from versioning import artifact_version_dict, build_artifact_version


load_lab_env(ROOT)

DEFAULT_PROVIDER = "openrouter"
DEFAULT_VERSION = "v9"
TRANSCRIPTS_DIR = ROOT / "transcripts"


def json_block(value: Any, *, max_chars: int = 12000) -> str:
    text = json.dumps(value, ensure_ascii=False, indent=2, default=str)
    if len(text) > max_chars:
        return text[:max_chars] + "\n...<truncated>"
    return text


def transcript_path_for(version: str, provider: str) -> Path:
    timestamp = datetime.now().strftime("%Y%m%dT%H%M%S%f")
    transcript_id = "_".join([safe_slug(version), safe_slug(provider), "ui", timestamp])
    return TRANSCRIPTS_DIR / f"{transcript_id}.transcript.json"


def new_session(provider_name: str, model: str | None, version: str, max_tool_rounds: int) -> dict[str, Any]:
    system_prompt_path = ARTIFACTS_DIR / "system_prompt.md"
    tools_path = ARTIFACTS_DIR / "tools.yaml"
    artifact_version = build_artifact_version(version, system_prompt_path, tools_path)
    selected_model = model or getattr(make_provider(provider_name), "default_model", None)
    transcript_id = "_".join([safe_slug(version), safe_slug(provider_name), "ui"])
    return {
        "transcript_id": transcript_id,
        **artifact_version_dict(artifact_version),
        "provider": provider_name,
        "model": selected_model,
        "system_prompt": str(system_prompt_path),
        "tools": str(tools_path),
        "history_window": 5,
        "max_tool_rounds": max_tool_rounds,
        "created_at": now_iso(),
        "updated_at": now_iso(),
        "turns": [],
    }


@st.cache_resource(show_spinner=False)
def cached_provider(provider_name: str) -> Any:
    return make_provider(provider_name)


@st.cache_data(show_spinner=False)
def load_artifacts(version: str) -> dict[str, Any]:
    system_prompt_path = ARTIFACTS_DIR / "system_prompt.md"
    tools_path = ARTIFACTS_DIR / "tools.yaml"
    system_prompt = system_prompt_path.read_text(encoding="utf-8")
    tool_declarations = load_tool_declarations(tools_path)
    return {
        "system_prompt": system_prompt,
        "tools": to_openai_tools(tool_declarations),
        "artifact_version": build_artifact_version(version, system_prompt_path, tools_path).artifact_version,
        "tool_names": [item["name"] for item in tool_declarations],
    }


def ensure_state(provider_name: str, model: str | None, version: str, max_tool_rounds: int) -> None:
    config = {
        "provider": provider_name,
        "model": model or "",
        "version": version,
        "max_tool_rounds": max_tool_rounds,
    }
    if st.session_state.get("config") != config:
        st.session_state.config = config
        st.session_state.history = []
        st.session_state.ui_turns = []
        st.session_state.transcript_path = transcript_path_for(version, provider_name)
        st.session_state.transcript = new_session(provider_name, model or None, version, max_tool_rounds)


def render_tool_event(event: dict[str, Any], index: int) -> None:
    tool_name = event.get("tool", "tool")
    result = event.get("result", {})
    error = result.get("error") if isinstance(result, dict) else None
    status = "error" if error else "ok"
    with st.expander(f"{index}. {tool_name} · {status}", expanded=True):
        left, right = st.columns([1, 1])
        with left:
            st.caption("Arguments")
            st.code(json_block(event.get("args", {}), max_chars=4000), language="json")
        with right:
            st.caption("Result")
            st.code(json_block(result, max_chars=6000), language="json")


st.set_page_config(
    page_title="Research Agent Lab UI",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container {
        padding-top: 1.4rem;
        max-width: 1180px;
    }
    [data-testid="stSidebar"] {
        border-right: 1px solid #e7e5e4;
    }
    .metric-strip {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: .6rem;
        margin: .4rem 0 1rem;
    }
    .metric-strip > div {
        border: 1px solid #e7e5e4;
        border-radius: 8px;
        padding: .65rem .75rem;
        background: #fafafa;
    }
    .metric-strip span {
        display: block;
        color: #57534e;
        font-size: .78rem;
    }
    .metric-strip strong {
        display: block;
        margin-top: .2rem;
        font-size: .95rem;
        overflow-wrap: anywhere;
    }
    div[data-testid="stChatMessage"] {
        border-radius: 8px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("Run")
    provider_name = st.selectbox("Provider", ["openrouter", "openai", "anthropic", "gemini"], index=0)
    version = st.text_input("Version", value=DEFAULT_VERSION)
    model_input = st.text_input("Model override", value="")
    max_tool_rounds = st.slider("Max tool rounds", min_value=1, max_value=6, value=4)
    if st.button("New transcript", use_container_width=True):
        st.session_state.pop("config", None)
    st.divider()
    st.caption("Try")
    st.code("Tin AI hôm nay có gì nổi bật?", language="text")
    st.code("Tóm tắt 5 tweet mới nhất giúp mình", language="text")
    st.code("Đăng bản tin này lên Telegram giúp mình", language="text")

model = model_input.strip() or None
ensure_state(provider_name, model, version, max_tool_rounds)
artifacts = load_artifacts(version)

st.title("Research Agent")
st.markdown(
    f"""
    <div class="metric-strip">
      <div><span>Artifact version</span><strong>{artifacts["artifact_version"]}</strong></div>
      <div><span>Provider</span><strong>{provider_name}</strong></div>
      <div><span>Transcript</span><strong>{Path(st.session_state.transcript_path).name}</strong></div>
    </div>
    """,
    unsafe_allow_html=True,
)

left_col, right_col = st.columns([0.64, 0.36], gap="large")

with right_col:
    st.subheader("Tools")
    st.write(", ".join(artifacts["tool_names"]))
    st.subheader("Transcript")
    st.code(str(st.session_state.transcript_path), language="text")
    if Path(st.session_state.transcript_path).exists():
        st.download_button(
            "Download transcript",
            data=Path(st.session_state.transcript_path).read_text(encoding="utf-8"),
            file_name=Path(st.session_state.transcript_path).name,
            mime="application/json",
            use_container_width=True,
        )

with left_col:
    for turn in st.session_state.ui_turns:
        with st.chat_message("user"):
            st.write(turn["user"])
        with st.chat_message("assistant"):
            st.write(turn.get("assistant_text") or "")
            if turn.get("tool_events"):
                st.caption("Tool trace")
                for index, event in enumerate(turn["tool_events"], start=1):
                    render_tool_event(event, index)

    user_text = st.chat_input("Ask the research agent")
    if user_text:
        with st.chat_message("user"):
            st.write(user_text)

        messages = [
            {"role": "system", "content": artifacts["system_prompt"]},
            *trim_history(st.session_state.history, 5),
            {"role": "user", "content": user_text},
        ]

        turn_record: dict[str, Any] = {
            "turn_index": len(st.session_state.ui_turns) + 1,
            "started_at": now_iso(),
            "user": user_text,
            "status": "started",
            "assistant_text": None,
            "rounds": [],
            "tool_events": [],
        }

        with st.chat_message("assistant"):
            with st.spinner("Running agent"):
                try:
                    result = run_model_tool_loop(
                        provider=cached_provider(provider_name),
                        messages=messages,
                        tools=artifacts["tools"],
                        model=model,
                        max_tool_rounds=max_tool_rounds,
                    )
                    turn_record.update(result)
                    assistant_text = result["assistant_text"]
                    st.write(assistant_text)
                    st.session_state.history.append({"role": "user", "content": user_text})
                    st.session_state.history.append({"role": "assistant", "content": assistant_text})
                    if result.get("tool_events"):
                        st.caption("Tool trace")
                        for index, event in enumerate(result["tool_events"], start=1):
                            render_tool_event(event, index)
                except Exception as exc:
                    turn_record.update({
                        "status": "provider_error",
                        "error": f"{type(exc).__name__}: {str(exc)}",
                        "assistant_text": "Provider error. Check the run details and API keys.",
                    })
                    st.error(turn_record["error"])

        turn_record["ended_at"] = now_iso()
        st.session_state.ui_turns.append(turn_record)
        st.session_state.transcript["turns"].append(turn_record)
        write_transcript(Path(st.session_state.transcript_path), st.session_state.transcript)
        st.rerun()
