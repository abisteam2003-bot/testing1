import base64
from functools import wraps
import sqlite3
from flask import (
    Flask,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

app = Flask(__name__)
app.secret_key = "aquarium_secret_key_change_in_production"
DB_NAME = "store.db"

# Admin credentials
ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "admin123"


def init_db():
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                price REAL NOT NULL,
                tank_type TEXT NOT NULL,
                image_data TEXT NOT NULL,
                is_new_arrival INTEGER DEFAULT 0
            )
        """
        )
        cursor.execute("SELECT COUNT(*) FROM products")
        if cursor.fetchone()[0] == 0:
            sample_data = [
                (
                    "Neon Tetra",
                    3.50,
                    "10-20 Gallon Planted",
                    "https://images.unsplash.com/photo-1522069169874-c58ec4b76be5?w=500",
                    1,
                ),
                (
                    "Betta Splendens",
                    14.99,
                    "5 Gallon Nano Tank",
                    "https://images.unsplash.com/photo-1535591273668-578e31182c4f?w=500",
                    1,
                ),
                (
                    "Discus Fish",
                    49.99,
                    "55+ Gallon Warm Water",
                    "https://images.unsplash.com/photo-1544551763-46a013bb70d5?w=500",
                    0,
                ),
                (
                    "Rimless Glass Tank 20G",
                    89.00,
                    "Aquarium Tank Unit",
                    "https://images.unsplash.com/photo-1520302519846-95332f1f0a99?w=500",
                    1,
                ),
            ]
            cursor.executemany(
                """
                INSERT INTO products (name, price, tank_type, image_data, is_new_arrival)
                VALUES (?, ?, ?, ?, ?)
            """,
                sample_data,
            )
        conn.commit()


def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get("logged_in"):
            return redirect(url_for("login"))
        return f(*args, **kwargs)

    return decorated_function


def process_image(request_obj):
    file = request_obj.files.get("image_file")
    if file and file.filename != "":
        mime_type = file.mimetype or "image/jpeg"
        base64_data = base64.b64encode(file.read()).decode("utf-8")
        return f"data:{mime_type};base64,{base64_data}"

    image_url = request_obj.form.get("image_url", "").strip()
    return (
        image_url
        if image_url
        else "https://via.placeholder.com/300x200?text=No+Image"
    )


# --- Public Routes ---


@app.route("/")
def index():
    with sqlite3.connect(DB_NAME) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM products ORDER BY id DESC")
        all_products = cursor.fetchall()
        cursor.execute(
            "SELECT * FROM products WHERE is_new_arrival = 1 ORDER BY id DESC"
        )
        new_arrivals = cursor.fetchall()
    return render_template(
        "index.html", products=all_products, new_arrivals=new_arrivals
    )


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session["logged_in"] = True
            return redirect(url_for("admin_dashboard"))
        flash("Invalid username or password", "danger")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.pop("logged_in", None)
    return redirect(url_for("index"))


# --- Admin Routes ---


@app.route("/admin")
@login_required
def admin_dashboard():
    with sqlite3.connect(DB_NAME) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM products ORDER BY id DESC")
        products = cursor.fetchall()
    return render_template("admin.html", products=products)


@app.route("/api/product/<int:product_id>", methods=["GET"])
@login_required
def get_product(product_id):
    with sqlite3.connect(DB_NAME) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM products WHERE id = ?", (product_id,))
        product = cursor.fetchone()
        if product:
            return jsonify(dict(product))
        return jsonify({"error": "Product not found"}), 404


@app.route("/admin/add", methods=["POST"])
@login_required
def add_product():
    name = request.form["name"]
    price = float(request.form["price"])
    tank_type = request.form["tank_type"]
    is_new = 1 if "is_new_arrival" in request.form else 0
    image_data = process_image(request)

    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO products (name, price, tank_type, image_data, is_new_arrival)
            VALUES (?, ?, ?, ?, ?)
        """,
            (name, price, tank_type, image_data, is_new),
        )
        conn.commit()
    flash("Product added successfully!", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/edit/<int:product_id>", methods=["POST"])
@login_required
def edit_product(product_id):
    name = request.form["name"]
    price = float(request.form["price"])
    tank_type = request.form["tank_type"]
    is_new = 1 if "is_new_arrival" in request.form else 0

    file = request.files.get("image_file")
    url_input = request.form.get("image_url", "").strip()

    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        if file and file.filename != "":
            mime_type = file.mimetype or "image/jpeg"
            base64_data = base64.b64encode(file.read()).decode("utf-8")
            image_data = f"data:{mime_type};base64,{base64_data}"
            cursor.execute(
                """
                UPDATE products
                SET name = ?, price = ?, tank_type = ?, image_data = ?, is_new_arrival = ?
                WHERE id = ?
            """,
                (name, price, tank_type, image_data, is_new, product_id),
            )
        elif url_input != "":
            cursor.execute(
                """
                UPDATE products
                SET name = ?, price = ?, tank_type = ?, image_data = ?, is_new_arrival = ?
                WHERE id = ?
            """,
                (name, price, tank_type, url_input, is_new, product_id),
            )
        else:
            cursor.execute(
                """
                UPDATE products
                SET name = ?, price = ?, tank_type = ?, is_new_arrival = ?
                WHERE id = ?
            """,
                (name, price, tank_type, is_new, product_id),
            )
        conn.commit()

    flash("Product updated successfully!", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/delete/<int:product_id>", methods=["POST"])
@login_required
def delete_product(product_id):
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM products WHERE id = ?", (product_id,))
        conn.commit()
    flash("Product deleted successfully!", "info")
    return redirect(url_for("admin_dashboard"))


if __name__ == "__main__":
    init_db()
    app.run(debug=True, port=5000)