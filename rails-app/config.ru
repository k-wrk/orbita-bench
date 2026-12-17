require "bundler/setup"
require "rails"
require "action_controller/railtie"
require "action_view/railtie"
require "active_record/railtie"
require "digest"
require "json"

class BenchApp < Rails::Application
  config.root = __dir__
  config.eager_load = true
  config.consider_all_requests_local = false
  config.secret_key_base = "bench-secret-key-base-0123456789abcdef0123456789abcdef"
  config.hosts.clear
  config.cache_store = :memory_store
  config.log_level = :error
  config.logger = ActiveSupport::Logger.new($stderr)
  config.action_controller.perform_caching = true
  config.action_controller.allow_forgery_protection = false

  routes.append do
    get  "/api/ping",       to: "bench#ping"
    get  "/api/users/:id",  to: "bench#user"
    get  "/api/posts",      to: "bench#posts"
    post "/api/orders",     to: "bench#create_order"
    get  "/api/stats",      to: "bench#stats"
    post "/api/hash",       to: "bench#hash_payload"
    get  "/ssr",            to: "bench#ssr"
    get  "/te/plaintext",   to: "te#plaintext"
    get  "/te/json",        to: "te#json_message"
    get  "/te/db",          to: "te#db"
    get  "/te/queries",     to: "te#queries"
    get  "/te/fortunes",    to: "te#fortunes"
    get  "/te/updates",     to: "te#updates"
  end
end

ActiveRecord::Base.establish_connection(
  adapter: "sqlite3",
  database: ENV.fetch("BENCH_DB", "/data/bench.db"),
  pool: 16,
  timeout: 5000
)

# Apply WAL & busy_timeout on startup
ActiveRecord::Base.connection.execute("PRAGMA journal_mode = WAL;")
ActiveRecord::Base.connection.execute("PRAGMA synchronous = NORMAL;")
ActiveRecord::Base.connection.execute("PRAGMA busy_timeout = 5000;")
ActiveRecord::Base.connection.execute("PRAGMA foreign_keys = ON;")

