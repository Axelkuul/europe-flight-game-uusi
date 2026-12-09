from flask import Flask, jsonify, render_template, request
from geopy.distance import geodesic
import mysql.connector
import random
import os

app = Flask(__name__)

DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 3306,
    "user": "root",
    "password": "Hamahakki123!",
    "database": "europe_airport_game"
}


def create_connection():
    return mysql.connector.connect(**DB_CONFIG)


def hae_pelaaja(cursor, tunnus):
    if tunnus and str(tunnus).isdigit():
        cursor.execute("SELECT * FROM player WHERE id = %s", (int(tunnus),))
        player = cursor.fetchone()
        if player:
            return player
    elif tunnus:
        cursor.execute("SELECT * FROM player WHERE screen_name = %s ORDER BY id DESC LIMIT 1", (tunnus,))
        player = cursor.fetchone()
        if player:
            return player

    cursor.execute("SELECT * FROM player ORDER BY id DESC LIMIT 1")
    return cursor.fetchone()

# --------------------------------
# LENTOON LIITTYVÄT FUNKTIOT
# --------------------------------

def calculate_distance(departure, destination):
    return geodesic(departure, destination).kilometers


def fuel_consumed(distance, weather):
    fuel = distance
    if weather == "Cloudy":
        fuel *= 1.05
    elif weather == "Storm":
        fuel *= 1.15
    return fuel


def co2_consumed(fuel):
    return fuel * 0.5


def calculate_points(distance, co2):
    return round(distance * 0.11, 2)


def check_game_status(player):
    points = float(player.get("Goal_points") or 0)
    co2 = float(player.get("Co2_consumed") or 0)
    co2_max = float(player.get("Co2_Max") or 999999)
    fuel = float(player.get("Total_fuel") or 0)

    if co2 >= co2_max:
        return "LOST_ACTIVISTS"
    if points >= 1000 and co2 < co2_max:
        return "WON"
    if fuel <= 0:
        return "LOST_FUEL"
    return "ACTIVE"


# --------------------------------
# SIVUT (HTML)
# --------------------------------

@app.route("/")
def index():
    return render_template("main.html")


@app.route("/newgame")
def newgame():
    return render_template("newgame.html")


@app.route("/loadgame")
def loadgame():
    return render_template("loadgame-testi.html")


@app.route("/kartta")
def kartta():
    return render_template("kartta.html")


@app.route("/voitto")
def voitto():
    return render_template("voitto.html")


@app.route("/bensa")
def havio_bensa():
    return render_template("bensa.html")


@app.route("/co2")
def havio_co2():
    return render_template("co2.html")


# --------------------------------
# API: uuden pelin aloitus
# --------------------------------

@app.route("/api/login", methods=["POST"])
def api_login():
    data = request.get_json(silent=True) or {}
    screen_name = data.get("screen_name")

    if not screen_name:
        return jsonify({"error": "Nimi puuttuu"}), 400

    conn = create_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        start_airport = "LKPR"  # Praha on aina aloituskenttä

        cursor.execute("""
            INSERT INTO player (screen_name, current_airport, Total_fuel, Total_fuel_consumed, Co2_consumed, Co2_Max, Goal_points)
            VALUES (%s, %s, 3000, 0, 0, 5000, 0)
        """, (screen_name, start_airport))

        conn.commit()
        return jsonify({"player": {"id": cursor.lastrowid}})

    except Exception as e:
        print("LOGIN-VIRHE:", e)
        return jsonify({"error": str(e)}), 500

    finally:
        cursor.close()
        conn.close()

# --------------------------------
# API: pelaajan tiedot
# --------------------------------

@app.route("/api/player/<tunnus>", methods=["GET"])
def get_player_info(tunnus):
    conn = create_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        player = hae_pelaaja(cursor, tunnus)
        if player is None:
            return jsonify({"error": "Player not found"}), 404
        return jsonify(player)

    finally:
        cursor.close()
        conn.close()


# --------------------------------
# API: tulostaulukko (Top 10)
# --------------------------------

