import random
from enum import Enum
from typing import List, Dict, Optional, Tuple
import copy

class Role(str, Enum):
    WEREWOLF = "Werewolf"
    VILLAGER = "Villager"
    SEER = "Seer"
    WITCH = "Witch"
    HUNTER = "Hunter"
    IDIOT = "Idiot" # "White Wolf" in some translations, but "Idiot"/BaiChime is standard for the board "YuNvLieBai"

class Phase(str, Enum):
    SETUP = "Setup"
    NIGHT_SEER = "Night (Seer)"
    NIGHT_WOLF = "Night (Wolf)"
    NIGHT_WITCH = "Night (Witch)"
    NIGHT_HUNTER = "Night (Hunter)" # Optional check
    DAY_ANNOUNCE = "Day (Announce)"
    DAY_DISCUSSION = "Day (Discussion)"
    DAY_VOTING = "Day (Voting)"
    GAME_OVER = "Game Over"

class Player:
    def __init__(self, seat_id: int, role: Role):
        self.seat_id = seat_id
        self.role = role
        self.is_alive = True
        self.sheriff = False # JingZhang
        self.can_vote = True
        # Private state
        self.known_roles: Dict[int, Role] = {seat_id: role} # Knows self
        if role == Role.WEREWOLF:
            # Wolves know other wolves
            pass

    def __repr__(self):
        return f"<Player {self.seat_id} ({self.role}) Alive:{self.is_alive}>"

    def kill(self):
        self.is_alive = False

