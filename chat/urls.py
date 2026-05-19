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
    path('api/rooms/<int:room_id>/search/', views.SearchMessagesView.as_view(), name='search_messages'),
    path('api/rooms/<int:room_id>/pin/', views.PinRoomView.as_view(), name='pin_room'),
    path('api/rooms/<int:room_id>/clear/', views.ClearChatView.as_view(), name='clear_chat'),
    path('api/rooms/<int:room_id>/delete/', views.DeleteRoomView.as_view(), name='delete_room'),

    path('api/fcm-token/', views.UpdateFCMTokenView.as_view(), name='fcm_token'),
    path('api/profile/avatar/', views.AvatarView.as_view(), name='avatar'),
    path('api/profile/', views.ProfileView.as_view(), name='profile'),
    path('api/rooms/<int:room_id>/export/', views.ExportChatView.as_view(), name='export_chat'),
]
