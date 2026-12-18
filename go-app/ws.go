package main

// WebSockets of the benchmark: /ws/echo answers every message with the same message; /ws/sub joins the subscribers;
// POST /ws/publish sends its body to every subscriber and answers with their number. Same endpoints on every stack.

import (
	"io"
	"net/http"
	"strconv"
	"sync"

	"github.com/gorilla/websocket"
)

var upgrader = websocket.Upgrader{
	ReadBufferSize:  1024,
	WriteBufferSize: 1024,
	CheckOrigin:     func(*http.Request) bool { return true },
}

type subscriber struct {
	conn *websocket.Conn
	mu   sync.Mutex // one writer at a time
}

var (
	subsMu sync.RWMutex
	subs   = map[*subscriber]struct{}{}
)

func registerWS(mux *http.ServeMux) {
	mux.HandleFunc("GET /ws/echo", func(w http.ResponseWriter, r *http.Request) {
		c, err := upgrader.Upgrade(w, r, nil)
		if err != nil {
			return
		}
		defer c.Close()
		for {
			t, msg, err := c.ReadMessage()
			if err != nil {
				return
			}
			if err := c.WriteMessage(t, msg); err != nil {
				return
			}
		}
	})

	mux.HandleFunc("GET /ws/sub", func(w http.ResponseWriter, r *http.Request) {
		c, err := upgrader.Upgrade(w, r, nil)
		if err != nil {
			return
		}
		s := &subscriber{conn: c}
		subsMu.Lock()
		subs[s] = struct{}{}
		subsMu.Unlock()
		defer func() {
			subsMu.Lock()
			delete(subs, s)
			subsMu.Unlock()
			c.Close()
		}()
		for {
			if _, _, err := c.ReadMessage(); err != nil {
				return
			}
		}
	})

	mux.HandleFunc("POST /ws/publish", func(w http.ResponseWriter, r *http.Request) {
		body, _ := io.ReadAll(r.Body)
		subsMu.RLock()
		list := make([]*subscriber, 0, len(subs))
		for s := range subs {
			list = append(list, s)
		}
		subsMu.RUnlock()
		for _, s := range list {
			s.mu.Lock()
			_ = s.conn.WriteMessage(websocket.TextMessage, body)
			s.mu.Unlock()
		}
		w.Header().Set("Content-Type", "text/plain")
		_, _ = w.Write([]byte(strconv.Itoa(len(list))))
	})
}
