import json
from rest_framework import generics, status, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth.models import User
from django.shortcuts import render
from django.http import HttpResponse
from django.db.models import Q
from django.conf import settings
from django.utils import timezone
from .models import Room, Message, UserProfile
from .serializers import RegisterSerializer, UserSerializer, RoomSerializer, MessageSerializer


def _firebase_ctx():
    return {'FIREBASE_CONFIG': settings.FIREBASE_CONFIG}


def login_page(request):
    return render(request, 'chat/login.html')

def home_page(request):
    return render(request, 'chat/home.html', _firebase_ctx())

def room(request, room_id):
    return render(request, 'chat/room.html', {'room_id': room_id, **_firebase_ctx()})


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
        from django.db.models import Case, When, Value, IntegerField
        room_id = self.kwargs['room_id']
        return Message.objects.filter(
            room_id=room_id, room__members=self.request.user
        ).select_related(
            'sender', 'sender__profile', 'reply_to', 'reply_to__sender'
        ).prefetch_related('read_by', 'reactions').annotate(
            pin_order=Case(
                When(is_pinned=True, then=Value(0)),
                default=Value(1),
                output_field=IntegerField()
            )
        ).order_by('timestamp')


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
        serialized = MessageSerializer(msg, context={'request': request}).data
        # broadcast to room via channel layer
        from channels.layers import get_channel_layer
        from asgiref.sync import async_to_sync
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            f'chat_{room_id}',
            {
                'type': 'chat_message',
                'message_id': msg.id,
                'content': '',
                'file': serialized['file'],
                'file_type': file_type,
                'sender_id': request.user.id,
                'username': request.user.username,
                'timestamp': str(msg.timestamp),
                'reply_to': None,
            }
        )
        return Response(serialized, status=201)


class UpdateFCMTokenView(APIView):
    def post(self, request):
        token = request.data.get('fcm_token')
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        profile.fcm_token = token
        profile.save()
        return Response({'status': 'updated'})


class SearchMessagesView(APIView):
    def get(self, request, room_id):
        q = request.query_params.get('q', '').strip()
        if not q:
            return Response([])
        messages = Message.objects.filter(
            room_id=room_id,
            room__members=request.user,
            is_deleted=False,
            content__icontains=q,
        ).select_related('sender', 'sender__profile')[:30]
        return Response(MessageSerializer(messages, many=True, context={'request': request}).data)


class PinRoomView(APIView):
    def post(self, request, room_id):
        try:
            room = Room.objects.get(id=room_id, members=request.user)
        except Room.DoesNotExist:
            return Response({'error': 'Room not found'}, status=404)
        if room.pinned_by.filter(id=request.user.id).exists():
            room.pinned_by.remove(request.user)
            return Response({'pinned': False})
        else:
            room.pinned_by.add(request.user)
            return Response({'pinned': True})


class ClearChatView(APIView):
    def post(self, request, room_id):
        try:
            room = Room.objects.get(id=room_id, members=request.user)
            room.messages.all().delete()
            return Response({'status': 'cleared'})
        except Room.DoesNotExist:
            return Response({'error': 'Not found'}, status=404)


class DeleteRoomView(APIView):
    def delete(self, request, room_id):
        try:
            room = Room.objects.get(id=room_id, members=request.user)
            room.delete()
            return Response(status=204)
        except Room.DoesNotExist:
            return Response({'error': 'Not found'}, status=404)


class AvatarView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request):
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        avatar_url = request.build_absolute_uri(profile.avatar.url) if profile.avatar else None
        return Response({'avatar': avatar_url})

    def post(self, request):
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        avatar = request.FILES.get('avatar')
        if not avatar:
            return Response({'error': 'No file provided'}, status=400)
        profile.avatar = avatar
        profile.save()
        return Response({'avatar': request.build_absolute_uri(profile.avatar.url)})


class ProfileView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request):
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        return Response({
            'username': request.user.username,
            'email': request.user.email,
            'bio': profile.bio,
            'custom_status': profile.custom_status,
            'avatar': request.build_absolute_uri(profile.avatar.url) if profile.avatar else None,
        })

    def post(self, request):
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        profile.bio = request.data.get('bio', profile.bio)
        profile.custom_status = request.data.get('custom_status', profile.custom_status)
        if request.FILES.get('avatar'):
            profile.avatar = request.FILES['avatar']
        profile.save()
        return Response({
            'bio': profile.bio,
            'custom_status': profile.custom_status,
            'avatar': request.build_absolute_uri(profile.avatar.url) if profile.avatar else None,
        })


class ExportChatView(APIView):
    def get(self, request, room_id):
        fmt = request.query_params.get('format', 'txt')
        try:
            room = Room.objects.get(id=room_id, members=request.user)
        except Room.DoesNotExist:
            return Response({'error': 'Not found'}, status=404)
        messages = Message.objects.filter(room=room, is_deleted=False).select_related('sender').order_by('timestamp')
        if fmt == 'txt':
            lines = [f"Chat Export: {room.name or 'Room '+str(room.id)}", f"Exported: {timezone.now().strftime('%Y-%m-%d %H:%M')}", "-"*40]
            for m in messages:
                t = m.timestamp.strftime('%Y-%m-%d %H:%M')
                lines.append(f"[{t}] {m.sender.username}: {m.content or '[File]'}")
            content = "\n".join(lines)
            response = HttpResponse(content, content_type='text/plain')
            response['Content-Disposition'] = f'attachment; filename="chat_{room_id}.txt"'
            return response
        elif fmt == 'json':
            data = [{'time': m.timestamp.isoformat(), 'sender': m.sender.username, 'content': m.content or '[File]'} for m in messages]
            response = HttpResponse(json.dumps(data, indent=2), content_type='application/json')
            response['Content-Disposition'] = f'attachment; filename="chat_{room_id}.json"'
            return response
        return Response({'error': 'Invalid format'}, status=400)
