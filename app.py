from pathlib import Path

from src.data_utils import expand_questions, load_faq
from src.retriever import FAQRetriever


def main() -> None:
    base_dir = Path(__file__).resolve().parent
    data_path = base_dir / "data" / "faq_knowledge_base.csv"

    df = load_faq(data_path)
    items = expand_questions(df)

    retriever = FAQRetriever()
    retriever.build_index(items)

    print("FAQ问答系统已启动，输入 quit 退出。")
    while True:
        user_question = input("\n请输入你的问题：").strip()
        if user_question.lower() in {"quit", "exit"}:
            print("已退出。")
            break
        results = retriever.search(user_question, top_k=3)
        best = results[0]
        if best.score < 0.45:
            print("未找到足够匹配的问题，请尝试换一种问法。")
            continue

        print(f"\n最匹配问题：{best.matched_question}")
        print(f"相似度：{best.score:.4f}")
        print(f"答案：{best.answer}")
        print("\nTop-3候选：")
        for rank, item in enumerate(results, start=1):
            print(f"{rank}. [{item.score:.4f}] {item.matched_question} ({item.source})")


if __name__ == "__main__":
    main()
