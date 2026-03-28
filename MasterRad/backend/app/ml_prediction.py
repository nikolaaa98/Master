"""
ML modul za predviđanje potrošnje i proizvodnje električne energije.
Koristi Random Forest, Gradient Boosting, Linear i Ridge Regression algoritme.

Dodatni feature-i za bolje predviđanje:
- Meteorološki podaci (temperatura, vlažnost, vetar, oblačnost, pritisak)
- Kalendar i praznici (državni i verski praznici, školski raspust)
- Lag features (istorijski podaci o potrošnji)
- Industrijski faktori (radni sati, smene)
- Tarifni periodi (VT/NT)
- Sunčevo svetlo (izlazak, zalazak, trajanje dana)
"""

import os
import pickle
import sqlite3
import numpy as np
import requests
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
import warnings
warnings.filterwarnings('ignore')

# Putanja do baze i modela
DB_PATH = os.path.join(os.path.dirname(__file__), "energy_data.db")
MODELS_DIR = os.path.join(os.path.dirname(__file__), "models")

# Kreiraj folder za modele ako ne postoji
os.makedirs(MODELS_DIR, exist_ok=True)

# Koordinate Smedereva za vremensku prognozu
SMEDEREVO_LAT = 44.6636
SMEDEREVO_LON = 20.9280

# Srpski državni i verski praznici (mesec, dan)
SERBIAN_HOLIDAYS = [
    (1, 1),   # Nova godina
    (1, 2),   # Nova godina
    (1, 7),   # Božić (pravoslavni)
    (2, 15),  # Dan državnosti
    (2, 16),  # Dan državnosti
    (5, 1),   # Praznik rada
    (5, 2),   # Praznik rada
    (11, 11), # Dan primirja
]

# Pravoslavni pokretni praznici (približno, variraju po godinama)
# Vaskrs 2024: 5. maj, 2025: 20. april
EASTER_DATES = {
    2024: (5, 5),
    2025: (4, 20),
    2026: (4, 12),
    2027: (5, 2),
}

# Cache za vremenske podatke (da ne spamujemo API)
_weather_cache: Dict[str, Dict] = {}
_weather_cache_time: Dict[str, datetime] = {}
WEATHER_CACHE_DURATION = timedelta(minutes=30)


def get_weather_data(timestamp: datetime) -> Dict:
    """
    Dohvati meteorološke podatke za Smederevo.
    Koristi Open-Meteo API (besplatan, bez API ključa).
    """
    cache_key = timestamp.strftime('%Y-%m-%d-%H')
    
    # Proveri cache
    if cache_key in _weather_cache:
        cache_time = _weather_cache_time.get(cache_key, datetime.min)
        if datetime.now() - cache_time < WEATHER_CACHE_DURATION:
            return _weather_cache[cache_key]
    
    try:
        # Open-Meteo API za istorijske i trenutne podatke
        date_str = timestamp.strftime('%Y-%m-%d')
        hour = timestamp.hour
        
        # Za buduće podatke koristi forecast
        if timestamp > datetime.now():
            url = (
                f"https://api.open-meteo.com/v1/forecast?"
                f"latitude={SMEDEREVO_LAT}&longitude={SMEDEREVO_LON}"
                f"&hourly=temperature_2m,relative_humidity_2m,wind_speed_10m,"
                f"cloud_cover,surface_pressure,precipitation"
                f"&timezone=Europe/Belgrade"
            )
        else:
            # Za prošle podatke koristi archive API
            url = (
                f"https://archive-api.open-meteo.com/v1/archive?"
                f"latitude={SMEDEREVO_LAT}&longitude={SMEDEREVO_LON}"
                f"&start_date={date_str}&end_date={date_str}"
                f"&hourly=temperature_2m,relative_humidity_2m,wind_speed_10m,"
                f"cloud_cover,surface_pressure,precipitation"
                f"&timezone=Europe/Belgrade"
            )
        
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            data = response.json()
            hourly = data.get('hourly', {})
            
            # Pronađi podatke za traženi sat
            times = hourly.get('time', [])
            target_time = timestamp.strftime('%Y-%m-%dT%H:00')
            
            idx = 0
            for i, t in enumerate(times):
                if t.startswith(timestamp.strftime('%Y-%m-%dT%H')):
                    idx = i
                    break
            
            weather = {
                'temperature': hourly.get('temperature_2m', [15.0])[idx] if hourly.get('temperature_2m') else 15.0,
                'humidity': hourly.get('relative_humidity_2m', [60.0])[idx] if hourly.get('relative_humidity_2m') else 60.0,
                'wind_speed': hourly.get('wind_speed_10m', [5.0])[idx] if hourly.get('wind_speed_10m') else 5.0,
                'cloud_cover': hourly.get('cloud_cover', [50.0])[idx] if hourly.get('cloud_cover') else 50.0,
                'pressure': hourly.get('surface_pressure', [1013.0])[idx] if hourly.get('surface_pressure') else 1013.0,
                'precipitation': hourly.get('precipitation', [0.0])[idx] if hourly.get('precipitation') else 0.0,
            }
            
            # Sačuvaj u cache
            _weather_cache[cache_key] = weather
            _weather_cache_time[cache_key] = datetime.now()
            
            return weather
    except Exception as e:
        print(f"Greška pri dohvatanju vremenskih podataka: {e}")
    
    # Prosečne vrednosti za Smederevo ako API ne radi
    return get_average_weather_for_month(timestamp.month)


