import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth.models import User
from .models import Room, Message, UserProfile
import firebase_admin
from firebase_admin import credentials, messaging
from django.conf import settings
import os


def init_firebase():
    if not firebase_admin._apps and os.path.exists(settings.FIREBASE_CREDENTIALS_PATH):
        cred = credentials.Certificate(str(settings.FIREBASE_CREDENTIALS_PATH))
        firebase_admin.initialize_app(cred)


init_firebase()


class ChatConsumer(AsyncWebsocketConsumer):

    async def connect(self):
        self.room_id = int(self.scope['url_route']['kwargs']['room_id'])
        self.room_group_name = f'chat_{self.room_id}'
        self.user = self.scope['user']
        self.presence_group = f'presence_{self.user.id if self.user.is_authenticated else ""}'

        if not self.user.is_authenticated:
            await self.close()
            return

        self.presence_group = f'presence_{self.user.id}'
        await self.channel_layer.group_add(self.room_group_name, self.channel_name)
        await self.channel_layer.group_add(self.presence_group, self.channel_name)
        await self.set_online(True)
        await self.accept()

        
        await self.broadcast_presence(True)

    async def disconnect(self, close_code):
        if not hasattr(self, 'user') or not self.user.is_authenticated:
            return
        await self.set_online(False)
        await self.broadcast_presence(False)
        await self.channel_layer.group_discard(self.room_group_name, self.channel_name)
        await self.channel_layer.group_discard(self.presence_group, self.channel_name)

    async def receive(self, text_data):
        data = json.loads(text_data)
        msg_type = data.get('type', 'message')

        if msg_type == 'message':
            content = data.get('content', '')
            message = await self.save_message(content)
            await self.channel_layer.group_send(self.room_group_name, {
                'type': 'chat_message',
                'message_id': message.id,
                'content': content,
                'sender_id': self.user.id,
                'username': self.user.username,
                'timestamp': str(message.timestamp),
            })
            await self.send_push_notifications(message)

        elif msg_type == 'read':
            message_id = data.get('message_id')
            await self.mark_read(message_id)
            await self.channel_layer.group_send(self.room_group_name, {
                'type': 'read_receipt',
                'message_id': message_id,
                'user_id': self.user.id,
                'username': self.user.username,
            })

    async def chat_message(self, event):
        await self.send(text_data=json.dumps({
            'type': 'message',
            'message_id': event['message_id'],
            'content': event['content'],
            'sender_id': event['sender_id'],
            'username': event['username'],
            'timestamp': event['timestamp'],
        }))

    async def presence_update(self, event):
        await self.send(text_data=json.dumps({
            'type': 'presence',
            'user_id': event['user_id'],
            'username': event['username'],
            'is_online': event['is_online'],
        }))

    async def read_receipt(self, event):
        await self.send(text_data=json.dumps({
            'type': 'read_receipt',
            'message_id': event['message_id'],
            'user_id': event['user_id'],
            'username': event['username'],
        }))

    async def broadcast_presence(self, is_online):
        room_ids = await self.get_user_room_ids()
        for rid in room_ids:
            await self.channel_layer.group_send(f'chat_{rid}', {
                'type': 'presence_update',
                'user_id': self.user.id,
                'username': self.user.username,
                'is_online': is_online,
            })

    @database_sync_to_async
    def get_user_room_ids(self):
        return list(Room.objects.filter(members=self.user).values_list('id', flat=True))

    @database_sync_to_async
    def save_message(self, content):
        return Message.objects.create(room_id=self.room_id, sender=self.user, content=content)

    @database_sync_to_async
    def mark_read(self, message_id):
        try:
            msg = Message.objects.get(id=message_id)
            msg.read_by.add(self.user)
            msg.is_read = True
            msg.save()
        except Message.DoesNotExist:
            pass

    @database_sync_to_async
    def set_online(self, status):
        UserProfile.objects.filter(user=self.user).update(is_online=status)

    @database_sync_to_async
    def get_room_members_tokens(self):
        try:
            room = Room.objects.get(id=self.room_id)
            profiles = UserProfile.objects.filter(
                user__in=room.members.exclude(id=self.user.id)
            ).exclude(fcm_token='')
            tokens = []
            for p in profiles:
                if p.fcm_token:
                    tokens.append(p.fcm_token)
            return tokens
        except Room.DoesNotExist:
            return []

    async def send_push_notifications(self, message):
        if not firebase_admin._apps:
            print('[FCM] Firebase not initialized')
            return
        tokens = await self.get_room_members_tokens()
        print(f'[FCM] Sending to {len(tokens)} tokens: {tokens}')
        if not tokens:
            return
        try:
            result = messaging.send_each_for_multicast(
                messaging.MulticastMessage(
                    notification=messaging.Notification(
                        title=self.user.username,
                        body=message.content[:100],
                    ),
                    tokens=list(tokens),
                )
            )
            print(f'[FCM] Success: {result.success_count}, Failed: {result.failure_count}')
            for i, resp in enumerate(result.responses):
                if not resp.success:
                    print(f'[FCM] Token {i} failed: {resp.exception}')
        except Exception as e:
            print(f'[FCM] Exception: {e}')
