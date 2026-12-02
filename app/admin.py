from django.contrib import admin

from .models import CommunityRating, Game, OfficialReview


@admin.register(Game)
class GameAdmin(admin.ModelAdmin):
    list_display = ("title", "provider", "provider_game_id", "last_synced_at")
    search_fields = ("title", "cheapshark_id", "provider_game_id")


@admin.register(OfficialReview)
class OfficialReviewAdmin(admin.ModelAdmin):
    list_display = ("game", "title", "score", "author", "updated_at")
    list_filter = ("score", "created_at")
    search_fields = ("game__title", "title", "body")
    readonly_fields = ("author",)

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser

    def save_model(self, request, obj, form, change):
        if not obj.author_id:
            obj.author = request.user
        super().save_model(request, obj, form, change)


@admin.register(CommunityRating)
class CommunityRatingAdmin(admin.ModelAdmin):
    list_display = ("game", "user", "updated_at")
    search_fields = ("game__title", "user__username")
