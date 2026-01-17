from fastapi import FastAPI, HTTPException, Body
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel
from typing import List, Optional, Dict
import asyncio

from app.backend.game_engine import WolfGame, Role, Phase
from app.backend.llm_service import LLMService
from app.backend.ai_agent import AIPlayer

app = FastAPI()
app.mount("/static", StaticFiles(directory="app/frontend/static"), name="static")

# Global Game State
game = WolfGame()
ai_agents: Dict[int, AIPlayer] = {}
llm_service = LLMService() # Will use env var

class InitGameRequest(BaseModel):
    user_seat: int = -1 # -1 for random
    user_role: Optional[str] = None # Optional role request

class ActionRequest(BaseModel):
    action_type: str
    target: Optional[int] = None

@app.get("/", response_class=HTMLResponse)
async def read_root():
    with open("app/frontend/index.html", "r") as f:
        return f.read()

@app.post("/api/new_game")
async def new_game(req: InitGameRequest):
    global game, ai_agents
    game = WolfGame()

    # Map string role to Enum if provided
    role_enum = None
    if req.user_role:
        try:
            role_enum = Role(req.user_role)
        except ValueError:
            pass

    game.init_game(req.user_seat, role_enum)

    # Initialize AI Agents for all players except User (let's say User is always Seat 1 for MVP simplicity unless random)
    # Actually, we need to know which seat is the user.
    # Logic: Pick a random seat for user if -1.
    user_seat = req.user_seat
    if user_seat == -1:
        # Just pick seat 1 for user for now, simpler frontend
        user_seat = 1

    ai_agents = {}
    for pid, player in game.players.items():
        if pid != user_seat:
            ai_agents[pid] = AIPlayer(player, llm_service)
            ai_agents[pid].update_memory(f"Game Start. You are {player.role.value} in seat {pid}.")

    return {"status": "started", "user_seat": user_seat, "user_role": game.players[user_seat].role.value}

@app.get("/api/state")
async def get_state():
    """Returns public state for the frontend."""
    # Filter log for public consumption
    public_log = [entry for entry in game.log if entry.get("public", True)]

    return {
        "turn": game.turn,
        "phase": game.phase.value,
        "players": [
            {
                "id": p.seat_id,
                "is_alive": p.is_alive,
                "is_sheriff": p.sheriff,
                # Hide role unless dead or game over (MVP: hide always unless exposed)
                "status": "alive" if p.is_alive else "dead"
            }
            for p in game.players.values()
        ],
        "log": public_log[-5:] # Last 5 public events
    }

@app.get("/api/debug_state")
async def get_debug_state():
    """Returns full state including roles and AI thoughts."""
    return {
        "players": [
            {
                "id": p.seat_id,
                "role": p.role.value,
                "is_alive": p.is_alive,
                "memory": ai_agents[p.seat_id].get_history_text() if p.seat_id in ai_agents else "USER"
            }
            for p in game.players.values()
        ]
    }

@app.post("/api/user_action")
async def user_action(req: ActionRequest):
    # Determine user seat (MVP: Assume seat 1 is user)
    user_seat = 1
    res = game.perform_action(user_seat, req.action_type, req.target)
    return res

