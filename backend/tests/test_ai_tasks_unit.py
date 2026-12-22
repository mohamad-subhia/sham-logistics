from unittest.mock import MagicMock

from app.tasks.ai_tasks import refresh_active_shipments_ai_signals


def _run_bound_task(task):
    if hasattr(task, "apply"):
        return task.run()
    return task(MagicMock())


def test_ai_refresh_task_respects_disable_flag(monkeypatch):
    monkeypatch.setattr("app.tasks.ai_tasks.settings.AI_SIGNALS_REFRESH_ENABLED", False)
    result = _run_bound_task(refresh_active_shipments_ai_signals)
    assert result["status"] == "disabled"
    assert result["processed"] == 0
    assert result["updated"] == 0
