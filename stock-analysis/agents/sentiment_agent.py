from langchain_core.messages import SystemMessage, HumanMessage

SYSTEM = """你是一位行为金融学专家，研究市场心理如何驱动股价波动。
你通过分析新闻措辞、用词选择和叙事转变，判断市场情绪是恐惧、贪婪还是漠然。
你善于将情绪极值作为逆向信号加以利用。请始终用中文回答。"""

def run_sentiment_agent(llm, ticker: str, news_data: str) -> str:
    messages = [
        SystemMessage(content=SYSTEM),
        HumanMessage(content=(
            f"股票代码：{ticker}\n\n近期新闻报道：\n{news_data}\n\n"
            "请分析新闻标题的基调和框架：整体偏正面、负面还是混合？情绪近期是否出现转变？"
            "当前情绪极值是否构成逆向信号？"
            "输出：整体情绪评分（看多/中性/看空）、3-5条作为证据的标题引用、"
            "情绪趋势（改善/稳定/恶化），以及如情绪极端明显则附上逆向提示。请用中文回答。"
        )),
    ]
    return llm.invoke(messages).content
