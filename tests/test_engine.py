import unittest
from app.backend.game_engine import WolfGame, Role, Phase

class TestGameEngine(unittest.TestCase):
    def setUp(self):
        self.game = WolfGame()
        self.game.init_game()

    def test_initialization(self):
        self.assertEqual(len(self.game.players), 12)
        roles = [p.role for p in self.game.players.values()]
        self.assertEqual(roles.count(Role.WEREWOLF), 4)
        self.assertEqual(roles.count(Role.VILLAGER), 4)
        self.assertEqual(roles.count(Role.SEER), 1)
        self.assertEqual(self.game.phase, Phase.NIGHT_SEER)

    def test_seer_check(self):
        seer = next(p for p in self.game.players.values() if p.role == Role.SEER)
        target = next(p for p in self.game.players.values() if p.role == Role.WEREWOLF)

        res = self.game.perform_action(seer.seat_id, "check", target.seat_id)
        self.assertTrue(res["success"])
        self.assertEqual(res["result"], "Bad") # Werewolf is Bad
        self.assertEqual(self.game.phase, Phase.NIGHT_WOLF)

    def test_wolf_kill(self):
        self.game.phase = Phase.NIGHT_WOLF # Force phase
        wolves = [p for p in self.game.players.values() if p.role == Role.WEREWOLF]
        lead_wolf = wolves[0]
        target = next(p for p in self.game.players.values() if p.role == Role.VILLAGER)

        res = self.game.perform_action(lead_wolf.seat_id, "kill", target.seat_id)
        self.assertTrue(res["success"])
        self.assertEqual(self.game.phase, Phase.NIGHT_WITCH)
        self.assertEqual(self.game.night_actions["wolf_target"], target.seat_id)

    def test_witch_save(self):
        # Setup: Wolf kills someone
        self.game.phase = Phase.NIGHT_WOLF
        wolf = next(p for p in self.game.players.values() if p.role == Role.WEREWOLF)
        target = next(p for p in self.game.players.values() if p.role == Role.VILLAGER)
        self.game.perform_action(wolf.seat_id, "kill", target.seat_id)

        # Witch saves
        witch = next(p for p in self.game.players.values() if p.role == Role.WITCH)
        res = self.game.perform_action(witch.seat_id, "save")
        self.assertTrue(res["success"])

        # Verify no death
        self.assertEqual(self.game.phase, Phase.DAY_DISCUSSION)
        # Note: in my engine code, Witch transitions to DAY_DISCUSSION immediately after action

        self.assertEqual(self.game.died_last_night, [])
        self.assertTrue(self.game.players[target.seat_id].is_alive)

if __name__ == '__main__':
    unittest.main()
