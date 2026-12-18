// wsbench: a WebSocket load client for the benchmark, with the standard library only (RFC 6455 text frames written by hand).
//
//	wsbench idle   -url ws://host:port/ws/echo -n 5000 -hold 20s
//	wsbench echo   -url ws://host:port/ws/echo -n 64 -duration 15s
//	wsbench fanout -url ws://host:port/ws/sub -publish http://host:port/ws/publish -n 100 -count 200 [-subscribe '{"action":"subscribe","channel":"public:bench"}']
//	wsbench connect -url ws://host:port/ws/echo -n 64 -duration 10s
//
// Every mode prints one JSON object on the last line of standard output.
package main

import (
	"bufio"
	"bytes"
	"crypto/rand"
	"encoding/base64"
	"encoding/binary"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"net"
	"net/http"
	"net/url"
	"os"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

var seqRe = regexp.MustCompile(`seq\\?":(\d+)`)

type conn struct {
	c net.Conn
	r *bufio.Reader
}

func dial(raw string) (*conn, error) {
	u, err := url.Parse(raw)
	if err != nil {
		return nil, err
	}
	host := u.Host
	if !strings.Contains(host, ":") {
		host += ":80"
	}
	c, err := net.DialTimeout("tcp", host, 10*time.Second)
	if err != nil {
		return nil, err
	}
	key := make([]byte, 16)
	_, _ = rand.Read(key)
	path := u.RequestURI()
	req := fmt.Sprintf("GET %s HTTP/1.1\r\nHost: %s\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n",
		path, u.Host, base64.StdEncoding.EncodeToString(key))
	_ = c.SetDeadline(time.Now().Add(10 * time.Second))
	if _, err := c.Write([]byte(req)); err != nil {
		c.Close()
		return nil, err
	}
	r := bufio.NewReaderSize(c, 4096)
	status, err := r.ReadString('\n')
	if err != nil || !strings.Contains(status, "101") {
		c.Close()
		return nil, fmt.Errorf("handshake: %q %v", status, err)
	}
	for {
		line, err := r.ReadString('\n')
		if err != nil {
			c.Close()
			return nil, err
		}
		if line == "\r\n" {
			break
		}
	}
	_ = c.SetDeadline(time.Time{})
	return &conn{c: c, r: r}, nil
}

func (w *conn) send(msg []byte) error {
	n := len(msg)
	hdr := []byte{0x81}
	switch {
	case n < 126:
		hdr = append(hdr, 0x80|byte(n))
	case n < 65536:
		hdr = append(hdr, 0x80|126, byte(n>>8), byte(n))
	default:
		hdr = append(hdr, 0x80|127)
		hdr = binary.BigEndian.AppendUint64(hdr, uint64(n))
	}
	mask := make([]byte, 4)
	_, _ = rand.Read(mask)
	hdr = append(hdr, mask...)
	out := make([]byte, n)
	for i := range msg {
		out[i] = msg[i] ^ mask[i%4]
	}
	_, err := w.c.Write(append(hdr, out...))
	return err
}

// recv returns the next text or binary message; pings are answered, a close ends with io.EOF.
func (w *conn) recv() ([]byte, error) {
	for {
		b0, err := w.r.ReadByte()
		if err != nil {
			return nil, err
		}
		b1, err := w.r.ReadByte()
		if err != nil {
			return nil, err
		}
		op := b0 & 0x0f
		n := uint64(b1 & 0x7f)
		switch n {
		case 126:
			var b [2]byte
			if _, err := io.ReadFull(w.r, b[:]); err != nil {
				return nil, err
			}
			n = uint64(binary.BigEndian.Uint16(b[:]))
		case 127:
			var b [8]byte
			if _, err := io.ReadFull(w.r, b[:]); err != nil {
				return nil, err
			}
			n = binary.BigEndian.Uint64(b[:])
		}
		payload := make([]byte, n)
		if _, err := io.ReadFull(w.r, payload); err != nil {
			return nil, err
		}
		switch op {
		case 0x1, 0x2, 0x0:
			return payload, nil
		case 0x8:
			return nil, io.EOF
		case 0x9:
			// a pong carries the ping's payload, masked like every client frame
			mask := []byte{1, 2, 3, 4}
			frame := []byte{0x8a, 0x80 | byte(len(payload))}
			frame = append(frame, mask...)
			for i := range payload {
				frame = append(frame, payload[i]^mask[i%4])
			}
			_, _ = w.c.Write(frame)
		}
	}
}

func pct(xs []float64, p float64) float64 {
	if len(xs) == 0 {
		return 0
	}
	sort.Float64s(xs)
	i := int(float64(len(xs)-1) * p)
	return xs[i]
}

func emit(v map[string]any) {
	b, _ := json.Marshal(v)
	fmt.Println(string(b))
}

func main() {
	if len(os.Args) < 2 {
		fmt.Fprintln(os.Stderr, "usage: wsbench idle|echo|fanout|connect [flags]")
		os.Exit(2)
	}
	mode := os.Args[1]
	fs := flag.NewFlagSet(mode, flag.ExitOnError)
	target := fs.String("url", "ws://127.0.0.1:8081/ws/echo", "WebSocket URL")
	publish := fs.String("publish", "", "fanout: HTTP URL that publishes one message to every subscriber")
	subscribe := fs.String("subscribe", "", "fanout: first message each subscriber sends, if the server needs one")
	n := fs.Int("n", 64, "connections")
	hold := fs.Duration("hold", 20*time.Second, "idle: how long to hold the connections")
	dur := fs.Duration("duration", 15*time.Second, "echo, connect: how long to run")
	count := fs.Int("count", 200, "fanout: messages published")
	gap := fs.Duration("gap", 50*time.Millisecond, "fanout: pause between publishes")
	size := fs.Int("size", 64, "echo: payload bytes")
	total := fs.Int("total", 5000, "connect: connections to open and close")
	ramp := fs.Duration("ramp", 2*time.Millisecond, "idle, fanout: pause between opening connections")
	_ = fs.Parse(os.Args[2:])

	switch mode {
	case "idle":
		var ok, failed atomic.Int64
		var mu sync.Mutex
		var conns []*conn
		start := time.Now()
		var wg sync.WaitGroup
		sem := make(chan struct{}, 256)
		for i := 0; i < *n; i++ {
			wg.Add(1)
			sem <- struct{}{}
			go func() {
				defer wg.Done()
				defer func() { <-sem }()
				c, err := dial(*target)
				if err != nil {
					failed.Add(1)
					return
				}
				ok.Add(1)
				mu.Lock()
				conns = append(conns, c)
				mu.Unlock()
			}()
			time.Sleep(*ramp)
		}
		wg.Wait()
		connectSecs := time.Since(start).Seconds()
		// held: the connections still open at the end, found out by a ping-pong round on a sample
		time.Sleep(*hold)
		alive := 0
		for _, c := range conns {
			_ = c.c.SetReadDeadline(time.Now().Add(time.Millisecond))
			one := make([]byte, 1)
			if _, err := c.c.Read(one); err != nil {
				var ne net.Error
				if errors.As(err, &ne) && ne.Timeout() {
					alive++
				}
			} else {
				alive++
			}
		}
		emit(map[string]any{"mode": "idle", "requested": *n, "opened": ok.Load(), "failed": failed.Load(), "alive_after_hold": alive, "connect_seconds": connectSecs})
	case "echo":
		payload := bytes.Repeat([]byte("x"), *size)
		var total atomic.Int64
		var errs atomic.Int64
		var mu sync.Mutex
		var lat []float64
		deadline := time.Now().Add(*dur)
		var wg sync.WaitGroup
		for i := 0; i < *n; i++ {
			c, err := dial(*target)
			if err != nil {
				errs.Add(1)
				continue
			}
			wg.Add(1)
			go func() {
				defer wg.Done()
				defer c.c.Close()
				var mine []float64
				for time.Now().Before(deadline) {
					t0 := time.Now()
					if c.send(payload) != nil {
						errs.Add(1)
						break
					}
					if _, err := c.recv(); err != nil {
						errs.Add(1)
						break
					}
					mine = append(mine, float64(time.Since(t0).Microseconds())/1000)
					total.Add(1)
				}
				mu.Lock()
				lat = append(lat, mine...)
				mu.Unlock()
			}()
		}
		wg.Wait()
		emit(map[string]any{"mode": "echo", "connections": *n, "messages": total.Load(), "msg_per_s": float64(total.Load()) / dur.Seconds(), "errors": errs.Load(),
			"p50_ms": pct(lat, 0.5), "p95_ms": pct(lat, 0.95), "p99_ms": pct(lat, 0.99)})
	case "fanout":
		var mu sync.Mutex
		var lat []float64
		var got atomic.Int64
		var readyN atomic.Int64
		sent := make([]atomic.Int64, *count)
		var conns []*conn
		for i := 0; i < *n; i++ {
			c, err := dial(*target)
			if err != nil {
				fmt.Fprintln(os.Stderr, "subscriber:", err)
				continue
			}
			if *subscribe != "" {
				_ = c.send([]byte(*subscribe))
				ans, err := c.recv() // the "subscribed" answer
				if err != nil {
					continue
				}
				if os.Getenv("WSDEBUG") != "" {
					fmt.Fprintf(os.Stderr, "subscribe answer: %s\n", ans)
				}
			}
			conns = append(conns, c)
			readyN.Add(1)
			go func() {
				for {
					msg, err := c.recv()
					if err != nil {
						if os.Getenv("WSDEBUG") != "" {
							fmt.Fprintf(os.Stderr, "subscriber read ended: %v\n", err)
						}
						return
					}
					now := time.Now().UnixNano()
					if os.Getenv("WSDEBUG") != "" {
						fmt.Fprintf(os.Stderr, "msg: %s\n", msg)
					}
					// the publisher writes its index as `"seq":N` somewhere in the message (escaped when the server wraps it in a string)
					if m := seqRe.FindSubmatch(msg); m != nil {
						seq, _ := strconv.Atoi(string(m[1]))
						if seq >= 0 && seq < len(sent) {
							if t0 := sent[seq].Load(); t0 != 0 {
								mu.Lock()
								lat = append(lat, float64(now-t0)/1e6)
								mu.Unlock()
								got.Add(1)
							}
						}
					}
				}
			}()
			time.Sleep(*ramp)
		}
		time.Sleep(time.Second)
		client := &http.Client{Timeout: 10 * time.Second}
		for seq := 0; seq < *count; seq++ {
			body := fmt.Sprintf(`{"seq":%d,"text":"fanout message"}`, seq)
			sent[seq].Store(time.Now().UnixNano())
			resp, err := client.Post(*publish, "application/json", strings.NewReader(body))
			if err == nil {
				b, _ := io.ReadAll(resp.Body)
				resp.Body.Close()
				if os.Getenv("WSDEBUG") != "" {
					fmt.Fprintf(os.Stderr, "publish %d -> %d %s\n", seq, resp.StatusCode, b)
				}
			}
			time.Sleep(*gap)
		}
		time.Sleep(2 * time.Second)
		want := int64(len(conns)) * int64(*count)
		mu.Lock()
		l := append([]float64(nil), lat...)
		mu.Unlock()
		emit(map[string]any{"mode": "fanout", "subscribers": len(conns), "published": *count, "expected": want, "delivered": got.Load(),
			"delivered_pct": 100 * float64(got.Load()) / float64(max64(want, 1)), "p50_ms": pct(l, 0.5), "p95_ms": pct(l, 0.95), "p99_ms": pct(l, 0.99), "max_ms": pct(l, 1)})
	case "connect":
		var ok, failed, started atomic.Int64
		t0 := time.Now()
		var wg sync.WaitGroup
		for i := 0; i < *n; i++ {
			wg.Add(1)
			go func() {
				defer wg.Done()
				for started.Add(1) <= int64(*total) {
					c, err := dial(*target)
					if err != nil {
						failed.Add(1)
						continue
					}
					ok.Add(1)
					c.c.Close()
				}
			}()
		}
		wg.Wait()
		secs := time.Since(t0).Seconds()
		emit(map[string]any{"mode": "connect", "workers": *n, "connections": ok.Load(), "per_s": float64(ok.Load()) / secs, "failed": failed.Load()})
	default:
		fmt.Fprintln(os.Stderr, "unknown mode", mode)
		os.Exit(2)
	}
}

func max64(a, b int64) int64 {
	if a > b {
		return a
	}
	return b
}