@app.route("/api/leaderboard", methods=["GET"])
def get_leaderboard():
    conn = create_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT screen_name, Goal_points 
            FROM player 
            ORDER BY Goal_points DESC 
            LIMIT 10
        """)
        players = cursor.fetchall()
        return jsonify(players)

    except Exception as e:
        print("LEADERBOARD-VIRHE:", e)
        return jsonify({"error": str(e)}), 500

    finally:
        cursor.close()
        conn.close()


# --------------------------------
# API: nykyinen kenttä + 4 vaihtoehtoa lentotietoineen
# --------------------------------

@app.route("/api/vaihtoehdot/<ident>")
def api_vaihtoehdot(ident):
    conn = None
    cur = None

    try:
        conn = create_connection()
        cur = conn.cursor()

        cur.execute("""
            SELECT name, ident, latitude_deg, longitude_deg
            FROM airport
            WHERE ident = %s
        """, (ident,))

        current = cur.fetchone()

        if current is None:
            return jsonify({"error": "Lentokenttää ei löytynyt: " + ident}), 404

        cur.execute("""
            SELECT name, ident, latitude_deg, longitude_deg
            FROM airport
            WHERE type = 'large_airport'
            AND continent = 'EU'
            AND ident != %s
        """, (ident,))

        rows = cur.fetchall()

        if len(rows) < 4:
            return jsonify({"error": "Kartassa on alle 4 sopivaa lentokenttää."}), 400

        chosen = random.sample(rows, 4)
        departure = (float(current[2]), float(current[3]))

        options = []
        for row in chosen:
            destination = (float(row[2]), float(row[3]))
            distance = calculate_distance(departure, destination)
            fuel = fuel_consumed(distance, "Clear")
            co2 = co2_consumed(fuel)
            points = calculate_points(distance, co2)

            options.append({
                "name": row[0],
                "ident": row[1],
                "lat": destination[0],
                "lon": destination[1],
                "distance_km": round(distance, 2),
                "fuel_needed": round(fuel, 2),
                "co2": round(co2, 2),
                "points": round(points, 2)
            })

        return jsonify({
            "current": {
                "name": current[0],
                "ident": current[1],
                "lat": departure[0],
                "lon": departure[1]
            },
            "options": options
        })

    except Exception as e:
        print("API-VIRHE:", e)
        return jsonify({"error": str(e)}), 500

    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()


# --------------------------------
# API: 4 vaihtoehtoista lentokenttää
# --------------------------------

@app.route("/api/airports/<current_airport>", methods=["GET"])
def get_airports(current_airport):
    conn = create_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT name, ident, latitude_deg, longitude_deg
            FROM airport
            WHERE type = 'large_airport'
              AND continent = 'EU'
              AND ident != %s
        """, (current_airport,))

        airports = cursor.fetchall()
        selected = random.sample(airports, min(4, len(airports)))
        return jsonify(selected)

    finally:
        cursor.close()
        conn.close()


# --------------------------------
# API: lennon esikatselu
# --------------------------------

@app.route("/api/preview-flight", methods=["POST"])
def preview_flight():
    data = request.get_json(silent=True) or {}
    tunnus = data.get("username") or data.get("player_id")
    destination_ident = data.get("destination")

    conn = create_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        player = hae_pelaaja(cursor, tunnus)
        if player is None:
            return jsonify({"error": "Player not found"}), 404

        cursor.execute("""
            SELECT ident, name, latitude_deg, longitude_deg
            FROM airport
            WHERE ident IN (%s, %s)
        """, (player["current_airport"], destination_ident))

        airports = {row["ident"]: row for row in cursor.fetchall()}

        if player["current_airport"] not in airports or destination_ident not in airports:
            return jsonify({"error": "Airport not found"}), 404

        dep = airports[player["current_airport"]]
        dest = airports[destination_ident]

        distance = calculate_distance(
            (dep["latitude_deg"], dep["longitude_deg"]),
            (dest["latitude_deg"], dest["longitude_deg"])
        )

        weather = random.choice(["Clear", "Cloudy", "Storm"])
        fuel = fuel_consumed(distance, weather)
        co2 = co2_consumed(fuel)
        points = calculate_points(distance, co2)
        available_fuel = float(player["Total_fuel"] or 0)

        return jsonify({
            "from_ident": dep["ident"],
            "to_ident": dest["ident"],
            "to_name": dest["name"],
            "weather": weather,
            "distance": round(distance, 2),
            "fuel_needed": round(fuel, 2),
            "co2": round(co2, 2),
            "points": round(points, 2),
            "has_enough_fuel": available_fuel >= fuel,
            "available_fuel": round(available_fuel, 2),
            "raw": {
                "fuel": fuel,
                "co2": co2,
                "points": points
            }
        })

    finally:
        cursor.close()
        conn.close()


