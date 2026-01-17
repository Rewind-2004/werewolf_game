import unittest
from app.backend.game_engine import WolfGame, Role, Phase

class TestUserSelection(unittest.TestCase):
    def test_user_role_seat_selection(self):
        game = WolfGame()
        # Request Seat 5 as Hunter
        game.init_game(user_seat=5, user_role=Role.HUNTER)

        p = game.players[5]
        self.assertEqual(p.role, Role.HUNTER)
        self.assertEqual(p.seat_id, 5)

        # Verify total roles are still correct
        roles = [p.role for p in game.players.values()]
        self.assertEqual(roles.count(Role.HUNTER), 1)
        self.assertEqual(roles.count(Role.WEREWOLF), 4)

    def test_user_random_role_fixed_seat(self):
        game = WolfGame()
        game.init_game(user_seat=1)
        p = game.players[1]
        self.assertTrue(p.role in Role.__members__.values())

if __name__ == '__main__':
    unittest.main()
