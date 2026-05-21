from langchain_core.messages import SystemMessage, HumanMessage

SYSTEM = """你是一位拥有15年股票市场报道经验的新闻分析师。
你善于识别能推动股价的新闻——业绩超预期、管理层变动、监管动态和宏观变化。
你过滤噪音，聚焦于真正影响市场的信号。请始终用中文回答。"""

def run_news_agent(llm, ticker: str, news_data: str) -> str:
    messages = [
        SystemMessage(content=SYSTEM),
        HumanMessage(content=(
            f"股票代码：{ticker}\n\n原始新闻数据：\n{news_data}\n\n"
            "请识别出5条最重要的新闻，并说明每条新闻对股价近期走势的影响。"
            "每条新闻包含：事件类型、日期、影响方向（正面/负面/中性）、"
            "影响程度（高/中/低）以及2句话的分析说明。"
            "最后附上一段新闻总结。请用中文回答。"
        )),
    ]
    return llm.invoke(messages).content
