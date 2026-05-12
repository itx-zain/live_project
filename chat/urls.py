from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from . import views

urlpatterns = [
    path('', views.login_page, name='login_page'),
    path('home/', views.home_page, name='home'),
    path('room/<int:room_id>/', views.room, name='room'),
    path('api/register/', views.RegisterView.as_view(), name='register'),
    path('api/login/', TokenObtainPairView.as_view(), name='login'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('api/users/', views.UserListView.as_view(), name='users'),
    path('api/rooms/', views.RoomListCreateView.as_view(), name='rooms'),
    path('api/rooms/<int:pk>/', views.RoomDetailView.as_view(), name='room_detail'),
    path('api/rooms/<int:room_id>/messages/', views.MessageListView.as_view(), name='messages'),
    path('api/rooms/<int:room_id>/upload/', views.FileUploadView.as_view(), name='file_upload'),
    path('api/fcm-token/', views.UpdateFCMTokenView.as_view(), name='fcm_token'),
]
