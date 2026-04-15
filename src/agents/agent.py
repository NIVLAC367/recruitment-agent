"""
New Waves 招聘筛选智能体
帮助HR筛选简历，管理招聘流程
"""

import os
import sys
import json

# 尝试添加正确的路径到sys.path
current_dir = os.path.dirname(os.path.abspath(__file__))
workspace_root = os.path.dirname(current_dir)  # src目录的父目录就是workspace
if workspace_root not in sys.path:
    sys.path.insert(0, workspace_root)
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from langchain.agents import create_agent
from langchain_openai import ChatOpenAI
from langgraph.graph import MessagesState
from langgraph.graph.message import add_messages
from typing import Annotated
from langchain_core.messages import AnyMessage
from coze_coding_utils.runtime_ctx.context import default_headers, new_context

from storage.memory.memory_saver import get_memory_saver
from tools.job_tools import list_jobs, create_job, get_job_detail, save_job_resumes
from tools.resume_tools import parse_resume, filter_resumes, batch_parse_resumes
from tools.feishu_tools import send_text_notification, send_recruitment_result

LLM_CONFIG = "config/agent_llm_config.json"

# 默认保留最近 20 轮对话 (40 条消息)
MAX_MESSAGES = 40


def _windowed_messages(old, new):
    """滑动窗口: 只保留最近 MAX_MESSAGES 条消息"""
    combined = add_messages(old, new)
    # 确保返回的是列表类型以支持切片
    if not isinstance(combined, list):
        combined = list(combined)
    return combined[-MAX_MESSAGES:]


class AgentState(MessagesState):
    """招聘Agent的状态schema"""
    messages: Annotated[list[AnyMessage], _windowed_messages]


def build_agent(ctx=None):
    workspace_path = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
    config_path = os.path.join(workspace_path, LLM_CONFIG)

    with open(config_path, 'r', encoding='utf-8') as f:
        cfg = json.load(f)

    api_key = os.getenv("COZE_WORKLOAD_IDENTITY_API_KEY")
    base_url = os.getenv("COZE_INTEGRATION_MODEL_BASE_URL")

    llm = ChatOpenAI(
        model=cfg['config'].get("model"),
        api_key=api_key,
        base_url=base_url,
        temperature=cfg['config'].get('temperature', 0.7),
        streaming=True,
        timeout=cfg['config'].get('timeout', 600),
        extra_body={
            "thinking": {
                "type": cfg['config'].get('thinking', 'disabled')
            }
        },
        default_headers=default_headers(ctx) if ctx else {}
    )

    # 注册工具
    tools = [
        list_jobs,
        create_job,
        get_job_detail,
        save_job_resumes,
        parse_resume,
        filter_resumes,
        batch_parse_resumes,
        send_text_notification,
        send_recruitment_result,
    ]

    return create_agent(
        model=llm,
        system_prompt=cfg.get("sp"),
        tools=tools,
        checkpointer=get_memory_saver(),
        state_schema=AgentState,
    )
