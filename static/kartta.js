
const START_AIRPORT = "LKPR"; // Praha
const START_FUEL = 3000;
const FUEL_PER_KM = 1;
const Co2_Max = 2500;
const MAX_FUEL = 3000;
const MAX_POINTS = 100;
let totalPoints = 0;
let co2Used = 0;

const info = document.getElementById("info");
let currentAirport = START_AIRPORT;

const buyFuelButton = document.getElementById("buyFuel");

buyFuelButton.onclick = () => {
  if (totalPoints >= 20) {
    totalPoints -= 20;
    fuel = Math.min(fuel + 3000, MAX_FUEL);

    info.textContent =
      "Ostit 3000 litraa polttoainetta! Polttoainetta: "
      + Math.round(fuel) + " l | Pisteitä: "
      + totalPoints.toFixed(2);

    loadOptions(currentAirport);
  } else {
    info.textContent =
      "Pisteitä ei ole tarpeeksi! Tarvitset 20 pistettä.";
  }
};
const map = L.map("map").setView([50.1, 14.26], 4);

L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 19,
  attribution: "&copy; OpenStreetMap-kartoittajat"
}).addTo(map);

const optionsLayer = L.layerGroup().addTo(map);
const flightLayer = L.layerGroup().addTo(map);

let playerMarker = null;
let previousPosition = null;
let fuel = START_FUEL;
let flights = 0;

const redIcon = L.divIcon({
  className: "",
  html: '<div class="dot-red"></div>',
  iconSize: [16, 16],
  iconAnchor: [8, 8]
});

const playerIcon = L.divIcon({
  className: "",
  html: '<div class="dot-player"></div>',
  iconSize: [22, 22],
  iconAnchor: [11, 11]
});

// Pisteiden laskeminen: 0,05 pistettä kilometriltä
function calculatePoints(distance, fuelUsed) {
  return Math.round(distance * 0.05);
}

function loadOptions(ident) {
  fetch("/api/vaihtoehdot/" + encodeURIComponent(ident))
    .then(response => response.json())
    .then(data => {
      if (data.error) {
        info.textContent = data.error;
        return;
      }

      const current = data.current;
      const position = [current.lat, current.lon];

      // Pelaajan sijainti
      if (playerMarker) {
        map.removeLayer(playerMarker);
      }

      playerMarker = L.marker(position, { icon: playerIcon })
        .addTo(map)
        .bindPopup("Olet täällä: " + current.name);

      // Lentoreitti
      if (previousPosition) {
        L.polyline([previousPosition, position], {
          color: "#007bff",
          weight: 2,
          dashArray: "6 6"
        }).addTo(flightLayer);
      }

      previousPosition = position;

      // Lentokenttävaihtoehdot
      optionsLayer.clearLayers();
      let canFlyAnywhere = false;

      data.options.forEach(airport => {
        const km = airport.distance_km;
        const fuelNeeded = airport.fuel_needed;
        const points = calculatePoints(km, fuelNeeded);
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
          "<b style='color: green;'>Pisteitä lennosta: " +
          Math.round(points) + " p</b><br>" +
          "<b style='color: blue;'>Pisteet yhteensä: " +
          Math.min(totalPoints, MAX_POINTS).toFixed(2) + " p</b>";
        box.appendChild(details);

        const button = document.createElement("button");
        button.className = "fly-btn";

        if (co2Used >= Co2_Max) 
        button.textContent = "CO₂-PÄÄSTÖRAJA YLITETTY!";
        button.disabled = true;

       if (totalPoints >= 100) {
       button.textContent = "🎉 OLET VOITTANUT!";
       button.disabled = true;
      } else {
      button.textContent = enough ? "Lennä tänne" : "Polttoaine ei riitä";
      button.disabled = !enough;
}
      
        button.onclick = () => {
        map.closePopup();

        fuel -= fuelNeeded;       // Vähentää polttoainetta
        co2Used += co2;           // Lisää CO₂-päästöt
        totalPoints = Math.min(totalPoints + points, MAX_POINTS);    // Lisää lennon pisteet vanhoihin pisteisiin
        flights += 1;             // Lisää lentojen määrää
      
      if (co2Used >= Co2_Max) {
      loadOptions(airport.ident);
      return;

    }

      if (totalPoints >= MAX_POINTS) {
      loadOptions(airport.ident);
      return;


  }
        loadOptions(airport.ident);

    };

        box.appendChild(button);

        L.marker([airport.lat, airport.lon], { icon: redIcon })
          .addTo(optionsLayer)
          .bindPopup(box)
          .bindTooltip(Math.round(km) + " km", {
            permanent: true,
            direction: "right",
            offset: [10, 0],
            className: "dist-label"
          });
      });

      // Zoomaus
      const mapPoints = [position].concat(
        data.options.map(a => [a.lat, a.lon])
      );

      map.fitBounds(mapPoints, { padding: [40, 40] });

      let text =
        "Sijainti: " + current.name +
        " | Lentoja: " + flights;

      if (!canFlyAnywhere) {
        text += " | Polttoaine ei riitä yhteenkään lentokenttään.";
      } else {
        text += " | Paina punaista pistettä.";
      }

      info.textContent = text;
    })
    .catch(error => {
      info.textContent = "Tietojen lataus epäonnistui: " + error;
    });
}

loadOptions(START_AIRPORT);
