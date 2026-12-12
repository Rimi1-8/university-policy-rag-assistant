"""Ragas judge adapter using native Ollama structured outputs."""
import asyncio
import json
import httpx
from ragas.llms.base import InstructorBaseRagasLLM
from .embeddings import generation_tokenizer

class LocalQwenJudge(InstructorBaseRagasLLM):
    """Implement Ragas' typed LLM interface without a hosted model provider."""
    def __init__(self, settings):
        self.settings = settings
        self.tokenizer = generation_tokenizer(str(settings.tokenizer_path))

    def generate(self, prompt, response_model):
        messages = [
            {"role": "system", "content": "Evaluate the evidence carefully. Return JSON matching the required schema."},
            {"role": "user", "content": prompt},
        ]
        count = len(self.tokenizer.apply_chat_template(
            messages, tokenize=True, add_generation_prompt=True, enable_thinking=False
        ))
        if count > 4096 - 768 - 96:
            raise ValueError("Evaluator prompt exceeds the local judge budget; use shorter evaluation samples.")
        payload = {
            "model": self.settings.model, "messages": messages, "stream": False, "think": False,
            "format": response_model.model_json_schema(),
            "options": {"num_ctx": 4096, "num_predict": 768, "num_gpu": 0,
                        "temperature": 0.7, "top_p": 0.8, "top_k": 20},
        }
        with httpx.Client(timeout=self.settings.request_timeout, trust_env=False) as client:
            response = client.post(self.settings.ollama_url + "/api/chat", json=payload)
            response.raise_for_status()
        result = response.json()
        if result.get("done_reason") == "length":
            raise ValueError("Evaluator output reached its token limit; this sample was not scored.")
        return response_model.model_validate_json(result["message"]["content"])

    async def agenerate(self, prompt, response_model):
        return await asyncio.to_thread(self.generate, prompt, response_model)
