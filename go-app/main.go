package main

import (
	"crypto/sha256"
	"database/sql"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"html/template"
	"log"
	"net/http"
	"os"
	"strconv"
	"strings"
	"sync"
	"time"

	_ "github.com/mattn/go-sqlite3"
)

type User struct {
	ID    int    `json:"id"`
	Name  string `json:"name"`
	Email string `json:"email"`
	Role  string `json:"role"`
}

type Post struct {
	ID     int    `json:"id"`
	Title  string `json:"title"`
	Tag    string `json:"tag"`
	Views  int    `json:"views"`
	Author string `json:"author"`
}

type StatRow struct {
	Tag        string  `json:"tag"`
	PostCount  int     `json:"post_count"`
	TotalViews int     `json:"total_views"`
	AvgViews   float64 `json:"avg_views"`
}

type OrderReq struct {
	UserID   int     `json:"user_id"`
	Item     string  `json:"item"`
	Quantity int     `json:"quantity"`
	Total    float64 `json:"total"`
}

type HashRecord struct {
	ID      any    `json:"id"`
	Payload string `json:"payload"`
}

type HashReq struct {
	Records []HashRecord `json:"records"`
}

var (
	db        *sql.DB
	writeMu   sync.Mutex
	cacheMu   sync.RWMutex
	statsData []StatRow
	statsExp  time.Time
	ssrTmpl   *template.Template
)

const ssrHTML = `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>{{.Title}}</title>
  <style>
    body { font-family: system-ui, sans-serif; margin: 2rem; color: #111; }
    table { border-collapse: collapse; width: 100%; }
    th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }
    .badge { background: #eef; padding: 2px 6px; border-radius: 4px; font-size: 12px; }
  </style>
</head>
<body>
  <header><h1>{{.Title}}</h1></header>
  <main>
    <section>
      <p>Rendered <strong>{{.Total}}</strong> posts with Go 1.24.</p>
      <table>
        <thead><tr><th>ID</th><th>Title</th><th>Author</th><th>Tag</th><th>Views</th></tr></thead>
        <tbody>
          {{range .Posts}}
          <tr>
            <td>{{.ID}}</td>
            <td>{{.Title}}</td>
            <td>{{.Author}}</td>
            <td><span class="badge">{{.Tag}}</span></td>
            <td>{{.Views}}</td>
          </tr>
          {{else}}
          <tr><td colspan="5">No posts found.</td></tr>
          {{end}}
        </tbody>
      </table>
    </section>
  </main>
</body>
</html>`

func writeJSON(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(v)
}

func computeStats() ([]StatRow, error) {
	rows, err := db.Query(`
		SELECT tag, COUNT(*) AS post_count, SUM(views) AS total_views, ROUND(AVG(views), 2) AS avg_views
		FROM posts
		GROUP BY tag
		ORDER BY total_views DESC`)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var out []StatRow
	for rows.Next() {
		var r StatRow
		if err := rows.Scan(&r.Tag, &r.PostCount, &r.TotalViews, &r.AvgViews); err != nil {
			return nil, err
		}
		out = append(out, r)
	}
	return out, nil
}

