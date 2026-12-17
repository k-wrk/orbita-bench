package com.bench;

import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseBody;

import java.util.*;
import java.util.concurrent.ThreadLocalRandom;

/** The TechEmpower-style scenarios, on PostgreSQL. */
@Controller
class TeController {
    private final JdbcTemplate pg;

    TeController() {
        HikariConfig cfg = new HikariConfig();
        cfg.setJdbcUrl("jdbc:postgresql://" + env("PG_HOST", "postgres") + ":" + env("PG_PORT", "5432") + "/" + env("PG_DATABASE", "bench"));
        cfg.setUsername(env("PG_USER", "bench"));
        cfg.setPassword(env("PG_PASSWORD", "bench"));
        cfg.setMaximumPoolSize(32);
        this.pg = new JdbcTemplate(new HikariDataSource(cfg));
    }

    private static String env(String k, String d) {
        String v = System.getenv(k);
        return v == null || v.isEmpty() ? d : v;
    }

    private static int rid() {
        return ThreadLocalRandom.current().nextInt(1, 10001);
    }

    private static int count(String q) {
        try {
            return Math.min(Math.max(Integer.parseInt(q), 1), 500);
        } catch (NumberFormatException e) {
            return 1;
        }
    }

    private Map<String, Object> world(int id) {
        Integer n = pg.queryForObject("SELECT randomnumber FROM world WHERE id = ?", Integer.class, id);
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("id", id);
        m.put("randomNumber", n);
        return m;
    }

    @GetMapping(value = "/te/plaintext", produces = MediaType.TEXT_PLAIN_VALUE)
    @ResponseBody
    public String plaintext() {
        return "Hello, World!";
    }

    @GetMapping("/te/json")
    @ResponseBody
    public Map<String, String> json() {
        return Map.of("message", "Hello, World!");
    }

    @GetMapping("/te/db")
    @ResponseBody
    public Map<String, Object> db() {
        return world(rid());
    }

    @GetMapping("/te/queries")
    @ResponseBody
    public List<Map<String, Object>> queries(@RequestParam(defaultValue = "1") String queries) {
        int n = count(queries);
        List<Map<String, Object>> out = new ArrayList<>(n);
        for (int i = 0; i < n; i++) out.add(world(rid()));
        return out;
    }

    @GetMapping("/te/fortunes")
    public String fortunes(Model model) {
        List<Map<String, Object>> rows = new ArrayList<>(pg.queryForList("SELECT id, message FROM fortune"));
        Map<String, Object> extra = new HashMap<>();
        extra.put("id", 0);
        extra.put("message", "Additional fortune added at request time.");
        rows.add(extra);
        rows.sort(Comparator.comparing(r -> (String) r.get("message")));
        model.addAttribute("fortunes", rows);
        return "te_fortunes";
    }

    @GetMapping("/te/updates")
    @ResponseBody
    public List<Map<String, Object>> updates(@RequestParam(defaultValue = "1") String queries) {
        int n = count(queries);
        List<Map<String, Object>> out = new ArrayList<>(n);
        for (int i = 0; i < n; i++) {
            Map<String, Object> w = world(rid());
            int num = rid();
            pg.update("UPDATE world SET randomnumber = ? WHERE id = ?", num, w.get("id"));
            w.put("randomNumber", num);
            out.add(w);
        }
        return out;
    }
}
