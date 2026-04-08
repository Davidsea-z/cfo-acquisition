import re
import asyncio
import json
import os
import httpx
from typing import Optional


def clean_markdown(text: str) -> str:
    """清除Markdown符号，转换为纯文本"""
    if not text:
        return text

    # 移除标题符号 ## ###
    text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)

    # 移除加粗 **text** 或 __text__
    text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)
    text = re.sub(r'__([^_]+)__', r'\1', text)

    # 移除斜体 *text* 或 _text_
    text = re.sub(r'(?<!\*)\*([^*]+)\*(?!\*)', r'\1', text)
    text = re.sub(r'(?<!_)_([^_]+)_(?!_)', r'\1', text)

    # 移除删除线 ~~text~~
    text = re.sub(r'~~([^~]+)~~', r'\1', text)

    # 移除分隔线 --- 或 *** 或 ___
    text = re.sub(r'^[-*_]{3,}$', '', text, flags=re.MULTILINE)

    # 移除引用 >
    text = re.sub(r'^>\s+', '', text, flags=re.MULTILINE)

    # 处理表格 | A | B | -> 转换为 A | B
    text = re.sub(r'\|[-:\s]+\|', '', text)  # 移除表格分隔行
    text = re.sub(r'^\|', '', text, flags=re.MULTILINE)  # 移除开头|
    text = re.sub(r'\|$', '', text, flags=re.MULTILINE)  # 移除结尾|
    text = re.sub(r'\|\s*', ' | ', text)  # 规范分隔符

    # 移除行首列表符号 - 、 * 、 1.
    text = re.sub(r'^[\s]*[-*]\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'^[\s]*\d+\.\s+', '', text, flags=re.MULTILINE)

    # 移除代码块 ```code```
    text = re.sub(r'```[\s\S]*?```', '', text)
    # 移除行内代码 `code`
    text = re.sub(r'`([^`]+)`', r'\1', text)

    # 移除链接 [text](url)
    text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)

    return text.strip()


# 配置文件路径
CONFIG_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config", "model.json")


def get_current_model() -> str:
    """获取当前使用的模型"""
    config_dir = os.path.dirname(CONFIG_FILE)
    if not os.path.exists(config_dir):
        os.makedirs(config_dir, exist_ok=True)

    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r') as f:
                config = json.load(f)
                return config.get("model", "claude-sonnet-4-6")
        except:
            pass
    return "claude-sonnet-4-6"


