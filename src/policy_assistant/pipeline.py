"""LCEL retrieval -> augmentation -> generation, retaining source documents."""
import json
import re
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.runnables import RunnableBranch, RunnableLambda, RunnablePassthrough
from .prompts import create_prompt
from .fees import answer_complete_fees
from .retrieval import retrieve
from .schemas import Answer, AssistantError, Citation, ModelAnswer

INSUFFICIENT = "I could not find sufficient information in the uploaded documents to answer that question."

class PolicyPipeline:
    def __init__(self, store, llm, tokenizer, settings):
        self.store, self.tokenizer, self.settings = store, tokenizer, settings
        self.parser = PydanticOutputParser(pydantic_object=ModelAnswer)
        self.prompt = create_prompt(self.parser.get_format_instructions())
        generation = self.prompt | llm | RunnableLambda(self._check_completion) | self.parser
        self.chain = (
            RunnablePassthrough.assign(documents=RunnableLambda(self._retrieve))
            | RunnableLambda(self._augment)
            | RunnableBranch(
                (lambda request: not request["documents"], RunnableLambda(self._empty)),
                RunnablePassthrough.assign(prediction=generation) | RunnableLambda(self._finalize),
            )
        )

    def _check_completion(self, message):
        if getattr(message, "response_metadata", {}).get("done_reason") == "length":
            raise AssistantError("The answer reached its length limit. Try a narrower question.")
        return message

    def _retrieve(self, request):
        return retrieve(self.store, request["question"], self.settings,
                        request.get("programme"), request.get("academic_year"))

    def _format(self, documents):
        return "\n\n".join(
            f"[S{index}] {document.metadata['filename']} | "
            f"PDF pages {document.metadata['page_start']}-{document.metadata['page_end']}\n"
            f"{document.page_content}"
            for index, document in enumerate(documents, 1)
        )

    def _token_count(self, prompt):
        roles = {"system": "system", "human": "user", "ai": "assistant"}
        messages = [{"role": roles[message.type], "content": message.content}
                    for message in prompt.to_messages()]
        return len(self.tokenizer.apply_chat_template(
            messages, tokenize=True, add_generation_prompt=True, enable_thinking=False
        ))

    def _augment(self, request):
        from langchain_core.documents import Document
        documents, parents = [], set()
        for document in request["documents"]:
            parent_id = document.metadata.get("parent_id")
            if parent_id and parent_id in parents:
                continue
            if parent_id:
                parents.add(parent_id)
            context = document.metadata.get("parent_context")
            documents.append(Document(page_content=context, metadata=document.metadata, id=document.id)
                             if context else document)
        budget = self.settings.context_tokens - self.settings.output_tokens - 96
        while documents:
            context = self._format(documents)
            prompt = self.prompt.invoke({"question": request["question"], "context": context})
            if self._token_count(prompt) <= budget:
                return {**request, "documents": documents, "context": context}
            documents.pop()  # Keep complete passages instead of cutting a rule in half.
        return {**request, "documents": [], "context": ""}

    def _empty(self, request):
        return Answer(
            status="insufficient_evidence", answer=INSUFFICIENT,
            retrieved_contexts=[d.page_content for d in request["documents"]],
            retrieved_ids=[d.metadata["chunk_id"] for d in request["documents"]],
        )

    def _finalize(self, request):
        prediction, documents = request["prediction"], request["documents"]
        if prediction.status == "insufficient_evidence":
            return self._empty(request)
        allowed = {f"S{index}": document for index, document in enumerate(documents, 1)}
        references = list(dict.fromkeys(value.strip().strip("[]") for value in prediction.citations))
        inline = set(re.findall(r"\[(S\d+)\]", prediction.answer))
        if not references or not inline.issubset(references) or not set(references).issubset(allowed):
            raise AssistantError("The model could not produce verifiable citations. Try a more specific question.")
        # Small models may return correct source IDs but omit inline formatting.
        # Resolve only IDs already validated against the actual retrieved documents.
        answer_text = prediction.answer.strip()
        missing = [source_id for source_id in references if source_id not in inline]
        if missing:
            answer_text += " " + " ".join(f"[{source_id}]" for source_id in missing)
        sources = []
        for source_id in references:
            document = allowed[source_id]
            metadata = document.metadata
            sources.append(Citation(
                source_id=source_id, filename=metadata["filename"], section=metadata["section"],
                pages=json.loads(metadata["pages"]), page_labels=json.loads(metadata["page_labels"]),
                excerpt=document.page_content,
            ))
        return Answer(
            status="answered", answer=answer_text, sources=sources,
            retrieved_contexts=[d.page_content for d in documents],
            retrieved_ids=[d.metadata["chunk_id"] for d in documents],
        )

    def invoke(self, question, programme=None, academic_year=None, query_context=None):
        if not question.strip() or len(question) > 1200:
            raise AssistantError("Enter a question between 1 and 1,200 characters.")
        fee_result = answer_complete_fees(self.store, question, query_context, programme, academic_year)
        if fee_result is not None:
            return fee_result
        return self.chain.invoke({
            "question": question.strip(), "programme": programme, "academic_year": academic_year,
        })
