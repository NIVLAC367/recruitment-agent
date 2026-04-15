"""
飞书通知工具
用于将筛选结果推送到飞书
"""

from langchain.tools import tool
from typing import Optional
from coze_coding_utils.log.write_log import request_context
from coze_coding_utils.runtime_ctx.context import new_context
import requests
import json


def _get_webhook_url() -> str:
    """获取飞书webhook URL"""
    from coze_workload_identity import Client
    client = Client()
    credential = client.get_integration_credential("integration-feishu-message")
    return json.loads(credential)["webhook_url"]


def _get_text_content(content):
    """安全获取文本内容"""
    if isinstance(content, str):
        return content
    elif isinstance(content, list):
        if content and isinstance(content[0], str):
            return " ".join(content)
        else:
            return " ".join(item.get("text", "") for item in content if isinstance(item, dict) and item.get("type") == "text")
    return str(content)


@tool
def send_text_notification(text: str) -> str:
    """
    发送纯文本通知到飞书。
    
    参数：
        text: 要发送的文本内容
    
    返回：
        发送结果
    """
    ctx = request_context.get() or new_context(method="send_text_notification")
    
    try:
        payload = {
            "msg_type": "text",
            "content": {"text": text}
        }
        
        response = requests.post(_get_webhook_url(), json=payload, timeout=10)
        result = response.json()
        
        if result.get("code") == 0 or result.get("StatusCode") == 0:
            return "✅ 飞书消息发送成功"
        else:
            return f"⚠️ 消息发送返回异常：{result}"
            
    except Exception as e:
        return f"❌ 消息发送失败：{str(e)}"


@tool
def send_recruitment_result(
    job_name: str,
    total_resumes: int,
    recommended_count: int,
    result_summary: str
) -> str:
    """
    发送招聘筛选结果到飞书。
    
    参数：
        job_name: 岗位名称
        total_resumes: 收到的简历总数
        recommended_count: 推荐的候选人数量
        result_summary: 筛选结果摘要
    
    返回：
        发送结果
    """
    ctx = request_context.get() or new_context(method="send_recruitment_result")
    
    try:
        # 构建富文本消息
        content_blocks = [
            [{"tag": "text", "text": "📢 简历筛选完成"}],
            [{"tag": "text", "text": f"**岗位：** {job_name}"}],
            [{"tag": "text", "text": f"**收到简历：** {total_resumes} 份"}],
            [{"tag": "text", "text": f"**推荐候选人：** {recommended_count} 人"}],
            [{"tag": "hr"}],
        ]
        
        # 添加结果摘要（截取前2000字符）
        summary_preview = result_summary[:2000] if len(result_summary) > 2000 else result_summary
        content_blocks.append([{"tag": "text", "text": "**筛选结果：**"}])
        content_blocks.append([{"tag": "text", "text": summary_preview}])
        
        payload = {
            "msg_type": "post",
            "content": {
                "post": {
                    "zh_cn": {
                        "title": "📋 New Waves 招聘筛选报告",
                        "content": content_blocks
                    }
                }
            }
        }
        
        response = requests.post(_get_webhook_url(), json=payload, timeout=10)
        result = response.json()
        
        if result.get("code") == 0 or result.get("StatusCode") == 0:
            return "✅ 筛选结果已发送到飞书"
        else:
            return f"⚠️ 消息发送返回异常：{result}"
            
    except Exception as e:
        return f"❌ 消息发送失败：{str(e)}"


@tool
def send_card_notification(
    title: str,
    content: str,
    job_name: Optional[str] = None,
    candidate_count: Optional[int] = None
) -> str:
    """
    发送卡片式通知到飞书。
    
    参数：
        title: 卡片标题
        content: 卡片内容
        job_name: 岗位名称（可选）
        candidate_count: 候选人数量（可选）
    
    返回：
        发送结果
    """
    ctx = request_context.get() or new_context(method="send_card_notification")
    
    try:
        # 构建卡片元素
        elements = [
            {
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": content
                }
            }
        ]
        
        # 构建header
        header = {
            "title": {
                "tag": "plain_text",
                "content": f"📋 {title}"
            },
            "template": "blue"  # 蓝色主题
        }
        
        payload = {
            "msg_type": "interactive",
            "card": {
                "header": header,
                "elements": elements
            }
        }
        
        response = requests.post(_get_webhook_url(), json=payload, timeout=10)
        result = response.json()
        
        if result.get("code") == 0 or result.get("StatusCode") == 0:
            return "✅ 卡片消息已发送到飞书"
        else:
            return f"⚠️ 消息发送返回异常：{result}"
            
    except Exception as e:
        return f"❌ 消息发送失败：{str(e)}"