class WolfGame:
    def __init__(self):
        self.players: Dict[int, Player] = {}
        self.phase = Phase.SETUP
        self.turn = 0
        self.winner: Optional[str] = None # "Werewolves" or "Villagers"
        self.log = []

        # Action tracking
        self.night_actions = {
            "seer_target": None,
            "wolf_target": None,
            "witch_save": False,
            "witch_poison_target": None,
            "witch_poison_used": False,
            "witch_save_used": False
        }
        self.votes: Dict[int, int] = {} # voter_id -> target_id
        self.died_last_night: List[int] = []

    def log_event(self, event: str, public: bool = True):
        self.log.append({
            "turn": self.turn,
            "phase": self.phase,
            "content": event,
            "public": public
        })

    def init_game(self, user_seat: int = -1, user_role: Optional[Role] = None):
        """Initializes 12 players with standard distribution."""
        roles = [Role.WEREWOLF] * 4 + \
                [Role.VILLAGER] * 4 + \
                [Role.SEER, Role.WITCH, Role.HUNTER, Role.IDIOT]

        # Handle User Role Preference
        if user_role and user_role in roles:
            roles.remove(user_role)
            # We will insert user_role at user_seat later
        else:
            user_role = None # Invalid or None

        random.shuffle(roles)

        # If user_seat is -1, pick random 1-12
        if user_seat == -1:
            user_seat = random.randint(1, 12)

        self.players = {}
        # Fill seats
        role_idx = 0
        for seat in range(1, 13):
            if seat == user_seat and user_role:
                assigned_role = user_role
            elif seat == user_seat and not user_role:
                 # Take next random role
                 assigned_role = roles[role_idx]
                 role_idx += 1
            else:
                 assigned_role = roles[role_idx]
                 role_idx += 1

            player = Player(seat, assigned_role)
            # Wolf vision setup
            if assigned_role == Role.WEREWOLF:
                # Will populate later
                pass
            self.players[seat] = player

        # Share wolf info
        wolves = [p.seat_id for p in self.players.values() if p.role == Role.WEREWOLF]
        for wolf_seat in wolves:
            for other_wolf in wolves:
                self.players[wolf_seat].known_roles[other_wolf] = Role.WEREWOLF

        self.phase = Phase.NIGHT_SEER
        self.turn = 1
        self.log_event("Game Initialized. Night falls.")

        # Reset night actions
        self._reset_night_actions()

    def _reset_night_actions(self):
        self.night_actions = {
            "seer_target": None,
            "wolf_target": None,
            "witch_save": False,
            "witch_poison_target": None,
            # Persistent witch potion states are stored in the Witch player object or separate flags
            # actually for MVP let's store usage in engine state to be safe
        }
        # Note: Potion usage tracking needs to persist across turns
        if not hasattr(self, "witch_potions"):
            self.witch_potions = {"antidote": True, "poison": True}

    def get_alive_players(self) -> List[int]:
        return [p.seat_id for p in self.players.values() if p.is_alive]

    def perform_action(self, actor_id: int, action_type: str, target_id: Optional[int] = None):
        """
        Core state transition method.
        action_type: 'check' (seer), 'kill' (wolf), 'save' (witch), 'poison' (witch), 'pass', 'vote'
        """
        player = self.players.get(actor_id)
        if not player or not player.is_alive:
            # Special case: Witch can save if she died SAME night? (Standard rules usually say yes or no depending on variant)
            # Standard: Witch cannot use potion if she is dead.
            # Exception: Hunter can shoot if dead.
            if player and player.role == Role.HUNTER and action_type == "shoot":
                pass
            else:
                return {"success": False, "error": "Player dead or invalid"}

        # Validate Phase
        if self.phase == Phase.NIGHT_SEER:
            if player.role != Role.SEER: return {"success": False, "error": "Not Seer"}
            if action_type == "check" and target_id:
                target = self.players[target_id]
                is_good = target.role != Role.WEREWOLF
                self.night_actions["seer_target"] = target_id
                self.log_event(f"Seer checked {target_id}", public=False)
                # Next phase
                self.phase = Phase.NIGHT_WOLF
                return {"success": True, "result": "Good" if is_good else "Bad"}

        elif self.phase == Phase.NIGHT_WOLF:
            if player.role != Role.WEREWOLF: return {"success": False, "error": "Not Wolf"}
            if action_type == "kill" and target_id:
                # In a real game, wolves must agree. Here we assume the input is the consensus or the "Master Wolf".
                self.night_actions["wolf_target"] = target_id
                self.log_event(f"Wolves targeted {target_id}", public=False)
                self.phase = Phase.NIGHT_WITCH
                return {"success": True}

        elif self.phase == Phase.NIGHT_WITCH:
            if player.role != Role.WITCH: return {"success": False, "error": "Not Witch"}

            victim = self.night_actions["wolf_target"]

            if action_type == "save":
                if self.witch_potions["antidote"] and victim:
                    if victim == actor_id and self.turn > 1:
                        # Cannot save self after night 1 usually
                        return {"success": False, "error": "Cannot save self"}
                    self.night_actions["witch_save"] = True
                    self.witch_potions["antidote"] = False
                    self.log_event("Witch used antidote", public=False)
                else:
                    return {"success": False, "error": "No antidote or invalid target"}

            elif action_type == "poison":
                if self.witch_potions["poison"] and target_id:
                    self.night_actions["witch_poison_target"] = target_id
                    self.witch_potions["poison"] = False
                    self.log_event(f"Witch poisoned {target_id}", public=False)
                else:
                    return {"success": False, "error": "No poison"}

            elif action_type == "pass":
                pass

            # Witch only gets one "turn" to do both? Or we treat it as done.
            # Simplified: Witch submits actions for both potions at once or sequentially?
            # Let's assume the Witch Step completes the night for now.
            self.phase = Phase.DAY_ANNOUNCE
            self.resolve_night_deaths()
            return {"success": True}

        elif self.phase == Phase.NIGHT_HUNTER:
            if player.role != Role.HUNTER: return {"success": False, "error": "Not Hunter"}
            if action_type == "shoot" and target_id:
                target_p = self.players.get(target_id)
                if target_p and target_p.is_alive:
                    target_p.kill()
                    self.log_event(f"Hunter shot Player {target_id}", public=True)
                    # Check if Hunter shot the Idiot? (Variant: Idiot dies if shot)
                    # Standard: Yes, usually.
                    self.check_game_over()
            # If pass or shoot done, move to day
            self.phase = Phase.DAY_DISCUSSION
            return {"success": True}

        elif self.phase == Phase.DAY_VOTING:
            if action_type == "vote" and target_id:
                self.votes[actor_id] = target_id
                # Check if everyone alive has voted
                alive_count = len(self.get_alive_players())
                if len(self.votes) >= alive_count:
                    self.resolve_votes()
                return {"success": True}

        return {"success": False, "error": "Invalid action for phase"}

    def resolve_night_deaths(self):
        deaths = []
        wolf_target = self.night_actions["wolf_target"]

        # Wolf kill
        if wolf_target and not self.night_actions["witch_save"]:
            deaths.append(wolf_target)

        # Witch poison
        if self.night_actions["witch_poison_target"]:
            deaths.append(self.night_actions["witch_poison_target"])

        # Apply deaths
        current_deaths = []
        for seat in deaths:
            p = self.players[seat]
            if p.is_alive:
                p.kill()
                current_deaths.append(seat)

        self.died_last_night = sorted(list(set(current_deaths)))
        self.log_event(f"Night ended. Deaths: {self.died_last_night}")

        # Check Hunter
        # If Hunter died, they might shoot.
        # For MVP auto-resolve: if Hunter died by poison, cannot shoot. If by wolf, can shoot.
        # But wait, standard rules say: Hunter cannot shoot if poisoned.

        hunter_died = False
        hunter_poisoned = False

        hunter_seat = next((s for s, p in self.players.items() if p.role == Role.HUNTER), None)
        if hunter_seat in self.died_last_night:
            hunter_died = True
            if self.night_actions["witch_poison_target"] == hunter_seat:
                hunter_poisoned = True

        if hunter_died and not hunter_poisoned:
            self.phase = Phase.NIGHT_HUNTER
            self.log_event("Hunter died and can shoot!", public=True)
            return

        self.phase = Phase.DAY_DISCUSSION
        self.check_game_over()
        # If game is over, ensure phase is updated
        if self.winner:
            self.phase = Phase.GAME_OVER

    def resolve_votes(self):
        # Tally votes
        counts = {}
        # Only count votes from players who can_vote
        valid_votes = {voter: target for voter, target in self.votes.items()
                       if self.players[voter].can_vote and self.players[voter].is_alive}

        if not valid_votes:
             self.log_event("No valid votes cast.")
             self._post_vote_cleanup()
             return

        for target in valid_votes.values():
            counts[target] = counts.get(target, 0) + 1

        # Find max
        if not counts:
            self.log_event("No votes cast.")
            self._post_vote_cleanup()
            return

        sorted_votes = sorted(counts.items(), key=lambda x: x[1], reverse=True)
        top_target, top_count = sorted_votes[0]

        # Check tie (simplified: random or no death? Standard: PK. MVP: No death on tie)
        if len(sorted_votes) > 1 and sorted_votes[1][1] == top_count:
            self.log_event("Vote tie. No one executed.")
        else:
            p = self.players[top_target]
            p.kill()
            self.log_event(f"Player {top_target} was voted out.")

            # Check Idiot (BaiChi)
            if p.role == Role.IDIOT:
                p.is_alive = True # Revive
                p.can_vote = False # Lose voting rights
                self.log_event(f"Player {top_target} is the Idiot! They survive but lose voting rights.")

        self._post_vote_cleanup()

    def _post_vote_cleanup(self):
        self.votes = {}
        self.check_game_over()
        # If game is over, ensure phase is updated
        if self.winner:
            self.phase = Phase.GAME_OVER

        if self.phase != Phase.GAME_OVER:
            self.phase = Phase.NIGHT_SEER
            self.turn += 1
            self._reset_night_actions()

    def check_game_over(self):
        wolves = [p for p in self.players.values() if p.role == Role.WEREWOLF and p.is_alive]
        villagers = [p for p in self.players.values() if p.role == Role.VILLAGER and p.is_alive]
        gods = [p for p in self.players.values() if p.role in [Role.SEER, Role.WITCH, Role.HUNTER, Role.IDIOT] and p.is_alive]

        if not wolves:
            self.winner = "Villagers"
            self.phase = Phase.GAME_OVER
        elif not villagers or not gods: # Slaughter rule (TuBian) - usually kill all villagers OR all gods
            self.winner = "Werewolves"
            self.phase = Phase.GAME_OVER
