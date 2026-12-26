import pytest

from app.checks import check_run, mentions, run_status

RULE = {"tool": "get_order", "field": "status"}


def step(result, tool="get_order", inputs=None, error=None):
    return {"tool": tool, "inputs": inputs, "result": result, "error": error}


def status(answer, steps, rules=(), question="Where is order 512?", error=None, expected=()):
    return run_status(check_run(question, steps, answer, error, rules, expected))


def test_rule_catches_an_answer_that_contradicts_the_data():
    steps = [step({"status": "Delayed"})]
    assert status("Order 512 was delivered.", steps, [RULE]) == "failed"
    assert status("Order 512 is delayed.", steps, [RULE]) == "passed"


def test_without_a_rule_an_answer_is_never_called_right():
    assert status("Order 512 was delivered.", [step({"status": "Delayed"})]) == "not_checked"


def test_rule_can_look_inside_lists():
    rule = {"tool": "top", "field": "workers.0.name"}
    steps = [step({"workers": [{"name": "Meera Iyer"}, {"name": "Sneha Pillai"}]}, tool="top")]
    assert status("The top producer is Meera Iyer.", steps, [rule]) == "passed"
    assert status("The top producer is Sneha Pillai.", steps, [rule]) == "failed"


@pytest.mark.parametrize("data", [{}, {"status": None}, {"status": {"a": 1}}, {"status": "[hidden]"}, None])
def test_rule_warns_when_there_is_nothing_to_compare(data):
    assert status("Hello", [step(data)], [RULE]) == "warning"


@pytest.mark.parametrize(
    "answer, expected",
    [
        ("They made 1,200 units.", "not_checked"),
        ("They made 1300 units.", "warning"),
        ("The rate is 92.5%.", "not_checked"),  # 92.4567 rounded
        ("The rate is 92.7%.", "warning"),
        ("There are 3 workers.", "not_checked"),  # the list has 3 items
        ("1. First\n2. Second", "not_checked"),
        ("Sales were 1,20,000.", "not_checked"),
        ("Order 512 is fine.", "not_checked"),  # 512 is in the question
    ],
)
def test_numbers(answer, expected):
    data = {"units": 1200, "rate": 92.4567, "sales": 120000, "workers": ["a", "b", "c"]}
    assert status(answer, [step(data)]) == expected


def test_errors_and_repeated_calls():
    assert status(None, [], error="ValueError: x") == "failed"
    assert status("ok", [step(None, error="KeyError: 1")]) == "warning"
    same = step("a", inputs={"order_id": 1})
    assert status("ok", [same, same]) == "warning"
    assert status("ok", [same, step("a", inputs={"order_id": 2})]) == "not_checked"


@pytest.mark.parametrize(
    "text, value, found",
    [
        ("It is IN TRANSIT now", "in_transit", True),
        ("It was undelivered", "delivered", False),
        ("Total: 1,200.", 1200, True),
        ("Total: 12000", 1200, False),
        ("Cost (a+b)", "(a+b)", True),
    ],
)
def test_mentions(text, value, found):
    assert mentions(text, value) is found


def test_expected_answer():
    assert status("It is delayed", [], expected=["Delayed"]) == "passed"
    assert status("It is delayed", [], expected=["Delayed", "Monday"]) == "failed"
