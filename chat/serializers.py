from rest_framework import serializers
from django.contrib.auth.models import User
from .models import UserProfile, Room, Message, MessageReaction


class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserProfile
        fields = ['avatar', 'is_online', 'last_seen']


class UserSerializer(serializers.ModelSerializer):
    profile = UserProfileSerializer(read_only=True)

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'profile']


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=6)

    class Meta:
        model = User
        fields = ['username', 'email', 'password']

    def create(self, validated_data):
        user = User.objects.create_user(**validated_data)
        UserProfile.objects.create(user=user)
        return user


class ReplyToSerializer(serializers.ModelSerializer):
    sender_username = serializers.CharField(source='sender.username', read_only=True)

    class Meta:
        model = Message
        fields = ['id', 'content', 'sender_username']


class MessageSerializer(serializers.ModelSerializer):
    sender = UserSerializer(read_only=True)
    read_by = UserSerializer(many=True, read_only=True)
    reply_to = ReplyToSerializer(read_only=True)
    reactions = serializers.SerializerMethodField()
    tick_status = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = [
            'id', 'room', 'sender', 'content', 'file', 'file_type',
            'timestamp', 'is_read', 'read_by', 'reply_to',
            'reactions', 'tick_status', 'is_edited', 'is_deleted', 'is_pinned', 'pinned_at',
        ]
        read_only_fields = ['sender', 'timestamp']

    def get_reactions(self, obj):
        return obj.get_reactions()

    def get_tick_status(self, obj):
        request = self.context.get('request')
        if not request:
            return 'single'
        room = obj.room
        total_others = room.members.exclude(id=obj.sender_id).count()
        read_count = obj.read_by.exclude(id=obj.sender_id).count()
        return 'double' if read_count >= total_others else 'single'


class RoomSerializer(serializers.ModelSerializer):
    members = UserSerializer(many=True, read_only=True)
    member_ids = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), many=True, write_only=True, source='members'
    )
    last_message = serializers.SerializerMethodField()
    is_pinned = serializers.SerializerMethodField()

    class Meta:
        model = Room
        fields = ['id', 'name', 'room_type', 'members', 'member_ids', 'created_at', 'last_message', 'is_pinned']

    def get_last_message(self, obj):
        msg = obj.messages.last()
        return MessageSerializer(msg, context=self.context).data if msg else None

    def get_is_pinned(self, obj):
        request = self.context.get('request')
        if request:
            return obj.pinned_by.filter(id=request.user.id).exists()
        return False

    def create(self, validated_data):
        members = validated_data.pop('members', [])
        room = Room.objects.create(**validated_data)
        room.members.set(members)
        return room
