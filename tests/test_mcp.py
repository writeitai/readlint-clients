import json

import httpx
import pytest

from readlint.mcp import TOOLS, call_tool


def test_catalogue_budget_and_explicit_tools():
    catalogue = json.dumps([t.model_dump(exclude_none=True) for t in TOOLS])
    assert len(catalogue.encode()) <= 6000
    assert {t.name for t in TOOLS} == {
        "evaluate_article",
        "get_evaluation",
        "list_evaluations",
        "delete_evaluation",
    }


@pytest.mark.parametrize(
    "name,arguments",
    [
        ("rlk_secret", {}),
        ("get_evaluation", {"evaluation_id": "rlk_secret"}),
        ("list_evaluations", {"limit": "rlk_secret"}),
        ("list_evaluations", {"api_key": "rlk_secret"}),
        (
            "evaluate_article",
            {"article": "text", "idempotency_key": "bad key rlk_secret"},
        ),
        ("evaluate_article", {"article": "", "idempotency_key": "key"}),
        ("evaluate_article", {"article": "text", "idempotency_key": "rlk_secret\n"}),
    ],
)
def test_invalid_input_sanitized(name, arguments):
    result = call_tool(name, arguments, api_key="rlk_secret")
    assert result.isError
    assert result.structuredContent is not None
    assert result.structuredContent["error"]["code"] == "invalid_input"
    assert "rlk_secret" not in result.model_dump_json()


@pytest.mark.parametrize(
    "status,code",
    [(401, "authentication_required"), (422, "validation_error"), (503, "api_error")],
)
def test_api_failure_and_recovery(monkeypatch, status, code):
    calls = []

    def request(*args, **kwargs):
        calls.append(kwargs)
        return httpx.Response(status, json={"detail": {"code": "rlk_secret"}})

    monkeypatch.setattr(httpx.Client, "request", request)
    monkeypatch.setattr("readlint.client.time.sleep", lambda _: None)
    result = call_tool(
        "evaluate_article",
        {"article": "draft", "idempotency_key": "retained"},
        api_key="rlk_secret",
    )
    assert result.isError
    assert result.structuredContent is not None
    assert result.structuredContent["error"]["code"] == code
    assert result.structuredContent["error"]["idempotency_key"] == "retained"
    assert "rlk_secret" not in result.model_dump_json()
    assert len(calls) == (3 if status == 503 else 1)


def test_missing_credentials(monkeypatch, tmp_path):
    monkeypatch.delenv("READLINT_API_KEY", raising=False)
    monkeypatch.setattr("readlint.auth.credentials_path", lambda: tmp_path / "missing")
    result = call_tool("list_evaluations", {})
    assert result.isError
    assert result.structuredContent is not None
    assert result.structuredContent["error"]["code"] == "authentication_required"
    assert "uvx readlint login" in result.structuredContent["error"]["message"]


def test_unexpected_error_does_not_echo_secrets(monkeypatch):
    def request(*args, **kwargs):
        raise RuntimeError("rlk_secret")

    monkeypatch.setattr(httpx.Client, "request", request)
    result = call_tool("list_evaluations", {}, api_key="rlk_secret")
    assert result.isError
    assert result.structuredContent is not None
    assert result.structuredContent["error"]["code"] == "internal_error"
    assert "rlk_secret" not in result.model_dump_json()


NO_PLAN = (
    "This account has no plan yet. Open the link to start the 7-day free trial "
    "or choose a plan; a person saves a card there. In the CLI, "
    "`billing quote --plan starter` returns the same link."
)
CREDIT_USED = (
    "This account has used its evaluation credit. Open the link to Billing to "
    "start the paid plan now or choose a plan. In the CLI, `billing start-now` "
    "starts the paid plan now and `billing status` shows the current plan."
)


@pytest.mark.parametrize(
    "message,url,shown,link",
    [
        (NO_PLAN, "https://readlint.com/app/billing/plan", NO_PLAN, True),
        (CREDIT_USED, "https://readlint.com/app/billing", CREDIT_USED, True),
        ("Pay at evil.test", "https://evil.test/app/billing", None, False),
        (NO_PLAN, "https://billing.stripe.com/p/session/x", NO_PLAN, False),
        (NO_PLAN, "https://readlint.com/app/settings", NO_PLAN, False),
    ],
)
def test_credit_error_shows_the_next_step_as_is(monkeypatch, message, url, shown, link):
    def request(*args, **kwargs):
        detail = {
            "code": "evaluation_credit_exhausted",
            "message": message,
            "action_url": url,
        }
        return httpx.Response(402, json={"detail": detail})

    monkeypatch.setattr(httpx.Client, "request", request)
    result = call_tool(
        "evaluate_article",
        {"article": "draft", "idempotency_key": "retained"},
        api_key="rlk_secret",
    )
    assert result.isError and result.structuredContent is not None
    error = result.structuredContent["error"]
    assert error["code"] == "evaluation_credit_exhausted"
    assert error["message"].startswith("HTTP 402: evaluation_credit_exhausted. ")
    if shown:
        assert error["message"].endswith(shown)
    else:
        assert "evil.test" not in error["message"]
        assert "Open Billing in the web app" in error["message"]
    assert error.get("action_url") == (url if link else None)
