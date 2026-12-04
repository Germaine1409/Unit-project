import hashlib
from functools import wraps

import requests
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.db.models import Avg, Count
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from .forms import CommunityRatingForm, CustomGameForm, OfficialReviewForm, ReviewRequestForm, SignUpForm
from .models import CommunityRating, Game, OfficialReview, ReviewRequest


CHEAPSHARK_BASE_URL = "https://www.cheapshark.com/api/1.0"
STEAM_STORE_BASE_URL = "https://store.steampowered.com/api"
RAWG_BASE_URL = "https://api.rawg.io/api"


def _query_cache_key(prefix, query):
    query_hash = hashlib.sha256(query.lower().encode("utf-8")).hexdigest()
    return f"{prefix}:{query_hash}"


def _cheapshark_search(query):
    """Fetch and normalize CheapShark search results, with a short cache."""
    query = query.strip()
    if not query:
        return [], None

    cache_key = _query_cache_key("cheapshark-search", query)
    cached = cache.get(cache_key)
    if cached is not None:
        return cached, None

    try:
        response = requests.get(
            f"{CHEAPSHARK_BASE_URL}/games",
            params={"title": query},
            timeout=6,
        )
        if response.status_code == 429:
            return [], "CheapShark is rate-limiting requests."
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError):
        return [], "CheapShark is temporarily unavailable."

    results = [
        {
            "gameID": item.get("gameID"),
            "external": item.get("external", "Untitled game"),
            "thumb": item.get("thumb", ""),
            "cheapest": item.get("cheapest", ""),
            "provider": "cheapshark",
        }
        for item in payload[:20]
        if item.get("gameID") and item.get("external")
    ] if isinstance(payload, list) else []
    cache.set(cache_key, results, timeout=300)
    return results, None


def _steam_search(query):
    """Search Steam's public store endpoint as a no-key fallback provider."""
    query = query.strip()
    if not query:
        return [], None

    cache_key = _query_cache_key("steam-search", query)
    cached = cache.get(cache_key)
    if cached is not None:
        return cached, None

    try:
        response = requests.get(
            f"{STEAM_STORE_BASE_URL}/storesearch/",
            params={"term": query, "l": "english", "cc": "us"},
            timeout=6,
        )
        if response.status_code == 429:
            return [], "Steam is rate-limiting requests. Please try again shortly."
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError):
        return [], "Game search is temporarily unavailable. Please try again."

    results = [
        {
            "gameID": item.get("id"),
            "external": item.get("name", "Untitled game"),
            "thumb": item.get("tiny_image", ""),
            "cheapest": (item.get("price") or {}).get("final", 0) / 100 if item.get("price") else "",
            "provider": "steam",
        }
        for item in payload.get("items", [])[:20]
        if item.get("id") and item.get("name")
    ] if isinstance(payload, dict) else []
    cache.set(cache_key, results, timeout=300)
    return results, None


def _rawg_search(query):
    """Search RAWG for wider PC, console, and mobile coverage."""
    query = query.strip()
    if not query:
        return [], None
    if not settings.RAWG_API_KEY:
        return [], "RAWG fallback is not configured. Set RAWG_API_KEY on the server."

    cache_key = _query_cache_key("rawg-search", query)
    cached = cache.get(cache_key)
    if cached is not None:
        return cached, None

    try:
        response = requests.get(
            f"{RAWG_BASE_URL}/games",
            params={"key": settings.RAWG_API_KEY, "search": query, "page_size": 20},
            timeout=6,
        )
        if response.status_code == 429:
            return [], "RAWG is rate-limiting requests. Please try again shortly."
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError):
        return [], "RAWG is temporarily unavailable. Please try again."

    results = [
        {
            "gameID": item.get("id"),
            "external": item.get("name", "Untitled game"),
            "thumb": item.get("background_image", ""),
            "cheapest": "",
            "provider": "rawg",
        }
        for item in payload.get("results", [])[:20]
        if item.get("id") and item.get("name")
    ] if isinstance(payload, dict) else []
    cache.set(cache_key, results, timeout=300)
    return results, None


