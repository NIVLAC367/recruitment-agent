"""
简历解析和筛选工具
用于解析简历内容并根据岗位要求进行筛选评分
"""

from langchain.tools import tool
from typing import List, Dict
from coze_coding_utils.log.write_log import request_context
from coze_coding_utils.runtime_ctx.context import new_context
from coze_coding_dev_sdk import LLMClient
from langchain_core.messages import SystemMessage, HumanMessage


# 筛选评分维度定义
FILTER_CRITERIA = """
## New Waves 简历筛选标准（7维度评分）

### 评分维度（每项0-10分，总分70分）

1. **英语能力** (0-10)
   - 雅思7+/托福100+/专八优秀：8-10分
   - 雅思6.5/专八良好/海外留学背景：6-7分
   - 雅思6/cet-6优秀：4-5分
   - 无明确英语证明：0-3分
   - 注意：市场业务类岗位要求较高，设计/技能类岗位可适当放宽1-2分

2. **工作经验匹配度** (0-10)
   - 3年以上直接相关经验：8-10分
   - 1-3年相关经验或有成功案例：6-7分
   - 跨行业但有迁移能力：4-5分
   - 经验较少或相关性弱：0-3分

3. **营销能力** (0-10)
   - 有完整营销项目经验+数据成果：8-10分
   - 有营销经验但深度不足：6-7分
   - 有相关技能但缺乏实战：4-5分
   - 无营销相关背景：0-3分

4. **逻辑性/条理性** (0-10)
   - 简历结构清晰、时间线连贯、描述有逻辑：8-10分
   - 基本清晰但有少量混乱：6-7分
   - 有明显逻辑问题或时间断层：0-5分

5. **团队协作能力** (0-10)
   - 有团队管理经验或跨部门协调经验：8-10分
   - 有团队协作经验：6-7分
   - 主要是独立工作：4-5分
   - 无法判断：0-3分

6. **欧美市场/文化了解程度** (0-10)
   - 有欧美市场深度运营经验+文化理解：8-10分
   - 有海外经验但深度一般：6-7分
   - 仅有英语能力但无海外经验：3-5分
   - 无任何海外关联：0-2分

7. **审美能力** (0-10)
   - 有设计作品集+视觉相关经验：8-10分
   - 个人形象/简历排版专业：6-7分
   - 简历风格中规中矩：4-5分
   - 简历粗糙/头像不专业/审美差：0-3分

### 门槛规则
- **强烈推荐：56分以上（80%+）** ⭐⭐⭐
- **推荐：42-55分（60%-79%）** ⭐⭐
- **不推荐：42分以下** ❌
"""


def _get_llm_client():
    """获取LLM客户端"""
    ctx = request_context.get() or new_context(method="parse_resume")
    return LLMClient(ctx=ctx)


def _get_text_content(content):
    """安全获取文本内容"""
    if isinstance(content, str):
        return content
    elif isinstance(content, list):
        if content and isinstance(content[0], str):
            return " ".join(content)
        else:
            return " ".join(item.get("text", "") for item in content if isinstance(item, dict))
    return str(content)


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
7. **简历印象**：整体排版风格、头像风格（如果可见）、专业度评价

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
    "resume_impression": "整体印象描述（排版、头像、专业度）"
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
        
        content = _get_text_content(response.content)
        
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
            return f"✅ 简历解析完成（候选人：{candidate_name}）\n\n⚠️ 无法结构化解析，返回原文：\n\n{content}"
        
        import json
        parsed_data = json.loads(json_str)
        
        # 保存候选人名称
        parsed_data['name'] = candidate_name if candidate_name != "未知候选人" else parsed_data.get('name', '未知')
        
        return f"""✅ 简历解析完成

**候选人：** {parsed_data.get('name', '未知')}
**简历印象：** {parsed_data.get('resume_impression', '未提供')}

**教育背景：**
{_format_education(parsed_data.get('education', []))}

**英语能力：** {parsed_data.get('english_ability', '未提供')}

**核心技能：** {', '.join(parsed_data.get('skills', [])[:5])}

**工作经历摘要：**
{_format_experience(parsed_data.get('experience', []))}

**其他亮点：** {', '.join(parsed_data.get('highlights', [])[:3])}
"""
        
    except Exception as e:
        return f"❌ 简历解析失败：{str(e)}\n\n请检查简历图片是否清晰，或稍后重试。"


def _format_education(education: List[dict]) -> str:
    """格式化教育背景"""
    if not education:
        return "未提供"
    return "\n".join([f"- {e.get('school', '')} | {e.get('major', '')} | {e.get('degree', '')} | {e.get('graduation', '')}" for e in education[:2]])


def _format_experience(experience: List[dict]) -> str:
    """格式化工作经历"""
    if not experience:
        return "未提供"
    return "\n".join([f"- {e.get('company', '')} ({e.get('duration', '')}) | {e.get('position', '')}\n  {e.get('responsibilities', '')[:100]}..." for e in experience[:3]])


