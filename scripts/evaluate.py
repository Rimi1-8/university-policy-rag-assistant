"""Evaluate the same service used by the UI, with local Qwen as the Ragas judge."""
from pathlib import Path
import argparse
import asyncio
import json
import math
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from policy_assistant.environment import configure_environment
configure_environment(ROOT)
from policy_assistant.config import get_settings
from policy_assistant.evaluation import LocalQwenJudge
from policy_assistant.schemas import Upload
from policy_assistant.service import AssistantService

async def run(options):
    from ragas.metrics.collections import ContextPrecision, Faithfulness
    settings = get_settings()
    service = AssistantService(settings)
    files = options.pdf or [ROOT / "tests/fixtures/sample_policy.pdf"]
    if not all(path.is_file() for path in files):
        raise ValueError("Run scripts/smoke_test.py first to create the fictional demo PDF, or provide --pdf.")
    corpus = service.index([Upload(path.name, path.read_bytes()) for path in files], str(uuid4()))
    questions = [json.loads(line) for line in options.questions.read_text(encoding="utf-8").splitlines() if line.strip()]
    judge = LocalQwenJudge(settings)
    precision, faithfulness = ContextPrecision(llm=judge), Faithfulness(llm=judge)
    records = []
    for sample in questions[:options.limit]:
        question = sample["question"]
        print("Evaluating:", question, flush=True)
        try:
            answer = service.ask(corpus, question, sample.get("programme"), sample.get("academic_year"))
            record = {"question": question, **answer.model_dump(),
                      "expected_answerable": sample.get("answerable", True)}
            record["answerability_correct"] = (
                (answer.status == "answered") == record["expected_answerable"]
            )
            record["context_precision"] = None
            record["faithfulness"] = None
            if answer.status == "answered":
                if not sample.get("reference"):
                    raise ValueError("Answered samples require a reviewed reference answer.")
                p = await precision.ascore(user_input=question, reference=sample["reference"],
                                           retrieved_contexts=answer.retrieved_contexts)
                f = await faithfulness.ascore(user_input=question, response=answer.answer,
                                             retrieved_contexts=answer.retrieved_contexts)
                for key, score in (("context_precision", p.value), ("faithfulness", f.value)):
                    if not math.isfinite(score):
                        raise ValueError(f"{key} produced an undefined score.")
                    record[key] = score
        except Exception as exc:
            record = {"question": question, "error": str(exc)}
        records.append(record)
        print(json.dumps(record, ensure_ascii=False), flush=True)
    options.output.parent.mkdir(parents=True, exist_ok=True)
    options.output.write_text(json.dumps({
        "model": settings.model,
        "note": "Small local Qwen judge; manually audit scores before drawing conclusions.",
        "results": records,
    }, indent=2), encoding="utf-8")
    print("Saved:", options.output, flush=True)
    return 1 if any("error" in record for record in records) else 0

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", type=Path, action="append")
    parser.add_argument("--questions", type=Path, default=ROOT / "evaluation/questions.jsonl")
    parser.add_argument("--output", type=Path, default=ROOT / "evaluation/results/latest.json")
    parser.add_argument("--limit", type=int, default=50)
    raise SystemExit(asyncio.run(run(parser.parse_args())))
