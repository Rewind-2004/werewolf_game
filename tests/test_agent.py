from app.backend.ai_agent import AIPlayer
from app.backend.game_engine import Player, Role, Phase
from app.backend.llm_service import LLMService

def test_ai_agent():
    # Mock LLM
    llm = LLMService(api_key="mock")
    player = Player(1, Role.WEREWOLF)
    agent = AIPlayer(player, llm)

    agent.update_memory("Game started.")
    agent.update_memory("It is night.")

    # Test decision making (will use fallback because mock key)
    decision = agent.decide(Phase.NIGHT_WOLF, [1, 2, 3])

    print("Decision:", decision)
    assert "thought" in decision
    assert "speech" in decision
    assert "action" in decision
    assert decision["action"]["type"] == "kill"

if __name__ == "__main__":
    test_ai_agent()