@tool
def filter_resumes(job_id: str, job_name: str, resumes: List[dict]) -> str:
    """
    根据7维度标准筛选简历并评分。
    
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
    filter_prompt = f"""你是New Waves公司的专业HR，请根据7个维度对候选人简历进行筛选和评分。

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
简历印象：{resume.get('resume_impression', '未提供')}
教育背景：{_format_education(resume.get('education', []))}
英语能力：{resume.get('english_ability', '未提供')}
核心技能：{', '.join(resume.get('skills', []))}
工作经历：{_format_experience(resume.get('experience', []))}
其他亮点：{', '.join(resume.get('highlights', []))}
"""
        filter_prompt += resume_text
    
    filter_prompt += """
### 输出要求：
请对每份简历进行7维度评分，并输出以下格式的结果：

```json
{
    "total_candidates": N,
    "recommended": [
        {
            "rank": 1,
            "name": "姓名",
            "total_score": 56,
            "percentage": "80%",
            "recommendation_level": "强烈推荐",
            "resume_impression": "一句话描述简历印象",
            "scores": {
                "english": {"score": 8, "note": "雅思7.5，有海外留学经历"},
                "experience": {"score": 7, "note": "3年海外社媒运营经验"},
                "marketing": {"score": 8, "note": "熟悉TikTok、Instagram运营"},
                "logic": {"score": 7, "note": "简历结构清晰，项目描述完整"},
                "teamwork": {"score": 6, "note": "有跨部门协作经验"},
                "cultural": {"score": 7, "note": "深度熟悉欧美文化"},
                "aesthetic": {"score": 7, "note": "有设计作品集"}
            },
            "core_experience": ["关键经历1", "关键经历2"],
            "keywords": ["关键词1", "关键词2", "关键词3"]
        }
    ],
    "not_recommended": [
        {
            "name": "姓名",
            "score": 35,
            "reason": "简要原因"
        }
    ]
}
```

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
        
        content = _get_text_content(response.content)
        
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
        stars_map = {
            "强烈推荐": "⭐⭐⭐",
            "推荐": "⭐⭐",
            "待定": "⭐",
            "不推荐": "❌"
        }
        
        output = f"""## 📋 简历筛选结果

### 岗位：{job_name}
### 收到简历：{result.get('total_candidates', len(resumes))} 份
### 门槛分数：42/70（60%）

---

"""
        
        # 推荐候选人
        recommended = result.get('recommended', [])
        if recommended:
            output += f"### ✅ 推荐候选人（{len(recommended)} 人）\n\n"
            for candidate in recommended:
                stars = stars_map.get(candidate.get('recommendation_level', '推荐'), "⭐⭐")
                scores = candidate.get('scores', {})
                
                output += f"""#### {candidate.get('rank')}. {candidate.get('name')} - {candidate.get('total_score')}/70 {stars}
**简历印象**：{candidate.get('resume_impression', '无')}

| 维度 | 得分 | 说明 |
|------|------|------|
n| 英语能力 | {scores.get('english', {}).get('score', '-')}/10 | {scores.get('english', {}).get('note', '-')} |
| 经验匹配 | {scores.get('experience', {}).get('score', '-')}/10 | {scores.get('experience', {}).get('note', '-')} |
| 营销能力 | {scores.get('marketing', {}).get('score', '-')}/10 | {scores.get('marketing', {}).get('note', '-')} |
| 逻辑条理 | {scores.get('logic', {}).get('score', '-')}/10 | {scores.get('logic', {}).get('note', '-')} |
| 团队协作 | {scores.get('teamwork', {}).get('score', '-')}/10 | {scores.get('teamwork', {}).get('note', '-')} |
| 欧美了解 | {scores.get('cultural', {}).get('score', '-')}/10 | {scores.get('cultural', {}).get('note', '-')} |
| 审美能力 | {scores.get('aesthetic', {}).get('score', '-')}/10 | {scores.get('aesthetic', {}).get('note', '-')} |

**核心经历**：
"""
                for exp in candidate.get('core_experience', []):
                    output += f"- {exp}\n"
                
                output += f"\n**关键词**：{' '.join(['#' + k for k in candidate.get('keywords', [])])}\n\n---\n\n"
        else:
            output += "### ✅ 推荐候选人：暂无\n\n"
        
        # 不推荐候选人
        not_recommended = result.get('not_recommended', [])
        if not_recommended:
            output += f"### ❌ 暂不推荐（{len(not_recommended)} 人）\n\n"
            for candidate in not_recommended:
                output += f"- **{candidate.get('name')}** ({candidate.get('score', 0)}/70) - {candidate.get('reason', '不满足基本要求')}\n"
        
        return output
        
    except Exception as e:
        return f"❌ 筛选失败：{str(e)}"
