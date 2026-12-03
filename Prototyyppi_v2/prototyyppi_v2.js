const API_URL = "http://localhost:5000/api";
let currentUser = null;
let pendingFlight = null;

async function loginPlayer() {
    const username = document.getElementById("username").value;
    const screenName = document.getElementById("screen_name").value;

    const res = await fetch(`${API_URL}/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, screen_name: screenName })
    });
    const data = await res.json();
    currentUser = data.player.id;

    document.getElementById("login-section").style.display = "none";
    document.getElementById("game-section").style.display = "block";

    handleGameState(data.player, data.game_status);
}

function showEnding(html) {
    document.getElementById("game-over-message").innerHTML =
        html + `<button onclick="playAgain()">Play again</button>`;
    document.getElementById("choices-section").style.display = "none";
    loadLeaderboard();
}

function handleGameState(player, status) {
    updatePlayerUI(player);
    document.getElementById("flight-preview").style.display = "none";

    if (status === "WON") {
        showEnding(`
            <h2>CONGRATULATIONS! You reached 500 points and won!</h2>
            <p>Final points: ${Math.round(player.Goal_points)} | CO2: ${Math.round(player.Co2_consumed)} kg</p>
        `);
        return;
    }
    if (status === "LOST_ACTIVISTS") {
        showEnding(`<h2>GAME OVER: Caught by the activists! (CO2 limit exceeded)</h2>`);
        return;
    }
    if (status === "LOST_FUEL") {
        showEnding(`
            <h2>GAME OVER: Out of fuel!</h2>
            <p>You can't reach another airport and can't afford to refuel.</p>
        `);
        return;
    }

    document.getElementById("game-over-message").innerHTML = "";
    document.getElementById("choices-section").style.display = "block";
    loadNextAirports(player.current_airport);
}

async function playAgain() {
    const res = await fetch(`${API_URL}/restart`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username: currentUser })
    });
    const data = await res.json();
    handleGameState(data.player, data.game_status);
}



async function loadNextAirports(currentAirport) {
    const res = await fetch(`${API_URL}/airports/${currentAirport}`);
    const airports = await res.json();

    const container = document.getElementById("airport-choices");
    container.innerHTML = "";

    airports.forEach((airport, index) => {
        const btn = document.createElement("button");
        btn.innerText = `${index + 1}. ${airport.name} (${airport.ident})`;
        btn.onclick = () => previewFlight(airport.ident);
        container.appendChild(btn);
    });
}

async function previewFlight(destinationIdent) {
    const res = await fetch(`${API_URL}/preview-flight`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username: currentUser, destination: destinationIdent })
    });
    const flight = await res.json();
    pendingFlight = flight;

    const previewBox = document.getElementById("flight-preview");
    previewBox.style.display = "block";

    let actionButtons = "";
    if (!flight.has_enough_fuel) {
        actionButtons = `
            <p style="color: red;">Not enough fuel! (Available: ${flight.available_fuel} L)</p>
            <button onclick="buyFuel()">Buy 2000L for 100 points</button>
            <button onclick="cancelFlight()">Cancel flight</button>
        `;
    } else {
        actionButtons = `
            <button onclick="confirmFlight()">Take this flight (Yes)</button>
            <button onclick="cancelFlight()">Cancel (No)</button>
        `;
    }

    previewBox.innerHTML = `
        <h3>FLIGHT INFORMATION</h3>
        <p>From: ${flight.from_ident} -> To: ${flight.to_name} (${flight.to_ident})</p>
        <p>Weather: ${flight.weather} | Distance: ${flight.distance} km</p>
        <p>Fuel needed: ${flight.fuel_needed} L | CO2: ${flight.co2} kg | Points: ${flight.points}</p>
        ${actionButtons}
    `;
}

async function confirmFlight() {
    if (!pendingFlight) return;

    const res = await fetch(`${API_URL}/confirm-flight`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            username: currentUser,
            destination: pendingFlight.to_ident,
            raw: pendingFlight.raw
        })
    });
    const data = await res.json();
    pendingFlight = null;

    handleGameState(data.player, data.game_status);
}

function cancelFlight() {
    pendingFlight = null;
    document.getElementById("flight-preview").style.display = "none";
}

async function buyFuel() {
    const res = await fetch(`${API_URL}/refill`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username: currentUser })
    });
    const data = await res.json();

    if (!res.ok) {
        alert(data.error);
        return;
    }

    alert(data.message);
    updatePlayerUI(data.player);
    if (pendingFlight) {
        previewFlight(pendingFlight.to_ident);
    }
}

async function loadLeaderboard() {
    const res = await fetch(`${API_URL}/leaderboard`);
    const players = await res.json();

    const list = document.getElementById("leaderboard-list");
    list.innerHTML = players.map((p, i) => 
        `<li>${i + 1}. ${p.screen_name} - ${Math.round(p.Goal_points || 0)} pts</li>`
    ).join("");
}

function quitGame() {
    document.getElementById("game-section").style.display = "none";
    document.getElementById("login-section").style.display = "block";
    currentUser = null;
    alert("Game ended.");
}

function updatePlayerUI(player) {
    document.getElementById("player-info").innerHTML = `
        <strong>Airport:</strong> ${player.current_airport} | 
        <strong>Fuel:</strong> ${Math.round(player.Total_fuel || 0)} L | 
        <strong>CO2:</strong> ${Math.round(player.Co2_consumed || 0)} / ${player.Co2_Max} kg | 
        <strong>Points:</strong> ${Math.round(player.Goal_points || 0)}
    `;
}

document.addEventListener("DOMContentLoaded", () => {
    loadLeaderboard();
});

loadLeaderboard();