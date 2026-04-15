"""
简历解析和筛选工具
用于解析简历内容并根据岗位要求进行筛选评分
"""

from langchain.tools import tool
from typing import List, Dict, Optional
from coze_coding_utils.log.write_log import request_context
from coze_coding_utils.runtime_ctx.context import new_context
from coze_coding_dev_sdk import LLMClient
from langchain_core.messages import SystemMessage, HumanMessage


# New Waves 公司的筛选标准
FILTER_CRITERIA = """
## New Waves 公司简历筛选标准

### 必须满足的条件（每项25分，共100分）：
1. **英语能力**：雅思6.5分及以上，或专业八级，或其他等效证明
2. **营销背景**：营销专业背景 或 欧美市场数字营销工作经验

### 加分项（每项10分，最高30分）：
3. **审美能力**：有设计、创意相关内容创作经历
4. **分析能力**：有市场分析、数据分析、品牌策略等相关经验
5. **协作能力**：有团队协作、项目管理、沟通表达相关经验

### 评分规则：
- 必须项必须满足才能进入推荐名单
- 加分项根据简历内容酌情给分
- 总分 = 必须项(0-100) + 加分项(0-30)，满分130分
"""


def _get_llm_client():
    """获取LLM客户端"""
    ctx = request_context.get() or new_context(method="parse_resume")
    return LLMClient(ctx=ctx)


@tool
def parse_resume(resume_url: str, candidate_name: str = "未知候选人") -> str:
    """
    解析简历内容（支持PDF截图或图片格式）。
    
    参数：
        resume_url: 简历图片或PDF的公开访问链接
        candidate_name: 候选人姓名（可选，用于标识）
    
    返回：
        解析后的简历结构化信息
    """
    ctx = request_context.get() or new_context(method="parse_resume")
    client = _get_llm_client()
    
    parse_prompt = f"""你是一个专业的HR简历分析助手。请从简历图片中提取以下信息：

1. **基本信息**：姓名、联系方式（邮箱/电话）
2. **教育背景**：学校、专业、学历、毕业时间
3. **工作经历**：公司名称、职位、工作时间、主要职责
4. **英语能力**：雅思/托福/专八等成绩，或其他英语能力证明
5. **专业技能**：营销、创意、数据分析、设计等技能
6. **其他亮点**：项目经历、作品集、获奖情况等

请以结构化的JSON格式输出：

```json
{{
    "name": "候选人姓名",
    "contact": {{"email": "邮箱", "phone": "电话"}},
    "education": [
        {{"school": "学校", "major": "专业", "degree": "学历", "graduation": "毕业时间"}}
    ],
    "experience": [
        {{"company": "公司", "position": "职位", "duration": "时间", "responsibilities": "主要职责"}}
    ],
    "english_ability": "英语能力描述（雅思/专八/其他）",
    "skills": ["技能1", "技能2"],
    "highlights": ["亮点1", "亮点2"],
    "raw_text": "完整简历文本（用于后续分析）"
}}
```

如果某项信息在简历中未找到，标注为"未提供"。请尽量提取完整信息。"""

    messages = [
        SystemMessage(content="你是一个专业的HR简历分析助手，擅长从简历图片中提取关键信息。"),
        HumanMessage(content=[
            {"type": "text", "text": parse_prompt},
            {"type": "image_url", "image_url": {"url": resume_url}}
        ])
    ]
    
    try:
        response = client.invoke(
            messages=messages,
            model="doubao-seed-1-6-vision-250815",
            temperature=0.3
        )
        
        content = response.content
        if isinstance(content, list):
            content = " ".join([item.get("text", "") for item in content if isinstance(item, dict)])
        elif not isinstance(content, str):
            content = str(content)
        
        # 尝试提取JSON部分
        if "```json" in content:
            json_start = content.find("```json") + 7
            json_end = content.find("```", json_start)
            json_str = content[json_start:json_end].strip()
        elif "{" in content and "}" in content:
            json_start = content.find("{")
            json_end = content.rfind("}") + 1
            json_str = content[json_start:json_end].strip()
        else:
            # 如果无法解析为JSON，返回原始文本
            return f"✅ 简历解析完成（候选人：{candidate_name}）\n\n⚠️ 无法结构化解析，返回原文：\n\n{content}"
        
        import json
        parsed_data = json.loads(json_str)
        
        # 保存候选人名称
        parsed_data['name'] = candidate_name if candidate_name != "未知候选人" else parsed_data.get('name', '未知')
        
        return f"✅ 简历解析完成\n\n**候选人：** {parsed_data.get('name', '未知')}\n\n**教育背景：**\n" + _format_education(parsed_data.get('education', [])) + "\n\n**英语能力：** " + parsed_data.get('english_ability', '未提供') + "\n\n**核心技能：** " + ", ".join(parsed_data.get('skills', [])[:5]) + "\n\n**工作经历摘要：** " + _format_experience(parsed_data.get('experience', []))
        
    except Exception as e:
        return f"❌ 简历解析失败：{str(e)}\n\n请检查简历图片是否清晰，或稍后重试。"