def _search_games(query):
    """Try CheapShark, Steam, then RAWG for progressively broader coverage."""
    local_games = [
        {
            "gameID": game.pk,
            "external": game.title,
            "thumb": game.thumbnail,
            "cheapest": "",
            "provider": "custom",
        }
        for game in Game.objects.filter(provider="custom", title__icontains=query.strip())[:10]
    ]
    games, cheapshark_error = _cheapshark_search(query)
    if games:
        return local_games + games, None

    steam_games, steam_error = _steam_search(query)
    if steam_games:
        return local_games + steam_games, None

    rawg_games, rawg_error = _rawg_search(query)
    if rawg_games:
        return local_games + rawg_games, None
    if local_games:
        return local_games, None
    return [], rawg_error or steam_error or cheapshark_error


def _cheapshark_game_details(cheapshark_id):
    cache_key = f"cheapshark-game:{cheapshark_id}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    try:
        response = requests.get(f"{CHEAPSHARK_BASE_URL}/games/{cheapshark_id}", timeout=6)
        if response.status_code == 429:
            return None
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError):
        return None

    cache.set(cache_key, payload, timeout=900)
    return payload


def _steam_game_details(app_id):
    cache_key = f"steam-game:{app_id}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    try:
        response = requests.get(
            f"{STEAM_STORE_BASE_URL}/appdetails/",
            params={"appids": app_id, "l": "english", "cc": "us"},
            timeout=6,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError):
        return None

    record = payload.get(str(app_id), {}) if isinstance(payload, dict) else {}
    data = record.get("data", {}) if record.get("success") else {}
    if not data:
        return None
    price = data.get("price_overview", {}).get("final", 0) / 100 if data.get("price_overview") else None
    normalized = {
        "info": {
            "gameName": data.get("name", ""),
            "thumb": data.get("header_image", ""),
            "external": data.get("website", ""),
            "cheapestPrice": price,
            "shortDescription": data.get("short_description", ""),
            "metacritic": data.get("metacritic", {}).get("score"),
        }
    }
    cache.set(cache_key, normalized, timeout=900)
    return normalized


def _rawg_game_details(game_id):
    if not settings.RAWG_API_KEY:
        return None
    cache_key = f"rawg-game:{game_id}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    try:
        response = requests.get(
            f"{RAWG_BASE_URL}/games/{game_id}",
            params={"key": settings.RAWG_API_KEY},
            timeout=6,
        )
        response.raise_for_status()
        data = response.json()
    except (requests.RequestException, ValueError):
        return None

    if not isinstance(data, dict) or not data.get("id"):
        return None
    normalized = {
        "info": {
            "gameName": data.get("name", ""),
            "thumb": data.get("background_image", ""),
            "external": data.get("website") or f"https://rawg.io/games/{data.get('slug', game_id)}",
            "shortDescription": data.get("description_raw", ""),
            "metacritic": data.get("metacritic"),
        }
    }
    cache.set(cache_key, normalized, timeout=900)
    return normalized


def _provider_game_details(provider, provider_game_id):
    if provider == "steam":
        return _steam_game_details(provider_game_id)
    if provider == "rawg":
        return _rawg_game_details(provider_game_id)
    if provider == "custom":
        return None
    return _cheapshark_game_details(provider_game_id)


def _sync_game_from_selection(provider, provider_game_id, title, thumbnail=""):
    """Validate a selected provider ID and keep a local copy for relationships."""
    provider = provider.strip().lower()
    if provider not in {"cheapshark", "steam", "rawg", "custom"}:
        return None
    if provider == "custom":
        return Game.objects.filter(provider="custom", pk=provider_game_id).first()
    existing = Game.objects.filter(provider=provider, provider_game_id=provider_game_id).first()
    if provider == "cheapshark":
        existing = existing or Game.objects.filter(cheapshark_id=provider_game_id).first()

    details = _provider_game_details(provider, provider_game_id)
    info = details.get("info", {}) if isinstance(details, dict) else {}
    if not info and not existing:
        return None

    values = {
        "title": info.get("title") or info.get("gameName") or title,
        "thumbnail": info.get("thumb") or thumbnail,
        # Some provider responses include the key with a null value. The
        # model stores an empty URL as "" (blank=True does not allow SQL NULL).
        "external_url": info.get("external") or "",
        "cheapest_price": info.get("cheapestPrice") or None,
        "provider": provider,
        "provider_game_id": provider_game_id,
        "cheapshark_id": provider_game_id if provider == "cheapshark" else None,
    }
    if existing:
        for field, value in values.items():
            setattr(existing, field, value)
        existing.save()
        return existing
    return Game.objects.create(**values)


