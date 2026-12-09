const MAX_FUEL = 3000;
const MAX_POINTS = 1000;
const Co2_Max = 5000;

let totalPoints = 0;
let co2Used = 0;
let fuel = 3000;
let flights = 0;
let currentAirport = "LKPR";

const params = new URLSearchParams(window.location.search);
const playerId = params.get("id") || localStorage.getItem("player_id");
const info = document.getElementById("info");
const buyFuelButton = document.getElementById("buyFuel");

const map = L.map("map").setView([50.1, 14.26], 4);

L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 19,
  attribution: "&copy; OpenStreetMap-kartoittajat"
}).addTo(map);

const optionsLayer = L.layerGroup().addTo(map);
const flightLayer = L.layerGroup().addTo(map);

let playerMarker = null;
let previousPosition = null;

const redIcon = L.divIcon({
  className: "",
  html: '<div class="dot-red"></div>',
  iconSize: [16, 16], 
  iconAnchor: [8, 8]
});

const playerIcon = L.divIcon({
  className: "",
  html: '<div class="dot-player"></div>',
  conSize: [22, 22],
  iconAnchor: [11, 11]
});

if (buyFuelButton) {
  buyFuelButton.onclick = async () => {
    if (!playerId) {
      info.textContent = "Pelaajaa ei tunnistettu! Aloita peli New Game -valikosta.";
      return;
    }

    try {
      const res = await fetch("/api/refill", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username: playerId })
      });
      const data = await res.json();

      if (!res.ok) {
        info.textContent = data.error || "Pisteitä ei ole tarpeeksi! Tarvitset 50 pistettä.";
        return;
      }

      fuel = parseFloat(data.player.Total_fuel);
      totalPoints = parseFloat(data.player.Goal_points);

      info.textContent =
        "Ostit polttoainetta! Polttoainetta: " + Math.round(fuel) +
        " l | Pisteitä: " + totalPoints.toFixed(2);

      loadOptions(currentAirport);
    } catch (err) {
      info.textContent = "Virhe tankkauksessa: " + err;
    }
  };
}

function loadOptions(ident) {
  currentAirport = ident;

  fetch("/api/vaihtoehdot/" + encodeURIComponent(ident))
    .then(response => response.json())
    .then(data => {
      if (data.error) {
        info.textContent = data.error;
        return;
      }

      const current = data.current;
      const position = [current.lat, current.lon];

      if (playerMarker) {
        map.removeLayer(playerMarker);
      }

      playerMarker = L.marker(position, { icon: playerIcon })
        .addTo(map)
        .bindPopup("Olet täällä: " + current.name);

      if (previousPosition) {
        L.polyline([previousPosition, position], {
          color: "#007bff",
          weight: 2,
          dashArray: "6 6"
        }).addTo(flightLayer);
      }

      previousPosition = position;
      optionsLayer.clearLayers();
      let canFlyAnywhere = false;

      data.options.forEach(airport => {
        const km = airport.distance_km;
        const fuelNeeded = airport.fuel_needed;
        const points = airport.points;
        const co2 = airport.co2;
        const enough = fuel >= fuelNeeded;

        if (enough) {
          canFlyAnywhere = true;
        }

        const box = document.createElement("div");

        const title = document.createElement("b");
        title.textContent = airport.name + " (" + airport.ident + ")";
        box.appendChild(title);

        const details = document.createElement("div");
        details.innerHTML =
          "Matka: " + Math.round(km) + " km<br>" +
          "Polttoainetta tarvitaan: " + Math.round(fuelNeeded) + " l<br>" +
          "Polttoainetta jäljellä: " + Math.round(fuel) + " l<br>" +
          "CO₂-päästöt tällä lennolla: " + Math.round(co2) + " kg<br>" +
          "CO₂-päästöjä jäljellä: " + Math.round(Co2_Max - co2Used) + " kg<br>" +
          "<b style='color: green;'>Pisteitä lennosta: " + points.toFixed(1) + " p</b><br>" +
          "<b style='color: blue;'>Pisteet yhteensä: " + totalPoints.toFixed(1) + " p</b>";
        box.appendChild(details);

        const button = document.createElement("button");
        button.className = "fly-btn";

        if (co2Used >= Co2_Max) {
  button.textContent = "CO₂-PÄÄSTÖRAJA YLITETTY!";
  button.disabled = true;
} else if (totalPoints >= MAX_POINTS) {
  button.textContent = "OLET VOITTANUT!";
  button.disabled = true;
} else if (fuel <= 0) {
  button.textContent = "Bensa loppu – tankkaa!";
  button.disabled = true;
} else {
  button.textContent = "Lennä tänne";
}

        button.onclick = async () => {
          map.closePopup();

          try {
            const res = await fetch("/api/confirm-flight", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({
                username: playerId,
                destination: airport.ident,
                raw: {
                  fuel: fuelNeeded,
                  co2: co2,
                  points: points
                }
              })
            });

            const result = await res.json();
            if (!res.ok) {
              info.textContent = "Virhe lennossa: " + (result.error || "Tuntematon virhe");
              return;
            }

            fuel = parseFloat(result.player.Total_fuel);
            co2Used = parseFloat(result.player.Co2_consumed);
            totalPoints = parseFloat(result.player.Goal_points);
            flights += 1;

            if (result.game_status === "WON") {
              window.location.href = "/voitto";
              return;
            }
            if (result.game_status === "LOST_ACTIVISTS") {
              window.location.href = "/co2";
              return;
            }
            if (result.game_status === "LOST_FUEL") {      
              window.location.href = "/bensa";              
              return;
            }
            loadOptions(airport.ident);
          } catch (err) {
            info.textContent = "Palvelinyhteys epäonnistui: " + err;
          }
        };

        box.appendChild(button);

        L.marker([airport.lat, airport.lon], { icon: redIcon })
          .addTo(optionsLayer)
          .bindPopup(box);
      });

      const mapPoints = [position].concat(
        data.options.map(a => [a.lat, a.lon])
      );
      map.fitBounds(mapPoints, { padding: [40, 40] });

            let text =
        "Sijainti: " + current.name +
        " | Lentoja: " + flights +
        " | Pisteet: " + totalPoints.toFixed(1) + " p" +
        " | Polttoaine: " + Math.round(fuel) + " l";

      info.textContent = text;
    })
    .catch(error => {
      info.textContent = "Tietojen lataus epäonnistui: " + error;
    });
}
async function initGame() {
  if (!playerId) {
    info.textContent = "Pelaajaa ei ole valittu – aloitetaan oletuskentältä.";
    loadOptions(currentAirport);
    return;
  }

  try {
    const res = await fetch("/api/player/" + encodeURIComponent(playerId));
    if (res.ok) {
      const p = await res.json();
      currentAirport = p.current_airport || "LKPR";
      fuel = parseFloat(p.Total_fuel ?? 3000);
      co2Used = parseFloat(p.Co2_consumed ?? 0);
      totalPoints = parseFloat(p.Goal_points ?? 0);

      if (totalPoints >= MAX_POINTS) {
        window.location.href = "/voitto";
        return;
      }
      if (co2Used >= Co2_Max) {
        window.location.href = "/co2";
        return;
      }
      if (fuel <= 0) {
        window.location.href = "/bensa";
        return;
      }
    }
  } catch (e) {
    console.error("Pelaajan tietojen haku epäonnistui:", e);
  }

  loadOptions(currentAirport);
}

initGame();