import unittest
from app.backend.game_engine import WolfGame, Role, Phase

class TestHunterAndFixes(unittest.TestCase):
    def setUp(self):
        self.game = WolfGame()
        self.game.init_game()

    def test_hunter_shoot_logic(self):
        # Identify Hunter and Wolf
        hunter = next(p for p in self.game.players.values() if p.role == Role.HUNTER)
        wolf = next(p for p in self.game.players.values() if p.role == Role.WEREWOLF)

        # Manually kill Hunter via Wolf Action
        self.game.phase = Phase.NIGHT_WOLF
        self.game.perform_action(wolf.seat_id, "kill", hunter.seat_id)

        # Skip Witch
        self.game.phase = Phase.NIGHT_WITCH
        self.game.perform_action(next(p for p in self.game.players.values() if p.role == Role.WITCH).seat_id, "pass")

        # Now Engine resolves deaths.
        # Check if Hunter is dead
        self.assertFalse(self.game.players[hunter.seat_id].is_alive)
        self.assertIn(hunter.seat_id, self.game.died_last_night)

        # Check if we can implement a "Shoot" mechanic?
        # Now code transitions to NIGHT_HUNTER
        self.assertEqual(self.game.phase, Phase.NIGHT_HUNTER)

    def test_idiot_expose_logic(self):
        # Mock Idiot being voted out
        idiot = next(p for p in self.game.players.values() if p.role == Role.IDIOT)
        self.game.phase = Phase.DAY_VOTING

        # Force votes against Idiot
        for p in self.game.players.values():
            if p.is_alive:
                self.game.votes[p.seat_id] = idiot.seat_id

        self.game.resolve_votes()

        # Idiot should be alive but exposed (needs implementation of exposed check if strictly required,
        # but here we check is_alive is True per MVP logic implemented previously)
        self.assertTrue(self.game.players[idiot.seat_id].is_alive)
        # Log should mention "Idiot! They survive"
        last_log = self.game.log[-1]["content"]
        self.assertIn("is the Idiot", last_log)

if __name__ == '__main__':
    unittest.main()