class BenchController < ActionController::Base
  prepend_view_path File.join(__dir__, "views")

  def ping
    render json: { ok: true, stack: "rails" }
  end

  def user
    if request.headers["X-Api-Key"] != "bench-secret"
      return render json: { error: "unauthorized" }, status: :unauthorized
    end
    id = Integer(params[:id], exception: false)
    return render json: { error: "invalid id" }, status: :bad_request unless id

    row = ActiveRecord::Base.connection.exec_query(
      "SELECT id, name, email, role FROM users WHERE id = ? LIMIT 1",
      "UserLookup",
      [id]
    ).first
    return render json: { error: "not found" }, status: :not_found unless row
    render json: row
  end

  def posts
    page = [params[:page].to_i, 1].max
    limit = params[:limit].to_i
    limit = 20 if limit < 1
    limit = 100 if limit > 100
    tag = params[:tag].presence || "rust"
    offset = (page - 1) * limit

    rows = ActiveRecord::Base.connection.exec_query(
      "SELECT p.id, p.title, p.tag, p.views, u.name AS author
       FROM posts p
       INNER JOIN users u ON u.id = p.user_id
       WHERE p.tag = ?
       ORDER BY p.id DESC
       LIMIT ? OFFSET ?",
      "PostsList",
      [tag, limit, offset]
    ).to_a

    render json: { page: page, limit: limit, tag: tag, count: rows.length, items: rows }
  end

  def create_order
    body = JSON.parse(request.raw_post) rescue nil
    return render json: { error: "invalid json" }, status: :bad_request unless body.is_a?(Hash)

    user_id = body["user_id"]
    item = body["item"]
    quantity = body["quantity"]
    total = body["total"]

    unless user_id.is_a?(Integer) && user_id >= 1 &&
           item.is_a?(String) && !item.strip.empty? &&
           quantity.is_a?(Integer) && quantity >= 1 &&
           total.is_a?(Numeric) && total >= 0
      return render json: { error: "validation failed" }, status: :unprocessable_entity
    end

    conn = ActiveRecord::Base.connection
    conn.exec_insert(
      "INSERT INTO orders (user_id, item, quantity, total, created_at) VALUES (?, ?, ?, ?, datetime('now'))",
      "CreateOrder",
      [user_id, item, quantity, total]
    )
    order_id = conn.select_value("SELECT last_insert_rowid()")
    render json: { id: order_id, status: "created" }, status: :created
  end

  def stats
    nocache = params[:nocache] == "1"
    compute = lambda do
      ActiveRecord::Base.connection.exec_query(
        "SELECT tag, COUNT(*) AS post_count, SUM(views) AS total_views, ROUND(AVG(views), 2) AS avg_views
         FROM posts
         GROUP BY tag
         ORDER BY total_views DESC"
      ).to_a
    end

    data = nocache ? compute.call : Rails.cache.fetch("bench:stats", expires_in: 60.seconds) { compute.call }
    render json: { cached: !nocache, stats: data }
  end

  def hash_payload
    body = JSON.parse(request.raw_post) rescue nil
    records = body.is_a?(Hash) ? body["records"] : nil
    return render json: { error: "invalid payload" }, status: :bad_request unless records.is_a?(Array)

    acc = ""
    records.each do |rec|
      acc = Digest::SHA256.hexdigest("#{acc}#{rec['id']}:#{rec['payload']}")
    end
    render json: { count: records.length, digest: acc }
  end

  def ssr
    limit = params[:limit].to_i
    limit = 50 if limit < 1
    limit = 100 if limit > 100

    @title = "Rails 8 SSR Benchmark"
    @posts = ActiveRecord::Base.connection.exec_query(
      "SELECT p.id, p.title, p.tag, p.views, u.name AS author
       FROM posts p
       INNER JOIN users u ON u.id = p.user_id
       ORDER BY p.id DESC
       LIMIT ?",
      "SSRPosts",
      [limit]
    ).to_a
    @total = @posts.length
    render "bench/ssr", layout: false
  end
end

# ---- TechEmpower-style scenarios, on PostgreSQL (ActiveRecord) ----
class TeRecord < ActiveRecord::Base
  self.abstract_class = true
  establish_connection(
    adapter: "postgresql",
    host: ENV.fetch("PG_HOST", "postgres"),
    port: ENV.fetch("PG_PORT", "5432"),
    username: ENV.fetch("PG_USER", "bench"),
    password: ENV.fetch("PG_PASSWORD", "bench"),
    database: ENV.fetch("PG_DATABASE", "bench"),
    pool: 8
  )
end

class World < TeRecord
  self.table_name = "world"
end

class Fortune < TeRecord
  self.table_name = "fortune"
end

class TeController < ActionController::Base
  prepend_view_path File.join(__dir__, "views")

  def plaintext
    render plain: "Hello, World!"
  end

  def json_message
    render json: { message: "Hello, World!" }
  end

  def db
    w = World.find(rand(1..10_000))
    render json: { id: w.id, randomNumber: w.randomnumber }
  end

  def queries
    render json: Array.new(count) { w = World.find(rand(1..10_000)); { id: w.id, randomNumber: w.randomnumber } }
  end

  def fortunes
    @fortunes = Fortune.all.to_a
    @fortunes << Fortune.new(id: 0, message: "Additional fortune added at request time.")
    @fortunes.sort_by!(&:message)
    render "te/fortunes", layout: false
  end

  def updates
    out = Array.new(count) do
      w = World.find(rand(1..10_000))
      w.update(randomnumber: rand(1..10_000))
      { id: w.id, randomNumber: w.randomnumber }
    end
    render json: out
  end

  private

  def count
    [[params[:queries].to_i, 1].max, 500].min
  end
end

BenchApp.initialize!
run BenchApp
