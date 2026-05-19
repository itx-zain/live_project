import json
import html
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth.models import User
from .models import Room, Message, UserProfile, MessageReaction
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
            content = html.escape(data.get('content', '').strip())
            reply_to_id = data.get('reply_to_id')
            message = await self.save_message(content, reply_to_id)
            reply_to = await self.get_reply_to(reply_to_id)
            await self.channel_layer.group_send(self.room_group_name, {
                'type': 'chat_message',
                'message_id': message.id,
                'content': content,
                'sender_id': self.user.id,
                'username': self.user.username,
                'timestamp': str(message.timestamp),
                'reply_to': reply_to,
            })
            await self.send_push_notifications(message)

        elif msg_type == 'read':
            message_id = data.get('message_id')
            all_read = await self.mark_read(message_id)
            await self.channel_layer.group_send(self.room_group_name, {
                'type': 'read_receipt',
                'message_id': message_id,
                'user_id': self.user.id,
                'username': self.user.username,
                'all_read': all_read,
            })

        elif msg_type == 'typing':
            await self.channel_layer.group_send(self.room_group_name, {
                'type': 'typing_event',
                'user_id': self.user.id,
                'username': self.user.username,
                'is_typing': data.get('is_typing', False),
            })

        elif msg_type == 'reaction':
            message_id = data.get('message_id')
            emoji = data.get('emoji', '')
            reactions = await self.toggle_reaction(message_id, emoji)
            await self.channel_layer.group_send(self.room_group_name, {
                'type': 'reaction_update',
                'message_id': message_id,
                'reactions': reactions,
            })

        elif msg_type == 'delete_message':
            message_id = data.get('message_id')
            success = await self.delete_message(message_id)
            if success:
                await self.channel_layer.group_send(self.room_group_name, {
                    'type': 'message_deleted',
                    'message_id': message_id,
                    'sender_id': self.user.id,
                })

        elif msg_type == 'edit_message':
            message_id = data.get('message_id')
            content = html.escape(data.get('content', '').strip())
            success = await self.edit_message(message_id, content)
            if success:
                await self.channel_layer.group_send(self.room_group_name, {
                    'type': 'message_edited',
                    'message_id': message_id,
                    'content': content,
                    'sender_id': self.user.id,
                })

        elif msg_type == 'pin_message':
            message_id = data.get('message_id')
            result = await self.toggle_pin_message(message_id)
            if result is not None:
                await self.channel_layer.group_send(self.room_group_name, {
                    'type': 'message_pinned',
                    'message_id': message_id,
                    'pinned': result['is_pinned'],
                    'pinned_at': result['pinned_at'],
                    'content': result['content'],
                    'sender_username': result['sender_username'],
                    'username': self.user.username,
                })

        elif msg_type == 'call_end':
            call_type = data.get('call_type', 'audio')
            duration = data.get('duration', 0)
            content = f'📞 Voice call • {self._format_duration(duration)}' if call_type == 'audio' else f'📹 Video call • {self._format_duration(duration)}'
            msg = await self.save_message(content)
            payload = dict(data)
            payload['type'] = 'call_signal'
            payload['sender_id'] = self.user.id
            payload['username'] = self.user.username
            payload['original_type'] = 'call_end'
            payload['message_id'] = msg.id
            payload['timestamp'] = str(msg.timestamp)
            payload['content'] = content
            await self.channel_layer.group_send(self.room_group_name, payload)

        elif msg_type == 'call_reject':
            call_type = data.get('call_type', 'audio')
            content = '📞 Voice call • No answer' if call_type == 'audio' else '📹 Video call • No answer'
            msg = await self.save_message(content)
            payload = dict(data)
            payload['type'] = 'call_signal'
            payload['sender_id'] = self.user.id
            payload['username'] = self.user.username
            payload['original_type'] = 'call_reject'
            payload['message_id'] = msg.id
            payload['timestamp'] = str(msg.timestamp)
            payload['content'] = content
            await self.channel_layer.group_send(self.room_group_name, payload)

        elif msg_type in ('call_request', 'call_accept', 'offer', 'answer', 'ice_candidate'):
            payload = dict(data)
            payload['type'] = 'call_signal'
            payload['sender_id'] = self.user.id
            payload['username'] = self.user.username
            payload['original_type'] = msg_type
            await self.channel_layer.group_send(self.room_group_name, payload)

    # ── EVENT HANDLERS ──

    async def chat_message(self, event):
        await self.send(text_data=json.dumps({
            'type': 'message',
            'message_id': event['message_id'],
            'content': event['content'],
            'file': event.get('file'),
            'file_type': event.get('file_type', ''),
            'sender_id': event['sender_id'],
            'username': event['username'],
            'timestamp': event['timestamp'],
            'reply_to': event.get('reply_to'),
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
            'all_read': event.get('all_read', False),
        }))

    async def typing_event(self, event):
        await self.send(text_data=json.dumps({
            'type': 'typing',
            'user_id': event['user_id'],
            'username': event['username'],
            'is_typing': event['is_typing'],
        }))

    async def reaction_update(self, event):
        await self.send(text_data=json.dumps({
            'type': 'reaction_update',
            'message_id': event['message_id'],
            'reactions': event['reactions'],
        }))

    async def message_deleted(self, event):
        await self.send(text_data=json.dumps({
            'type': 'message_deleted',
            'message_id': event['message_id'],
            'sender_id': event['sender_id'],
        }))

    async def message_edited(self, event):
        await self.send(text_data=json.dumps({
            'type': 'message_edited',
            'message_id': event['message_id'],
            'content': event['content'],
            'sender_id': event['sender_id'],
        }))

    async def message_pinned(self, event):
        await self.send(text_data=json.dumps({
            'type': 'message_pinned',
            'message_id': event['message_id'],
            'pinned': event['pinned'],
            'pinned_at': event.get('pinned_at'),
            'content': event.get('content', ''),
            'sender_username': event.get('sender_username', ''),
            'username': event['username'],
        }))

    async def call_signal(self, event):
        msg = dict(event)
        msg['type'] = event['original_type']
        msg.pop('original_type', None)
        await self.send(text_data=json.dumps(msg))

    # ── DB HELPERS ──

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
    def save_message(self, content, reply_to_id=None):
        return Message.objects.create(
            room_id=self.room_id,
            sender=self.user,
            content=content,
            reply_to_id=reply_to_id,
        )

    @database_sync_to_async
    def get_reply_to(self, reply_to_id):
        if not reply_to_id:
            return None
        try:
            msg = Message.objects.select_related('sender').get(id=reply_to_id)
            return {'id': msg.id, 'content': msg.content, 'sender_username': msg.sender.username}
        except Message.DoesNotExist:
            return None

    @database_sync_to_async
    def mark_read(self, message_id):
        try:
            msg = Message.objects.get(id=message_id, room_id=self.room_id)
            msg.read_by.add(self.user)
            msg.is_read = True
            msg.save()
            room = Room.objects.get(id=self.room_id)
            total_others = room.members.exclude(id=msg.sender_id).count()
            read_count = msg.read_by.exclude(id=msg.sender_id).count()
            return read_count >= total_others
        except (Message.DoesNotExist, Room.DoesNotExist):
            return False

    @database_sync_to_async
    def toggle_reaction(self, message_id, emoji):
        try:
            msg = Message.objects.get(id=message_id, room_id=self.room_id)
            reaction, created = MessageReaction.objects.get_or_create(
                message=msg, user=self.user, emoji=emoji
            )
            if not created:
                reaction.delete()
            return msg.get_reactions()
        except Message.DoesNotExist:
            return {}

    @database_sync_to_async
    def delete_message(self, message_id):
        try:
            msg = Message.objects.get(id=message_id, sender=self.user, room_id=self.room_id)
            msg.is_deleted = True
            msg.content = ''
            msg.save()
            return True
        except Message.DoesNotExist:
            return False

    @database_sync_to_async
    def edit_message(self, message_id, content):
        try:
            msg = Message.objects.get(id=message_id, sender=self.user, room_id=self.room_id)
            msg.content = content
            msg.is_edited = True
            msg.save()
            return True
        except Message.DoesNotExist:
            return False

    @database_sync_to_async
    def toggle_pin_message(self, message_id):
        from django.utils import timezone
        try:
            msg = Message.objects.select_related('sender').get(id=message_id, room_id=self.room_id)
            msg.is_pinned = not msg.is_pinned
            msg.pinned_at = timezone.now() if msg.is_pinned else None
            msg.save()
            return {
                'is_pinned': msg.is_pinned,
                'pinned_at': str(msg.pinned_at) if msg.pinned_at else None,
                'content': msg.content,
                'sender_username': msg.sender.username,
            }
        except Message.DoesNotExist:
            return None

    @database_sync_to_async
    def set_online(self, status):
        UserProfile.objects.filter(user=self.user).update(is_online=status)

    def _format_duration(self, seconds):
        try:
            seconds = int(seconds)
            m, s = divmod(seconds, 60)
            return f'{m}:{s:02d}'
        except:
            return 'Ended'

    @database_sync_to_async
    def get_room_members_tokens(self):
        try:
            room = Room.objects.get(id=self.room_id)
            profiles = UserProfile.objects.filter(
                user__in=room.members.exclude(id=self.user.id)
            ).exclude(fcm_token='')
            return [p.fcm_token for p in profiles if p.fcm_token]
        except Room.DoesNotExist:
            return []

    async def send_push_notifications(self, message):
        if not firebase_admin._apps:
            return
        tokens = await self.get_room_members_tokens()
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
        except Exception as e:
            print(f'[FCM] Exception: {e}')