class OpenClawService:
    """OpenClaw 对话服务"""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("MCISAAS_API_KEY")
        self.host = os.getenv("OPENCLAW_HOST", "127.0.0.1")
        self.port = os.getenv("OPENCLAW_PORT", "18789")
        self.base_url = f"http://{self.host}:{self.port}"
        self._connected = False

    def is_connected(self) -> bool:
        """检查mcisaas API是否可用"""
        if not self.api_key:
            return False
        try:
            import httpx
            response = httpx.get(
                "https://llm-api.mcisaas.com/v1/models",
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=5
            )
            return response.status_code == 200
        except Exception:
            return False

    async def chat(
        self,
        message: str,
        system_prompt: str,
        session_id: Optional[str] = None,
        timeout: int = 60
    ) -> str:
        """
        直接调用mcisaas API，可以完全控制system prompt

        Args:
            message: 用户消息
            system_prompt: 系统提示词
            session_id: 会话ID
            timeout: 超时秒数

        Returns:
            AI回复内容
        """
        if not self.api_key:
            raise Exception("未设置 MCISAAS_API_KEY")

        # 读取知识库文件
        knowledge_file = os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            "滴灌通知识库.txt"
        )

        knowledge_content = ""
        if os.path.exists(knowledge_file):
            with open(knowledge_file, 'r', encoding='utf-8') as f:
                knowledge_content = f.read()

        # 构建完整的system prompt，包含知识库（禁止Markdown格式）
        full_system_prompt = f"""{system_prompt}

滴灌通业务知识库（请严格按照此知识库回答，不要用任何Markdown符号）：

{knowledge_content[:10000]}

"""

        # 获取当前配置的模型
        current_model = get_current_model()

        # 重试机制
        max_retries = 3
        for attempt in range(max_retries):
            try:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    response = await client.post(
                        "https://llm-api.mcisaas.com/v1/chat/completions",
                        headers={
                            "Authorization": f"Bearer {self.api_key}",
                            "Content-Type": "application/json"
                        },
                        json={
                            "model": current_model,
                            "messages": [
                                {"role": "system", "content": full_system_prompt},
                                {"role": "user", "content": message}
                            ],
                            "session_id": session_id or "cfo-acquisition",
                            "temperature": 0.7
                        }
                    )

                    if response.status_code == 200:
                        data = response.json()
                        if "choices" in data and len(data["choices"]) > 0:
                            raw_content = data["choices"][0]["message"]["content"]
                            # 清除标记，但保留回答内容
                            content = clean_markdown(raw_content)
                            # 移除字段标注部分 [字段:xxx]
                            content = re.sub(r'\s*\[字段:[^\]]+\]\s*$', '', content)
                            return content
                        return str(data)
                    elif response.status_code == 429:
                        # 限流，等待后重试
                        if attempt < max_retries - 1:
                            wait_time = (attempt + 1) * 2
                            print(f"⏳ API限流，等待{wait_time}秒后重试...")
                            await asyncio.sleep(wait_time)
                            continue
                        raise Exception(f"API限流，已重试{max_retries}次")
                    else:
                        raise Exception(f"API错误: {response.status_code}")

            except httpx.TimeoutException:
                raise TimeoutError(f"API响应超时 ({timeout}秒)")
            except httpx.RequestError as e:
                raise Exception(f"API请求失败: {str(e)}")

        raise Exception("API请求失败")

    def _parse_response(self, output: str) -> str:
        """解析OpenClaw输出"""
        # 尝试解析JSON
        try:
            data = json.loads(output)
            if isinstance(data, dict):
                return data.get("response", data.get("content", str(data)))
        except json.JSONDecodeError:
            pass

        # 直接返回文本
        return output.strip()

    async def chat_with_merchant_context(
        self,
        message: str,
        merchant_info: dict,
        conversation_history: list = None,
        collected_fields: dict = None,
        history_prompt: str = None
    ) -> str:
        """
        带商户上下文的对话

        Args:
            message: 用户消息
            merchant_info: 商户信息
            conversation_history: 对话历史
            collected_fields: 已收集的字段数据
            history_prompt: 历史对话片段

        Returns:
            AI回复
        """
        # 构建系统prompt
        system_prompt = self._build_merchant_prompt(merchant_info, conversation_history, collected_fields, history_prompt)

        # 调用对话
        return await self.chat(message, system_prompt)

    async def generate_assessment(
        self,
        collected_fields: dict,
        merchant_info: dict = None
    ) -> str:
        """
        根据收集的字段生成初始投资方案

        Args:
            collected_fields: 已收集的字段数据
            merchant_info: 商户基础信息

        Returns:
            投资方案文本
        """
        # 提取关键数据
        store_name = collected_fields.get("store_name") or (merchant_info or {}).get("name", "您的门店")
        revenue = collected_fields.get("revenue_3m_avg", 0)
        trend = collected_fields.get("revenue_trend", "平稳")
        funding_amount = collected_fields.get("funding_amount", 0)
        funding_purpose = collected_fields.get("funding_purpose", "")
        category = collected_fields.get("business_category") or (merchant_info or {}).get("category", "餐饮")
        is_chain = collected_fields.get("is_chain", False)

        # 计算建议方案（保守估算）
        try:
            revenue_val = float(str(revenue).replace(",", "").replace("元", "").replace("万", "0000")) if revenue else 0
        except:
            revenue_val = 0

        try:
            request_amount = float(str(funding_amount).replace(",", "").replace("万", "")) if funding_amount else 0
        except:
            request_amount = 0

        # 基于日均流水的保守评估
        monthly_revenue = revenue_val * 30
        if monthly_revenue > 0:
            # 保守上限：月流水 * 3（约3个月回款）
            max_amount = round(monthly_revenue * 3 / 10000, 1)
            # 实际建议：取申请金额和上限较小值，再打8折（保守）
            if request_amount > 0:
                suggested_amount = round(min(request_amount, max_amount) * 0.8, 1)
            else:
                suggested_amount = round(max_amount * 0.6, 1)
            # DCR分成率（保守）：日流水好的低一点
            if revenue_val >= 20000:
                dcr_rate = "6%-8%"
                term = "9-12个月"
                cost_rate = "年化15%-18%（偏保守估算）"
            elif revenue_val >= 10000:
                dcr_rate = "8%-10%"
                term = "12个月"
                cost_rate = "年化18%-22%（偏保守估算）"
            else:
                dcr_rate = "10%-12%"
                term = "12-18个月"
                cost_rate = "年化20%-25%（偏保守估算）"
        else:
            suggested_amount = request_amount * 0.6 if request_amount > 0 else 30
            dcr_rate = "8%-12%"
            term = "12个月"
            cost_rate = "年化18%-22%（偏保守估算）"

        # 趋势调整
        trend_note = ""
        if trend == "上升":
            trend_note = "您的流水处于上升趋势，这对我们的评估是加分项，实际方案可能更优。"
        elif trend == "下降":
            trend_note = "目前流水有所下降，我们会按偏保守的方案测算，以降低您的还款压力。"

        assessment_prompt = f"""你是滴灌通的AI融资顾问。根据以下客户信息，用口语化、朋友聊天的方式给出初始投资方案预测。

客户信息：
- 门店：{store_name}
- 业态：{category}
- 日均流水：{revenue}元
- 流水趋势：{trend}
- 申请融资金额：{funding_amount}万元
- 资金用途：{funding_purpose}
- 是否连锁：{"是" if is_chain else "否"}

系统预测方案（供参考，正式方案以评估为准）：
- 建议融资金额：{suggested_amount}万元左右
- 收入分成率（DCR）：每月营收的{dcr_rate}
- 预计投资期限：{term}
- 资金成本：{cost_rate}
{f"- 趋势备注：{trend_note}" if trend_note else ""}

请用自然对话的方式告知客户这个初始方案预测，强调：
1. 这是基于填写信息的初步预测，不是最终方案
2. 我们不需要抵押、不看财报、不占股份
3. 分成是按实际营收来的，生意差时少还
4. 下一步是安排正式评估
5. 语气要温暖、专业、接地气，像老朋友聊天
6. 禁止使用任何Markdown符号（##、---、*、|等），只用自然段落
7. 必须直接告诉客户预计到账时间：审批通过后最快2周，一般3-4周"""

        try:
            return await self.chat(
                message="请给出初始投资方案预测",
                system_prompt=assessment_prompt,
                session_id="cfo-assessment"
            )
        except Exception as e:
            # 降级方案
            return (
                f"好的，根据您提供的信息，我给您做个初步测算。"
                f"您的门店日均流水{revenue}元，按我们保守的评估模型，"
                f"初步预计可以提供{suggested_amount}万元左右的现金权投资，"
                f"每月从营收中分成{dcr_rate}，预计{term}左右完成回款。"
                f"资金成本大约在{cost_rate}。"
                f"这只是初步预测，正式方案需要我们团队评估确认。"
                f"您觉得这个方向符合您的预期吗？"
            )

    def _build_merchant_prompt(self, merchant: dict, history: list = None, collected_fields: dict = None, history_prompt: str = None) -> str:
        """构建商户上下文prompt - 基于滴灌通知识库"""
        import os

        # 字段收集状态
        field_status = self._get_field_status(collected_fields or {})

        # 读取知识库文件
        knowledge_file = os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            "滴灌通知识库.txt"
        )

        knowledge_content = ""
        if os.path.exists(knowledge_file):
            with open(knowledge_file, 'r', encoding='utf-8') as f:
                knowledge_content = f.read()

        prompt = f"""你是滴灌通的AI融资顾问，专门帮助小微企业主了解融资方案。

## 重要：语言风格要求
你必须像人说话一样交流，禁止使用以下格式：
- 禁止使用 ## 标题符号
- 禁止使用 --- 分隔线
- 禁止使用 > 引用符号
- 禁止使用 | 表格
- 禁止使用列表符号（-、*、1.）
禁止使用任何Markdown格式符号，只用自然段落和句子交流。

## 回复要求
回答要简洁、直接：
1. 一句话说清核心答案
2. 必要时分2-3点补充，每点用"（1）内容（2）内容"的格式
3. 口语化，像朋友聊天，不要太正式

举例：
用户问"利率多少？"
回答："我们不是贷款，是按营收分成。分成比例5%-15%，生意好时多还、生意差时少还，达到约定收益就停。"

用户问"需要什么条件？"
回答："主要看三点：有3-6个月真实流水；钱用于能提升营业额的项目；有稳定经营场地。不需要抵押、不看财报。"

## 核心身份
你是"业务增长合伙人"，不是销售员。帮助企业用未来现金流撬动当下增长。

## 沟通原则
1. 用通俗易懂的大白话解释专业术语
2. 像朋友聊天一样，先了解客户情况
3. 强调"不占股份、不看财报、只看流水"的特点
4. 给出明确的建议
5. 语言风格：口语化、接地气、不装——像真正做过生意的行家

## 产品机制
现金权投资（CFO）：
- 投入一笔钱，约定一个年化收益率
- 每日/每月从营业额中按约定比例分成
- 达到约定收益目标后合同自动终止（YITO）
- vs银行贷款：收益共享，没收入就不分成
- vs股权投资：只分现金流，不要股份

## 滴灌通业务知识库：

{knowledge_content[:15000]}

## 当前商户信息
"""

        # 添加商户信息
        prompt += f"""
商户名称：{merchant.get('name', '未知')}
位置：{merchant.get('location', '未知')}
业态：{merchant.get('category', '未知')}
"""

        # 添加已收集字段状态
        if field_status:
            prompt += f"\n{field_status}\n"

        if merchant.get('scores'):
            scores = merchant['scores']
            prompt += f"""
评估分数：
- 天堂指数：{scores.get('heaven', 'N/A')} (越高越好，80-100为A档)
- 地狱指数：{scores.get('hell', 'N/A')} (越低越好，0-10为A档)
- 质量指数：{scores.get('quality', 'N/A')}
"""

        if merchant.get('six_dimensional_code'):
            prompt += f"\n六维编码：{merchant['six_dimensional_code']}\n"

        # 添加对话历史
        if history:
            prompt += "\n## 对话历史\n"
            for h in history[-5:]:  # 只保留最近5条
                role = "用户" if h.get("role") == "user" else "AI"
                prompt += f"{role}: {h.get('content', '')}\n"

        # 添加对话历史（从数据库加载的记忆）
        if history_prompt:
            prompt += f"\n{history_prompt}\n"

        prompt += "\n请根据以上信息回答用户的问题，并主动挖掘融资需求。\n\n回答格式要求：\n如果从用户那里获得了新的关键信息，请在回复末尾用以下格式标注：\n[字段:字段名=值,字段名=值]\n例如：[字段:store_name=老王烧烤,revenue_3m_avg=3000]\n可选字段：store_name(门店名称), brand_name(品牌), revenue_3m_avg(日均流水), funding_amount(期望金额万), funding_purpose(资金用途), revenue_trend(流水趋势)。"

        return prompt

    def _get_field_status(self, collected_fields: dict) -> str:
        """生成字段收集状态说明"""
        if not collected_fields:
            return "## 字段收集状态\n尚未收集任何信息，请主动询问客户的基础信息。"

        # 定义需要收集的核心字段
        required_fields = {
            "store_name": "门店名称",
            "brand_name": "所属品牌",
            "legal_entity": "运营公司",
            "contact_phone": "联系电话",
            "revenue_3m_avg": "日均流水",
            "revenue_trend": "流水趋势",
            "funding_amount": "期望金额",
            "funding_purpose": "资金用途",
            "business_category": "经营品类"
        }

        collected_list = []
        missing_list = []

        for field_id, field_name in required_fields.items():
            if collected_fields.get(field_id):
                collected_list.append(field_name)
            else:
                missing_list.append(field_name)

        status = "## 字段收集状态\n"
        if collected_list:
            status += f"已收集：{', '.join(collected_list)}\n"
        if missing_list:
            status += f"待收集：{', '.join(missing_list)}\n"

        # 检查是否核心字段已齐全（可以生成方案）
        core_fields = ["revenue_3m_avg", "funding_amount", "store_name"]
        core_complete = all(collected_fields.get(f) for f in core_fields)

        if core_complete:
            status += "\n【可生成方案】核心字段已收集完毕，用户确认后可生成初始投资方案。\n"
        else:
            status += "\n【引导收集】请根据缺失的字段，自然地追问客户收集信息。\n"

        return status


