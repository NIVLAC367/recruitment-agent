"""
岗位管理工具
用于列出历史岗位和创建新岗位
"""

from langchain.tools import tool
from typing import Optional, List
from coze_coding_utils.log.write_log import request_context
from coze_coding_utils.runtime_ctx.context import new_context
import json

# 内存中存储岗位数据（实际生产环境应使用数据库）
_jobs_storage = {}


@tool
def list_jobs() -> str:
    """
    列出所有已有的招聘岗位。
    
    返回：
        包含所有岗位信息的字符串列表
    """
    ctx = request_context.get() or new_context(method="list_jobs")
    
    if not _jobs_storage:
        return "目前没有已创建的招聘岗位。请先创建一个新岗位。"
    
    result = "## 已有的招聘岗位\n\n"
    for job_id, job_info in _jobs_storage.items():
        result += f"**{job_info['name']}** (ID: {job_id})\n"
        result += f"- 创建时间: {job_info.get('created_at', '未知')}\n"
        if job_info.get('jd'):
            jd_preview = job_info['jd'][:100] + "..." if len(job_info['jd']) > 100 else job_info['jd']
            result += f"- JD概要: {jd_preview}\n"
        result += "\n"
    
    return result


@tool
def create_job(job_name: str, job_description: str) -> str:
    """
    创建新的招聘岗位。
    
    参数：
        job_name: 岗位名称，如"海外社交媒体运营"、"创意策划"等
        job_description: 岗位的详细JD（职位描述），包括岗位职责、任职要求等
    
    返回：
        创建成功的岗位信息
    """
    ctx = request_context.get() or new_context(method="create_job")
    
    import time
    
    job_id = f"job_{int(time.time() * 1000)}"
    
    _jobs_storage[job_id] = {
        "name": job_name,
        "jd": job_description,
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "resumes": []
    }
    
    return f"""✅ 岗位创建成功！

**岗位名称：** {job_name}
**岗位ID：** {job_id}
**创建时间：** {_jobs_storage[job_id]['created_at']}

请记住这个岗位ID，后续上传简历时需要关联此岗位。"""


@tool
def get_job_detail(job_name_or_id: str) -> str:
    """
    获取指定岗位的详细信息。
    
    参数：
        job_name_or_id: 岗位名称或岗位ID
    
    返回：
        岗位的详细信息
    """
    ctx = request_context.get() or new_context(method="get_job_detail")
    
    # 先按ID查找
    if job_name_or_id in _jobs_storage:
        job = _jobs_storage[job_name_or_id]
        return f"""## 岗位详情

**岗位名称：** {job['name']}
**岗位ID：** {job_name_or_id}
**创建时间：** {job.get('created_at', '未知')}

### 职位描述(JD)：
{job.get('jd', '暂无详细JD')}

### 已上传简历数量：**{len(job.get('resumes', []))}** 份
"""
    
    # 按名称查找
    for job_id, job_info in _jobs_storage.items():
        if job_info['name'] == job_name_or_id:
            return f"""## 岗位详情

**岗位名称：** {job_info['name']}
**岗位ID：** {job_id}
**创建时间：** {job_info.get('created_at', '未知')}

### 职位描述(JD)：
{job_info.get('jd', '暂无详细JD')}

### 已上传简历数量：**{len(job_info.get('resumes', []))}** 份
"""
    
    return f"未找到岗位：{job_name_or_id}。请先创建岗位或确认岗位名称/ID是否正确。"


@tool
def save_job_resumes(job_id: str, resumes: List[dict]) -> str:
    """
    保存已解析的简历到指定岗位。
    
    参数：
        job_id: 岗位ID
        resumes: 解析后的简历列表，每份简历是一个dict，包含name、content等信息
    
    返回：
        保存结果
    """
    ctx = request_context.get() or new_context(method="save_job_resumes")
    
    if job_id not in _jobs_storage:
        return f"错误：未找到岗位ID {job_id}"
    
    _jobs_storage[job_id]['resumes'] = resumes
    
    return f"✅ 已成功保存 {len(resumes)} 份简历到岗位「{_jobs_storage[job_id]['name']}」"


def get_all_jobs() -> dict:
    """获取所有岗位数据（供内部使用）"""
    return _jobs_storage


def get_job_by_id(job_id: str) -> Optional[dict]:
    """根据ID获取岗位信息（供内部使用）"""
    return _jobs_storage.get(job_id)
