"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path

from app import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.home, name='home'),
    path('search/', views.game_search, name='game-search'),
    path('games/request-review/', views.review_request, name='review-request'),
    path('api/games/search/', views.game_search_api, name='game-search-api'),
    path('games/<int:game_id>/', views.game_detail, name='game-detail'),
    path('games/<int:game_id>/ratings/', views.submit_rating, name='submit-rating'),
    path('accounts/login/', auth_views.LoginView.as_view(template_name='registration/login.html'), name='login'),
    path('accounts/signup/', views.signup, name='signup'),
    path('accounts/logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('manage/reviews/', views.review_management, name='manage-reviews'),
    path('manage/games/new/', views.custom_game_create, name='custom-game-create'),
    path('manage/reviews/<int:review_id>/edit/', views.review_edit, name='edit-review'),
    path('manage/reviews/<int:review_id>/delete/', views.review_delete, name='delete-review'),
]
