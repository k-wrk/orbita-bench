package com.bench;

// WebSockets of the benchmark: /ws/echo answers every message with the same message; /ws/sub joins the subscribers;
// POST /ws/publish sends its body to every subscriber and answers with their number.

import java.io.IOException;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Configuration;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.socket.CloseStatus;
import org.springframework.web.socket.TextMessage;
import org.springframework.web.socket.WebSocketSession;
import org.springframework.web.socket.config.annotation.EnableWebSocket;
import org.springframework.web.socket.config.annotation.WebSocketConfigurer;
import org.springframework.web.socket.config.annotation.WebSocketHandlerRegistry;
import org.springframework.web.socket.handler.ConcurrentWebSocketSessionDecorator;
import org.springframework.web.socket.handler.TextWebSocketHandler;

@Configuration
@EnableWebSocket
public class WsConfig implements WebSocketConfigurer {
    static final Set<WebSocketSession> SUBSCRIBERS = ConcurrentHashMap.newKeySet();

    @Override
    public void registerWebSocketHandlers(WebSocketHandlerRegistry registry) {
        registry.addHandler(new TextWebSocketHandler() {
            @Override
            protected void handleTextMessage(WebSocketSession session, TextMessage message) throws IOException {
                session.sendMessage(message);
            }
        }, "/ws/echo").setAllowedOrigins("*");

        registry.addHandler(new TextWebSocketHandler() {
            @Override
            public void afterConnectionEstablished(WebSocketSession session) {
                // one writer at a time on a session: the publishing thread and the container's own
                SUBSCRIBERS.add(new ConcurrentWebSocketSessionDecorator(session, 5000, 1 << 20));
            }

            @Override
            public void afterConnectionClosed(WebSocketSession session, CloseStatus status) {
                SUBSCRIBERS.removeIf(s -> s.getId().equals(session.getId()));
            }
        }, "/ws/sub").setAllowedOrigins("*");
    }
}

@RestController
class WsPublish {
    @PostMapping("/ws/publish")
    String publish(@RequestBody String body) {
        TextMessage message = new TextMessage(body);
        int n = 0;
        for (WebSocketSession s : WsConfig.SUBSCRIBERS) {
            try {
                s.sendMessage(message);
                n++;
            } catch (IOException e) {
                // a subscriber that went away is removed when its close arrives
            }
        }
        return Integer.toString(n);
    }
}
