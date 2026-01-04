from flask import Flask, jsonify, request
from flask_cors import CORS
from database import get_connection
from datetime import date
import uuid

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})


def generate_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:8].upper()}"


@app.route("/health", methods=["GET"])
def health_check():
    return jsonify({"status": "ok"}), 200


@app.route("/movies", methods=["GET"])
def get_movies():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM tbl_movie")
    rows = cursor.fetchall()

    movies = []
    for row in rows:
        genre_str = row.get("genre") or ""
        genres = [g.strip() for g in genre_str.split(",") if g.strip()]

        movies.append(
            {
                "id": row["movie_id"],
                "title": row["title"],
                "description": row.get("movie_description") or "",
                "genre": genres,
                "duration": row["duration"],
                "rating": float(row["rating"]) if row.get("rating") is not None else 0,
                "posterUrl": row.get("poster") or "",
                "backdropUrl": row.get("poster") or "",
                "trailerUrl": row.get("trailer") or "",
                "status": "now-playing",
                "ageRating": row.get("age_rating") or "PG",
            }
        )

    cursor.close()
    conn.close()
    return jsonify(movies)


@app.route("/movies/<movie_id>", methods=["GET"])
def get_movie_by_id(movie_id: str):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM tbl_movie WHERE movie_id = %s", (movie_id,))
    row = cursor.fetchone()

    cursor.close()
    conn.close()

    if not row:
        return jsonify({"error": "Movie not found"}), 404

    genre_str = row.get("genre") or ""
    genres = [g.strip() for g in genre_str.split(",") if g.strip()]

    movie = {
        "id": row["movie_id"],
        "title": row["title"],
        "description": row.get("movie_description") or "",
        "genre": genres,
        "duration": row["duration"],
        "rating": float(row["rating"]) if row.get("rating") is not None else 0,
        "posterUrl": row.get("poster") or "",
        "backdropUrl": row.get("poster") or "",
        "trailerUrl": row.get("trailer") or "",
        "status": "now-playing",
        "ageRating": row.get("age_rating") or "PG",
    }
    return jsonify(movie)


@app.route("/movies/<movie_id>/showtimes", methods=["GET"])
def get_movie_showtimes(movie_id: str):
    """Lấy lịch chiếu theo movie_id, có thể filter cinemaId và date (YYYY-MM-DD)."""
    cinema_id = request.args.get("cinemaId")
    date_str = request.args.get("date")

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    query = (
        "SELECT s.showtime_id, s.movie_id, s.release_date, s.start_time, h.cinema_id "
        "FROM tbl_showtime s "
        "JOIN tbl_hall h ON s.hall_id = h.hall_id "
        "WHERE s.movie_id = %s"
    )
    params = [movie_id]

    if cinema_id:
        query += " AND h.cinema_id = %s"
        params.append(cinema_id)

    if date_str:
        query += " AND s.release_date = %s"
        params.append(date_str)

    cursor.execute(query, tuple(params))
    rows = cursor.fetchall()
    today = date.today()

    showtimes = []
    for row in rows:
        release_date = row["release_date"]
        day_offset = (release_date - today).days

        start_time = row["start_time"]
        hours, remainder = divmod(start_time.total_seconds(), 3600)
        minutes = remainder // 60
        time_str = f"{int(hours):02d}:{int(minutes):02d}"

        showtimes.append(
            {
                "id": row["showtime_id"],
                "movieId": row["movie_id"],
                "cinemaId": row["cinema_id"],
                "time": time_str,
                "dayOffset": day_offset,
            }
        )

    cursor.close()
    conn.close()
    return jsonify(showtimes)


@app.route("/movies/<movie_id>/cinemas", methods=["GET"])
def get_cinemas_by_movie(movie_id: str):
    """
    Lấy danh sách rạp đang chiếu một phim.
    """
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    query = """
        SELECT DISTINCT c.cinema_id, c.cinema_name
        FROM tbl_showtime s
        JOIN tbl_hall h ON s.hall_id = h.hall_id
        JOIN tbl_cinema c ON h.cinema_id = c.cinema_id
        WHERE s.movie_id = %s
    """
    params = [movie_id]

    cursor.execute(query, tuple(params))
    rows = cursor.fetchall()
    cinemas = [
        {"id": row["cinema_id"], "name": row["cinema_name"]}
        for row in rows
    ]

    cursor.close()
    conn.close()
    return jsonify(cinemas)


@app.route("/cinemas", methods=["GET"])
def get_cinemas():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT cinema_id, cinema_name FROM tbl_cinema")

    rows = cursor.fetchall()
    cinemas = [
        {"id": row["cinema_id"], "name": row["cinema_name"]}
        for row in rows
    ]

    cursor.close()
    conn.close()
    return jsonify(cinemas)


@app.route("/combos", methods=["GET"])
def get_combos():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM tbl_combo")
    rows = cursor.fetchall()

    combos = [
        {
            "id": row["combo_id"],
            "name": row["combo_name"],
            "price": float(row["price"]),
            "imageUrl": row.get("preview_image") or "",
            "description": row.get("combo_description") or "",
        }
        for row in rows
    ]

    cursor.close()
    conn.close()
    return jsonify(combos)


@app.route("/showtimes/<showtime_id>/seats", methods=["GET"])
def get_seats(showtime_id: str):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT seat FROM tbl_ticket WHERE showtime_id = %s", (showtime_id,))
    rows = cursor.fetchall()
    booked_seats = {row["seat"] for row in rows}
    cursor.close()
    conn.close()

    rows_labels = [chr(c) for c in range(ord("A"), ord("A") + 10)]  # A-J
    max_cols = 12
    default_price = 100000

    seats = []
    for r in rows_labels:
        for num in range(1, max_cols + 1):
            seat_id = f"{r}{num}"
            seats.append(
                {
                    "id": seat_id,
                    "row": r,
                    "number": num,
                    "status": "booked" if seat_id in booked_seats else "available",
                    "price": default_price,
                }
            )

    return jsonify(seats)