def get_average_weather_for_month(month: int) -> Dict:
    """
    Vraća prosečne vremenske uslove za Smederevo po mesecu.
    """
    # Prosečne temperature po mesecima za Smederevo (°C)
    avg_temps = {
        1: 0.5, 2: 3.0, 3: 8.0, 4: 14.0, 5: 19.0, 6: 22.5,
        7: 24.5, 8: 24.0, 9: 19.5, 10: 13.5, 11: 7.0, 12: 2.0
    }
    
    # Prosečna vlažnost po mesecima (%)
    avg_humidity = {
        1: 80, 2: 75, 3: 68, 4: 65, 5: 65, 6: 63,
        7: 60, 8: 60, 9: 65, 10: 72, 11: 78, 12: 82
    }
    
    return {
        'temperature': avg_temps.get(month, 15.0),
        'humidity': avg_humidity.get(month, 65.0),
        'wind_speed': 5.0,
        'cloud_cover': 50.0,
        'pressure': 1013.0,
        'precipitation': 0.0,
    }


def get_sunlight_data(timestamp: datetime) -> Dict:
    """
    Izračunaj podatke o sunčevom svetlu za dati datum i lokaciju.
    """
    from math import sin, cos, acos, radians, degrees
    
    # Pojednostavljen proračun izlaska/zalaska sunca
    day_of_year = timestamp.timetuple().tm_yday
    lat = radians(SMEDEREVO_LAT)
    
    # Deklinacija sunca
    declination = radians(-23.45) * cos(radians(360 / 365 * (day_of_year + 10)))
    
    # Satni ugao izlaska sunca
    try:
        hour_angle = acos(-sin(lat) * sin(declination) / (cos(lat) * cos(declination)))
        hour_angle_deg = degrees(hour_angle)
    except:
        hour_angle_deg = 90  # Default za ekstremne slučajeve
    
    # Izlazak i zalazak sunca (u satima od ponoći)
    sunrise = 12 - hour_angle_deg / 15
    sunset = 12 + hour_angle_deg / 15
    day_length = sunset - sunrise
    
    # Trenutni položaj sunca (0-1, gde 0.5 je podne)
    current_hour = timestamp.hour + timestamp.minute / 60
    if sunrise <= current_hour <= sunset:
        sun_position = (current_hour - sunrise) / day_length
        is_daylight = 1
    else:
        sun_position = 0
        is_daylight = 0
    
    return {
        'sunrise_hour': round(sunrise, 2),
        'sunset_hour': round(sunset, 2),
        'day_length_hours': round(day_length, 2),
        'is_daylight': is_daylight,
        'sun_position': round(sun_position, 3),
    }


def is_holiday(timestamp: datetime) -> Tuple[int, int]:
    """
    Proveri da li je datum praznik.
    Vraća (is_holiday, holiday_type) gde je holiday_type:
    0 = nije praznik
    1 = državni praznik
    2 = verski praznik
    3 = produženi vikend (petak pre praznika ili ponedeljak posle)
    """
    month = timestamp.month
    day = timestamp.day
    year = timestamp.year
    
    # Državni i verski praznici
    for h_month, h_day in SERBIAN_HOLIDAYS:
        if month == h_month and day == h_day:
            if h_month == 1 and h_day == 7:  # Božić
                return (1, 2)
            return (1, 1)
    
    # Vaskrs (pokretni praznik)
    easter = EASTER_DATES.get(year)
    if easter:
        e_month, e_day = easter
        # Vaskrs + Vaskršnji ponedeljak
        if month == e_month and day in [e_day, e_day + 1]:
            return (1, 2)
        # Veliki petak
        if month == e_month and day == e_day - 2:
            return (1, 2)
    
    # Provera za produženi vikend
    weekday = timestamp.weekday()
    tomorrow = timestamp + timedelta(days=1)
    yesterday = timestamp - timedelta(days=1)
    
    # Petak pre praznika
    if weekday == 4:  # Petak
        for h_month, h_day in SERBIAN_HOLIDAYS:
            if tomorrow.month == h_month and tomorrow.day == h_day:
                return (1, 3)
    
    # Ponedeljak posle praznika
    if weekday == 0:  # Ponedeljak
        for h_month, h_day in SERBIAN_HOLIDAYS:
            if yesterday.month == h_month and yesterday.day == h_day:
                return (1, 3)
    
    return (0, 0)


def is_school_break(timestamp: datetime) -> int:
    """
    Proveri da li je školski raspust (manji industrijski kapacitet).
    """
    month = timestamp.month
    day = timestamp.day
    
    # Zimski raspust (25. dec - 15. jan)
    if (month == 12 and day >= 25) or (month == 1 and day <= 15):
        return 1
    
    # Letnji raspust (15. jun - 1. sep)
    if (month == 6 and day >= 15) or month in [7, 8] or (month == 9 and day == 1):
        return 1
    
    # Prolećni raspust (kraj aprila, ~1 nedelja)
    if month == 4 and 20 <= day <= 30:
        return 1
    
    return 0