# --------------------------------
# API: lennon vahvistaminen
# --------------------------------

@app.route("/api/confirm-flight", methods=["POST"])
def confirm_flight():
    data = request.get_json(silent=True) or {}
    tunnus = data.get("username") or data.get("player_id")
    destination_ident = data.get("destination")
    raw = data.get("raw") or {}

    conn = create_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        player = hae_pelaaja(cursor, tunnus)
        if player is None:
            if float(player["Total_fuel"] or 0) <= 0:
                return jsonify({"error": "Bensa on loppu, tankkaa ensin."}), 400
            

        cursor.execute("""
            UPDATE player
            SET current_airport = %s,
                destination = %s,
                Total_fuel = GREATEST(0, Total_fuel - %s),
                Total_fuel_consumed = Total_fuel_consumed + %s,
                Co2_consumed = Co2_consumed + %s,
                Goal_points = Goal_points + %s
            WHERE id = %s
        """, (
            destination_ident,
            destination_ident,
            raw["fuel"],
            raw["fuel"],
            raw["co2"],
            raw["points"],
            player["id"]
        ))

        conn.commit()

        cursor.execute("SELECT * FROM player WHERE id = %s", (player["id"],))
        updated_player = cursor.fetchone()

        return jsonify({
            "player": updated_player,
            "game_status": check_game_status(updated_player)
        })

    finally:
        cursor.close()
        conn.close()


# --------------------------------
# API: pelaajan pisteet
# --------------------------------

@app.route("/api/pisteet/<int:player_id>")
def hae_pisteet(player_id):
    conn = create_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT Goal_points, Co2_consumed, Co2_Max
            FROM player
            WHERE id = %s
        """, (player_id,))

        player = cursor.fetchone()

        if player is None:
            return jsonify({"error": "Player not found"}), 404

        co2_used = float(player["Co2_consumed"] or 0)
        co2_max = float(player["Co2_Max"] or 2500)

        return jsonify({
            "points": float(player["Goal_points"] or 0),
            "co2": co2_used,
            "co2_max": co2_max,
            "co2_remaining": max(0, co2_max - co2_used)
        })

    finally:
        cursor.close()
        conn.close()


# --------------------------------
# API: polttoaineen ostaminen
# --------------------------------

@app.route("/api/refill", methods=["POST"])
def refill_fuel():
    data = request.get_json(silent=True) or {}
    tunnus = data.get("username") or data.get("player_id")

    conn = create_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        player = hae_pelaaja(cursor, tunnus)
        if player is None:
            return jsonify({"error": "Player not found"}), 404

        cursor.execute("""
            UPDATE player
            SET Total_fuel = 3000,
                Goal_points = Goal_points - 20
            WHERE id = %s
              AND Goal_points >= 20
        """, (player["id"],))

        conn.commit()

        if cursor.rowcount == 0:
            return jsonify({
                "error": "You do not have enough points (need 20)."
            }), 400

        cursor.execute("SELECT * FROM player WHERE id = %s", (player["id"],))
        updated_player = cursor.fetchone()

        return jsonify({
            "message": "Refilled fuel tank to 3000 litres!",
            "player": updated_player
        })

    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)