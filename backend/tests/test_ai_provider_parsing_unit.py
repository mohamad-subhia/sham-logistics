from app.ai.providers.parsing import parse_ai_result


def test_parse_ai_result_handles_markdown_json_block():
    text = """```json
    {
      "risk_score": 0.62,
      "delay_probability": 0.58,
      "anomaly_score": 0.11,
      "confidence_score": 0.88,
      "explanation": "Weather and traffic elevated risk.",
      "factors": [{"name":"weather","impact":0.7}]
    }
    ```"""
    result = parse_ai_result(provider="openai", model="m", text=text)
    assert result.risk_score == 0.62
    assert result.delay_probability == 0.58
    assert result.confidence_score == 0.88
    assert result.factors[0]["name"] == "weather"
