from rest_framework import generics, status, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth.models import User
from django.shortcuts import render
from .models import Room, Message, UserProfile
from .serializers import RegisterSerializer, UserSerializer, RoomSerializer, MessageSerializer


def login_page(request):
    return render(request, 'chat/login.html')

def home_page(request):
    return render(request, 'chat/home.html')

def room(request, room_id):
    return render(request, 'chat/room.html', {'room_id': room_id})


class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        refresh = RefreshToken.for_user(user)
        return Response({
            'user': UserSerializer(user).data,
            'access': str(refresh.access_token),
            'refresh': str(refresh),
        }, status=status.HTTP_201_CREATED)


class UserListView(generics.ListAPIView):
    queryset = User.objects.all()
    serializer_class = UserSerializer


class RoomListCreateView(generics.ListCreateAPIView):
    serializer_class = RoomSerializer

    def get_queryset(self):
        return self.request.user.rooms.all()

    def perform_create(self, serializer):
        room = serializer.save(created_by=self.request.user)
        room.members.add(self.request.user)


class RoomDetailView(generics.RetrieveAPIView):
    serializer_class = RoomSerializer

    def get_queryset(self):
        return self.request.user.rooms.all()


class MessageListView(generics.ListAPIView):
    serializer_class = MessageSerializer

    def get_queryset(self):
        room_id = self.kwargs['room_id']
        return Message.objects.filter(room_id=room_id, room__members=self.request.user)


class FileUploadView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, room_id):
        file = request.FILES.get('file')
        if not file:
            return Response({'error': 'No file provided'}, status=400)

        file_type = file.content_type.split('/')[0]
        msg = Message.objects.create(
            room_id=room_id,
            sender=request.user,
            file=file,
            file_type=file_type,
        )
        return Response(MessageSerializer(msg).data, status=201)


class UpdateFCMTokenView(APIView):
    def post(self, request):
        token = request.data.get('fcm_token')
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        profile.fcm_token = token
        profile.save()
        return Response({'status': 'updated'})