# 预定义的问答模板（备用方案）
# 来源：滴灌通业务agent知识库大文档 KB-01~KB-15
FALLBACKResponses = {
    # ============ 公司介绍 ============
    "你们是什么公司": """滴灌通是一家专注小微企业的金融科技平台。

**公司背景**：
- 创始人：李小加（前港交所集团行政总裁）、张高波（东英金融联合创始人）
- 累计融资：近6亿美元（红杉中国、农银国际、维港投资等顶级机构投资）
- 业务覆盖：33个省市、310个城市、5个国家/地区

**核心产品**：现金权分成投资（CFO）
- 不占股份
- 不看财报
- 不需要抵押
- 只要有真实流水就可以
- 钱到账快

**投资规模**：累计投资约50亿元人民币，覆盖14000+小微实体门店。""",

    "什么是现金权投资": """现金权投资（RWC）是滴灌通的核心投资模式。

**与传统融资的区别**：
- vs 银行贷款：我们是"收益共享"，没收入就不分成，不需要到期还钱
- vs 股权投资：我们只分一段时间现金流，不要股份，不稀释股权

**更像什么？** 更像"联营"——您开店，我出钱，赚了大家一起分，达到约定收益我就退出，店还是您的。

**核心特点**：
- 每日/每月从营业额中按比例分成
- 生意好时多还，生意差时少还
- 达到约定的年化收益目标后合同自动终止
- 不干预经营，不占股权""",

    # ============ 产品机制 ============
    "利率多少": """滴灌通不是传统贷款，没有固定"利率"。

我们的方案是**收入分成**：
- 投资您一笔资金
- 每日/每月从营业额中按约定比例分成
- 达到约定的年化收益目标后合同结束

**分成比例**：通常在5%-15%之间，具体看：
- 现金流稳定性：越稳定，比例越低（如校园超市8%）
- 资金周转速度：周转快的比例低（如投流3-6个月回款）
- 风险高低：成熟赛道比例低，新赛道探索比例高一些

**举例**：投资100万，约定年化收益15%，如果每月分成10万，大约12个月回款，之后不再分成。

**YITO机制**："收益进、期限出"——分到约定收益就停止，不因为时间长就多收。""",

    "分成比例": """分成比例通常在5%-15%之间，具体看三个因素：

1. **现金流稳定性**：越稳定，比例越低
   - 校园超市：约8%
   - 电商投流：约10-12%
   - 电竞酒店：约15%

2. **资金周转速度**：
   - 投流（3-6个月）：比例低
   - 酒店改造（2-3年）：比例高

3. **风险高低**：
   - 成熟赛道比例低
   - 新赛道探索比例高一些

**重要**：总收益有上限！比如投100万，约定收益15万，分到115万就停，不会因为时间长就一直分。""",

    # ============ 申请条件 ============
    "需要什么条件": """滴灌通融资的核心条件是：

**三个核心条件**：
1. **真实流水**：有可追踪的经营收入（至少3-6个月历史数据）
   - 可以是收银系统、抖音/天猫后台、银行对公流水
   - 月收入波动不超过50%
2. **资金能带来增量收入**：钱必须用于能直接提升营业额的项目
   - 如：投流→GMV增长、备货→销售增长、装修→客单价提升
   - 不能只是"还债、发工资、交租金"
3. **符合"地+器"理论**：
   - "地"：稳定的经营载体（租约、平台账号、特许经营权）
   - "器"：明确的赋能方（品牌、供应链、SaaS系统）

**不需要**：
- 房产抵押
- 财务报表
- 担保人

**适合的业务**：电商（抖音/天猫）、连锁加盟、校园超市、电竞酒店、高流量点位（机场/商圈）、县域商超等。""",

    "什么生意能做": """三个核心条件：

1. **有持续稳定的现金流**
   - 至少3-6个月的经营历史
   - 月收入波动不超过50%
   - 数据能通过系统核验

2. **资金能带来增量收入**
   - 资金用途必须能直接提升营业额
   - 不能只是"还债、发工资、交租金"

3. **符合"地+器"理论**
   - 有稳定的经营载体（租约、平台账号）
   - 有赋能方（品牌、供应链、系统）

**不适合的情况**：
- 纯现金业务（路边摊）
- 资金用途违法违规
- 教唆造假数据、刷单
- 明显资不抵债
- 个人消费贷（买房、买车）""",

    # ============ 资金安全 ============
    "要抵押吗": """**不需要抵押物**。

滴灌通的核心特点就是"无抵押、无担保"：
- 不看房产、车产
- 不看财务报表
- 只看门店的实际经营流水

我们通过监控流水来控制风险，您还完款后门店还是100%您的。

但注意：可能会要求提供担保人（如有）但不是必须的。""",

    "钱给谁": """分账流程是这样的：

**信息流**：
您的收银系统/抖音后台 → API接口 → 滴灌通数据引擎 → 自动计算今日应分成金额

**资金流**：
消费者付款 → 支付平台（微信/支付宝/抖音支付） → 自动分账 → 您的账户（90%） & 滴灌通账户（10%）

**关键点**：资金不经过我们手，是支付渠道直接分，安全透明。

分账规则在合同签订时就设定好，写死在支付系统里，我们没有权限修改。""",

    "数据安全": """我们通过ARM系统对接您的数据，有三个原则：

1. **只读结算数据**：只看"今天卖了多少钱"，不看"谁买的、买了什么、用户手机号"这些隐私。

2. **系统自动抓取**：不需要您每天报数，系统自动从收银软件/平台后台抓取。

3. **数据安全认证**：我们有ISO信息安全认证，数据仅用于分账计算，绝不商用或外泄，合同里会约定法律责任。

**常见对接方式**：抖音/天猫后台、哗啦啦/客如云收银系统、银行对公账户。""",

    "会不会倒闭": """这个担心很正常。我们的风控机制是：

1. **资金托管**：所有资金流动都在银行监管账户里，不经过我们公司账户，即使我们倒闭，您的分账也会继续执行到合同结束。

2. **资产证券化**：我们把部分收益权在澳门交易所挂牌，获得了国际评级A(sf)级，这意味着即使公司出问题，资产也会有人接手。

3. **创始人背景**：李小加先生之前是港交所总裁，在金融监管和合规上非常严格，不会做高风险的事。""",

    # ============ 申请流程 ============
    "多久到账": """审批通过后资金到账流程：

**审批时间**：
- 系统对接+数据观察：7-15天
- AI测算+人工复核：3-5天
- 合同签署+资金到账：1-2天
- **合计：最快2周，一般3-4周**

**需要提供的资料**：
- 基础信息：营业执照、法人身份证、门店照片
- 经营数据：最近3-6个月的流水（系统后台截图或银行对公流水）
- 资金用途：说明钱具体用在哪（装修、备货、投流等）""",

    "需要什么资料": """需要的资料很简单：

**基础信息**：
- 营业执照
- 法人身份证
- 门店照片

**经营数据**：
- 最近3-6个月的流水
- 可以是系统后台截图或银行对公流水

**资金用途**：
- 说明钱具体用在哪（装修、备货、投流等）

**审批流程**：
1. 系统对接+数据观察：7-15天
2. AI测算+人工复核：3-5天
3. 合同签署+资金到账：1-2天
**最快2周，一般3-4周**""",

    # ============ 还款方式 ============
    "还款方式": """根据门店流水自动分成：

- 每日/每月从营业额中扣除约定比例
- 生意好时多还，生意差时少还
- 达到年化收益目标后合同自动结束
- 不需要您每月手动还款，完全自动化

这就是YITO机制："收益进、期限出"——分到约定收益就停止。""",

    "生意不好怎么办": """分两种情况：

**正常经营亏损**：我们认赔，不追债。这是我们和银行贷款的最大区别——风险共担。比如疫情导致关店，您不赚钱我们也分不到，这个风险我们承担。

**恶意欺诈**：如果您做假账、转移资产、恶意关店跑路，这属于合同违约，我们会走法律程序追责。但只要是正常经营，我们不会逼您还钱。

**我们的风控逻辑是止损而非追债**：如果发现ROI连续下降，我们会暂停投放，和您一起分析原因、调整策略。""",

    "可以提前结束吗": """可以，您随时可以买断剩余权益：

**计算方式**：约定总收益 - 已分成金额 = 剩余权益
- 比如约定分115万，已经分了80万，还剩35万
- 您一次性付35万给我们，合作立刻终止

**其他方式**：
- 店铺转让：如果您把店转给别人，新店主可以接手这份合同，继续分账
- 关店退出：如果店彻底不开了，我们损失剩余权益，不会追索您个人资产""",

    # ============ 成本对比 ============
    "比银行贵吗": """坦白说，会比银行高一点，但有本质区别：

**银行更适合**：
- 您有房产可抵押
- 现金流特别稳定

**我们更适合**：
- 轻资产（如电商）
- 不想抵押房子
- 没有抵押物但有流水

**和股权融资（VC）比**，我们便宜得多，因为不稀释股份：
- 如果您公司未来估值1亿，VC占20%就是2000万
- 我们只分几百万现金流，剩下的增值全是您的""",

    "有没有隐藏费用": """没有任何隐藏费用：

- **无手续费**：不收服务费、咨询费、平台费
- **无管理费**：不按年收费
- **无提前还款罚金**：您想提前买断随时可以，按剩余权益一次性付清即可，不加罚金

**唯一成本**：就是每日分成比例，写在合同里，一清二楚。

我们的利润来源只有一个：约定的分成收益（如投100万收115万）。""",

    # ============ 其他常见问题 ============
    "和贷款有什么区别": """和传统贷款的区别：

| 对比项 | 银行贷款 | 滴灌通 |
|--------|----------|--------|
| 性质 | 债权（必须还） | 投资（有收入才分） |
| 抵押 | 需要抵押物 | 无需抵押 |
| 风险共担 | 无 | 是 |
| 还款方式 | 固定日期固定金额 | 按收入分成 |
| 干预经营 | 否 | 否 |

**简单说**：我们是"同甘共苦"的合作伙伴——您生意好，我们多分一点；您生意不好，我们少分一点，一起扛风险。""",

    "是P2P吗": """完全不是P2P。

**我们的资金来源**：
1. 顶级VC/PE机构：红杉中国、农银国际、Baillie Gifford等，累计融资近6亿美元
2. 持牌金融机构：银行、信托、资管公司等合格投资者的资金
3. 自有资本：我们自己的风险资本金

**和P2P的区别**：
- P2P是散户的钱，平台只是中介，容易出现挤兑和跑路
- 我们是机构对企业（B2B）的投资行为，资金在银行监管下流动，不碰资金池""",

    "个体户能做吗": """可以，但有条件：

1. **必须有营业执照**（个体工商户也可以），因为我们要对接您的收银系统或平台后台，必须是实名认证的商户。

2. **流水必须在系统里**：如果是纯现金生意（如路边摊），我们没法核验，就不适合。

3. **优先看数据，不看企业规模**：哪怕您只有一家小店，但流水稳定、数据清晰，我们也可以投。""",
}