@app.route("/showtimes/<showtime_id>/hold-seats", methods=["POST"])
def hold_seats(showtime_id: str):
    _ = request.get_json(silent=True) or {}
    draft_id = generate_id("DRAFT")
    return jsonify({"bookingDraftId": draft_id}), 200


@app.route("/bookings", methods=["POST"])
def create_booking():
    data = request.get_json(silent=True) or {}
    seats = data.get("seats") or []
    customer_info = data.get("customer") or {}
    total_price = data.get("totalPrice") or 0
    payment_method = data.get("paymentMethod") or "credit-card"
    showtime_id = data.get("showtimeId")

    if not seats or not customer_info or not showtime_id:
        return jsonify({"status": "failed", "message": "Missing required fields (seats, customer, showtimeId)."}), 400

    customer_name = customer_info.get("name")
    customer_email = customer_info.get("email")
    customer_phone = customer_info.get("phone")

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("SELECT customer_id FROM tbl_customer WHERE email = %s", (customer_email,))
        row = cursor.fetchone()

        if row:
            customer_id = row["customer_id"]
        else:
            customer_id = generate_id("CUS")
            cursor.execute(
                "INSERT INTO tbl_customer (customer_id, customer_name, email, phone_number) VALUES (%s, %s, %s, %s)",
                (customer_id, customer_name, customer_email, customer_phone),
            )

        method_map = {"credit-card": "Card", "e-wallet": "E-wallet", "bank-transfer": "Card"}
        method_value = method_map.get(payment_method, "Card")

        payment_id = generate_id("PAY")
        cursor.execute(
            "INSERT INTO tbl_payment (payment_id, customer_id, amount, payment_date, method) VALUES (%s, %s, %s, NOW(), %s)",
            (payment_id, customer_id, float(total_price), method_value),
        )

        seat_price = float(total_price) / len(seats) if seats else float(total_price)
        for seat in seats:
            ticket_id = generate_id("TIC")
            cursor.execute(
                "INSERT INTO tbl_ticket (ticket_id, price, seat, customer_id, showtime_id, payment_id) VALUES (%s, %s, %s, %s, %s, %s)",
                (ticket_id, seat_price, seat, customer_id, showtime_id, payment_id),
            )

        conn.commit()
        booking_code = payment_id
        return jsonify({"status": "success", "bookingCode": booking_code, "message": "Booking created successfully."}), 201

    except Exception as exc:
        conn.rollback()
        return jsonify({"status": "failed", "message": f"Error creating booking: {exc}"}), 500
    finally:
        cursor.close()
        conn.close()


@app.route("/bookings/<booking_code>", methods=["GET"])
def get_booking_detail(booking_code: str):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM tbl_payment WHERE payment_id = %s", (booking_code,))
    payment = cursor.fetchone()
    if not payment:
        cursor.close()
        conn.close()
        return jsonify({"error": "Booking not found"}), 404

    cursor.execute(
        """
        SELECT
            t.ticket_id, t.seat, t.price, t.showtime_id,
            s.release_date, s.start_time,
            s.movie_id, m.title AS movie_title, m.movie_description, m.genre,
            m.duration, m.rating, m.age_rating, m.poster, m.trailer,
            h.cinema_id, c.cinema_name
        FROM tbl_ticket t
        JOIN tbl_showtime s ON t.showtime_id = s.showtime_id
        JOIN tbl_movie m ON s.movie_id = m.movie_id
        JOIN tbl_hall h ON s.hall_id = h.hall_id
        JOIN tbl_cinema c ON h.cinema_id = c.cinema_id
        WHERE t.payment_id = %s
        """,
        (booking_code,),
    )
    rows = cursor.fetchall()
    cursor.close()
    conn.close()

    if not rows:
        return jsonify({"error": "Tickets not found for this booking"}), 404

    first = rows[0]
    genres = [g.strip() for g in (first.get("genre") or "").split(",") if g.strip()]

    movie = {
        "id": first["movie_id"],
        "title": first["movie_title"],
        "description": first.get("movie_description") or "",
        "genre": genres,
        "duration": first.get("duration") or 0,
        "rating": float(first["rating"]) if first.get("rating") is not None else 0,
        "posterUrl": first.get("poster") or "",
        "backdropUrl": first.get("poster") or "",
        "trailerUrl": first.get("trailer") or "",
        "status": "now-playing",
        "ageRating": first.get("age_rating") or "PG",
    }

    cinema = {"id": first["cinema_id"], "name": first["cinema_name"]}
    today = date.today()
    release_date = first["release_date"]
    day_offset = (release_date - today).days

    start_time = first["start_time"]
    hours, remainder = divmod(start_time.total_seconds(), 3600)
    minutes = remainder // 60
    time_str = f"{int(hours):02d}:{int(minutes):02d}"

    showtime = {
        "id": first["showtime_id"],
        "movieId": first["movie_id"],
        "cinemaId": first["cinema_id"],
        "time": time_str,
        "dayOffset": day_offset,
    }

    seats = [row["seat"] for row in rows]
    combos = []  # chưa liên kết combo
    total_price = float(payment["amount"])

    return jsonify({
        "bookingCode": booking_code,
        "status": "success",
        "movie": movie,
        "cinema": cinema,
        "showtime": showtime,
        "seats": seats,
        "combos": combos,
        "totalPrice": total_price,
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
