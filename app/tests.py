from unittest.mock import Mock, patch

import requests
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import CommunityRating, Game, OfficialReview


User = get_user_model()


class PublicPagesTests(TestCase):
    def test_home_page_loads(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Find the games")

    @patch("app.views.requests.get")
    def test_game_search_uses_title_parameter_and_returns_normalized_results(self, mock_get):
        response_data = [{"gameID": "123", "external": "Portal 2", "thumb": "https://img.test/portal.jpg", "cheapest": "2.99"}]
        mock_response = Mock(status_code=200)
        mock_response.json.return_value = response_data
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response

        response = self.client.get(reverse("game-search-api"), {"q": "Portal 2"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["games"][0]["gameID"], "123")
        self.assertEqual(mock_get.call_args.kwargs["params"], {"title": "Portal 2"})
        self.assertEqual(response.json()["games"][0]["provider"], "cheapshark")

    @patch("app.views.requests.get")
    def test_game_search_falls_back_to_steam_when_cheapshark_fails(self, mock_get):
        cheapshark_response = Mock(status_code=503)
        cheapshark_response.raise_for_status.side_effect = requests.RequestException("CheapShark unavailable")
        steam_response = Mock(status_code=200)
        steam_response.json.return_value = {"items": [{"id": 620, "name": "Portal 2", "tiny_image": "https://img.test/portal.jpg"}]}
        steam_response.raise_for_status.return_value = None
        mock_get.side_effect = [cheapshark_response, steam_response]

        response = self.client.get(reverse("game-search-api"), {"q": "Fallback Portal"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["games"][0]["provider"], "steam")
        self.assertEqual(response.json()["games"][0]["gameID"], 620)

    @override_settings(RAWG_API_KEY="test-rawg-key")
    @patch("app.views.requests.get")
    def test_game_search_falls_back_to_rawg_for_non_steam_games(self, mock_get):
        cheapshark_response = Mock(status_code=503)
        cheapshark_response.raise_for_status.side_effect = requests.RequestException("CheapShark unavailable")
        steam_response = Mock(status_code=200)
        steam_response.json.return_value = {"items": []}
        steam_response.raise_for_status.return_value = None
        rawg_response = Mock(status_code=200)
        rawg_response.json.return_value = {"results": [{"id": 1234, "name": "Honkai: Star Rail", "background_image": "https://img.test/honkai.jpg"}]}
        rawg_response.raise_for_status.return_value = None
        mock_get.side_effect = [cheapshark_response, steam_response, rawg_response]

        response = self.client.get(reverse("game-search-api"), {"q": "Honkai Star Rail"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["games"][0]["provider"], "rawg")
        self.assertEqual(response.json()["games"][0]["external"], "Honkai: Star Rail")


class SignupTests(TestCase):
    def test_signup_page_loads(self):
        response = self.client.get(reverse("signup"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Create your account")

    def test_visitor_can_create_an_account(self):
        response = self.client.post(reverse("signup"), {
            "username": "new-player",
            "email": "player@example.com",
            "password1": "A-strong-password-123!",
            "password2": "A-strong-password-123!",
        })
        self.assertRedirects(response, reverse("home"))
        user = User.objects.get(username="new-player")
        self.assertTrue(user.check_password("A-strong-password-123!"))


class ReviewPermissionsTests(TestCase):
    def setUp(self):
        self.regular_user = User.objects.create_user(username="player", password="safe-password-123")
        self.superuser = User.objects.create_superuser(username="admin", password="safe-password-123")

    def test_review_management_requires_login(self):
        response = self.client.get(reverse("manage-reviews"))
        self.assertRedirects(response, f"{reverse('login')}?next={reverse('manage-reviews')}")

    def test_regular_users_are_denied(self):
        self.client.force_login(self.regular_user)
        response = self.client.get(reverse("manage-reviews"))
        self.assertEqual(response.status_code, 403)

    def test_superuser_can_open_management_page(self):
        self.client.force_login(self.superuser)
        response = self.client.get(reverse("manage-reviews"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Publish an official review")

    def test_regular_users_cannot_create_custom_games(self):
        self.client.force_login(self.regular_user)
        response = self.client.get(reverse("custom-game-create"))
        self.assertEqual(response.status_code, 403)

    def test_superuser_can_create_custom_game_entry(self):
        self.client.force_login(self.superuser)
        response = self.client.post(reverse("custom-game-create"), {
            "title": "My Unlisted Game",
            "thumbnail": "https://img.test/custom.jpg",
            "external_url": "https://example.com/my-game",
        })
        self.assertRedirects(response, reverse("manage-reviews"))
        self.assertTrue(Game.objects.filter(provider="custom", title="My Unlisted Game").exists())

    def test_superuser_can_open_custom_game_page(self):
        self.client.force_login(self.superuser)
        response = self.client.get(reverse("custom-game-create"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Add your own game entry")

    def test_superuser_can_create_review_for_existing_selected_game(self):
        game = Game.objects.create(cheapshark_id=42, provider_game_id=42, title="Test Game")
        self.client.force_login(self.superuser)
        response = self.client.post(reverse("manage-reviews"), {
            "provider": "cheapshark",
            "provider_game_id": game.cheapshark_id,
            "game_title": game.title,
            "thumbnail": "",
            "title": "Worth a look",
            "body": "A thoughtful review.",
            "score": 8,
            "pros": "Good pacing",
            "cons": "A little short",
        })
        self.assertRedirects(response, reverse("manage-reviews"))
        self.assertTrue(OfficialReview.objects.filter(game=game, author=self.superuser).exists())


class CommunityRatingTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="rater", password="safe-password-123")
        self.game = Game.objects.create(cheapshark_id=88, title="Rated Game")

    def test_authenticated_user_can_create_and_update_one_rating(self):
        self.client.force_login(self.user)
        url = reverse("submit-rating", args=[self.game.pk])
        values = {"story": 8, "gameplay": 9, "graphics": 7, "sound_music": 8, "replayability": 6, "enjoyment": 9}
        self.assertRedirects(self.client.post(url, values), reverse("game-detail", args=[self.game.pk]))
        self.assertEqual(CommunityRating.objects.filter(game=self.game, user=self.user).count(), 1)

        values["story"] = 10
        self.client.post(url, values)
        rating = CommunityRating.objects.get(game=self.game, user=self.user)
        self.assertEqual(rating.story, 10)

    def test_rating_values_are_validated(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("submit-rating", args=[self.game.pk]), {
            "story": 11, "gameplay": 9, "graphics": 7, "sound_music": 8, "replayability": 6, "enjoyment": 9,
        })
        self.assertEqual(response.status_code, 400)
        self.assertFalse(CommunityRating.objects.exists())
