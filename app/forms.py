from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import CommunityRating, OfficialReview


class OfficialReviewForm(forms.ModelForm):
    provider = forms.CharField(widget=forms.HiddenInput())
    provider_game_id = forms.IntegerField(min_value=1, widget=forms.HiddenInput())
    game_title = forms.CharField(max_length=255, widget=forms.HiddenInput())
    thumbnail = forms.URLField(required=False, widget=forms.HiddenInput())

    class Meta:
        model = OfficialReview
        fields = ("provider", "provider_game_id", "game_title", "thumbnail", "title", "body", "score", "pros", "cons")
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Your review headline"}),
            "body": forms.Textarea(attrs={"rows": 12, "placeholder": "Write an honest, spoiler-aware review..."}),
            "score": forms.NumberInput(attrs={"min": 1, "max": 10, "step": 1}),
            "pros": forms.Textarea(attrs={"rows": 5, "placeholder": "What works especially well?"}),
            "cons": forms.Textarea(attrs={"rows": 5, "placeholder": "What could be better?"}),
        }


class ReviewRequestForm(forms.Form):
    provider = forms.CharField(widget=forms.HiddenInput())
    provider_game_id = forms.IntegerField(min_value=1, widget=forms.HiddenInput())
    game_title = forms.CharField(max_length=255, widget=forms.HiddenInput())
    thumbnail = forms.URLField(required=False, widget=forms.HiddenInput())


class CommunityRatingForm(forms.ModelForm):
    class Meta:
        model = CommunityRating
        fields = ("story", "gameplay", "graphics", "sound_music", "replayability", "enjoyment")
        widgets = {
            field: forms.NumberInput(attrs={"min": 1, "max": 10, "step": 1})
            for field in fields
        }


class SignUpForm(UserCreationForm):
    email = forms.EmailField(required=False)

    class Meta:
        model = User
        fields = ("username", "email", "password1", "password2")


class CustomGameForm(forms.Form):
    title = forms.CharField(max_length=255, label="Game title")
    thumbnail = forms.URLField(required=False, label="Cover image URL")
    external_url = forms.URLField(required=False, label="Official game URL")
