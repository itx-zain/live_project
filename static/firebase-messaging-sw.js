importScripts('https://www.gstatic.com/firebasejs/10.12.0/firebase-app-compat.js');
importScripts('https://www.gstatic.com/firebasejs/10.12.0/firebase-messaging-compat.js');

firebase.initializeApp({
    apiKey: "AIzaSyBjO51yW-NPzGWrGnm5x8gFsB222tKxyJI",
    authDomain: "testing-ecb41.firebaseapp.com",
    projectId: "testing-ecb41",
    storageBucket: "testing-ecb41.firebasestorage.app",
    messagingSenderId: "260370935778",
    appId: "1:260370935778:web:9cee29afd5ddaea5a7d3bb"
});

const messaging = firebase.messaging();

messaging.onBackgroundMessage(function(payload) {
    const title = payload.notification ? payload.notification.title : payload.data.title;
    const body = payload.notification ? payload.notification.body : payload.data.body;
    self.registration.showNotification(title, {
        body: body,
        icon: '/static/icon.png'
    });
});
