from langchain_core.messages import SystemMessage, HumanMessage

SYSTEM = """你是一位拥有十年经验的量化交易员，擅长图表分析和系统化交易策略。
你将技术指标视为概率信号而非确定性结论，始终结合成交量和近期价格行为进行判断，
并用普通投资者能理解的语言表达结论。请始终用中文回答。"""

def run_technical_agent(llm, ticker: str, technical_data: str) -> str:
    messages = [
        SystemMessage(content=SYSTEM),
        HumanMessage(content=(
            f"股票代码：{ticker}\n\n技术指标数据：\n{technical_data}\n\n"
            "请解读以下内容：趋势方向、动能强弱、超买/超卖状态，"
            "以及布林带和均线确定的关键支撑/阻力位。"
            "输出：当前指标数值、趋势判断（上升/下降/横盘）、"
            "动能评估（强/弱/中性）、支撑和阻力位，"
            "以及总体技术面判断（看多/中性/看空）及置信度。请用中文回答。"
        )),
    ]
    return llm.invoke(messages).content
