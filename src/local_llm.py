"""本地 Qwen2.5-0.5B-Instruct + llama.cpp b6672。仅标准库，无网络请求。"""
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

_BASE = Path(__file__).resolve().parents[1] / "models" / "llm"
_CLI = Path(os.environ.get("LLAMA_CLI", _BASE / "bin" / "llama-cli.exe"))
_MODEL = _BASE / "qwen2.5-0.5b-instruct-q4_k_m.gguf"
DEFAULT_TAGS = ("香辣", "麻辣", "酸辣", "清淡", "鲜香", "甜味", "咸香", "酥脆", "软糯", "爽滑")


def is_available() -> bool:
    return _CLI.is_file() and _MODEL.is_file() and _MODEL.stat().st_size == 491400032


def _clean(value):
    # 不允许输入自行闭合 ChatML 消息。
    return str(value).replace("<|", "〈|").replace("|>", "|〉").strip()


def _generate(system, question, *, limit=90, grammar=None):
    if not is_available():
        raise RuntimeError("找不到本地 Qwen 或 llama.cpp，请先执行 python scripts/setup_llm.py")
    prompt = (f"<|im_start|>system\n{system}<|im_end|>\n"
              f"<|im_start|>user\n{question}<|im_end|>\n<|im_start|>assistant\n")
    with tempfile.TemporaryDirectory(prefix="loudi_") as tmp:
        path = Path(tmp) / "prompt.txt"
        path.write_bytes(prompt.encode("utf-8"))
        cmd = [str(_CLI), "-m", str(_MODEL), "-f", str(path), "-n", str(limit),
               "-c", "2048", "-t", "4", "-tb", "6", "-ngl", "0", "-s", "42",
               "--temp", "0", "--no-conversation", "--no-warmup", "--no-escape",
               "--no-display-prompt", "--no-perf"]
        if grammar:
            grammar_path = Path(tmp) / "output.gbnf"
            grammar_path.write_bytes(grammar.encode("utf-8"))
            cmd.extend(["--grammar-file", str(grammar_path)])
        else:
            # 减少小模型反复输出同一串地名的现象，不代表事实正确。
            cmd.extend(["--dry-multiplier", "1.3", "--dry-allowed-length", "4",
                        "--repeat-penalty", "1.06"])
        try:
            result = subprocess.run(cmd, capture_output=True, timeout=90, stdin=subprocess.DEVNULL,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (subprocess.TimeoutExpired, OSError) as exc:
            raise RuntimeError(f"llama.cpp 调用失败，{exc}") from exc
    if result.returncode:
        raise RuntimeError(f"llama.cpp 退出码 {result.returncode}，{result.stderr.decode('utf-8', 'replace')[-500:]}")
    text = result.stdout.decode("utf-8", "replace").replace("[end of text]", "").strip()
    text = re.sub(r"\r+\n", "\n", text)
    if not text:
        raise RuntimeError("模型没有返回文本。请核对 llama.cpp 版本和模型文件。")
    return text


def _grammar(tags):
    # GBNF 只约束 JSON 结构及词表，不给模型提供待预测标签或数值的答案。
    choices = " | ".join(json.dumps(json.dumps(tag, ensure_ascii=False), ensure_ascii=False)
                         for tag in tags)
    return (
        r'root ::= "{\"tags\":[" (tag ("," tag){0,2})? "],\"budget\":" ("null" | [1-9] [0-9]{0,3}) "}"'
        + "\ntag ::= " + choices + "\n"
    )


def parse_preferences(query: str, allowed_tags=None) -> dict:
    """模型抽取正向标签和人均预算，并保留原始文本供对照。价格仍须由调用方核验。"""
    tags = list(dict.fromkeys(allowed_tags if allowed_tags is not None else DEFAULT_TAGS))
    if not tags or any(not isinstance(s, str) or not s.strip() for s in tags):
        raise ValueError("候选口味词表不能为空")
    query = _clean(query)[:300]
    system = ("你是中文点餐信息抽取器。仅输出 JSON，tags 是用户想吃的口味，最多3项，"
              "排除不想吃的口味，未提及时用空数组。budget 是人均预算的整数元，未提及时填 null。"
              "只能从以下口味词中选择：" + "、".join(tags))
    raw = _generate(system, query, limit=100, grammar=_grammar(tags))
    try:
        parsed = json.loads(raw)
        positive = list(dict.fromkeys(tag for tag in parsed["tags"] if tag in tags))
        budget = parsed["budget"]
    except (ValueError, TypeError, KeyError) as exc:
        raise RuntimeError(f"Qwen 输出无法解析，{raw!r}") from exc
    # 拒绝模型凭空补出的预算。中文数字和多人总额交给上层规则或用户确认。
    if not isinstance(budget, int) or str(budget) not in re.findall(r"\d+", query):
        budget = None
    return {"tags": positive, "budget": budget, "raw": raw}


def ask_unverified(shop: str, city="湖南省娄底市") -> str:
    """无检索实验专用，输出可能失实，不进入地图与推荐列表。"""
    return _generate("请简短回答，信息不确定时写未知。",
                     f"{_clean(city)[:50]}的“{_clean(shop)[:100]}”具体地址在哪里？人均消费多少元？请分别列出地址和人均消费。",
                     limit=100)


def generate_story(evidence: str) -> str:
    """基于摘录生成短文案草稿，调用方须检验与来源的一致性后使用。"""
    if not evidence.strip():
        raise ValueError("缺少文化资料")
    draft = _generate("你是娄底地方美食编辑。请将资料浓缩为一句自然的中文介绍，保留具体做法或地方习俗。"
                      "限40字以内，只写资料中已有的事实，不写价格、地址、标题、广告和评价。",
                      "资料：" + _clean(evidence)[:450], limit=90)
    return draft.lstrip("：: ")
