from flask import Flask, request, jsonify
from flask_cors import CORS
from geopy.distance import geodesic
import mysql.connector
import random

app = Flask(__name__)
CORS(app)

DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 3306,
    "user": "root",
    "password": "Hamahakki123!",
    "database": "europe_airport_game"
}

TEST_MODE = False    #Testailua varten, jos test-mode = false, niin pelissä käytetään alemmalla olevia arvoja

WIN_POINTS = 500
REFILL_COST = 100
MIN_FLIGHT_FUEL = 50
START_FUEL = 2000
CO2_MAX = 4500

if TEST_MODE:
    WIN_POINTS = 500       #Peli käyttää näitä jos test-mode = true
    CO2_MAX = 4000         
    MIN_FLIGHT_FUEL = 50   
    REFILL_COST = 100      

def apply_overrides(player):
    if player:
        player["Co2_Max"] = CO2_MAX
    return player

def get_db():
    return mysql.connector.connect(**DB_CONFIG)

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
    if co2 <= 500:
        return distance * 0.1 + 20
    elif co2 <= 1000:
        return distance * 0.1
    return distance * 0.1 - 10

def check_game_status(player):
    points = player.get("Goal_points") or 0
    co2 = player.get("Co2_consumed") or 0
    co2_max = CO2_MAX if TEST_MODE else (player.get("Co2_Max") or 999999)
    fuel = player.get("Total_fuel") or 0

    if points >= WIN_POINTS:
        return "WON"
    if co2 >= co2_max:
        return "LOST_ACTIVISTS"
    if fuel < MIN_FLIGHT_FUEL and points < REFILL_COST:
        return "LOST_FUEL"
    return "ACTIVE"

@app.route("/api/login", methods=["POST"])
def login():
    data = request.json
    username = data.get("username")
    screen_name = data.get("screen_name", username)

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM player WHERE id = %s", (username,))
    player = cursor.fetchone()

    if not player:
        cursor.execute(
            """INSERT INTO player (id, screen_name, current_airport, Total_fuel, Co2_Max, Goal_points, Co2_consumed, Total_fuel_consumed) 
               VALUES (%s, %s, %s, 2000, 10000, 0, 0, 0)""",
            (username, screen_name, "LFPK")
        )
        conn.commit()
        cursor.execute("SELECT * FROM player WHERE id = %s", (username,))
        player = cursor.fetchone()

    cursor.close()
    conn.close()

    return jsonify({
        "player": player,
        "game_status": check_game_status(player)
    })

@app.route("/api/airports/<current_airport>", methods=["GET"])
def get_airports(current_airport):
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT name, ident, latitude_deg, longitude_deg
        FROM airport
        WHERE type = 'large_airport' AND continent = 'EU' AND ident != %s
    """, (current_airport,))
    airports = cursor.fetchall()
    cursor.close()
    conn.close()

    selected = random.sample(airports, min(4, len(airports)))
    return jsonify(selected)

@app.route("/api/preview-flight", methods=["POST"])
def preview_flight():
    data = request.json
    username = data["username"]
    destination_ident = data["destination"]

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT current_airport, Total_fuel FROM player WHERE id = %s", (username,))
    player = cursor.fetchone()

    cursor.execute("SELECT ident, name, latitude_deg, longitude_deg FROM airport WHERE ident IN (%s, %s)",
                   (player["current_airport"], destination_ident))
    airports = {row["ident"]: row for row in cursor.fetchall()}
    cursor.close()
    conn.close()

    dep = airports[player["current_airport"]]
    dest = airports[destination_ident]

    distance = calculate_distance((dep["latitude_deg"], dep["longitude_deg"]),
                                  (dest["latitude_deg"], dest["longitude_deg"]))
    weather = random.choice(["Clear", "Cloudy", "Storm"])
    fuel = fuel_consumed(distance, weather)
    co2 = co2_consumed(fuel)
    points = calculate_points(distance, co2)
    available_fuel = player["Total_fuel"] or 0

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

@app.route("/api/confirm-flight", methods=["POST"])
def confirm_flight():
    data = request.json
    username = data["username"]
    destination_ident = data["destination"]
    raw = data["raw"]

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        UPDATE player
        SET current_airport = %s, destination = %s,
            Total_fuel = Total_fuel - %s, Total_fuel_consumed = Total_fuel_consumed + %s,
            Co2_consumed = Co2_consumed + %s, Goal_points = Goal_points + %s
        WHERE id = %s
    """, (destination_ident, destination_ident, raw["fuel"],
          raw["fuel"], raw["co2"], raw["points"], username))
    conn.commit()

    cursor.execute("SELECT * FROM player WHERE id = %s", (username,))
    updated_player = cursor.fetchone()
    cursor.close()
    conn.close()

    return jsonify({
        "player": updated_player,
        "game_status": check_game_status(updated_player)
    })

@app.route("/api/refill", methods=["POST"])
def refill_fuel():
    username = request.json["username"]
    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        UPDATE player
        SET Total_fuel = Total_fuel + 2000, Goal_points = Goal_points - %s
        WHERE id = %s AND Goal_points >= %s
    """, (REFILL_COST, username, REFILL_COST))
    conn.commit()

    if cursor.rowcount == 0:
        cursor.close()
        conn.close()
        return jsonify({"error": f"You do not have enough points (need {REFILL_COST})."}), 400

    cursor.execute("SELECT * FROM player WHERE id = %s", (username,))
    player = cursor.fetchone()
    cursor.close()
    conn.close()
    return jsonify({"message": "Bought 2000 litres of fuel!", "player": player})

@app.route("/api/leaderboard", methods=["GET"])
def api_leaderboard():
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT screen_name, Goal_points
        FROM player ORDER BY Goal_points DESC LIMIT 15
    """)
    players = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify(players)

@app.route("/api/restart", methods=["POST"])
def restart():
    player_id = request.json["username"]
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        UPDATE player
        SET current_airport = 'LFPK', Total_fuel = %s, Goal_points = 0,
            Co2_consumed = 0, Total_fuel_consumed = 0
        WHERE id = %s
    """, (START_FUEL, player_id))
    conn.commit()
    cursor.execute("SELECT * FROM player WHERE id = %s", (player_id,))
    player = cursor.fetchone()
    cursor.close()
    conn.close()
    return jsonify({"player": player, "game_status": check_game_status(player)})

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)