package main

// The TechEmpower-style scenarios, on PostgreSQL: /te/plaintext, /te/json, /te/db, /te/queries, /te/fortunes, /te/updates.

import (
	"context"
	"fmt"
	"html/template"
	"math/rand/v2"
	"net/http"
	"os"
	"sort"
	"strconv"

	"github.com/jackc/pgx/v5/pgxpool"
)

type World struct {
	ID           int `json:"id"`
	RandomNumber int `json:"randomNumber"`
}

type Fortune struct {
	ID      int
	Message string
}

var (
	pg           *pgxpool.Pool
	fortunesTmpl = template.Must(template.New("fortunes").Parse(
		`<!DOCTYPE html><html><head><title>Fortunes</title></head><body><table><tr><th>id</th><th>message</th></tr>` +
			`{{range .}}<tr><td>{{.ID}}</td><td>{{.Message}}</td></tr>{{end}}</table></body></html>`))
)

func envOr(k, d string) string {
	if v := os.Getenv(k); v != "" {
		return v
	}
	return d
}

func openPG() {
	dsn := fmt.Sprintf("postgres://%s:%s@%s:%s/%s?pool_max_conns=32",
		envOr("PG_USER", "bench"), envOr("PG_PASSWORD", "bench"), envOr("PG_HOST", "postgres"),
		envOr("PG_PORT", "5432"), envOr("PG_DATABASE", "bench"))
	var err error
	pg, err = pgxpool.New(context.Background(), dsn)
	if err != nil {
		panic(err)
	}
}

func randomID() int { return rand.IntN(10000) + 1 }

// queryCount reads ?queries=N the way the TechEmpower rules say: anything else is 1, and at most 500.
func queryCount(r *http.Request) int {
	n, err := strconv.Atoi(r.URL.Query().Get("queries"))
	if err != nil || n < 1 {
		return 1
	}
	if n > 500 {
		return 500
	}
	return n
}

func registerTE(mux *http.ServeMux) {
	openPG()
	ctx := context.Background()

	mux.HandleFunc("GET /te/plaintext", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/plain")
		_, _ = w.Write([]byte("Hello, World!"))
	})

	mux.HandleFunc("GET /te/json", func(w http.ResponseWriter, r *http.Request) {
		writeJSON(w, 200, map[string]string{"message": "Hello, World!"})
	})

	mux.HandleFunc("GET /te/db", func(w http.ResponseWriter, r *http.Request) {
		var wd World
		wd.ID = randomID()
		if err := pg.QueryRow(ctx, "SELECT randomnumber FROM world WHERE id = $1", wd.ID).Scan(&wd.RandomNumber); err != nil {
			http.Error(w, err.Error(), 500)
			return
		}
		writeJSON(w, 200, wd)
	})

	mux.HandleFunc("GET /te/queries", func(w http.ResponseWriter, r *http.Request) {
		n := queryCount(r)
		out := make([]World, n)
		for i := range out {
			out[i].ID = randomID()
			if err := pg.QueryRow(ctx, "SELECT randomnumber FROM world WHERE id = $1", out[i].ID).Scan(&out[i].RandomNumber); err != nil {
				http.Error(w, err.Error(), 500)
				return
			}
		}
		writeJSON(w, 200, out)
	})

	mux.HandleFunc("GET /te/fortunes", func(w http.ResponseWriter, r *http.Request) {
		rows, err := pg.Query(ctx, "SELECT id, message FROM fortune")
		if err != nil {
			http.Error(w, err.Error(), 500)
			return
		}
		defer rows.Close()
		list := make([]Fortune, 0, 16)
		for rows.Next() {
			var f Fortune
			if err := rows.Scan(&f.ID, &f.Message); err != nil {
				http.Error(w, err.Error(), 500)
				return
			}
			list = append(list, f)
		}
		list = append(list, Fortune{ID: 0, Message: "Additional fortune added at request time."})
		sort.Slice(list, func(i, j int) bool { return list[i].Message < list[j].Message })
		w.Header().Set("Content-Type", "text/html; charset=utf-8")
		_ = fortunesTmpl.Execute(w, list)
	})

	mux.HandleFunc("GET /te/updates", func(w http.ResponseWriter, r *http.Request) {
		n := queryCount(r)
		out := make([]World, n)
		for i := range out {
			out[i].ID = randomID()
			if err := pg.QueryRow(ctx, "SELECT randomnumber FROM world WHERE id = $1", out[i].ID).Scan(&out[i].RandomNumber); err != nil {
				http.Error(w, err.Error(), 500)
				return
			}
			out[i].RandomNumber = randomID()
			if _, err := pg.Exec(ctx, "UPDATE world SET randomnumber = $1 WHERE id = $2", out[i].RandomNumber, out[i].ID); err != nil {
				http.Error(w, err.Error(), 500)
				return
			}
		}
		writeJSON(w, 200, out)
	})
}
