const API_URL = "http://127.0.0.1:5000/api";

async function startNewGame() {
    const name = document.getElementById("playerName").value.trim();

    if (!name) {
        alert("Kirjoita pelinimesi ensin!");
        return;
    }

    try {
        const res = await fetch(`${API_URL}/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ screen_name: name })
        });

        if (!res.ok) {
            alert("Virhe pelin aloituksessa (palvelinvirhe). Tarkista Python-terminaali.");
            return;
        }

        const data = await res.json();

        window.location.href = `/kartta?id=${data.player.id}`;
    } catch (error) {
        alert("Yhteyttä palvelimeen ei saatu. Onko Python-koodi päällä?");
    }
}