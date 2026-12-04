from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q


class Game(models.Model):
    """A locally cached game record from an API provider or the administrator."""

    cheapshark_id = models.PositiveIntegerField(unique=True, null=True, blank=True)
    provider = models.CharField(max_length=20, default="cheapshark")
    provider_game_id = models.PositiveIntegerField(null=True, blank=True)
    title = models.CharField(max_length=255)
    thumbnail = models.URLField(blank=True)
    external_url = models.URLField(blank=True)
    cheapest_price = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    last_synced_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["title"]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "provider_game_id"],
                condition=Q(provider_game_id__isnull=False),
                name="one_game_per_provider_id",
            )
        ]

    def __str__(self):
        return self.title


class OfficialReview(models.Model):
    """The site's editorial review, writable only by superusers."""

    game = models.OneToOneField(Game, on_delete=models.CASCADE, related_name="official_review")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="official_reviews")
    title = models.CharField(max_length=200)
    body = models.TextField()
    score = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(10)])
    pros = models.TextField(blank=True)
    cons = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.game.title}: {self.title}"


class ReviewRequest(models.Model):
    """A community request for an official review of a catalog game."""

    game = models.ForeignKey(Game, on_delete=models.CASCADE, related_name="review_requests")
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="review_requests")
    created_at = models.DateTimeField(auto_now_add=True)
    is_fulfilled = models.BooleanField(default=False)

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["game", "requested_by"],
                condition=Q(is_fulfilled=False),
                name="one_open_review_request_per_user_game",
            )
        ]

    def __str__(self):
        return f"{self.requested_by} requested a review of {self.game}"


class CommunityRating(models.Model):
    """One editable rating per authenticated user and game."""

    game = models.ForeignKey(Game, on_delete=models.CASCADE, related_name="community_ratings")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="community_ratings")
    story = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(10)])
    gameplay = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(10)])
    graphics = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(10)])
    sound_music = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(10)])
    replayability = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(10)])
    enjoyment = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(10)])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["game", "user"], name="one_community_rating_per_user_game")
        ]
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.user} rated {self.game}"