@app.post("/api/step")
async def step_game():
    """
    Advances the game.
    If it's an AI's turn to act (e.g. Night Wolf), this triggers the AI agent.
    If it's Day Discussion, this triggers one round of AI speeches (simplified).
    """
    if game.phase == Phase.GAME_OVER:
        return {"status": "Game Over", "winner": game.winner}

    # Logic to identify whose turn it is
    # Night Phases: Seer -> Wolf -> Witch -> Hunter
    # Day Phases: Announce -> Discussion -> Vote

    # 1. Handle Night Actions (AI)
    if "Night" in game.phase.value:
        # Find active role for this phase
        active_role = None
        if game.phase == Phase.NIGHT_SEER: active_role = Role.SEER
        elif game.phase == Phase.NIGHT_WOLF: active_role = Role.WEREWOLF
        elif game.phase == Phase.NIGHT_WITCH: active_role = Role.WITCH

        # Check if it's AI's turn
        actors = [p for p in game.players.values() if p.role == active_role and p.is_alive]

        # If no actors (e.g. Seer dead), engine usually handles transition?
        # My engine `perform_action` doesn't auto-skip if actor is dead, so we must check.
        if not actors:
            # Force skip by asking engine to skip or moving phase manually
            # We add a skip_phase method or just hard transition
            if game.phase == Phase.NIGHT_SEER:
                game.phase = Phase.NIGHT_WOLF
                return {"status": "Skipped Seer (Dead)", "phase": game.phase.value}
            elif game.phase == Phase.NIGHT_WOLF:
                # Should not happen unless all wolves dead -> Game Over
                game.phase = Phase.NIGHT_WITCH
                return {"status": "Skipped Wolf (All Dead)", "phase": game.phase.value}
            elif game.phase == Phase.NIGHT_WITCH:
                game.phase = Phase.DAY_ANNOUNCE
                game.resolve_night_deaths()
                return {"status": "Skipped Witch (Dead)", "phase": game.phase.value}

        results = []
        # Fix Wolf Multi-Action: If multiple wolves, only one needs to act effectively or we aggregate.
        # MVP Simplification: If Wolves, only the first living wolf in list acts for the team.
        active_actors = actors if active_role != Role.WEREWOLF else [actors[0]]

        for actor in active_actors:
            if actor.seat_id in ai_agents:
                agent = ai_agents[actor.seat_id]

                # Pre-Action Context Injection
                if active_role == Role.WITCH:
                    victim = game.night_actions.get("wolf_target")
                    if victim:
                         agent.update_memory(f"System: Player {victim} died tonight. You have antidote={game.witch_potions['antidote']}.")

                # AI turn
                decision = agent.decide(game.phase, game.get_alive_players())
                act = decision.get("action", {})
                res = game.perform_action(actor.seat_id, act.get("type", "pass"), act.get("target"))

                # Log thought
                agent.update_memory(f"Thinking: {decision.get('thought')}")

                # Post-Action Feedback Loop
                if active_role == Role.SEER and res.get("success"):
                     check_res = res.get("result", "Unknown")
                     target_id = act.get("target")
                     agent.update_memory(f"System: Result of checking Player {target_id} is {check_res}.")

                if active_role != Role.WEREWOLF:
                     pass
                results.append(res)
            else:
                # User turn. Stop here and wait for /user_action

                # Inject info for User if Witch/Seer
                # MVP: This is hard because frontend needs to poll "Am I allowed to see victim?"
                # For now, we assume user relies on UI buttons or their own memory/log.
                # Ideally, we send "context_hint" in the API response.
                return {"status": "Waiting for User", "phase": game.phase.value}

        return {"status": "Stepped", "phase": game.phase.value, "results": results}

    # 2. Handle Day Discussion
    if game.phase == Phase.DAY_DISCUSSION:
        # Generate speeches for all AI alive
        # MVP: Just one round of speech then move to Vote
        for pid, agent in ai_agents.items():
            if game.players[pid].is_alive:
                decision = agent.decide(game.phase, game.get_alive_players())
                game.log_event(f"Player {pid} says: {decision.get('speech')}")

        game.phase = Phase.DAY_VOTING
        return {"status": "Discussion Ended", "phase": game.phase.value}

    # 3. Handle Voting
    if game.phase == Phase.DAY_VOTING:
        # AI votes
        for pid, agent in ai_agents.items():
             if game.players[pid].is_alive:
                decision = agent.decide(game.phase, game.get_alive_players())
                act = decision.get("action", {})
                game.perform_action(pid, "vote", act.get("target"))

        # If user is alive, wait for user vote.
        # Engine resolves votes only when ALL alive players voted.
        user_alive = game.players[1].is_alive
        if user_alive and 1 not in game.votes:
             return {"status": "Waiting for User Vote"}

        # If user is dead or voted, engine might have auto-resolved?
        # My engine resolve_votes checks count.
        # If user dead, he doesn't vote, so count should match.

        # Try to trigger resolution if not done
        # We need to manually call a check or ensure engine did it.
        # Engine does it inside perform_action("vote").

        return {"status": "Voting Processed", "phase": game.phase.value}

    return {"status": "Idle", "phase": game.phase.value}