def _format_education(education: List[dict]) -> str:
    """格式化教育背景"""
    if not education:
        return "未提供"
    return "\n".join([f"- {e.get('school', '')} | {e.get('major', '')} | {e.get('degree', '')}" for e in education[:2]])


def _format_experience(experience: List[dict]) -> str:
    """格式化工作经历"""
    if not experience:
        return "未提供"
    return "\n".join([f"- {e.get('company', '')} ({e.get('duration', '')}) | {e.get('position', '')}" for e in experience[:3]])


@tool
def filter_resumes(job_id: str, job_name: str, resumes: List[dict]) -> str:
    """
    根据岗位要求筛选简历并评分。
    
    参数：
        job_id: 岗位ID
        job_name: 岗位名称
        resumes: 简历数据列表，每份简历包含name、education、experience、english_ability、skills等字段
    
    返回：
        筛选结果，包含推荐候选人列表及评分
    """
    ctx = request_context.get() or new_context(method="filter_resumes")
    client = _get_llm_client()
    
    if not resumes:
        return "❌ 未提供简历数据，请先上传并解析简历。"
    
    # 构建筛选prompt
    filter_prompt = f"""你是New Waves公司的专业HR，请根据以下标准对候选人简历进行筛选和评分。

### 岗位信息：
**岗位名称：** {job_name}

### 筛选标准：
{FILTER_CRITERIA}

### 候选人简历列表：
"""
    
    # 添加每份简历信息
    for i, resume in enumerate(resumes, 1):
        resume_text = f"""
--- 简历 {i} ---
姓名：{resume.get('name', '未知')}
教育背景：{_format_education(resume.get('education', []))}
英语能力：{resume.get('english_ability', '未提供')}
核心技能：{', '.join(resume.get('skills', []))}
工作经历：{_format_experience(resume.get('experience', []))}
其他亮点：{', '.join(resume.get('highlights', []))}
"""
        filter_prompt += resume_text
    
    filter_prompt += """
### 输出要求：
请对每份简历进行评分，并输出以下格式的结果：

```json
{
    "total_candidates": N,
    "recommended": [
        {
            "rank": 1,
            "name": "姓名",
            "total_score": 95,
            "must_have_score": 85,
            "bonus_score": 10,
            "strengths": ["优势1", "优势2"],
            "concerns": ["顾虑1", "顾虑2"],
            "recommendation": "强烈推荐/推荐/待定"
        }
    ],
    "not_recommended": [
        {
            "name": "姓名",
            "reason": "不推荐原因",
            "missing_criteria": ["缺失项1", "缺失项2"]
        }
    ]
}
```

评分说明：
- 必须项(英语能力、营销背景)必须满足才能推荐
- 加分项根据实际情况酌情给分
- 总分 = 必须项得分 + 加分项得分

请直接输出JSON格式的评分结果，不要有其他解释文字。"""

    messages = [
        SystemMessage(content="你是一个专业的HR招聘专家，擅长简历筛选和人才评估。"),
        HumanMessage(content=filter_prompt)
    ]
    
    try:
        response = client.invoke(
            messages=messages,
            model="doubao-seed-2-0-pro-260215",
            temperature=0.3,
            max_completion_tokens=8000
        )
        
        content = response.content
        if isinstance(content, list):
            content = " ".join([item.get("text", "") for item in content if isinstance(item, dict)])
        elif not isinstance(content, str):
            content = str(content)
        
        # 提取JSON结果
        if "```json" in content:
            json_start = content.find("```json") + 7
            json_end = content.find("```", json_start)
            json_str = content[json_start:json_end].strip()
        elif "{" in content and "}" in content:
            json_start = content.find("{")
            json_end = content.rfind("}") + 1
            json_str = content[json_start:json_end].strip()
        else:
            return f"⚠️ 无法解析评分结果，请查看原始分析：\n\n{content}"
        
        import json
        result = json.loads(json_str)
        
        # 格式化输出结果
        output = f"""## 📋 简历筛选结果

### 岗位：{job_name}
### 筛选标准：New Waves 招聘标准
### 收到简历：{result.get('total_candidates', len(resumes))} 份

---

"""
        
        # 推荐候选人
        recommended = result.get('recommended', [])
        if recommended:
            output += f"### ✅ 推荐候选人（{len(recommended)} 人）\n\n"
            for candidate in recommended:
                rec_emoji = "🌟" if candidate.get('recommendation') == '强烈推荐' else "👍"
                output += f"""#### {candidate.get('rank')}. {candidate.get('name')} {rec_emoji}
**总分：{candidate.get('total_score')}/130** （必须项：{candidate.get('must_have_score')}/100 + 加分项：{candidate.get('bonus_score')}/30）

**✅ 亮点：**
"""
                for strength in candidate.get('strengths', []):
                    output += f"- {strength}\n"
                
                concerns = candidate.get('concerns', [])
                if concerns:
                    output += "\n**⚠️ 需关注：**\n"
                    for concern in concerns:
                        output += f"- {concern}\n"
                
                output += f"\n**推荐等级：** {candidate.get('recommendation')}\n\n---\n\n"
        else:
            output += "### ✅ 推荐候选人：暂无\n\n"
        
        # 不推荐候选人
        not_recommended = result.get('not_recommended', [])
        if not_recommended:
            output += f"### ❌ 暂不推荐（{len(not_recommended)} 人）\n\n"
            for candidate in not_recommended:
                output += f"""**{candidate.get('name')}**
- 不推荐原因：{candidate.get('reason')}
- 缺失项：{', '.join(candidate.get('missing_criteria', []))}

---
"""
        
        return output
        
    except Exception as e:
        return f"❌ 筛选失败：{str(e)}"


@tool
def batch_parse_resumes(resume_urls: List[str], candidate_names: List[str] = None) -> str:
    """
    批量解析多份简历。
    
    参数：
        resume_urls: 简历图片或PDF的公开访问链接列表
        candidate_names: 对应的候选人姓名列表（可选）
    
    返回：
        所有简历的解析结果
    """
    ctx = request_context.get() or new_context(method="batch_parse_resumes")
    
    if candidate_names is None:
        candidate_names = ["未知候选人"] * len(resume_urls)
    elif len(candidate_names) < len(resume_urls):
        candidate_names.extend(["未知候选人"] * (len(resume_urls) - len(candidate_names)))
    
    results = []
    for i, (url, name) in enumerate(zip(resume_urls, candidate_names), 1):
        result = parse_resume(url, name)
        results.append((i, name, result))
    
    output = f"## 📄 批量简历解析完成（共 {len(resume_urls)} 份）\n\n"
    for idx, name, result in results:
        output += f"### {idx}. {name}\n{result}\n\n"
    
    return output
