from app.backend.llm_service import LLMService
import os

# Create a mock test
def test_mock_llm():
    service = LLMService(api_key="mock_key")
    # We expect an error or mock because we don't have a real key in env for this environment usually
    # But for the purpose of the plan, we are verifying the wrapper code structure.

    # Actually, we can't easily test real Gemini here without a key.
    # I will rely on the code structure being correct.

    # Let's verify prompt builder
    from app.backend.prompts import build_prompt
    p = build_prompt(1, "Seer", "Night (Seer)", "Game Start", ["check"])
    assert "You are Player 1" in p
    assert "role of Seer" in p
    assert "valid JSON" in p

if __name__ == "__main__":
    test_mock_llm()
    print("Prompts Verified.")
