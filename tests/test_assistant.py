from peoplecore.assistant import CORPUS, ask, filter_authorized


def test_authorization_filter_runs_on_the_corpus():
    employee_sources = {c.source_id for c in filter_authorized(CORPUS, "Employee")}
    hr_sources = {c.source_id for c in filter_authorized(CORPUS, "HR officer")}
    assert "payroll-rules" not in employee_sources
    assert "payroll-rules" in hr_sources


def test_answers_are_grounded_with_sources():
    answer = ask("How is leave approval decided?", "Employee")
    assert answer.grounded and answer.safe_mode
    assert answer.sources == ("Leave policy · v3.2",)


def test_restricted_topic_is_not_answered_from_unauthorized_chunks():
    answer = ask("How is the snapshot reproduced with the rule version?", "Employee")
    assert not answer.grounded
    assert answer.sources == ()
    assert "snapshot" not in answer.text.lower()


def test_same_question_is_answered_for_payroll_roles():
    answer = ask("How is the snapshot reproduced with the rule version?", "Payroll specialist")
    assert answer.grounded and answer.sources == ("Payroll run rules · v1.4",)


def test_empty_or_stopword_only_query_is_ungrounded():
    assert not ask("", "HR officer").grounded
    assert not ask("how is the", "HR officer").grounded