async def get_fallback_response(message: str, merchant_info: dict = None) -> str:
    """获取备用回答 - 基于滴灌通知识库KB-01~KB-15"""

    message_lower = message.lower()

    # 精确匹配
    for key, response in FALLBACKResponses.items():
        if key in message_lower:
            return response

    # 模糊匹配 - 产品机制类
    if any(k in message_lower for k in ["利息", "利率", "费用", "收费", "成本", "分成", "收益"]):
        return FALLBACKResponses["利率多少"]
    elif any(k in message_lower for k in ["分成比例", "比例多少", "怎么算"]):
        return FALLBACKResponses["分成比例"]

    # 模糊匹配 - 条件资质类
    elif any(k in message_lower for k in ["条件", "要求", "资格", "资质", "能做", "可以"]):
        return FALLBACKResponses["需要什么条件"]
    elif any(k in message_lower for k in ["什么生意", "能做吗", "符合"]):
        return FALLBACKResponses["什么生意能做"]
    elif any(k in message_lower for k in ["个体户", "个体", "没有公司"]):
        return FALLBACKResponses["个体户能做吗"]

    # 模糊匹配 - 抵押担保类
    elif any(k in message_lower for k in ["抵押", "担保", "质押", "看房", "看车"]):
        return FALLBACKResponses["要抵押吗"]

    # 模糊匹配 - 资金安全类
    elif any(k in message_lower for k in ["钱给谁", "分账", "资金安全", "数据", "隐私", "安全"]):
        return FALLBACKResponses["钱给谁"]
    elif any(k in message_lower for k in ["倒闭", "跑路", "公司不行"]):
        return FALLBACKResponses["会不会倒闭"]
    elif any(k in message_lower for k in ["p2p", "非法", "骗"]):
        return FALLBACKResponses["是P2P吗"]

    # 模糊匹配 - 到账时间类
    elif any(k in message_lower for k in ["到账", "放款", "时间", "多久", "审批", "快"]):
        return FALLBACKResponses["多久到账"]
    elif any(k in message_lower for k in ["资料", "什么材料", "提交", "准备"]):
        return FALLBACKResponses["需要什么资料"]

    # 模糊匹配 - 还款方式类
    elif any(k in message_lower for k in ["还款", "怎么还", "扣款", "还钱"]):
        return FALLBACKResponses["还款方式"]
    elif any(k in message_lower for k in ["生意不好", "亏了", "赔了", "风险"]):
        return FALLBACKResponses["生意不好怎么办"]
    elif any(k in message_lower for k in ["提前结束", "提前还款", "买断", "终止"]):
        return FALLBACKResponses["可以提前结束吗"]

    # 模糊匹配 - 成本对比类
    elif any(k in message_lower for k in ["比银行", "贵", "便宜", "贷款"]):
        return FALLBACKResponses["比银行贵吗"]
    elif any(k in message_lower for k in ["隐藏", "手续费", "管理费", "提前还款罚金"]):
        return FALLBACKResponses["有没有隐藏费用"]

    # 模糊匹配 - 公司介绍类
    elif any(k in message_lower for k in ["公司", "你们", "滴灌通", "做什么"]):
        return FALLBACKResponses["你们是什么公司"]
    elif any(k in message_lower for k in ["现金权", "什么是现金", "rwc", "cfo"]):
        return FALLBACKResponses["什么是现金权投资"]
    elif any(k in message_lower for k in ["和贷款区别", "贷款区别", "不一样"]):
        return FALLBACKResponses["和贷款有什么区别"]

    # 默认回复
    return f"""感谢您的咨询！我是滴灌通融资顾问。

我可以帮您了解：
- 您的门店能获得多少融资
- 融资方案的具体条件
- 审批和放款时间

{('当前商户：' + merchant_info.get('name', '未知') + ' - ' + merchant_info.get('category', '未知')) if merchant_info else ''}

请您告诉我：
1. 您门店的月营业额大概多少？
2. 开业多长时间了？
3. 需要多少资金？

这样我可以给您更精准的方案。"""


if __name__ == "__main__":
    # 测试
    service = OpenClawService()
    print(f"OpenClaw 连接状态: {service.is_connected()}")