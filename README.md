#  Atmosfire — Real-Time Chat Application

![Python](https://img.shields.io/badge/Python-3.10%2B-blue?style=flat-square&logo=python)
![Django](https://img.shields.io/badge/Django-4.x-green?style=flat-square&logo=django)
![Django Channels](https://img.shields.io/badge/Django%20Channels-WebSocket-red?style=flat-square)
![WebRTC](https://img.shields.io/badge/WebRTC-Voice%20%26%20Video-orange?style=flat-square)
![Firebase](https://img.shields.io/badge/Firebase-FCM-yellow?style=flat-square&logo=firebase)
![License](https://img.shields.io/badge/License-MIT-purple?style=flat-square)

---

Atmosfire is a full-featured, real-time chat web application built with **Django REST Framework**, **Django Channels (WebSocket)**, and **WebRTC**. It supports private and group messaging, voice/video calls, file sharing, push notifications, and a dark/light theme — all in a clean, modern UI.

---

##  Table of Contents

- [Features](#-features)
- [Tech Stack](#-tech-stack)
- [Project Structure](#-project-structure)
- [Installation & Setup](#-installation--setup)
- [Environment Configuration](#-environment-configuration)
- [Running the Project](#-running-the-project)
- [API Endpoints](#-api-endpoints)
- [WebSocket Events](#-websocket-events)
- [WebRTC Call Flow](#-webrtc-call-flow)
- [Firebase Push Notifications](#-firebase-push-notifications)
- [Screenshots](#-screenshots)
- [Contributing](#-contributing)

---

## ✨ Features

###  Messaging
- Real-time private and group chat using WebSockets
- Message delivery with single (✓) and double (✓✓) read receipts
- File attachments (images, documents, videos)
- Voice message recording and playback (up to 2 minutes)
- Call history saved in chat (persists after page reload)

###  Voice & Video Calls
- One-on-one **audio calls** via WebRTC
- One-on-one **video calls** with Picture-in-Picture (local preview)
- Ringtone on incoming calls (both caller and receiver)
- Calling... / Ringing... status based on receiver online status
- Call controls: Mute, Camera On/Off, End Call
- Call timer during active call
- Missed / Ended call bubbles in chat (WhatsApp style)

###  Notifications
- In-app **toast notifications** (top-right, auto-dismiss in 5s)
- **Browser notifications** for new messages
- **Firebase Cloud Messaging (FCM)** push notifications (even when tab is closed)
- Incoming call notification with caller name

###  User Profile
- Profile photo upload (stored on server)
- Avatar displayed in sidebar, call popup, and contact info
- Initials fallback when no photo is set
- Click avatar to change photo anytime

###  UI/UX
- Dark Mode / Light Mode toggle (saved in localStorage)
- Responsive, modern design with Tailwind CSS
- Online/Offline presence indicator
- Sidebar with avatar + username side-by-side
- Typing-friendly input with Enter-to-send

###  Rooms
- Create private (one-on-one) or group chats
- Auto-fill room name from selected members
- Last message preview in sidebar

---

##  Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Django 4.x, Django REST Framework |
| Real-time | Django Channels, Redis (Channel Layer) |
| Voice/Video | WebRTC (RTCPeerConnection, ICE, STUN) |
| Push Notifications | Firebase Cloud Messaging (FCM) |
| Authentication | JWT (SimpleJWT) |
| Database | SQLite (dev) / PostgreSQL (prod) |
| Frontend | HTML, Tailwind CSS, Vanilla JavaScript |
| Media Storage | Django media files |

---

##  Project Structure

```
live_chat/                      # Django project root
├── live_chat/
│   ├── settings.py             # Project settings
│   ├── urls.py                 # Root URL config
│   ├── asgi.py                 # ASGI config (Channels)
│   ├── routing.py              # WebSocket routing
│   └── wsgi.py
├── chat/                       # Main chat app
│   ├── models.py               # Room, Message, UserProfile
│   ├── serializers.py          # DRF serializers
│   ├── views.py                # REST API views
│   ├── consumers.py            # WebSocket consumer
│   ├── urls.py                 # Chat API URLs
│   ├── routing.py              # App-level WS routing
│   ├── admin.py
│   ├── middleware.py           # JWT auth middleware for WS
│   ├── migrations/
│   └── templates/
│       └── chat/
│           ├── home.html       # Main chat UI (all features)
│           ├── login.html      # Login page
│           ├── signup.html     # Signup page
│           └── room.html       # Legacy room page
├── static/
│   └── firebase-messaging-sw.js  # FCM service worker
├── media/
│   └── chat_files/             # Uploaded files & voice messages
├── firebase-credentials.json   # Firebase admin SDK key
├── db.sqlite3
├── manage.py
└── README.md
```

---

##  Installation & Setup

### Prerequisites

- Python 3.10+
- Redis server (for Django Channels)
- Node.js (optional, for any frontend tooling)
- Firebase project (for push notifications)

### 1. Clone the repository

```bash
git clone https://github.com/yourusername/atmosfire.git
cd atmosfire
```

### 2. Create a virtual environment

```bash
python -m venv venv
source venv/bin/activate        # Linux/Mac
venv\Scripts\activate           # Windows
```

### 3. Install dependencies

```bash
pip install django
pip install djangorestframework
pip install django-channels
pip install channels-redis
pip install djangorestframework-simplejwt
pip install firebase-admin
pip install daphne
```

Or if a `requirements.txt` is present:

```bash
pip install -r requirements.txt
```

### 4. Start Redis

```bash

sudo service redis start


brew services start redis


docker run -d -p 6379:6379 redis

In `live_chat/settings.py`, configure these values:

```python
# Channel Layer (Redis)
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {
            "hosts": [("127.0.0.1", 6379)],
        },
    },
}

# Firebase credentials path
FIREBASE_CREDENTIALS_PATH = BASE_DIR / "firebase-credentials.json"

# Media files
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

Place your `firebase-credentials.json` (downloaded from Firebase Console) in the project root.







```bash
python manage.py migrate
python manage.py runserver
```

### Production (with Daphne for ASGI)

```bash
daphne -b 0.0.0.0 -p 8000 live_chat.asgi:application


Open your browser at: `http://127.0.0.1:8000/chat/`



##  API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/chat/api/register/` | Register new user |
| POST | `/chat/api/login/` | Login (returns JWT tokens) |
| POST | `/chat/api/token/refresh/` | Refresh access token |
| GET | `/chat/api/users/` | List all users |
| GET/POST | `/chat/api/rooms/` | List or create chat rooms |
| GET | `/chat/api/rooms/<id>/` | Get room details |
| GET | `/chat/api/rooms/<id>/messages/` | Get room messages |
| POST | `/chat/api/rooms/<id>/upload/` | Upload file/voice message |
| POST | `/chat/api/fcm-token/` | Save FCM push token |
| GET/POST | `/chat/api/profile/avatar/` | Get or update profile photo |

All endpoints (except register/login) require `Authorization: Bearer <access_token>` header.





Connect to: `ws://<host>/ws/chat/<room_id>/?token=<access_token>`

### Client → Server

| Event Type | Description |
|-----------|-------------|
| `message` | Send a text message |
| `read` | Mark a message as read |
| `call_request` | Initiate a voice/video call |
| `call_accept` | Accept incoming call |
| `call_reject` | Reject incoming call |
| `offer` | WebRTC offer (SDP) |
| `answer` | WebRTC answer (SDP) |
| `ice_candidate` | ICE candidate exchange |
| `call_end` | End active call |

### Server → Client

| Event Type | Description |
|-----------|-------------|
| `message` | New message received |
| `presence` | User online/offline update |
| `read_receipt` | Message read by recipient |
| `call_signal` | Forwarded call events |

---

##  WebRTC Call Flow

```
Caller                          Server (WS)                    Receiver
  |                                 |                               |
  |-- call_request ---------------->|-- call_request -------------->|
  |                                 |                   [popup + ringtone]
  |<-- call_accept -----------------|<-- call_accept ---------------|
  |                                 |                               |
  |-- offer (SDP) ----------------->|-- offer ---------------------->|
  |<-- answer (SDP) ----------------|<-- answer --------------------|
  |                                 |                               |
  |-- ice_candidate --------------->|-- ice_candidate ------------->|
  |<-- ice_candidate ---------------|<-- ice_candidate -------------|
  |                                 |                               |
  |=========== Audio / Video connected (peer-to-peer) ============|
  |                                 |                               |
  |-- call_end -------------------->|-- call_end ------------------>|
```

STUN servers used: `stun.l.google.com:19302`, `stun1.l.google.com:19302`

---

##  Firebase Push Notifications

1. Go to [Firebase Console](https://console.firebase.google.com/)
2. Create a project → Add a Web App
3. Enable **Cloud Messaging**
4. Download `firebase-credentials.json` (Service Account) → place in project root
5. Copy your `apiKey`, `messagingSenderId`, `appId`, `vapidKey` into `home.html`
6. The `firebase-messaging-sw.js` in `/static/` handles background notifications

Notifications are sent when:
- A new message arrives (FCM push)
- An incoming call is received (in-app toast + browser notification)
- A call is rejected (toast notification to caller)

---

##  Screenshots

| Feature | Description |
|---------|-------------|
|  Chat UI | Dark sidebar, message bubbles, read receipts |
|  Audio Call | Call bar with name, status, timer, mute/end |
|  Video Call | Full-screen video, PiP local preview |
|  Toast | Top-right notifications for messages and calls |
|  Profile | Avatar upload via sidebar or Settings menu |

---

##  Key Models

### `UserProfile`
Extends Django's `User` with: `avatar`, `is_online`, `last_seen`, `fcm_token`

### `Room`
Fields: `name`, `room_type` (private/group), `members` (M2M), `created_by`, `created_at`

### `Message`
Fields: `room`, `sender`, `content`, `file`, `file_type`, `timestamp`, `is_read`, `read_by` (M2M)

---

##  Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/your-feature`
3. Commit your changes: `git commit -m 'Add your feature'`
4. Push to the branch: `git push origin feature/your-feature`
5. Open a Pull Request

---

##  License

This project is licensed under the MIT License.

---

##  Author

Built with  using Django + WebRTC + Firebase

> For any issues or feature requests, please open a GitHub issue.