func main() {
	dbPath := os.Getenv("BENCH_DB")
	if dbPath == "" {
		dbPath = "/data/bench.db"
	}
	var err error
	db, err = sql.Open("sqlite3", dbPath+"?_journal_mode=WAL&_synchronous=NORMAL&_busy_timeout=5000&_foreign_keys=ON")
	if err != nil {
		log.Fatal(err)
	}
	db.SetMaxOpenConns(8)
	db.SetMaxIdleConns(8)

	ssrTmpl = template.Must(template.New("ssr").Parse(ssrHTML))

	mux := http.NewServeMux()
	registerTE(mux)
	registerWS(mux)

	mux.HandleFunc("GET /api/ping", func(w http.ResponseWriter, r *http.Request) {
		writeJSON(w, 200, map[string]any{"ok": true, "stack": "go"})
	})

	mux.HandleFunc("GET /api/users/{id}", func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("X-Api-Key") != "bench-secret" {
			writeJSON(w, 401, map[string]string{"error": "unauthorized"})
			return
		}
		id, err := strconv.Atoi(r.PathValue("id"))
		if err != nil {
			writeJSON(w, 400, map[string]string{"error": "invalid id"})
			return
		}
		var u User
		err = db.QueryRow("SELECT id, name, email, role FROM users WHERE id = ? LIMIT 1", id).
			Scan(&u.ID, &u.Name, &u.Email, &u.Role)
		if err == sql.ErrNoRows {
			writeJSON(w, 404, map[string]string{"error": "not found"})
			return
		} else if err != nil {
			writeJSON(w, 500, map[string]string{"error": err.Error()})
			return
		}
		writeJSON(w, 200, u)
	})

	mux.HandleFunc("GET /api/posts", func(w http.ResponseWriter, r *http.Request) {
		q := r.URL.Query()
		page, _ := strconv.Atoi(q.Get("page"))
		if page < 1 {
			page = 1
		}
		limit, _ := strconv.Atoi(q.Get("limit"))
		if limit < 1 {
			limit = 20
		} else if limit > 100 {
			limit = 100
		}
		tag := q.Get("tag")
		if tag == "" {
			tag = "rust"
		}
		offset := (page - 1) * limit

		rows, err := db.Query(`
			SELECT p.id, p.title, p.tag, p.views, u.name AS author
			FROM posts p
			INNER JOIN users u ON u.id = p.user_id
			WHERE p.tag = ?
			ORDER BY p.id DESC
			LIMIT ? OFFSET ?`, tag, limit, offset)
		if err != nil {
			writeJSON(w, 500, map[string]string{"error": err.Error()})
			return
		}
		defer rows.Close()
		items := make([]Post, 0, limit)
		for rows.Next() {
			var p Post
			if err := rows.Scan(&p.ID, &p.Title, &p.Tag, &p.Views, &p.Author); err != nil {
				writeJSON(w, 500, map[string]string{"error": err.Error()})
				return
			}
			items = append(items, p)
		}
		writeJSON(w, 200, map[string]any{
			"page": page, "limit": limit, "tag": tag, "count": len(items), "items": items,
		})
	})

	mux.HandleFunc("POST /api/orders", func(w http.ResponseWriter, r *http.Request) {
		var body OrderReq
		if err := json.NewDecoder(r.Body).Decode(&body); err != nil {
			writeJSON(w, 400, map[string]string{"error": "invalid json"})
			return
		}
		if body.UserID < 1 || strings.TrimSpace(body.Item) == "" || body.Quantity < 1 || body.Total < 0 {
			writeJSON(w, 422, map[string]string{"error": "validation failed"})
			return
		}
		writeMu.Lock()
		res, err := db.Exec(
			"INSERT INTO orders (user_id, item, quantity, total, created_at) VALUES (?, ?, ?, ?, datetime('now'))",
			body.UserID, body.Item, body.Quantity, body.Total,
		)
		writeMu.Unlock()
		if err != nil {
			writeJSON(w, 500, map[string]string{"error": err.Error()})
			return
		}
		id, _ := res.LastInsertId()
		writeJSON(w, 201, map[string]any{"id": id, "status": "created"})
	})

	mux.HandleFunc("GET /api/stats", func(w http.ResponseWriter, r *http.Request) {
		nocache := r.URL.Query().Get("nocache") == "1"
		var stats []StatRow
		var err error
		if nocache {
			stats, err = computeStats()
		} else {
			cacheMu.RLock()
			valid := statsData != nil && time.Now().Before(statsExp)
			if valid {
				stats = statsData
			}
			cacheMu.RUnlock()
			if !valid {
				stats, err = computeStats()
				if err == nil {
					cacheMu.Lock()
					statsData = stats
					statsExp = time.Now().Add(60 * time.Second)
					cacheMu.Unlock()
				}
			}
		}
		if err != nil {
			writeJSON(w, 500, map[string]string{"error": err.Error()})
			return
		}
		writeJSON(w, 200, map[string]any{"cached": !nocache, "stats": stats})
	})

	mux.HandleFunc("POST /api/hash", func(w http.ResponseWriter, r *http.Request) {
		var body HashReq
		if err := json.NewDecoder(r.Body).Decode(&body); err != nil || body.Records == nil {
			writeJSON(w, 400, map[string]string{"error": "invalid payload"})
			return
		}
		acc := ""
		for _, rec := range body.Records {
			sum := sha256.Sum256([]byte(fmt.Sprintf("%s%v:%s", acc, rec.ID, rec.Payload)))
			acc = hex.EncodeToString(sum[:])
		}
		writeJSON(w, 200, map[string]any{"count": len(body.Records), "digest": acc})
	})

	mux.HandleFunc("GET /ssr", func(w http.ResponseWriter, r *http.Request) {
		limit, _ := strconv.Atoi(r.URL.Query().Get("limit"))
		if limit < 1 {
			limit = 50
		} else if limit > 100 {
			limit = 100
		}
		rows, err := db.Query(`
			SELECT p.id, p.title, p.tag, p.views, u.name AS author
			FROM posts p
			INNER JOIN users u ON u.id = p.user_id
			ORDER BY p.id DESC
			LIMIT ?`, limit)
		if err != nil {
			http.Error(w, err.Error(), 500)
			return
		}
		defer rows.Close()
		posts := make([]Post, 0, limit)
		for rows.Next() {
			var p Post
			if err := rows.Scan(&p.ID, &p.Title, &p.Tag, &p.Views, &p.Author); err != nil {
				http.Error(w, err.Error(), 500)
				return
			}
			posts = append(posts, p)
		}
		w.Header().Set("Content-Type", "text/html; charset=utf-8")
		_ = ssrTmpl.Execute(w, map[string]any{
			"Title": "Go SSR Benchmark",
			"Total": len(posts),
			"Posts": posts,
		})
	})

	log.Println("Go benchmark server listening on :8080")
	log.Fatal(http.ListenAndServe(":8080", mux))
}
