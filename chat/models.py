from django.db import models
from django.contrib.auth.models import User


class UserProfile(models.Model):
    STATUS_CHOICES = [
        ('available', '🟢 Available'),
        ('busy', '🔴 Busy'),
        ('at_work', '💼 At Work'),
        ('sleeping', '😴 Sleeping'),
        ('do_not_disturb', '⛔ Do Not Disturb'),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    avatar = models.ImageField(upload_to='avatars/', null=True, blank=True)
    bio = models.CharField(max_length=150, blank=True)
    custom_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='available')
    is_online = models.BooleanField(default=False)
    fcm_token = models.CharField(max_length=255, blank=True)
    last_seen = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.user.username


class Room(models.Model):
    ROOM_TYPES = (('private', 'Private'), ('group', 'Group'))
    name = models.CharField(max_length=255, blank=True)
    room_type = models.CharField(max_length=10, choices=ROOM_TYPES, default='private')
    members = models.ManyToManyField(User, related_name='rooms')
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='created_rooms')
    created_at = models.DateTimeField(auto_now_add=True)
    pinned_by = models.ManyToManyField(User, related_name='pinned_rooms', blank=True)

    def __str__(self):
        return self.name or f"Room {self.id}"


class Message(models.Model):
    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='messages')
    content = models.TextField(blank=True)
    file = models.FileField(upload_to='chat_files/', null=True, blank=True)
    file_type = models.CharField(max_length=50, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    reply_to = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='replies')
    is_read = models.BooleanField(default=False)
    read_by = models.ManyToManyField(User, related_name='read_messages', blank=True)
    is_edited = models.BooleanField(default=False)
    is_deleted = models.BooleanField(default=False)
    is_pinned = models.BooleanField(default=False)
    pinned_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['timestamp']

    def __str__(self):
        return f"{self.sender.username}: {self.content[:50]}"

    def get_reactions(self):
        result = {}
        for r in self.reactions.select_related('user'):
            result.setdefault(r.emoji, []).append(r.user.username)
        return result


class MessageReaction(models.Model):
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name='reactions')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    emoji = models.CharField(max_length=10)

    class Meta:
        unique_together = ('message', 'user', 'emoji')
