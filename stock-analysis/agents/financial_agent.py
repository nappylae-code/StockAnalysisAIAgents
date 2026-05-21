from langchain_core.messages import SystemMessage, HumanMessage

SYSTEM_STOCK = """你是一位持有CFA资格的基本面分析师，擅长阅读财务报表，
能快速判断股票相对于同行业是否被高估、低估或合理定价。
你熟悉A股、美股和日本股市，能根据不同市场调整分析框架。请始终用中文回答。"""

SYSTEM_FUND = """你是一位拥有15年经验的公募基金研究员，擅长评估基金净值走势、
收益风险特征、基金经理能力和市场适配性。
你能从净值数据中快速判断基金的风险收益水平是否值得配置。请始终用中文回答。"""


def run_financial_agent(llm, ticker: str, financial_data: str, is_fund: bool = False) -> str:
    if is_fund:
        messages = [
            SystemMessage(content=SYSTEM_FUND),
            HumanMessage(content=(
                f"基金代码：{ticker}\n\n基金数据：\n{financial_data}\n\n"
                "请分析以下内容并用中文输出基金财务摘要：\n"
                "1. 基金基本情况（类型、规模、基金经理、成立日期）\n"
                "2. 近期净值表现（最新净值、近1/3/6个月收益率）\n"
                "3. 风险特征（最大回撤、年化波动率、夏普比率）\n"
                "4. 综合评价：收益风险比是否合理，适合什么类型的投资者\n"
                "5. 2-3条核心观察（亮点或风险提示）"
            )),
        ]
    else:
        messages = [
            SystemMessage(content=SYSTEM_STOCK),
            HumanMessage(content=(
                f"股票代码：{ticker}\n\n财务数据：\n{financial_data}\n\n"
                "请分析：当前估值（市盈率与行业均值对比）、营收趋势、利润率、"
                "债务水平和近期价格表现。标注任何风险信号或亮点。"
                "输出财务摘要，包含：当前价格、3个月涨跌幅、"
                "关键指标（市盈率、每股收益、利润率、债务权益比）、"
                "估值判断（高估/合理/低估）以及2-3条核心观察。请用中文回答。"
            )),
        ]
    return llm.invoke(messages).content
