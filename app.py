from flask import Flask, render_template, request
import requests
import math
from groq import Groq

app = Flask(__name__)

# 🔑 Add your Groq API key
client = Groq(api_key="YOUR_GROQ_API_KEY")


# ---------------- AI ----------------
def suggest_doctor(symptom):
    try:
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {
                    "role": "user",
                    "content": f"""
A patient has this symptom: {symptom}.
Choose doctor from:
General Physician, Cardiologist, Dermatologist, Neurologist,
Orthopedic, Pediatrician, ENT Specialist, Gynecologist.
Return only doctor name.
"""
                }
            ]
        )
        return response.choices[0].message.content.strip()
    except:
        return "General Physician"


# ---------------- LOCATION ----------------
def get_coordinates(city):
    url = "https://nominatim.openstreetmap.org/search"
    params = {"q": city, "format": "json"}
    headers = {"User-Agent": "healthcare-agent"}

    try:
        data = requests.get(url, params=params, headers=headers).json()
        if not data:
            return None, None
        return float(data[0]["lat"]), float(data[0]["lon"])
    except:
        return None, None


def get_nearest_city(lat, lon):
    url = "https://nominatim.openstreetmap.org/reverse"
    params = {"lat": lat, "lon": lon, "format": "json"}
    headers = {"User-Agent": "healthcare-agent"}

    try:
        data = requests.get(url, params=params, headers=headers).json()
        address = data.get("address", {})
        return address.get("city") or address.get("town") or address.get("district")
    except:
        return "Unknown"


# ---------------- HOSPITALS ----------------
def get_hospitals(lat, lon):
    url = "https://overpass-api.de/api/interpreter"
    headers = {"User-Agent": "healthcare-agent"}

    for radius in [0.04, 0.1, 0.2]:
        query = f"""
        [out:json][timeout:25];
        (
          node["amenity"="hospital"]({lat-radius},{lon-radius},{lat+radius},{lon+radius});
          node["amenity"="clinic"]({lat-radius},{lon-radius},{lat+radius},{lon+radius});
        );
        out center;
        """

        try:
            res = requests.get(url, params={'data': query}, headers=headers, timeout=10)
            data = res.json()
            if data["elements"]:
                return data["elements"]
        except:
            continue

    return []


# ---------------- DISTANCE ----------------
def distance(lat1, lon1, lat2, lon2):
    R = 6371
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)

    a = (math.sin(dlat/2)**2 +
         math.cos(math.radians(lat1)) *
         math.cos(math.radians(lat2)) *
         math.sin(dlon/2)**2)

    return round(R * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a)), 2)


# ---------------- MAIN ROUTE ----------------
@app.route("/", methods=["GET", "POST"])
def home():
    result = None

    if request.method == "POST":
        city = request.form["city"]
        symptom = request.form["symptom"]

        doctor = suggest_doctor(symptom)
        lat, lon = get_coordinates(city)

        if lat:
            hospitals_data = get_hospitals(lat, lon)

            hospitals = []

            for h in hospitals_data:
                name = h.get("tags", {}).get("name", "No name")

                if "lat" in h:
                    h_lat, h_lon = h["lat"], h["lon"]
                elif "center" in h:
                    h_lat, h_lon = h["center"]["lat"], h["center"]["lon"]
                else:
                    continue

                dist = distance(lat, lon, h_lat, h_lon)

                hospitals.append({
                    "name": name,
                    "distance": dist,
                    "lat": h_lat,
                    "lon": h_lon
                    })

            hospitals = sorted(hospitals, key=lambda x: x["distance"])[:10]

            result = {
                "doctor": doctor,
                "city": city,
                "lat": lat,
                "lon": lon,
                "hospitals": hospitals
            }

    return render_template("index.html", result=result)


if __name__ == "__main__":
    app.run(debug=True)