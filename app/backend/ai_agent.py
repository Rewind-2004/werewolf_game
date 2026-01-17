from typing import List, Dict, Any
from app.backend.game_engine import Player, Role, Phase
from app.backend.llm_service import LLMService
from app.backend.prompts import build_prompt

class AIPlayer:
    def __init__(self, player: Player, llm: LLMService):
        self.player = player
        self.llm = llm
        self.memory = [] # List of strings or event objects

    def update_memory(self, event: str):
        self.memory.append(event)

    def get_history_text(self) -> str:
        return "\n".join(self.memory[-10:]) # Keep context window manageable

    def decide(self, phase: Phase, alive_players: List[int]) -> Dict[str, Any]:
        """
        Calls LLM to generate thought, speech, and action.
        """
        # Determine available actions based on role and phase
        # This is for the PROMPT context, not strict validation (Engine does that)
        available_actions = []
        if phase == Phase.DAY_VOTING:
            available_actions = ["vote"]
        elif phase == Phase.NIGHT_WOLF and self.player.role == Role.WEREWOLF:
            available_actions = ["kill"]
        elif phase == Phase.NIGHT_SEER and self.player.role == Role.SEER:
            available_actions = ["check"]
        elif phase == Phase.NIGHT_WITCH and self.player.role == Role.WITCH:
            available_actions = ["save", "poison", "pass"]

        prompt = build_prompt(
            seat_id=self.player.seat_id,
            role=self.player.role.value,
            phase=phase.value,
            history=self.get_history_text(),
            available_actions=available_actions
        )

        response = self.llm.generate_json(prompt)

        # Fallback if LLM fails or mocks
        if "error" in response:
            return self._fallback_decision(phase, alive_players)

        return response

    def _fallback_decision(self, phase: Phase, alive_players: List[int]):
        """Simple rule-based fallback if LLM is down/errors."""
        import random
        candidates = [p for p in alive_players if p != self.player.seat_id]
        if not candidates: candidates = [self.player.seat_id] # Should not happen unless game over

        target = random.choice(candidates)

        action_type = "pass"
        if phase == Phase.DAY_VOTING:
            action_type = "vote"
        elif phase == Phase.NIGHT_WOLF and self.player.role == Role.WEREWOLF:
            action_type = "kill"
        elif phase == Phase.NIGHT_SEER and self.player.role == Role.SEER:
            action_type = "check"

        return {
            "thought": "I am defaulting to random choice because my brain is fuzzy.",
            "speech": "I am not sure...",
            "action": {"type": action_type, "target": target}
        }