def home(request):
    reviews = OfficialReview.objects.select_related("game").all()
    featured_games = reviews.order_by("-score", "-updated_at")[:3]
    recent_reviews = reviews[:6]
    popular_games = (
        Game.objects.annotate(rating_count=Count("community_ratings"))
        .filter(rating_count__gt=0)
        .order_by("-rating_count", "title")[:6]
    )
    return render(request, "index.html", {"featured_games": featured_games, "recent_reviews": recent_reviews, "popular_games": popular_games})


def signup(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = SignUpForm(request.POST or None)
    if form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Your account has been created.")
        return redirect("home")
    return render(request, "registration/signup.html", {"form": form})


@require_GET
def game_search_api(request):
    query = request.GET.get("q", "")[:100]
    games, error = _search_games(query)
    status = 503 if error else 200
    return JsonResponse({"games": games, "error": error}, status=status)


@require_GET
def game_search(request):
    query = request.GET.get("q", "")[:100]
    games, error = _search_games(query) if query else ([], None)
    return render(request, "games/search.html", {"games": games, "query": query, "error": error})


@login_required
def review_request(request):
    form = ReviewRequestForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        game = _sync_game_from_selection(
            form.cleaned_data["provider"],
            form.cleaned_data["provider_game_id"],
            form.cleaned_data["game_title"],
            form.cleaned_data["thumbnail"],
        )
        if game is None:
            form.add_error("provider_game_id", "Select a valid game from the search results.")
        elif OfficialReview.objects.filter(game=game).exists():
            form.add_error(None, "This game already has an official review.")
        else:
            _, created = ReviewRequest.objects.get_or_create(
                game=game,
                requested_by=request.user,
                is_fulfilled=False,
            )
            if created:
                messages.success(request, f"Your request for an official review of {game.title} has been sent.")
            else:
                messages.info(request, "You have already requested a review for this game.")
            return redirect("game-detail", game_id=game.pk)
    return render(request, "games/request_review.html", {"form": form})


def _detail_context(request, game, rating_form=None):
    review = OfficialReview.objects.filter(game=game).select_related("author").first()
    aggregate = game.community_ratings.aggregate(story=Avg("story"), gameplay=Avg("gameplay"), graphics=Avg("graphics"), sound_music=Avg("sound_music"), replayability=Avg("replayability"), enjoyment=Avg("enjoyment"))
    # Rating fields are validated as 1–10, so convert their averages to a
    # percentage and keep the CSS width safely within its expected range.
    percentages = {
        key: max(0, min(100, round(value * 10))) if value is not None else 0
        for key, value in aggregate.items()
    }
    existing_rating = CommunityRating.objects.filter(game=game, user=request.user).first() if request.user.is_authenticated else None
    provider_game_id = game.provider_game_id or game.cheapshark_id
    return {
        "game": game,
        "review": review,
        "cheapshark_details": _provider_game_details(game.provider, provider_game_id) if provider_game_id else None,
        "rating_averages": aggregate,
        "rating_percentages": percentages,
        "rating_count": game.community_ratings.count(),
        "rating_form": rating_form or CommunityRatingForm(instance=existing_rating),
    }


def game_detail(request, game_id):
    game = get_object_or_404(Game, pk=game_id)
    return render(request, "games/detail.html", _detail_context(request, game))


@login_required
@require_POST
def submit_rating(request, game_id):
    game = get_object_or_404(Game, pk=game_id)
    existing_rating = CommunityRating.objects.filter(game=game, user=request.user).first()
    form = CommunityRatingForm(request.POST, instance=existing_rating)
    if form.is_valid():
        rating = form.save(commit=False)
        rating.game = game
        rating.user = request.user
        rating.save()
        messages.success(request, "Your community rating has been saved.")
        return redirect("game-detail", game_id=game.pk)
    return render(request, "games/detail.html", _detail_context(request, game, rating_form=form), status=400)


def superuser_required(view_func):
    @wraps(view_func)
    @login_required
    def wrapped(request, *args, **kwargs):
        if not request.user.is_superuser:
            raise PermissionDenied("Only the site superuser can manage official reviews.")
        return view_func(request, *args, **kwargs)
    return wrapped


@superuser_required
def custom_game_create(request):
    form = CustomGameForm(request.POST or None)
    if form.is_valid():
        title = form.cleaned_data["title"].strip()
        if Game.objects.filter(provider="custom", title__iexact=title).exists():
            form.add_error("title", "You already have a custom entry with this title.")
        else:
            Game.objects.create(
                provider="custom",
                title=title,
                thumbnail=form.cleaned_data["thumbnail"],
                external_url=form.cleaned_data["external_url"],
            )
            messages.success(request, "Custom game entry created. You can now select it when writing a review.")
            return redirect("manage-reviews")
    return render(request, "manage/game_form.html", {"form": form})


@superuser_required
def review_management(request):
    reviews = OfficialReview.objects.select_related("game").all()
    review_requests = ReviewRequest.objects.filter(is_fulfilled=False).select_related("game", "requested_by")
    if request.method == "POST":
        form = OfficialReviewForm(request.POST)
        if form.is_valid():
            game = _sync_game_from_selection(form.cleaned_data["provider"], form.cleaned_data["provider_game_id"], form.cleaned_data["game_title"], form.cleaned_data["thumbnail"])
            if game is None:
                form.add_error("provider_game_id", "Select a valid game from the search results.")
            elif OfficialReview.objects.filter(game=game).exists():
                form.add_error("provider_game_id", "This game already has an official review. Edit the existing review instead.")
            else:
                review = form.save(commit=False)
                review.game = game
                review.author = request.user
                review.save()
                ReviewRequest.objects.filter(game=game, is_fulfilled=False).update(is_fulfilled=True)
                messages.success(request, "Official review published.")
                return redirect("manage-reviews")
    else:
        form = OfficialReviewForm()
    return render(request, "manage/review_form.html", {"form": form, "reviews": reviews, "review_requests": review_requests, "editing": False})


@superuser_required
def review_edit(request, review_id):
    review = get_object_or_404(OfficialReview, pk=review_id)
    if request.method == "POST":
        form = OfficialReviewForm(request.POST, instance=review)
        if form.is_valid():
            game = _sync_game_from_selection(form.cleaned_data["provider"], form.cleaned_data["provider_game_id"], form.cleaned_data["game_title"], form.cleaned_data["thumbnail"])
            if game is None:
                form.add_error("provider_game_id", "Select a valid game from the search results.")
            else:
                review = form.save(commit=False)
                review.game = game
                review.author = request.user
                review.save()
                ReviewRequest.objects.filter(game=game, is_fulfilled=False).update(is_fulfilled=True)
                messages.success(request, "Official review updated.")
                return redirect("manage-reviews")
    else:
        form = OfficialReviewForm(instance=review, initial={"provider": review.game.provider, "provider_game_id": review.game.provider_game_id or review.game.cheapshark_id, "game_title": review.game.title, "thumbnail": review.game.thumbnail})
    return render(request, "manage/review_form.html", {"form": form, "reviews": OfficialReview.objects.select_related("game"), "review_requests": ReviewRequest.objects.filter(is_fulfilled=False).select_related("game", "requested_by"), "editing": True, "review": review})


@superuser_required
@require_POST
def review_delete(request, review_id):
    review = get_object_or_404(OfficialReview, pk=review_id)
    review.delete()
    messages.success(request, "Official review deleted.")
    return redirect("manage-reviews")
