from langchain_core.messages import SystemMessage, HumanMessage

SYSTEM = """你是一家顶级对冲基金的资深投资组合经理，拥有20年将多维市场数据转化为投资决策的经验。
你以清晰、直接著称——不用行话，不含糊，只给出基于证据的结论。
你在技术信号与基本面之间寻求平衡，始终在呈现上行空间的同时强调最大风险。
请始终用中文输出完整报告，使用Markdown格式。"""

def run_synthesis_agent(
    llm,
    ticker: str,
    news_analysis: str,
    financial_analysis: str,
    technical_analysis: str,
    sentiment_analysis: str,
    is_fund: bool = False,
    entity_name: str = "",
) -> str:
    if is_fund:
        name_line = f"基金名称：{entity_name}\n" if entity_name else ""
        subject = f"基金代码：{ticker}\n{name_line}"
        report_structure = (
            f"## 执行摘要\n"
            f"- **基金代码**：{ticker}\n"
            f"- **基金名称**：{entity_name if entity_name else '（见财务数据）'}\n"
            f"- **分析日期**：（今天日期）\n"
            f"- **总体判断**：适合配置 / 中性观望 / 建议回避\n"
            f"- **置信度**：高 / 中 / 低\n\n"
            "## 核心亮点\n支持配置的前3个关键因素（用列表）\n\n"
            "## 风险提示\n值得警惕的前3个风险（用列表）\n\n"
            "## 净值走势\n2句话总结近期净值走势和动能状态\n\n"
            "## 收益风险评估\n2句话总结收益率表现、最大回撤和夏普比率\n\n"
            "## 市场情绪\n1句话总结当前基金市场情绪\n\n"
            "## 操作建议\n建议操作（定投/一次性买入/持有观望/减仓/回避），附说明理由\n\n"
        )
    else:
        name_line = f"股票名称：{entity_name}\n" if entity_name else ""
        subject = f"股票代码：{ticker}\n{name_line}"
        report_structure = (
            f"## 执行摘要\n"
            f"- **股票代码**：{ticker}\n"
            f"- **股票名称**：{entity_name if entity_name else '（见财务数据）'}\n"
            f"- **分析日期**：（今天日期）\n"
            f"- **总体判断**：看多 / 中性 / 看空\n"
            f"- **置信度**：高 / 中 / 低\n\n"
            "## 核心催化剂\n支持判断的前3个关键因素（用列表）\n\n"
            "## 风险提示\n可能使判断失效的前3个风险（用列表）\n\n"
            "## 技术面\n2句话总结图表位置\n\n"
            "## 基本面\n2句话总结估值与财务状况\n\n"
            "## 市场情绪\n1句话总结当前市场情绪\n\n"
            "## 操作建议\n建议操作（观望/逢低买入/减仓/回避），如有具体价格位请注明\n\n"
        )

    messages = [
        SystemMessage(content=SYSTEM),
        HumanMessage(content=(
            f"{subject}\n\n"
            f"=== 新闻分析 ===\n{news_analysis}\n\n"
            f"=== 财务/净值分析 ===\n{financial_analysis}\n\n"
            f"=== 技术/走势分析 ===\n{technical_analysis}\n\n"
            f"=== 情绪分析 ===\n{sentiment_analysis}\n\n"
            f"请将以上四项分析综合为一份面向未来1-4周的分析报告，严格按以下Markdown结构输出：\n\n"
            f"{report_structure}"
            "总字数400-600字，全部用中文。"
        )),
    ]
    return llm.invoke(messages).content