def get_tariff_info(timestamp: datetime) -> Dict:
    """
    Odredi tarifni period (VT/NT) prema EPS tarifama za domaćinstva.
    """
    hour = timestamp.hour
    weekday = timestamp.weekday()
    month = timestamp.month
    
    # Zimska tarifa (novembar - mart)
    if month in [11, 12, 1, 2, 3]:
        # Viša tarifa: 06-22h radnim danima
        if weekday < 5 and 6 <= hour < 22:
            return {
                'tariff': 'VT',
                'tariff_code': 1,
                'price_rsd_kwh': 9.613,  # Viša tarifa
                'season': 'winter'
            }
        else:
            return {
                'tariff': 'NT',
                'tariff_code': 0,
                'price_rsd_kwh': 3.041,  # Niža tarifa
                'season': 'winter'
            }
    else:
        # Letnja tarifa (april - oktobar)
        # Viša tarifa: 08-24h radnim danima
        if weekday < 5 and 8 <= hour < 24:
            return {
                'tariff': 'VT',
                'tariff_code': 1,
                'price_rsd_kwh': 9.613,
                'season': 'summer'
            }
        else:
            return {
                'tariff': 'NT',
                'tariff_code': 0,
                'price_rsd_kwh': 3.041,
                'season': 'summer'
            }


def get_industrial_factor(timestamp: datetime) -> Dict:
    """
    Izračunaj industrijske faktore (smene, radni dani fabrika).
    """
    hour = timestamp.hour
    weekday = timestamp.weekday()
    holiday, _ = is_holiday(timestamp)
    
    # Fabrike rade 24/7 ali sa različitim kapacitetom
    if weekday < 5 and not holiday:
        # Radni dan
        if 6 <= hour < 14:
            shift = 'first'  # Prva smena - pun kapacitet
            industrial_activity = 1.0
        elif 14 <= hour < 22:
            shift = 'second'  # Druga smena - 90%
            industrial_activity = 0.9
        else:
            shift = 'third'  # Treća smena - 60%
            industrial_activity = 0.6
    elif weekday == 5:  # Subota
        if 6 <= hour < 14:
            shift = 'saturday_morning'
            industrial_activity = 0.5
        else:
            shift = 'saturday_rest'
            industrial_activity = 0.2
    else:  # Nedelja i praznici
        shift = 'minimal'
        industrial_activity = 0.15
    
    return {
        'shift': shift,
        'industrial_activity': industrial_activity,
        'is_working_hours': 1 if (weekday < 5 and 7 <= hour < 16) else 0,
        'is_industrial_peak': 1 if (weekday < 5 and 9 <= hour < 12) else 0,
    }


def extract_time_features(timestamp: datetime, include_weather: bool = True, 
                          include_extended: bool = True) -> Dict:
    """
    Izvuci sve karakteristike iz timestamp-a za ML model.
    
    Args:
        timestamp: Datum i vreme
        include_weather: Da li uključiti vremenske podatke
        include_extended: Da li uključiti proširene feature-e (praznici, tarife, itd.)
    """
    features = {
        # Osnovni vremenski feature-i
        'hour': timestamp.hour,
        'day_of_week': timestamp.weekday(),  # 0=ponedeljak, 6=nedelja
        'day_of_month': timestamp.day,
        'month': timestamp.month,
        'is_weekend': 1 if timestamp.weekday() >= 5 else 0,
        'is_night': 1 if timestamp.hour < 6 or timestamp.hour >= 23 else 0,
        'is_morning_peak': 1 if 6 <= timestamp.hour < 9 else 0,
        'is_evening_peak': 1 if 17 <= timestamp.hour < 22 else 0,
        
        # Ciklični feature-i (sin/cos encoding)
        'hour_sin': np.sin(2 * np.pi * timestamp.hour / 24),
        'hour_cos': np.cos(2 * np.pi * timestamp.hour / 24),
        'day_sin': np.sin(2 * np.pi * timestamp.weekday() / 7),
        'day_cos': np.cos(2 * np.pi * timestamp.weekday() / 7),
        'month_sin': np.sin(2 * np.pi * timestamp.month / 12),
        'month_cos': np.cos(2 * np.pi * timestamp.month / 12),
        'day_of_year_sin': np.sin(2 * np.pi * timestamp.timetuple().tm_yday / 365),
        'day_of_year_cos': np.cos(2 * np.pi * timestamp.timetuple().tm_yday / 365),
    }
    
    if include_extended:
        # Praznici
        holiday, holiday_type = is_holiday(timestamp)
        features['is_holiday'] = holiday
        features['holiday_type'] = holiday_type
        features['is_school_break'] = is_school_break(timestamp)
        
        # Tarife
        tariff = get_tariff_info(timestamp)
        features['tariff_code'] = tariff['tariff_code']
        features['is_winter_season'] = 1 if tariff['season'] == 'winter' else 0
        
        # Industrijski faktori
        industrial = get_industrial_factor(timestamp)
        features['industrial_activity'] = industrial['industrial_activity']
        features['is_working_hours'] = industrial['is_working_hours']
        features['is_industrial_peak'] = industrial['is_industrial_peak']
        
        # Sunčevo svetlo
        sunlight = get_sunlight_data(timestamp)
        features['day_length_hours'] = sunlight['day_length_hours']
        features['is_daylight'] = sunlight['is_daylight']
        features['sun_position'] = sunlight['sun_position']
    
    if include_weather:
        # Meteorološki podaci
        weather = get_weather_data(timestamp)
        features['temperature'] = weather['temperature']
        features['humidity'] = weather['humidity']
        features['wind_speed'] = weather['wind_speed']
        features['cloud_cover'] = weather['cloud_cover']
        features['pressure'] = weather['pressure']
        features['precipitation'] = weather['precipitation']
        
        # Izvedeni vremenski feature-i
        features['heating_degree'] = max(0, 18 - weather['temperature'])  # Za grejanje
        features['cooling_degree'] = max(0, weather['temperature'] - 24)  # Za hlađenje
        features['is_cold'] = 1 if weather['temperature'] < 5 else 0
        features['is_hot'] = 1 if weather['temperature'] > 28 else 0
        features['is_rainy'] = 1 if weather['precipitation'] > 0.1 else 0
        features['is_cloudy'] = 1 if weather['cloud_cover'] > 70 else 0
    
    return features


