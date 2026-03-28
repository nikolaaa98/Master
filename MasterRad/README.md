# SCADA Sistem za Monitoring Elektroenergetske Mreže Smedereva

Inteligentni sistem za real-time praćenje, analizu i predviđanje potrošnje i proizvodnje električne energije na nivou grada Smedereva.

## 📋 Sadržaj

- [O projektu](#o-projektu)
- [Tehnologije](#tehnologije)
- [Struktura projekta](#struktura-projekta)
- [Instalacija](#instalacija)
- [Pokretanje](#pokretanje)
- [Funkcionalnosti](#funkcionalnosti)
- [API Endpoints](#api-endpoints)

## 🎯 O projektu

Sistem simulira rad elektroenergetske mreže grada Smedereva sa sledećim mogućnostima:
- Real-time praćenje proizvodnje 6 elektrana EPS-a (ukupno ~5000 MW kapaciteta)
- Monitoring potrošnje 725 objekata (664 ulice + 61 javni objekat)
- ML predviđanje potrošnje i proizvodnje
- Detekcija i praćenje kvarova
- Analitika i istorijski trendovi
- Interaktivna mapa sa svim objektima

## 🛠 Tehnologije

### Backend
- **Python 3.9+**
- **FastAPI** - REST API framework
- **SQLite** - baza podataka za perzistenciju
- **scikit-learn** - ML algoritmi (Random Forest, Gradient Boosting, Ridge, Linear Regression)
- **NumPy** - numerički proračuni
- **OpenPyXL** - generisanje Excel izveštaja

### Frontend
- **React 19** - UI framework
- **TypeScript** - tipiziran JavaScript
- **Recharts** - grafikoni i vizualizacije
- **Leaflet / React-Leaflet** - interaktivne mape

## 📁 Struktura projekta

```
MasterRad/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI aplikacija, API endpointi
│   │   ├── ml_prediction.py     # ML modul za treniranje i predikcije
│   │   ├── data.json            # Podaci o objektima i ulicama Smedereva
│   │   ├── energy_data.db       # SQLite baza (generiše se automatski)
│   │   ├── models/              # Sačuvani ML modeli (.pkl)
│   │   └── cache/               # Keširani podaci
│   ├── requirements.txt         # Python zavisnosti
│   └── venv/                    # Python virtualno okruženje
├── frontend/
│   ├── src/
│   │   ├── App.tsx              # Glavna komponenta
│   │   ├── Dashboard.tsx        # Real-time podaci
│   │   ├── MapView.tsx          # Interaktivna mapa
│   │   ├── MLPrediction.tsx     # ML treniranje i predviđanje
│   │   ├── OutageMonitor.tsx    # Monitor kvarova
│   │   ├── HistoricalTrends.tsx # Istorijski trendovi
│   │   └── Analytics.tsx        # Analitika po objektu
│   ├── public/
│   └── package.json
├── scripts/
│   └── generate_documentation.py
├── run.sh                       # Skripta za pokretanje
├── stop.sh                      # Skripta za zaustavljanje
└── README.md
```

## 💻 Instalacija

### Preduslovi
- Python 3.9 ili noviji
- Node.js 18 ili noviji
- npm ili yarn

### 1. Kloniranje repozitorijuma
```bash
git clone <repo-url>
cd MasterRad
```

### 2. Backend setup
```bash
# Kreiranje virtualnog okruženja
cd backend
python3 -m venv venv

# Aktivacija virtualnog okruženja
source venv/bin/activate  # Linux/macOS
# ili
venv\Scripts\activate     # Windows

# Instalacija zavisnosti
pip install -r requirements.txt
```

### 3. Frontend setup
```bash
cd frontend
npm install
```

## 🚀 Pokretanje

### Opcija 1: Korišćenjem skripte (preporučeno)
```bash
# Iz root direktorijuma projekta
chmod +x run.sh
./run.sh
```

Skripta automatski pokreće backend i frontend servere.

### Opcija 2: Ručno pokretanje

**Terminal 1 - Backend:**
```bash
cd backend
source venv/bin/activate
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Terminal 2 - Frontend:**
```bash
cd frontend
npm start
```

### Pristup aplikaciji
- **Frontend:** http://localhost:3000
- **Backend API:** http://localhost:8000
- **API Dokumentacija:** http://localhost:8000/docs

### Zaustavljanje
```bash
./stop.sh
```

## ⚡ Funkcionalnosti

### 1. Real-time Dashboard
- Ukupna proizvodnja Srbije (MW)
- Potrošnja Smedereva i udeo u mreži (%)
- Gubici u prenosu
- Detalji po svakoj elektrani

### 2. Interaktivna Mapa
- 725 markera (objekti i ulice)
- Boje po tipu objekta
- Popup sa detaljima potrošnje
- Mogućnost isključenja/uključenja potrošača

### 3. ML Predviđanje
- Izbor objekta ili celog grada
- 4 algoritma: Random Forest, Gradient Boosting, Ridge, Linear Regression
- Treniranje na istorijskim podacima
- Predikcije do 7 dana unapred
- Grafikon i tabela predikcija

### 4. Monitor Kvarova
- Aktivni kvarovi u realnom vremenu
- Istorija kvarova
- Predikcija rizika od kvara
- Statistika po tipovima objekata

### 5. Istorijski Trendovi
- Grafikoni proizvodnje i potrošnje
- Potrošnja po kategorijama
- Top potrošači
- Analiza gubitaka

### 6. Analitika po Objektu
- Detaljna statistika
- Satni proseci
- Obračun troškova (NT/VT tarife)
- Export u Excel

## 🔌 API Endpoints

| Endpoint | Metoda | Opis |
|----------|--------|------|
| `/api/energy-status` | GET | Trenutni status energije |
| `/api/map-data` | GET | Podaci za mapu |
| `/api/historical-trends` | GET | Istorijski trendovi |
| `/api/object-analytics/{name}` | GET | Analitika objekta |
| `/api/outages/active` | GET | Aktivni kvarovi |
| `/api/outages/history` | GET | Istorija kvarova |
| `/api/outages/prediction` | GET | Predikcija kvarova |
| `/api/ml/train` | POST | Treniranje ML modela |
| `/api/ml/predict-city` | GET | Predikcija za grad |
| `/api/ml/predict/{name}` | GET | Predikcija za objekat |
| `/api/recording/toggle` | POST | Uključi/isključi snimanje |

Kompletna API dokumentacija dostupna na: http://localhost:8000/docs

## 📊 Podaci

### Elektrane (6)
- TE Nikola Tesla A (1502 MW)
- TE Nikola Tesla B (1240 MW)
- TE Kostolac A (281 MW)
- TE Kostolac B (700 MW)
- HE Đerdap I (1058 MW)
- HE Đerdap II (270 MW)

### Objekti Smedereva (725)
- 664 ulice sa domaćinstvima
- 6 industrijskih objekata (uključujući HBIS železaru)
- 13 obrazovnih institucija
- 14 državnih institucija
- 5 zdravstvenih ustanova
- 5 sportskih objekata
- I drugi...

## 📝 Licence

Ovaj projekat je razvijen kao master rad.

## 👤 Autor

Nikola Miljković

---

**Napomena:** Aplikacija koristi simulirane podatke za demonstraciju funkcionalnosti SCADA sistema. Vrednosti potrošnje i proizvodnje su bazirane na realnim parametrima elektroenergetskog sistema Srbije.
