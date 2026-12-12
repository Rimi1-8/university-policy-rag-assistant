"""Regression coverage for complete fees, exemptions, scope, and table integrity."""
import copy
import json
from pathlib import Path
import pytest
from langchain_core.runnables import RunnableLambda
from policy_assistant.config import Settings
from policy_assistant.fee_tables import extract_fee_schedules, fee_documents
from policy_assistant.fees import answer_complete_fees
from policy_assistant.pipeline import PolicyPipeline

FIXTURE = Path(__file__).parent / "fixtures/fee_table_ocr.json"

@pytest.fixture
def schedules():
    return extract_fee_schedules(json.loads(FIXTURE.read_text(encoding="utf-8")))

class FeeStore:
    def __init__(self, records):
        self.documents = fee_documents(records, "fees.pdf", "fixture-hash", 3, "3")
    def get(self, **kwargs):
        return {"metadatas": [document.metadata for document in self.documents]}
    def similarity_search_with_score(self, *args, **kwargs):
        raise AssertionError("Complete fee arithmetic must use the verified schedule, not a tuition-only hit.")

def test_geometry_recovers_semesters_and_admission_batch(schedules):
    assert [record["semester"] for record in schedules] == [1, 2, 3, 4]
    third = schedules[2]
    assert third["academic_year"] == "2026-27"
    assert third["admission_batch"] == "2025-26"
    assert third["day_total"] == "58190"
    assert third["tuition"] == "35000"
    assert {room["kind"] for room in third["accommodation"]} == {"shared", "single"}

@pytest.mark.parametrize("room,total", [("shared", "32,450"), ("single", "34,220")])
def test_st_hosteller_gets_all_charges_and_correct_total(schedules, room, total):
    result = answer_complete_fees(FeeStore(schedules),
        f"Complete regular M.Tech 3rd semester fees, ST category, hosteller, {room} room")
    assert result.status == "answered"
    assert total in result.answer
    assert "23,190" in result.answer
    assert "4,230" in result.answer and "4,630" in result.answer
    assert "₹0" in result.answer
    assert result.sources[0].pages == [3]

def test_unknown_room_lists_both_verified_options(schedules):
    result = answer_complete_fees(FeeStore(schedules),
        "Complete fees for regular mtech third semester, hosteller, ST category")
    assert result.status == "answered"
    assert "32,450" in result.answer and "34,220" in result.answer

def test_general_category_does_not_receive_st_waiver(schedules):
    result = answer_complete_fees(FeeStore(schedules),
        "Complete regular MTech semester 3 general category hosteller shared room fees")
    assert result.status == "answered"
    assert "67,450" in result.answer
    assert "32,450" not in result.answer

def test_st_day_scholar_does_not_pay_hostel_rent(schedules):
    result = answer_complete_fees(FeeStore(schedules),
        "Complete regular MTech semester 3 ST day scholar fees")
    assert result.status == "answered"
    assert "23,190" in result.answer
    assert "| Hostel rent" not in result.answer

def test_excluded_admission_scheme_does_not_receive_waiver(schedules):
    result = answer_complete_fees(FeeStore(schedules),
        "Complete regular MTech semester 3 ST hosteller QIP fees")
    assert result.status == "insufficient_evidence"
    assert "excludes" in result.answer
    assert "32,450" not in result.answer

def test_ambiguous_query_asks_for_scope_and_accepts_followup(schedules):
    first = answer_complete_fees(FeeStore(schedules), "complete3rd semester fees")
    assert first.status == "needs_clarification"
    assert first.query_context["semester"] == 3
    final = answer_complete_fees(FeeStore(schedules),
        "mtech, hosteller and i belong to st category", first.query_context)
    assert final.status == "answered"
    assert "32,450" in final.answer and "34,220" in final.answer

def test_different_funding_schedules_require_clarification(schedules):
    alternative = copy.deepcopy(schedules[2])
    alternative["funding"] = "self-financed"
    store = FeeStore(schedules + [alternative])
    first = answer_complete_fees(store, "Complete MTech 3rd semester ST hosteller fees")
    assert first.status == "needs_clarification" and "self-financed" in first.answer
    final = answer_complete_fees(store, "regular programme", first.query_context)
    assert final.status == "answered" and "32,450" in final.answer

def test_wrong_academic_year_does_not_use_another_year(schedules):
    result = answer_complete_fees(FeeStore(schedules),
        "Complete regular MTech semester 3 ST hosteller fees academic year 2025-26")
    assert result.status == "insufficient_evidence"

def test_missing_tuition_exemption_cannot_be_assumed(schedules):
    records = copy.deepcopy(schedules)
    for record in records:
        record["waiver_categories"] = []
    result = answer_complete_fees(FeeStore(records),
        "Complete regular MTech semester 3 ST hosteller fees")
    assert result.status == "insufficient_evidence"

def test_corrupted_printed_day_total_rejects_semester():
    regions = json.loads(FIXTURE.read_text(encoding="utf-8"))
    for region in regions:
        if region[1] == "58190":
            region[1] = "58191"
    records = extract_fee_schedules(regions)
    assert 3 not in {record["semester"] for record in records}

def test_inconsistent_column_anchors_are_not_guessed():
    regions = json.loads(FIXTURE.read_text(encoding="utf-8"))
    for region in regions:
        if region[1] == "IV":
            region[1] = "V"
    assert extract_fee_schedules(regions) == []

def test_complete_fee_does_not_call_the_llm(schedules):
    def fail(_):
        raise AssertionError("LLM arithmetic should not run")
    chain = PolicyPipeline(FeeStore(schedules), RunnableLambda(fail), None, Settings())
    result = chain.invoke("Complete regular MTech semester 3 ST hosteller shared room fees")
    assert result.status == "answered" and "32,450" in result.answer

def test_unverified_corpus_cannot_return_tuition_as_complete_fee():
    result = answer_complete_fees(FeeStore([]), "Complete MTech semester 3 ST hosteller fees")
    assert result.status == "insufficient_evidence"
    assert "tuition amount alone" in result.answer

def test_total_including_unlisted_mess_is_not_invented(schedules):
    result = answer_complete_fees(FeeStore(schedules),
        "Complete regular MTech semester 3 ST hosteller fees including mess")
    assert result.status == "insufficient_evidence"
    assert "mess" in result.answer.lower()
    assert "32,450" not in result.answer

def test_room_reply_implies_hostel_and_regular_clears_excluded_scheme(schedules):
    first = answer_complete_fees(FeeStore(schedules),
        "Complete regular MTech semester 3 ST hosteller QIP fees")
    final = answer_complete_fees(FeeStore(schedules), "regular shared room", first.query_context)
    assert final.status == "answered" and "32,450" in final.answer

def test_separate_tuition_question_uses_normal_retrieval(schedules):
    assert answer_complete_fees(FeeStore(schedules),
        "What is the MTech semester 3 tuition fee?") is None

def test_explicit_service_scope_cannot_be_bypassed_by_fee_route(schedules):
    result = answer_complete_fees(FeeStore(schedules),
        "Complete regular MTech semester 3 ST hosteller fees",
        academic_year="2025-26")
    assert result.status == "insufficient_evidence"
    result = answer_complete_fees(FeeStore(schedules),
        "Complete regular MTech semester 3 ST hosteller fees",
        programme="MBA")
    assert result.status == "insufficient_evidence"