def get_lag_features(timestamp: datetime, object_name: Optional[str] = None, 
                      consumption_history: Optional[List[float]] = None) -> Dict:
    """
    Dohvati lag feature-e (istorijske podatke o potrošnji).
    Ovo su najvažniji feature-i za predviđanje!
    
    Args:
        timestamp: Trenutni timestamp
        object_name: Ime objekta (None za grad)
        consumption_history: Lista istorijskih potrošnji (ako je dostupna)
    """
    lag_features = {
        'lag_1h': 0,      # Potrošnja pre 1 sat
        'lag_2h': 0,      # Potrošnja pre 2 sata
        'lag_3h': 0,      # Potrošnja pre 3 sata
        'lag_6h': 0,      # Potrošnja pre 6 sati
        'lag_12h': 0,     # Potrošnja pre 12 sati
        'lag_24h': 0,     # Potrošnja pre 24 sata (isti sat prethodnog dana)
        'lag_168h': 0,    # Potrošnja pre 168 sati (isti sat prošle nedelje)
        'rolling_avg_6h': 0,   # Prosek poslednjih 6 sati
        'rolling_avg_24h': 0,  # Prosek poslednjih 24 sata
        'rolling_std_24h': 0,  # Standardna devijacija poslednjih 24 sata
        'trend_6h': 0,    # Trend poslednjih 6 sati
    }
    
    if consumption_history and len(consumption_history) > 0:
        # Ako imamo istoriju, izračunaj lag feature-e
        hist = list(reversed(consumption_history))  # Najnoviji prvo
        
        if len(hist) >= 1:
            lag_features['lag_1h'] = hist[0]
        if len(hist) >= 2:
            lag_features['lag_2h'] = hist[1]
        if len(hist) >= 3:
            lag_features['lag_3h'] = hist[2]
        if len(hist) >= 6:
            lag_features['lag_6h'] = hist[5]
            lag_features['rolling_avg_6h'] = np.mean(hist[:6])
            lag_features['trend_6h'] = (hist[0] - hist[5]) / 5 if hist[5] != 0 else 0
        if len(hist) >= 12:
            lag_features['lag_12h'] = hist[11]
        if len(hist) >= 24:
            lag_features['lag_24h'] = hist[23]
            lag_features['rolling_avg_24h'] = np.mean(hist[:24])
            lag_features['rolling_std_24h'] = np.std(hist[:24])
        if len(hist) >= 168:
            lag_features['lag_168h'] = hist[167]
    else:
        # Dohvati iz baze
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            if object_name:
                cursor.execute('''
                    SELECT consumption FROM object_data
                    WHERE name = ? AND timestamp < ?
                    ORDER BY timestamp DESC
                    LIMIT 168
                ''', (object_name, timestamp.strftime('%Y-%m-%d %H:%M:%S')))
            else:
                cursor.execute('''
                    SELECT consumption FROM city_data
                    WHERE timestamp < ?
                    ORDER BY timestamp DESC
                    LIMIT 168
                ''', (timestamp.strftime('%Y-%m-%d %H:%M:%S'),))
            
            rows = cursor.fetchall()
            conn.close()
            
            if rows:
                hist = [r[0] for r in rows]
                if len(hist) >= 1:
                    lag_features['lag_1h'] = hist[0]
                if len(hist) >= 2:
                    lag_features['lag_2h'] = hist[1]
                if len(hist) >= 3:
                    lag_features['lag_3h'] = hist[2]
                if len(hist) >= 6:
                    lag_features['lag_6h'] = hist[5]
                    lag_features['rolling_avg_6h'] = np.mean(hist[:6])
                    lag_features['trend_6h'] = (hist[0] - hist[5]) / 5 if hist[5] != 0 else 0
                if len(hist) >= 12:
                    lag_features['lag_12h'] = hist[11]
                if len(hist) >= 24:
                    lag_features['lag_24h'] = hist[23]
                    lag_features['rolling_avg_24h'] = np.mean(hist[:24])
                    lag_features['rolling_std_24h'] = np.std(hist[:24])
                if len(hist) >= 168:
                    lag_features['lag_168h'] = hist[167]
        except Exception as e:
            print(f"Greška pri dohvatanju lag feature-a: {e}")
    
    return lag_features


