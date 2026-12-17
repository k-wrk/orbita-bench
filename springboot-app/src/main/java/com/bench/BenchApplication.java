package com.bench;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.*;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;

@SpringBootApplication
public class BenchApplication {
    public static void main(String[] args) {
        SpringApplication.run(BenchApplication.class, args);
    }
}

@Controller
class BenchController {
    private final JdbcTemplate jdbc;
    private final Object writeLock = new Object();
    private volatile List<Map<String, Object>> cachedStats = null;
    private volatile long cacheExpiresAt = 0;

    BenchController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @GetMapping("/api/ping")
    @ResponseBody
    public Map<String, Object> ping() {
        return Map.of("ok", true, "stack", "springboot");
    }

    @GetMapping("/api/users/{id}")
    @ResponseBody
    public ResponseEntity<?> user(@RequestHeader(value = "X-Api-Key", required = false) String apiKey,
                                  @PathVariable String id) {
        if (!"bench-secret".equals(apiKey)) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).body(Map.of("error", "unauthorized"));
        }
        int userId;
        try {
            userId = Integer.parseInt(id);
        } catch (NumberFormatException e) {
            return ResponseEntity.badRequest().body(Map.of("error", "invalid id"));
        }
        List<Map<String, Object>> rows = jdbc.queryForList(
            "SELECT id, name, email, role FROM users WHERE id = ? LIMIT 1", userId
        );
        if (rows.isEmpty()) {
            return ResponseEntity.status(HttpStatus.NOT_FOUND).body(Map.of("error", "not found"));
        }
        return ResponseEntity.ok(rows.get(0));
    }

    @GetMapping("/api/posts")
    @ResponseBody
    public Map<String, Object> posts(@RequestParam(defaultValue = "1") int page,
                                     @RequestParam(defaultValue = "20") int limit,
                                     @RequestParam(defaultValue = "rust") String tag) {
        int p = Math.max(1, page);
        int l = Math.max(1, Math.min(100, limit));
        int offset = (p - 1) * l;

        List<Map<String, Object>> items = jdbc.queryForList(
            "SELECT p.id, p.title, p.tag, p.views, u.name AS author " +
            "FROM posts p INNER JOIN users u ON u.id = p.user_id " +
            "WHERE p.tag = ? ORDER BY p.id DESC LIMIT ? OFFSET ?",
            tag, l, offset
        );

        Map<String, Object> resp = new LinkedHashMap<>();
        resp.put("page", p);
        resp.put("limit", l);
        resp.put("tag", tag);
        resp.put("count", items.size());
        resp.put("items", items);
        return resp;
    }

    @PostMapping("/api/orders")
    @ResponseBody
    public ResponseEntity<?> createOrder(@RequestBody(required = false) Map<String, Object> body) {
        if (body == null) {
            return ResponseEntity.badRequest().body(Map.of("error", "invalid json"));
        }
        Object uidObj = body.get("user_id");
        Object itemObj = body.get("item");
        Object qtyObj = body.get("quantity");
        Object totObj = body.get("total");

        if (!(uidObj instanceof Number) || ((Number) uidObj).intValue() < 1 ||
            !(itemObj instanceof String) || ((String) itemObj).isBlank() ||
            !(qtyObj instanceof Number) || ((Number) qtyObj).intValue() < 1 ||
            !(totObj instanceof Number) || ((Number) totObj).doubleValue() < 0) {
            return ResponseEntity.status(HttpStatus.UNPROCESSABLE_ENTITY).body(Map.of("error", "validation failed"));
        }

        long orderId;
        synchronized (writeLock) {
            jdbc.update(
                "INSERT INTO orders (user_id, item, quantity, total, created_at) VALUES (?, ?, ?, ?, datetime('now'))",
                ((Number) uidObj).intValue(),
                itemObj,
                ((Number) qtyObj).intValue(),
                ((Number) totObj).doubleValue()
            );
            Long id = jdbc.queryForObject("SELECT last_insert_rowid()", Long.class);
            orderId = id != null ? id : 0L;
        }
        return ResponseEntity.status(HttpStatus.CREATED).body(Map.of("id", orderId, "status", "created"));
    }

    private List<Map<String, Object>> computeStats() {
        return jdbc.queryForList(
            "SELECT tag, COUNT(*) AS post_count, SUM(views) AS total_views, ROUND(AVG(views), 2) AS avg_views " +
            "FROM posts GROUP BY tag ORDER BY total_views DESC"
        );
    }

    @GetMapping("/api/stats")
    @ResponseBody
    public Map<String, Object> stats(@RequestParam(value = "nocache", required = false) String nocache) {
        boolean bypass = "1".equals(nocache);
        List<Map<String, Object>> data;
        if (bypass) {
            data = computeStats();
        } else {
            long now = System.currentTimeMillis();
            if (cachedStats != null && now < cacheExpiresAt) {
                data = cachedStats;
            } else {
                data = computeStats();
                cachedStats = data;
                cacheExpiresAt = now + 60_000L;
            }
        }
        return Map.of("cached", !bypass, "stats", data);
    }

    @PostMapping("/api/hash")
    @ResponseBody
    public ResponseEntity<?> hashPayload(@RequestBody(required = false) Map<String, Object> body) throws Exception {
        if (body == null || !(body.get("records") instanceof List<?> records)) {
            return ResponseEntity.badRequest().body(Map.of("error", "invalid payload"));
        }
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        String acc = "";
        for (Object o : records) {
            Map<?, ?> rec = (Map<?, ?>) o;
            Object id = rec.get("id");
            Object payload = rec.get("payload");
            String input = acc + (id != null ? id.toString() : "") + ":" + (payload != null ? payload.toString() : "");
            byte[] digest = md.digest(input.getBytes(StandardCharsets.UTF_8));
            acc = HexFormat.of().formatHex(digest);
        }
        return ResponseEntity.ok(Map.of("count", records.size(), "digest", acc));
    }

    @GetMapping("/ssr")
    public String ssr(@RequestParam(defaultValue = "50") int limit, Model model) {
        int l = Math.max(1, Math.min(100, limit));
        List<Map<String, Object>> posts = jdbc.queryForList(
            "SELECT p.id, p.title, p.tag, p.views, u.name AS author " +
            "FROM posts p INNER JOIN users u ON u.id = p.user_id " +
            "ORDER BY p.id DESC LIMIT ?", l
        );
        model.addAttribute("title", "Spring Boot 3 SSR Benchmark");
        model.addAttribute("total", posts.size());
        model.addAttribute("posts", posts);
        return "ssr";
    }
}