def get_training_data(hours: int = 168, object_name: Optional[str] = None, 
                      include_weather: bool = True, include_lag: bool = True) -> Tuple[np.ndarray, np.ndarray, np.ndarray, List[str]]:
    """
    Dohvati podatke za treniranje iz baze.
    
    Args:
        hours: Broj sati istorije za korišćenje
        object_name: Ime objekta (None za ceo grad)
        include_weather: Da li uključiti vremenske podatke
        include_lag: Da li uključiti lag feature-e
    
    Returns:
        X: Feature matrica
        y_consumption: Target za potrošnju
        y_production: Target za proizvodnju
        timestamps: Lista timestamp-ova
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    if object_name:
        # Podaci za specifični objekat/ulicu
        if hours <= 0:
            # Uzmi sve dostupne podatke
            cursor.execute('''
                SELECT timestamp, consumption, production, type
                FROM object_data
                WHERE name = ?
                ORDER BY timestamp ASC
            ''', (object_name,))
        else:
            cursor.execute('''
                SELECT timestamp, consumption, production, type
                FROM object_data
                WHERE name = ? AND timestamp > datetime('now', ?)
                ORDER BY timestamp ASC
            ''', (object_name, f'-{hours} hours'))
    else:
        # Podaci za ceo grad
        if hours <= 0:
            # Uzmi sve dostupne podatke
            cursor.execute('''
                SELECT timestamp, consumption, production, 'city' as type
                FROM city_data
                ORDER BY timestamp ASC
            ''')
        else:
            cursor.execute('''
                SELECT timestamp, consumption, production, 'city' as type
                FROM city_data
                WHERE timestamp > datetime('now', ?)
                ORDER BY timestamp ASC
            ''', (f'-{hours} hours',))
    
    rows = cursor.fetchall()
    conn.close()
    
    if len(rows) < 10:
        return np.array([]), np.array([]), np.array([]), []
    
    X_list = []
    y_consumption = []
    y_production = []
    timestamps = []
    
    # Za lag feature-e, potrebna nam je istorija potrošnje
    consumption_history = []
    
    for i, row in enumerate(rows):
        try:
            ts = datetime.strptime(row[0], '%Y-%m-%d %H:%M:%S')
        except:
            try:
                ts = datetime.fromisoformat(row[0])
            except:
                continue
        
        # Izvuci feature-e
        # Za brže treniranje, koristi keširane prosečne vremenske podatke umesto API
        features = extract_time_features(ts, include_weather=False, include_extended=True)
        
        # Dodaj prosečne vremenske podatke za mesec (brže od API-ja)
        if include_weather:
            weather = get_average_weather_for_month(ts.month)
            features['temperature'] = weather['temperature']
            features['humidity'] = weather['humidity']
            features['wind_speed'] = weather['wind_speed']
            features['cloud_cover'] = weather['cloud_cover']
            features['pressure'] = weather['pressure']
            features['precipitation'] = weather['precipitation']
            features['heating_degree'] = max(0, 18 - weather['temperature'])
            features['cooling_degree'] = max(0, weather['temperature'] - 24)
            features['is_cold'] = 1 if weather['temperature'] < 5 else 0
            features['is_hot'] = 1 if weather['temperature'] > 28 else 0
            features['is_rainy'] = 0
            features['is_cloudy'] = 0
        
        # Lag feature-i
        if include_lag and len(consumption_history) > 0:
            lag_features = get_lag_features(ts, object_name, consumption_history)
            features.update(lag_features)
        elif include_lag:
            # Dodaj nule za lag ako nema istorije
            lag_features = get_lag_features(ts, object_name, [])
            features.update(lag_features)
        
        X_list.append(list(features.values()))
        y_consumption.append(row[1] if row[1] is not None else 0)
        y_production.append(row[2] if row[2] is not None else 0)
        timestamps.append(row[0])
        
        # Dodaj trenutnu potrošnju u istoriju za sledeći uzorak
        consumption_history.append(row[1] if row[1] is not None else 0)
    
    return np.array(X_list), np.array(y_consumption), np.array(y_production), timestamps


def get_feature_names(include_weather: bool = True, include_lag: bool = True) -> List[str]:
    """
    Vraća nazive svih feature-a za prikaz važnosti.
    """
    names = [
        # Osnovni vremenski
        'Sat', 'Dan u nedelji', 'Dan u mesecu', 'Mesec',
        'Vikend', 'Noć', 'Jutarnji pik', 'Večernji pik',
        # Ciklični
        'Sat (sin)', 'Sat (cos)', 'Dan (sin)', 'Dan (cos)',
        'Mesec (sin)', 'Mesec (cos)', 'Dan godine (sin)', 'Dan godine (cos)',
        # Prošireni
        'Praznik', 'Tip praznika', 'Školski raspust',
        'Tarifni kod', 'Zimska sezona',
        'Industrijska aktivnost', 'Radno vreme', 'Industrijski pik',
        'Dužina dana', 'Dnevno svetlo', 'Pozicija sunca',
    ]
    
    if include_weather:
        names.extend([
            'Temperatura', 'Vlažnost', 'Brzina vetra',
            'Oblačnost', 'Pritisak', 'Padavine',
            'Stepen grejanja', 'Stepen hlađenja',
            'Hladno', 'Vruće', 'Kišovito', 'Oblačno'
        ])
    
    if include_lag:
        names.extend([
            'Lag 1h', 'Lag 2h', 'Lag 3h', 'Lag 6h',
            'Lag 12h', 'Lag 24h', 'Lag 168h',
            'Prosek 6h', 'Prosek 24h', 'StdDev 24h', 'Trend 6h'
        ])
    
    return names


def train_model(hours: int = 168, object_name: Optional[str] = None, algorithm: str = 'random_forest',
                include_weather: bool = True, include_lag: bool = True) -> Dict:
    """
    Treniraj ML model za predviđanje potrošnje i proizvodnje.
    
    Args:
        hours: Broj sati podataka za treniranje
        object_name: Ime objekta/ulice (None za ceo grad)
        algorithm: 'random_forest', 'gradient_boosting', 'linear', 'ridge'
        include_weather: Uključi vremenske feature-e
        include_lag: Uključi lag feature-e (istorijske podatke)
    
    Returns:
        Dict sa informacijama o treniranju i metrici
    """
    X, y_consumption, y_production, timestamps = get_training_data(
        hours, object_name, include_weather, include_lag
    )
    
    if len(X) < 20:
        return {
            'success': False,
            'error': f'Nedovoljno podataka za treniranje. Potrebno minimum 20 uzoraka, pronađeno {len(X)}.',
            'samples': len(X)
        }
    
    # Podeli podatke na train/test
    X_train, X_test, y_cons_train, y_cons_test = train_test_split(
        X, y_consumption, test_size=0.2, random_state=42
    )
    _, _, y_prod_train, y_prod_test = train_test_split(
        X, y_production, test_size=0.2, random_state=42
    )
    
    # Standardizacija
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)
    
    # Odaberi algoritam sa poboljšanim hiperparametrima
    if algorithm == 'random_forest':
        model_consumption = RandomForestRegressor(
            n_estimators=150,  # Povećano
            max_depth=15,      # Povećano za više feature-a
            min_samples_split=4,
            min_samples_leaf=2,
            random_state=42,
            n_jobs=-1
        )
        model_production = RandomForestRegressor(
            n_estimators=150,
            max_depth=15,
            min_samples_split=4,
            min_samples_leaf=2,
            random_state=42,
            n_jobs=-1
        )
        algorithm_name = 'Random Forest'
    elif algorithm == 'gradient_boosting':
        model_consumption = GradientBoostingRegressor(
            n_estimators=150,
            max_depth=6,
            learning_rate=0.08,
            min_samples_split=4,
            random_state=42
        )
        model_production = GradientBoostingRegressor(
            n_estimators=150,
            max_depth=6,
            learning_rate=0.08,
            min_samples_split=4,
            random_state=42
        )
        algorithm_name = 'Gradient Boosting'
    elif algorithm == 'ridge':
        model_consumption = Ridge(alpha=0.5)
        model_production = Ridge(alpha=0.5)
        algorithm_name = 'Ridge Regression'
    else:
        model_consumption = LinearRegression()
        model_production = LinearRegression()
        algorithm_name = 'Linear Regression'
    
    # Treniraj modele
    model_consumption.fit(X_train_scaled, y_cons_train)
    model_production.fit(X_train_scaled, y_prod_train)
    
    # Evaluacija
    y_cons_pred = model_consumption.predict(X_test_scaled)
    y_prod_pred = model_production.predict(X_test_scaled)
    
    # Metrike za potrošnju
    cons_mae = mean_absolute_error(y_cons_test, y_cons_pred)
    cons_rmse = np.sqrt(mean_squared_error(y_cons_test, y_cons_pred))
    cons_r2 = r2_score(y_cons_test, y_cons_pred)
    
    # Metrike za proizvodnju
    prod_mae = mean_absolute_error(y_prod_test, y_prod_pred)
    prod_rmse = np.sqrt(mean_squared_error(y_prod_test, y_prod_pred))
    prod_r2 = r2_score(y_prod_test, y_prod_pred)
    
    # Sačuvaj modele
    model_key = object_name if object_name else 'city'
    model_key = model_key.replace(' ', '_').replace('/', '_')
    
    model_data = {
        'scaler': scaler,
        'model_consumption': model_consumption,
        'model_production': model_production,
        'algorithm': algorithm,
        'trained_at': datetime.now().isoformat(),
        'training_hours': hours,
        'samples': len(X),
        'include_weather': include_weather,
        'include_lag': include_lag,
        'feature_count': X.shape[1]
    }
    
    model_path = os.path.join(MODELS_DIR, f'{model_key}_model.pkl')
    with open(model_path, 'wb') as f:
        pickle.dump(model_data, f)
    
    # Feature importance (za tree-based algoritme)
    feature_names = get_feature_names(include_weather, include_lag)
    
    feature_importance = None
    if hasattr(model_consumption, 'feature_importances_'):
        importance = model_consumption.feature_importances_
        # Osiguraj da su dužine iste
        min_len = min(len(feature_names), len(importance))
        feature_importance = [
            {'feature': name, 'importance': round(float(imp) * 100, 2)}
            for name, imp in sorted(zip(feature_names[:min_len], importance[:min_len]), key=lambda x: -x[1])
        ][:12]  # Top 12 features (povećano zbog više feature-a)
    
    return {
        'success': True,
        'object_name': object_name if object_name else 'Grad Smederevo',
        'algorithm': algorithm_name,
        'training_hours': hours,
        'training_samples': len(X),
        'feature_count': X.shape[1],
        'train_size': len(X_train),
        'test_size': len(X_test),
        'consumption_metrics': {
            'mae': round(cons_mae, 4),
            'rmse': round(cons_rmse, 4),
            'r2_score': round(cons_r2, 4),
            'accuracy_percent': round(max(0, cons_r2 * 100), 2)
        },
        'production_metrics': {
            'mae': round(prod_mae, 4),
            'rmse': round(prod_rmse, 4),
            'r2_score': round(prod_r2, 4),
            'accuracy_percent': round(max(0, prod_r2 * 100), 2)
        },
        'feature_importance': feature_importance,
        'model_path': model_path,
        'features_used': {
            'time_features': True,
            'weather_features': include_weather,
            'lag_features': include_lag,
            'holiday_features': True,
            'tariff_features': True,
            'industrial_features': True,
            'sunlight_features': True
        }
    }


def predict_energy(object_name: Optional[str] = None, hours_ahead: int = 24,
                   include_weather: bool = True) -> Dict:
    """
    Predvidi potrošnju i proizvodnju za naredni period.
    
    Args:
        object_name: Ime objekta/ulice (None za ceo grad)
        hours_ahead: Broj sati unapred za predviđanje
        include_weather: Koristi realne vremenske podatke
    
    Returns:
        Dict sa predikcijama
    """
    model_key = object_name if object_name else 'city'
    model_key = model_key.replace(' ', '_').replace('/', '_')
    model_path = os.path.join(MODELS_DIR, f'{model_key}_model.pkl')
    
    if not os.path.exists(model_path):
        return {
            'success': False,
            'error': f'Model nije pronađen. Potrebno je prvo trenirati model za {object_name or "grad"}.'
        }
    
    # Učitaj model
    with open(model_path, 'rb') as f:
        model_data = pickle.load(f)
    
    scaler = model_data['scaler']
    model_consumption = model_data['model_consumption']
    model_production = model_data['model_production']
    model_include_weather = model_data.get('include_weather', True)
    model_include_lag = model_data.get('include_lag', True)
    
    # Generiši predviđanja za svaki sat
    predictions = []
    now = datetime.now()
    
    total_consumption = 0
    total_production = 0
    
    # Dohvati istorijske podatke za lag feature-e
    consumption_history = []
    if model_include_lag:
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            if object_name:
                cursor.execute('''
                    SELECT consumption FROM object_data
                    WHERE name = ? ORDER BY timestamp DESC LIMIT 168
                ''', (object_name,))
            else:
                cursor.execute('''
                    SELECT consumption FROM city_data ORDER BY timestamp DESC LIMIT 168
                ''')
            rows = cursor.fetchall()
            conn.close()
            consumption_history = [r[0] for r in reversed(rows)]
        except:
            pass
    
    for h in range(hours_ahead):
        future_time = now + timedelta(hours=h)
        
        # Izvuci feature-e
        features = extract_time_features(
            future_time, 
            include_weather=include_weather and model_include_weather, 
            include_extended=True
        )
        
        # Dodaj lag feature-e
        if model_include_lag:
            lag_features = get_lag_features(future_time, object_name, consumption_history)
            features.update(lag_features)
        
        X = np.array([list(features.values())])
        
        # Proveri da li broj feature-a odgovara modelu
        expected_features = model_data.get('feature_count', X.shape[1])
        if X.shape[1] != expected_features:
            # Ako ne odgovara, koristi samo osnovne feature-e
            features = extract_time_features(future_time, include_weather=False, include_extended=True)
            X = np.array([list(features.values())])
        
        try:
            X_scaled = scaler.transform(X)
            cons_pred = max(0, float(model_consumption.predict(X_scaled)[0]))
            prod_pred = max(0, float(model_production.predict(X_scaled)[0]))
        except Exception as e:
            # Fallback na prosečne vrednosti
            cons_pred = 50.0
            prod_pred = 30.0
        
        total_consumption += cons_pred
        total_production += prod_pred
        
        # Dodaj u istoriju za sledeći sat
        consumption_history.append(cons_pred)
        
        # Dohvati tarifne informacije za prikaz
        tariff = get_tariff_info(future_time)
        holiday, _ = is_holiday(future_time)
        weather_info = get_average_weather_for_month(future_time.month)
        if include_weather and model_include_weather:
            try:
                weather_info = get_weather_data(future_time)
            except:
                pass
        
        predictions.append({
            'timestamp': future_time.isoformat(),
            'hour': future_time.strftime('%Y-%m-%d %H:%M'),
            'hour_display': future_time.strftime('%d.%m. %H:00'),
            'consumption_mw': round(cons_pred, 4),
            'production_mw': round(prod_pred, 4),
            'flow_mw': round(prod_pred - cons_pred, 4),
            'is_weekend': 1 if future_time.weekday() >= 5 else 0,
            'is_peak': features.get('is_evening_peak', 0) == 1 or features.get('is_morning_peak', 0) == 1,
            'is_holiday': holiday,
            'tariff': tariff['tariff'],
            'price_rsd_kwh': tariff['price_rsd_kwh'],
            'temperature': weather_info.get('temperature', 15),
            'cloud_cover': weather_info.get('cloud_cover', 50),
        })
    
    # Statistike predikcija
    consumptions = [p['consumption_mw'] for p in predictions]
    productions = [p['production_mw'] for p in predictions]
    
    # Izračunaj troškove po tarifama
    vt_cost = sum(p['consumption_mw'] * 1000 * 9.613 for p in predictions if p['tariff'] == 'VT')
    nt_cost = sum(p['consumption_mw'] * 1000 * 3.041 for p in predictions if p['tariff'] == 'NT')
    
    return {
        'success': True,
        'object_name': object_name if object_name else 'Grad Smederevo',
        'algorithm': model_data.get('algorithm', 'unknown'),
        'model_trained_at': model_data.get('trained_at', 'unknown'),
        'hours_ahead': hours_ahead,
        'predictions': predictions,
        'summary': {
            'total_consumption_mwh': round(float(total_consumption), 2),
            'total_production_mwh': round(float(total_production), 2),
            'avg_consumption_mw': round(float(np.mean(consumptions)), 4),
            'max_consumption_mw': round(float(np.max(consumptions)), 4),
            'min_consumption_mw': round(float(np.min(consumptions)), 4),
            'avg_production_mw': round(float(np.mean(productions)), 4),
            'max_production_mw': round(float(np.max(productions)), 4),
            'min_production_mw': round(float(np.min(productions)), 4),
            'estimated_cost_rsd': round(float(vt_cost + nt_cost), 2),
            'vt_cost_rsd': round(float(vt_cost), 2),
            'nt_cost_rsd': round(float(nt_cost), 2),
        },
        'model_info': {
            'features_used': model_data.get('feature_count', 'unknown'),
            'include_weather': model_include_weather,
            'include_lag': model_include_lag,
        }
    }


def get_all_trainable_objects() -> List[Dict]:
    """
    Dohvati listu svih objekata i ulica koji imaju dovoljno podataka za treniranje.
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT name, type, COUNT(*) as samples
        FROM object_data
        WHERE timestamp > datetime('now', '-168 hours')
        GROUP BY name
        HAVING samples >= 10
        ORDER BY samples DESC
    ''')
    
    objects = cursor.fetchall()
    conn.close()
    
    result = []
    for obj in objects:
        model_key = obj[0].replace(' ', '_').replace('/', '_')
        model_path = os.path.join(MODELS_DIR, f'{model_key}_model.pkl')
        
        model_info = None
        if os.path.exists(model_path):
            try:
                with open(model_path, 'rb') as f:
                    model_data = pickle.load(f)
                model_info = {
                    'trained_at': model_data.get('trained_at'),
                    'algorithm': model_data.get('algorithm'),
                    'samples': model_data.get('samples')
                }
            except:
                pass
        
        result.append({
            'name': obj[0],
            'type': obj[1],
            'available_samples': obj[2],
            'has_model': os.path.exists(model_path),
            'model_info': model_info
        })
    
    return result


def get_city_data_count() -> Dict:
    """
    Dohvati broj dostupnih podataka za grad.
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT COUNT(*) as samples,
               MIN(timestamp) as first_record,
               MAX(timestamp) as last_record
        FROM city_data
    ''')
    
    row = cursor.fetchone()
    conn.close()
    
    model_path = os.path.join(MODELS_DIR, 'city_model.pkl')
    model_info = None
    if os.path.exists(model_path):
        try:
            with open(model_path, 'rb') as f:
                model_data = pickle.load(f)
            model_info = {
                'trained_at': model_data.get('trained_at'),
                'algorithm': model_data.get('algorithm'),
                'training_hours': model_data.get('training_hours'),
                'samples': model_data.get('samples')
            }
        except:
            pass
    
    return {
        'name': 'Grad Smederevo',
        'type': 'city',
        'available_samples': row[0] if row else 0,
        'first_record': row[1] if row else None,
        'last_record': row[2] if row else None,
        'has_model': os.path.exists(model_path),
        'model_info': model_info
    }


def delete_model(object_name: Optional[str] = None) -> Dict:
    """
    Obriši sačuvani model.
    """
    model_key = object_name if object_name else 'city'
    model_key = model_key.replace(' ', '_').replace('/', '_')
    model_path = os.path.join(MODELS_DIR, f'{model_key}_model.pkl')
    
    if os.path.exists(model_path):
        os.remove(model_path)
        return {'success': True, 'message': f'Model za {object_name or "grad"} je obrisan.'}
    else:
        return {'success': False, 'error': 'Model nije pronađen.'}
