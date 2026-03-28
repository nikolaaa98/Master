


from fastapi import Body
from typing import Optional
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from random import uniform, gauss, choice, randint
from time import time, sleep
import json
import os
import sqlite3
from datetime import datetime
import threading
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
import tempfile
import math

# Import ML modul
from . import ml_prediction

app = FastAPI()

# Flag za praćenje da li je simulacija pokrenuta
_simulation_started = False

@app.on_event("startup")
async def startup_event():
    """Pokreni background taskove pri startu aplikacije"""
    global _simulation_started
    if not _simulation_started:
        _simulation_started = True
        # Pokreni simulaciju u background thread-u
        simulation_thread = threading.Thread(target=outage_simulation_loop, daemon=True)
        simulation_thread.start()
        print("[STARTUP] Pokrenuta automatska simulacija otkaza na ulicama")

# Kontrola snimanja u bazu - po defaultu uključeno
RECORDING_ENABLED = True

# ============================================================================
# KONFIGURACIJA - Realni podaci za Smederevo
# ============================================================================

# Tarife po zonama (dinara po kWh) - cene EPS 2025
# NT = noćna/jeftina tarifa (23:00 - 07:00)
# VT = dnevna/skupa tarifa (07:00 - 23:00)
TARIFF_ZONES = {
    "green": {  # Do 350 kWh mesečno
        "nt": 2.40,
        "vt": 9.61,
        "name": "Zelena zona (do 350 kWh)"
    },
    "blue": {   # 350-1200 kWh mesečno
        "nt": 3.61,
        "vt": 14.42,
        "name": "Plava zona (350-1200 kWh)"
    },
    "red": {    # Preko 1200 kWh mesečno
        "nt": 5.00,
        "vt": 19.22,
        "name": "Crvena zona (preko 1200 kWh)"
    }
}

# Blok zone limiti (mesečna potrošnja)
BLOCK_GREEN_LIMIT = 350   # kWh - najjeftinija
BLOCK_BLUE_LIMIT = 1200   # kWh - srednja
# Preko 1200 kWh = crvena zona (najskuplja)

# Blok multiplikatori za cenu
BLOCK_MULTIPLIERS = {
    "green": 1.0,   # Najjeftinija zona - bez uvećanja
    "blue": 1.15,   # Srednja zona - 15% skuplja
    "red": 1.35     # Crvena zona - 35% skuplja
}

# Gubici u prenosu (3-5%) - realni gubici za lokalni prenos
# Gubici od elektrane do trafostanice + lokalni gubici
TRANSMISSION_LOSS_MIN = 0.03
TRANSMISSION_LOSS_MAX = 0.05

# Smederevo realistična potrošnja po periodu dana (MW)
# Bazna potrošnja grada: 8-50 MW zavisno od vremena
# Sa HBIS železarom: do 200 MW
CONSUMPTION_BY_PERIOD = {
    "night": (8, 12),         # 00:00-06:00
    "morning": (15, 25),      # 06:00-09:00  
    "day": (20, 35),          # 09:00-17:00
    "evening_peak": (30, 50), # 17:00-22:00 - PIK
    "late_evening": (15, 25)  # 22:00-00:00
}

# Faktor smanjenja za vikend
WEEKEND_FACTOR = 0.75

# Praznici (mesec, dan)
HOLIDAYS = [
    (1, 1), (1, 2), (1, 7),   # Nova godina + Božić
    (2, 15), (2, 16),         # Dan državnosti
    (5, 1), (5, 2),           # Praznik rada
    (11, 11),                 # Dan primirja
]

# Slava period (novembar-januar - više kuvanja)
SLAVA_MONTHS = [11, 12, 1]

# Potrošnja po tipu objekta (kW)
# HBIS Smederevo je jedna od najvećih železara u Evropi - troši 150-250 MW
# Objekti trebaju da troše više, ulice manje (realnija raspodela)
# Sve vrednosti osim ulica povećane za 40%
CONSUMPTION_PATTERNS = {
    "powerplant": {"base": 0, "peak_factor": 0},
    "factory": {"base": 39200, "peak_factor": 1.25},     # Default za nepoznate fabrike (+40%)
    "hospital": {"base": 1120, "peak_factor": 1.4},      # Bolnica 1.1-1.6 MW (+40%)
    "school": {"base": 210, "peak_factor": 2.0},         # Škola 210-420 kW (+40%)
    "municipality": {"base": 280, "peak_factor": 1.5},   # Opština 280-420 kW (+40%)
    "government": {"base": 252, "peak_factor": 1.4},     # Državne institucije 252-353 kW (+40%)
    "police": {"base": 168, "peak_factor": 1.3},         # Policija 168-218 kW (+40%)
    "fire_station": {"base": 210, "peak_factor": 1.4},   # Vatrogasci 210-294 kW (+40%)
    "court": {"base": 210, "peak_factor": 1.4},          # Sud 210-294 kW (+40%)
    "ambulance": {"base": 140, "peak_factor": 1.3},      # Hitna pomoć 140-182 kW (+40%)
    "health": {"base": 168, "peak_factor": 1.3},         # Dom zdravlja 168-218 kW (+40%)
    "kindergarten": {"base": 112, "peak_factor": 1.8},   # Vrtić 112-202 kW (+40%)
    "culture": {"base": 280, "peak_factor": 1.8},        # Kulturni centar 280-504 kW (+40%)
    "museum": {"base": 210, "peak_factor": 1.5},         # Muzej 210-315 kW (+40%)
    "library": {"base": 140, "peak_factor": 1.5},        # Biblioteka 140-210 kW (+40%)
    "fortress": {"base": 84, "peak_factor": 1.3},        # Osvetljenje tvrđave 84-109 kW (+40%)
    "landmark": {"base": 28, "peak_factor": 1.5},        # Spomenici 28-42 kW (+40%)
    "sports_center": {"base": 560, "peak_factor": 2.0},  # Sportski centar 560-1120 kW (+40%)
    "stadium": {"base": 420, "peak_factor": 4.0},        # Stadion 420 kW - 1.7 MW (+40%)
    "sports_hall": {"base": 490, "peak_factor": 2.0},    # Hala sportova 490-980 kW (+40%)
    "pool": {"base": 700, "peak_factor": 1.6},           # Bazen 700-1120 kW (+40%)
    "bus_station": {"base": 112, "peak_factor": 1.4},    # Autobuska 112-157 kW (+40%)
    "train_station": {"base": 168, "peak_factor": 1.4},  # Železnička 168-235 kW (+40%)
    "port": {"base": 210, "peak_factor": 1.5},           # Luka 210-315 kW (+40%)
    "post": {"base": 70, "peak_factor": 1.4},            # Pošta 70-98 kW (+40%)
    "market": {"base": 560, "peak_factor": 2.0},         # Pijaca/market 560-1120 kW (+40%)
    "shopping": {"base": 1120, "peak_factor": 1.8},      # Tržni centar 1.1-2 MW (+40%)
    "park": {"base": 35, "peak_factor": 3.0},            # Parkovi 35-105 kW (+40%)
    "house": {"base": 2.8, "peak_factor": 2.5},          # Prosečno domaćinstvo ~2.8 kW (+40%)
    "store": {"base": 84, "peak_factor": 1.6},           # Prodavnica 84-134 kW (+40%)
    "restaurant": {"base": 112, "peak_factor": 2.0},     # Restoran 112-224 kW (+40%)
    "prosecution": {"base": 140, "peak_factor": 1.3},    # Tužilaštvo 140-182 kW (+40%)
    "street": {"base": 2, "peak_factor": 2.5},           # Ulično osvetljenje + domaćinstva (NEPROMENJENO)
    "other": {"base": 42, "peak_factor": 1.4},           # Ostalo 42-59 kW (+40%)
}

# Posebna potrošnja za poznate fabrike (kW)
# UKUPNA INDUSTRIJA SMEDEREVA:
#   - prosečno: ~30-50 MW
#   - maksimum kad sve radi full load: ~70-80 MW
# Železara: ~60-70% industrije (prosek ~30 MW, max ~50 MW)
# Ostale fabrike zajedno: ~30-40% industrije (~10-20 MW ukupno)
FACTORY_CONSUMPTION = {
    # Železara se obrađuje posebno u get_realistic_consumption()
    "Fabrika železničkih vozila „Želvoz": {"base": 6000, "peak_factor": 1.6},  # 6-9.6 MW
    "PKC Wiring System DOO": {"base": 4800, "peak_factor": 1.5},               # 4.8-7.2 MW
    "Mayekawa SRB": {"base": 4200, "peak_factor": 1.4},                        # 4.2-5.9 MW
    "Tomi Trade d.o.o": {"base": 3600, "peak_factor": 1.4},                    # 3.6-5 MW
    "HW Engineering": {"base": 3000, "peak_factor": 1.3},                      # 3-3.9 MW
}

# Ulice bez značajnih objekata (samo put) - drastično manja potrošnja
LOW_CONSUMPTION_STREETS = [
    "Kolarski put",
    "Magistralni put",
    "Industrijski put",
    "Poljski put",
    "Seoski put",
]

# Prioritet za brownout (veći broj = važniji, ne isključuj)
PRIORITY_ORDER = {
    "park": 5,
    "landmark": 8,
    "house": 10,
    "fortress": 12,
    "street": 15,
    "store": 15,
    "restaurant": 20,
    "market": 25,
    "stadium": 28,
    "sports_center": 30,
    "other": 30,
    "sports_hall": 32,
    "pool": 35,
    "culture": 40,
    "museum": 42,
    "library": 45,
    "post": 50,
    "kindergarten": 55,
    "school": 60,
    "bus_station": 65,
    "train_station": 68,
    "port": 70,
    "factory": 75,
    "court": 80,
    "prosecution": 82,
    "municipality": 85,
    "government": 88,
    "police": 95,
    "fire_station": 96,
    "ambulance": 97,
    "health": 98,
    "hospital": 100,
    "powerplant": 100,
}

# Kapaciteti elektrana (MW) - REALNI podaci za Srbiju
# Smederevo dobija samo ~1.5-2% od svake elektrane jer sve ide u mrežu
# Troškovi proizvodnje u €/MWh i RSD/MWh (kurs 117 RSD = 1 EUR)
EUR_TO_RSD = 117.42

POWERPLANT_CAPACITY = {
    "TE Nikola Tesla A": {
        "capacity": 1502, 
        "type": "thermal", 
        "location": "Obrenovac",
        "fuel": "lignit",
        "cost_eur_min": 35,   # €/MWh
        "cost_eur_max": 45,   # €/MWh
        "cost_rsd_min": 4095, # RSD/MWh (35 * 117)
        "cost_rsd_max": 5265,  # RSD/MWh (45 * 117)
        "real_efficiency_min": 33,  # Termička efikasnost %
        "real_efficiency_max": 38
    },
    "TE Nikola Tesla B": {
        "capacity": 1240, 
        "type": "thermal", 
        "location": "Obrenovac",
        "fuel": "lignit",
        "cost_eur_min": 35,
        "cost_eur_max": 45,
        "cost_rsd_min": 4095,
        "cost_rsd_max": 5265,
        "real_efficiency_min": 35,  # Noviji blokovi - bolja efikasnost
        "real_efficiency_max": 40
    },
    "TE Kostolac A": {
        "capacity": 281, 
        "type": "thermal", 
        "location": "Kostolac",
        "fuel": "lignit",
        "cost_eur_min": 40,
        "cost_eur_max": 50,
        "cost_rsd_min": 4680,  # 40 * 117
        "cost_rsd_max": 5850,   # 50 * 117
        "real_efficiency_min": 28,  # Stariji blokovi
        "real_efficiency_max": 33
    },
    "TE Kostolac B": {
        "capacity": 700, 
        "type": "thermal", 
        "location": "Kostolac",
        "fuel": "lignit",
        "cost_eur_min": 38,
        "cost_eur_max": 48,
        "cost_rsd_min": 4446,  # 38 * 117
        "cost_rsd_max": 5616,   # 48 * 117
        "real_efficiency_min": 35,
        "real_efficiency_max": 40
    },
    "HE Đerdap I": {
        "capacity": 1058, 
        "type": "hydro", 
        "location": "Kladovo",
        "fuel": "voda",
        "cost_eur_min": 15,
        "cost_eur_max": 25,
        "cost_rsd_min": 1755,  # 15 * 117
        "cost_rsd_max": 2925,   # 25 * 117
        "real_efficiency_min": 90,  # Hidraulička efikasnost
        "real_efficiency_max": 93
    },
    "HE Đerdap II": {
        "capacity": 270, 
        "type": "hydro", 
        "location": "Prahovo",
        "fuel": "voda",
        "cost_eur_min": 15,
        "cost_eur_max": 25,
        "cost_rsd_min": 1755,
        "cost_rsd_max": 2925,
        "real_efficiency_min": 88,
        "real_efficiency_max": 92
    },
}

# Ukupna instalirana snaga Srbije: ~7400 MW
TOTAL_SERBIA_CAPACITY = 7400  # MW

# Smederevo troši 100-150 MW (sa železarom HBIS)
# Grad ~100k ljudi: ~25-40 MW
# HBIS železara: ~60-100 MW (zavisi od smene)
# Ostala industrija: ~10-20 MW
SMEDEREVO_CONSUMPTION_RANGE = (100, 150)  # MW

# Procenat koji Smederevo uzima od mreže (~2.5-4% ukupne proizvodnje)
# Srbija proizvodi ~3500 MW, Smederevo troši ~100-150 MW = ~3%
SMEDEREVO_GRID_SHARE = 0.03  # 3% prosečno

# Raspodela potrošnje Smedereva
SMEDEREVO_CONSUMPTION_SPLIT = {
    "residential": 0.15,   # 15% - domaćinstva (~15-20 MW)
    "commercial": 0.10,    # 10% - komercijalni objekti
    "public": 0.05,        # 5% - javne institucije
    "industry": 0.70,      # 70% - industrija (HBIS železara)
}

# ============================================================================
# HELPER FUNKCIJE
# ============================================================================

def get_current_period():
    """Dobij trenutni period dana"""
    hour = datetime.now().hour
    if 0 <= hour < 6:
        return "night"
    elif 6 <= hour < 9:
        return "morning"
    elif 9 <= hour < 17:
        return "day"
    elif 17 <= hour < 22:
        return "evening_peak"
    else:
        return "late_evening"

def get_current_tariff():
    """Dobij trenutnu tarifu - vraća tip i prosečnu cenu za prikaz"""
    hour = datetime.now().hour
    # Koristi srednju zonu (plava) za prikaz trenutne tarife
    if hour >= 23 or hour < 7:
        return "NT", TARIFF_ZONES["blue"]["nt"]  # Noćna tarifa
    else:
        return "VT", TARIFF_ZONES["blue"]["vt"]  # Dnevna tarifa

def is_weekend():
    """Da li je vikend"""
    return datetime.now().weekday() >= 5

def is_holiday():
    """Da li je praznik"""
    now = datetime.now()
    return (now.month, now.day) in HOLIDAYS

def is_slava_period():
    """Da li je period slava"""
    return datetime.now().month in SLAVA_MONTHS

def get_time_factor():
    """Faktor potrošnje po vremenu"""
    hour = datetime.now().hour
    if 17 <= hour <= 21:
        return 1.5  # Večernji pik
    elif 7 <= hour <= 9:
        return 1.3  # Jutarnji pik
    elif 0 <= hour <= 5:
        return 0.5  # Noć
    else:
        return 1.0

def get_transmission_loss():
    """Izračunaj gubitke u prenosu (8-12%)"""
    # SCADA: Gubici su stabilni sa malom varijacijom
    base_loss = (TRANSMISSION_LOSS_MIN + TRANSMISSION_LOSS_MAX) / 2
    return base_loss * get_scada_variation()

def calculate_cost(consumption_kwh, tariff_price):
    """Izračunaj cenu struje u dinarima"""
    return consumption_kwh * tariff_price

def calculate_billing_details(consumption_mw, obj_type, street_length=None, num_households=None):
    """
    Izračunaj detalje računa za struju po EPS tarifama 2025:
    - NT/VT raspodela po tipu objekta
    - Mesečna procena sa zonama (zelena/plava/crvena)
    - Cena sa svim stavkama i PDV
    - TV pretplata samo za domaćinstva (pravna lica ne plaćaju)
    - Broj domaćinstava računa se iz dužine ulice
    """
    # Konvertuj MW u kWh po satu
    consumption_kwh_per_hour = consumption_mw * 1000
    
    # Raspodela NT/VT zavisi od tipa objekta
    # NT = noćna tarifa (23:00-07:00) = 8 sati
    # VT = dnevna tarifa (07:00-23:00) = 16 sati
    NT_VT_RATIOS = {
        "factory": {"nt_percent": 30, "vt_percent": 70},      # Fabrika radi non-stop
        "hospital": {"nt_percent": 45, "vt_percent": 55},     # Bolnica uvek aktivna
        "house": {"nt_percent": 35, "vt_percent": 65},        # Domaćinstvo
        "street": {"nt_percent": 60, "vt_percent": 40},       # Ulično osvetljenje većinom noću
        "school": {"nt_percent": 5, "vt_percent": 95},        # Škola samo danju
        "kindergarten": {"nt_percent": 5, "vt_percent": 95},
        "municipality": {"nt_percent": 10, "vt_percent": 90},
        "government": {"nt_percent": 10, "vt_percent": 90},
        "court": {"nt_percent": 5, "vt_percent": 95},
        "restaurant": {"nt_percent": 25, "vt_percent": 75},
        "hotel": {"nt_percent": 40, "vt_percent": 60},
        "sports_center": {"nt_percent": 20, "vt_percent": 80},
        "stadium": {"nt_percent": 50, "vt_percent": 50},      # Utakmice često uveče
        "park": {"nt_percent": 70, "vt_percent": 30},         # Osvetljenje noću
        "fortress": {"nt_percent": 70, "vt_percent": 30},     # Osvetljenje noću
        "landmark": {"nt_percent": 65, "vt_percent": 35},
        "police": {"nt_percent": 45, "vt_percent": 55},
        "fire_station": {"nt_percent": 45, "vt_percent": 55},
        "bus_station": {"nt_percent": 30, "vt_percent": 70},
        "train_station": {"nt_percent": 35, "vt_percent": 65},
        "market": {"nt_percent": 5, "vt_percent": 95},
        "shopping": {"nt_percent": 10, "vt_percent": 90},
    }
    
    ratios = NT_VT_RATIOS.get(obj_type, {"nt_percent": 33, "vt_percent": 67})
    nt_percent = ratios["nt_percent"] / 100
    vt_percent = ratios["vt_percent"] / 100
    
    # Dnevna potrošnja (24 sata)
    daily_consumption_kwh = consumption_kwh_per_hour * 24
    daily_nt_kwh = daily_consumption_kwh * nt_percent
    daily_vt_kwh = daily_consumption_kwh * vt_percent
    
    # Mesečna potrošnja (30 dana)
    monthly_consumption_kwh = daily_consumption_kwh * 30
    monthly_nt_kwh = daily_nt_kwh * 30
    monthly_vt_kwh = daily_vt_kwh * 30
    
    # Odredi blok zonu na osnovu mesečne potrošnje
    if monthly_consumption_kwh <= BLOCK_GREEN_LIMIT:
        block_zone = "green"
    elif monthly_consumption_kwh <= BLOCK_BLUE_LIMIT:
        block_zone = "blue"
    else:
        block_zone = "red"
    
    # Uzmi cene za određenu zonu
    zone_tariffs = TARIFF_ZONES[block_zone]
    tariff_nt = zone_tariffs["nt"]
    tariff_vt = zone_tariffs["vt"]
    block_name = zone_tariffs["name"]
    
    # Dnevni troškovi po zonskim tarifama
    daily_nt_cost = daily_nt_kwh * tariff_nt
    daily_vt_cost = daily_vt_kwh * tariff_vt
    daily_total_cost = daily_nt_cost + daily_vt_cost
    
    # Mesečni troškovi po zonskim tarifama
    monthly_nt_cost = monthly_nt_kwh * tariff_nt
    monthly_vt_cost = monthly_vt_kwh * tariff_vt
    monthly_base_cost = monthly_nt_cost + monthly_vt_cost
    
    # ============================================================
    # NAKNADE - različite za industriju, institucije i domaćinstva
    # ============================================================
    
    # Tipovi koji NE plaćaju TV pretplatu (pravna lica)
    NO_TV_FEE_TYPES = [
        "factory", "hospital", "school", "kindergarten", "municipality",
        "government", "court", "police", "fire_station", "bus_station",
        "train_station", "market", "shopping", "sports_center", "stadium",
        "park", "fortress", "landmark", "hotel", "restaurant"
    ]
    
    # Izračunaj broj domaćinstava za ulice
    # Prosečna kuća zauzima ~15m frontne dužine, na obe strane ulice
    if obj_type == "street":
        if num_households is not None:
            households = num_households
        elif street_length is not None:
            # Na svakih 15m jedna kuća, sa obe strane ulice
            households = int((street_length / 15) * 2)
            households = max(households, 2)  # minimum 2 domaćinstva
        else:
            households = 20  # default ako nemamo podatke
    elif obj_type == "house":
        households = 1
    else:
        households = 0  # pravna lica nemaju TV pretplatu
    
    # TV pretplata - 255 RSD po domaćinstvu
    if obj_type in NO_TV_FEE_TYPES:
        tv_fee = 0
        tv_fee_description = "Pravna lica ne plaćaju TV pretplatu"
    else:
        tv_fee = 255 * households
        tv_fee_description = f"{households} domaćinstava x 255 RSD"
    
    # Naknada za mrežu - različita za industriju i domaćinstva
    # Industrija: 0.3 din/kWh (niža zbog visokog napona)
    # Domaćinstva: 0.5 din/kWh
    if obj_type == "factory":
        grid_fee_rate = 0.3
    else:
        grid_fee_rate = 0.5
    grid_fee = monthly_consumption_kwh * grid_fee_rate
    
    # Naknada za obnovljive izvore - 0.3 din/kWh
    renewable_fee = monthly_consumption_kwh * 0.3
    
    # Akciza - 0.15 din/kWh
    akciza = monthly_consumption_kwh * 0.15
    
    total_fees = tv_fee + grid_fee + renewable_fee + akciza
    
    # Ukupan račun sa svim naknadama
    monthly_total_with_fees = monthly_base_cost + total_fees
    
    # PDV (20%)
    pdv = monthly_total_with_fees * 0.20
    monthly_final = monthly_total_with_fees + pdv
    
    # Prosečna cena po kWh (efektivna)
    avg_price_per_kwh = monthly_final / monthly_consumption_kwh if monthly_consumption_kwh > 0 else 0
    
    return {
        # Satna potrošnja
        "hourly_consumption_kwh": round(consumption_kwh_per_hour, 2),
        
        # Dnevna statistika
        "daily_consumption_kwh": round(daily_consumption_kwh, 2),
        "daily_nt_kwh": round(daily_nt_kwh, 2),
        "daily_vt_kwh": round(daily_vt_kwh, 2),
        "daily_nt_cost_rsd": round(daily_nt_cost, 2),
        "daily_vt_cost_rsd": round(daily_vt_cost, 2),
        "daily_total_cost_rsd": round(daily_total_cost, 2),
        
        # Mesečna statistika
        "monthly_consumption_kwh": round(monthly_consumption_kwh, 2),
        "monthly_nt_kwh": round(monthly_nt_kwh, 2),
        "monthly_vt_kwh": round(monthly_vt_kwh, 2),
        "monthly_nt_cost_rsd": round(monthly_nt_cost, 2),
        "monthly_vt_cost_rsd": round(monthly_vt_cost, 2),
        
        # Blok zona
        "block_zone": block_zone,
        "block_name": block_name,
        
        # Tarife za zonu
        "tariff_nt_rsd": tariff_nt,
        "tariff_vt_rsd": tariff_vt,
        
        # Naknade (detaljna specifikacija)
        "households": households,
        "monthly_tv_fee_rsd": round(tv_fee, 2),
        "tv_fee_description": tv_fee_description,
        "grid_fee_rate": grid_fee_rate,
        "monthly_grid_fee_rsd": round(grid_fee, 2),
        "monthly_renewable_fee_rsd": round(renewable_fee, 2),
        "monthly_akciza_rsd": round(akciza, 2),
        "monthly_total_fees_rsd": round(total_fees, 2),
        
        # Ukupni račun
        "monthly_base_cost_rsd": round(monthly_base_cost, 2),
        "monthly_before_pdv_rsd": round(monthly_total_with_fees, 2),
        "monthly_pdv_rsd": round(pdv, 2),
        "monthly_final_rsd": round(monthly_final, 2),
        "monthly_final_eur": round(monthly_final / EUR_TO_RSD, 2),
        
        # Prosečna cena
        "avg_price_per_kwh_rsd": round(avg_price_per_kwh, 2),
        
        # NT/VT procenat
        "nt_percent": int(nt_percent * 100),
        "vt_percent": int(vt_percent * 100)
    }

def get_realistic_consumption(obj_type, period, is_wknd, is_hday, obj_name=None):
    """Izračunaj realističnu potrošnju za tip objekta sa SCADA varijacijom"""
    
    # POSEBNA LOGIKA ZA ŽELEZARU - radi 24/7
    # Ukupna industrija: prosečno 30-50 MW, maksimum 70-80 MW
    # Železara čini ~60-70% industrije
    if obj_type == "factory" and obj_name and "Železara" in obj_name:
        time_factor = get_time_factor()
        
        if period == "evening_peak":
            # Pik proizvodnje - do 50 MW
            consumption = uniform(40000, 50000) * time_factor
        elif period == "day":
            # Dnevna smena - 30-40 MW
            consumption = uniform(30000, 40000) * time_factor
        elif period == "morning":
            # Jutarnja smena - 25-35 MW
            consumption = uniform(25000, 35000) * time_factor
        elif period == "night":
            # Noćna smena - minimalno 20 MW (železara NIKAD ne staje potpuno)
            consumption = uniform(20000, 28000) * time_factor
        else:
            consumption = uniform(25000, 35000) * time_factor
        
        # Vikend: železara radi ali malo manje (85%)
        if is_wknd:
            consumption *= 0.85
        
        # Praznik: železara radi minimalno (60%)
        if is_hday:
            consumption *= 0.6
        
        consumption *= get_scada_variation()
        return consumption / 1000  # kW u MW
    
    # Posebna logika za OSTALE fabrike - 8-10x manje od železare
    if obj_type == "factory" and obj_name:
        if obj_name in FACTORY_CONSUMPTION:
            pattern = FACTORY_CONSUMPTION[obj_name]
            base = pattern["base"]
            peak_factor = pattern["peak_factor"]
        else:
            # Default za nepoznate fabrike
            base = 1500
            peak_factor = 1.3
        
        time_factor = get_time_factor()
        
        if period == "evening_peak":
            consumption = base * peak_factor * time_factor
        elif period == "day":
            consumption = base * time_factor
        elif period == "morning":
            consumption = base * 0.9 * time_factor
        elif period == "night":
            # Ostale fabrike noću rade na 30% kapaciteta
            consumption = base * 0.3 * time_factor
        else:
            consumption = base * time_factor
        
        if is_wknd:
            consumption *= 0.5  # Vikend: pola kapaciteta
        if is_hday:
            consumption *= 0.2  # Praznik: minimalno
        
        consumption *= get_scada_variation()
        return consumption / 1000  # kW u MW
    
    # Posebna logika za ulice bez objekata
    if obj_type == "street" and obj_name:
        if any(low_street.lower() in obj_name.lower() for low_street in LOW_CONSUMPTION_STREETS):
            pattern = {"base": 0.5, "peak_factor": 2.0}  # Samo rasveta, bez kuća
        else:
            pattern = CONSUMPTION_PATTERNS.get(obj_type, CONSUMPTION_PATTERNS["other"])
    else:
        pattern = CONSUMPTION_PATTERNS.get(obj_type, CONSUMPTION_PATTERNS["other"])
    
    base = pattern["base"]
    peak_factor = pattern["peak_factor"]
    time_factor = get_time_factor()
    
    # Izračunaj baznu potrošnju
    if period == "evening_peak":
        consumption = base * peak_factor * time_factor
    elif period == "morning":
        consumption = base * (1 + (peak_factor - 1) * 0.5) * time_factor
    elif period == "night":
        if obj_type in ["park", "fortress", "landmark", "street"]:
            consumption = base * peak_factor * 0.8  # Osvetljenje noću
        else:
            consumption = base * 0.4 * time_factor
    else:
        consumption = base * time_factor
    
    # Vikend smanjenje
    if is_wknd and obj_type not in ["hospital", "police", "fire_station", "ambulance", "house", "restaurant"]:
        consumption *= WEEKEND_FACTOR
    
    # Praznik efekat
    if is_hday:
        if obj_type in ["house", "restaurant"]:
            consumption *= 1.3
        elif obj_type in ["school", "municipality", "court", "factory"]:
            consumption *= 0.2
    
    # Slava period
    if is_slava_period() and obj_type == "house":
        consumption *= 1.2
    
    # SCADA: Mala real-time varijacija (±2%) umesto velike (±10%)
    consumption *= get_scada_variation()
    
    return consumption / 1000  # kW u MW

def get_powerplant_production(name):
    """
    Izračunaj proizvodnju elektrane i koliko ide Smederevu.
    VAŽNO: Elektrane napajaju celu Srbiju, Smederevo dobija samo ~1.5-2%
    Elektrane takođe imaju sopstvenu potrošnju (5-10% od proizvodnje)
    Vraća: (ukupna proizvodnja, deo za Smederevo, procenat, trošak po MWh u RSD, trošak za Smederevo, sopstvena potrošnja)
    """
    if name not in POWERPLANT_CAPACITY:
        return 0, 0, 0, 0, 0, 0
    
    plant = POWERPLANT_CAPACITY[name]
    capacity = plant["capacity"]
    plant_type = plant["type"]
    cost_rsd_min = plant.get("cost_rsd_min", 4000)
    cost_rsd_max = plant.get("cost_rsd_max", 5000)
    
    # SCADA: Koristi sačuvanu efikasnost ili generiši novu
    period = get_current_period()
    
    # Proveri da li imamo sačuvanu efikasnost
    if name in scada_state["powerplant_efficiencies"]:
        # Koristi sačuvanu vrednost sa malom real-time varijacijom (±2%)
        base_efficiency = scada_state["powerplant_efficiencies"][name]
        efficiency = base_efficiency * get_scada_variation()
    else:
        # Prvi put - generiši baznu efikasnost
        if plant_type == "thermal":
            if period == "night":
                base_efficiency = uniform(0.55, 0.75)
            elif period == "evening_peak":
                base_efficiency = uniform(0.80, 0.95)
            else:
                base_efficiency = uniform(0.65, 0.85)
        else:  # hydro
            month = datetime.now().month
            if month in [4, 5, 6]:  # Proleće
                base_efficiency = uniform(0.70, 0.90)
            elif month in [7, 8, 9]:  # Leto
                base_efficiency = uniform(0.40, 0.65)
            elif month in [1, 2, 3]:  # Zima
                base_efficiency = uniform(0.50, 0.70)
            else:  # Jesen
                base_efficiency = uniform(0.55, 0.75)
            
            if period == "evening_peak":
                base_efficiency = min(base_efficiency * 1.2, 0.95)
        
        # Sačuvaj baznu vrednost
        scada_state["powerplant_efficiencies"][name] = base_efficiency
        efficiency = base_efficiency
    
    # Ukupna proizvodnja elektrane
    total_production = capacity * efficiency
    
    # Sopstvena potrošnja elektrane (5-10% od proizvodnje) - za CELU elektranu
    # Termoelektrane troše više (pumpe za vodu, ventilatori, itd.)
    # Hidroelektrane troše manje
    if plant_type == "thermal":
        self_consumption_percent = uniform(0.07, 0.10)  # 7-10%
    else:
        self_consumption_percent = uniform(0.05, 0.07)  # 5-7%
    
    total_self_consumption = total_production * self_consumption_percent
    
    # Neto proizvodnja (posle sopstvene potrošnje)
    net_production = total_production - total_self_consumption
    
    # Trošak proizvodnje (RSD/MWh) - varijacija unutar opsega
    cost_rsd_per_mwh = uniform(cost_rsd_min, cost_rsd_max)
    
    # Koliko od toga ide Smederevu (~2.5-4% od svake elektrane)
    # Smederevo troši 100-150 MW, mreža proizvodi ~3500 MW = ~3-4%
    if "Kostolac" in name:
        smederevo_share = uniform(0.035, 0.050)  # Najbliži (Kostolac A i B)
    elif "Đerdap" in name:
        smederevo_share = uniform(0.025, 0.035)  # Srednje udaljeni
    else:
        smederevo_share = uniform(0.025, 0.040)  # TENT A i B
    
    production_for_smederevo = net_production * smederevo_share
    
    # Sopstvena potrošnja - SAMO Smederevov deo (proporcionalno)
    # Elektrane nisu u Smederevu, ali računamo proporcionalno
    self_consumption_for_smederevo = total_self_consumption * smederevo_share
    
    # Trošak proizvodnje za Smederevo (RSD po satu)
    # production_for_smederevo je u MW, pa trošak = MW * RSD/MWh
    production_cost_rsd_per_hour = production_for_smederevo * cost_rsd_per_mwh
    
    return total_production, production_for_smederevo, smederevo_share * 100, cost_rsd_per_mwh, production_cost_rsd_per_hour, self_consumption_for_smederevo

# Database setup
DB_PATH = os.path.join(os.path.dirname(__file__), "energy_data.db")

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    # Create table for city-level data (proširena sa tarifama i gubicima)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS city_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            production REAL,
            consumption REAL,
            flow REAL,
            transmission_loss REAL,
            tariff_type TEXT,
            tariff_price REAL,
            total_cost REAL,
            period TEXT,
            is_weekend INTEGER,
            is_holiday INTEGER
        )
    ''')
    # Create table for object-level data (proširena sa prioritetom i troškovima)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS object_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            name TEXT,
            type TEXT,
            production REAL,
            consumption REAL,
            flow REAL,
            transmission_loss REAL,
            tariff_type TEXT,
            tariff_price REAL,
            cost REAL,
            priority INTEGER
        )
    ''')
    # Create table for outages/failures - NOVI: tabela za otkaze
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS outage_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            name TEXT,
            type TEXT,
            outage_type TEXT,
            duration_seconds REAL,
            consumption_before REAL,
            is_resolved INTEGER DEFAULT 0,
            resolved_at DATETIME,
            cause TEXT
        )
    ''')
    conn.commit()
    conn.close()

init_db()

# Globalno stanje potrošnje i proizvodnje po lokacijama
location_consumption = {}  # Ručno postavljene vrednosti
location_production = {}   # Ručno postavljene vrednosti

# Praćenje otkaza - pamtimo kada je objekat isključen
outage_tracking = {}  # {name: {"start_time": datetime, "consumption_before": float, "type": str}}

# Istorija potrošnje za detekciju otkaza
consumption_history = {}  # {name: [last_5_values]}

# ============================================================================
# AUTOMATSKA SIMULACIJA OTKAZA
# ============================================================================
OUTAGE_SIMULATION_ENABLED = True  # Uključi/isključi simulaciju
OUTAGE_MIN_INTERVAL = 120  # Minimalni interval između otkaza (sekunde)
OUTAGE_MAX_INTERVAL = 120  # Maksimalni interval između otkaza (sekunde)
OUTAGE_MIN_DURATION = 30   # Minimalno trajanje otkaza (sekunde)
OUTAGE_MAX_DURATION = 30   # Maksimalno trajanje otkaza (sekunde)

# Lista uzroka otkaza za realističnost - specifični za ulice
OUTAGE_CAUSES = [
    "Preopterećenje transformatora",
    "Kvar na kablu",
    "Atmosferski uslovi - oluja",
    "Atmosferski uslovi - vetar",
    "Planirano održavanje",
    "Kvar osigurača",
    "Prenaponi u mreži",
    "Oštećenje stubova",
    "Kvar na rasveti",
    "Kratak spoj",
    "Oštećenje izolacije",
    "Pregorela sijalica na trafostanici",
    "Prekomerno opterećenje mreže"
]

def get_all_objects_for_simulation():
    """Dohvati samo ULICE za simulaciju otkaza"""
    data_path = os.path.join(os.path.dirname(__file__), "data.json")
    with open(data_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    objects = []
    # Ulice su u posebnom nizu "streets" sa ključem "street" umesto "name"
    for street in data.get("streets", []):
        street_name = street.get("street")
        if street_name and street_name != "streets":  # Preskoči header
            objects.append({
                "name": street_name,
                "type": "street"
            })
    return objects

def simulate_outage(obj_name: str, obj_type: str, cause: str, duration: int):
    """Simulira otkaz na objektu"""
    global location_consumption, outage_tracking
    
    # Proveri da li objekat već ima aktivan otkaz
    if obj_name in outage_tracking:
        return
    
    # Dohvati prosečnu potrošnju pre otkaza
    consumption_before = sum(consumption_history.get(obj_name, [0.1])) / max(len(consumption_history.get(obj_name, [0.1])), 1)
    
    # Zabeleži otkaz
    outage_tracking[obj_name] = {
        "start_time": datetime.now(),
        "consumption_before": consumption_before,
        "type": obj_type,
        "detected_at": datetime.now().isoformat(),
        "manual": False,
        "cause": cause,
        "duration": duration
    }
    
    # Isključi objekat
    location_consumption[obj_name] = 0
    
    # Zabeleži u bazu
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO outage_data (name, type, outage_type, consumption_before, is_resolved, cause)
        VALUES (?, ?, 'simulated', ?, 0, ?)
    ''', (obj_name, obj_type, consumption_before, cause))
    conn.commit()
    conn.close()
    
    print(f"[SIMULACIJA] Otkaz na: {obj_name} ({obj_type}) - Uzrok: {cause} - Trajanje: {duration}s")
    
    # Zakaži automatsko uključenje nakon duration sekundi
    def auto_restore():
        sleep(duration)
        restore_object(obj_name)
    
    restore_thread = threading.Thread(target=auto_restore, daemon=True)
    restore_thread.start()

def restore_object(obj_name: str):
    """Vraća objekat u normalan rad"""
    global location_consumption, outage_tracking
    
    if obj_name in outage_tracking:
        start_time = outage_tracking[obj_name]["start_time"]
        duration = (datetime.now() - start_time).total_seconds()
        
        # Ažuriraj bazu
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('''
            UPDATE outage_data 
            SET is_resolved = 1, resolved_at = ?, duration_seconds = ?
            WHERE name = ? AND is_resolved = 0
        ''', (datetime.now().isoformat(), duration, obj_name))
        conn.commit()
        conn.close()
        
        print(f"[SIMULACIJA] Objekat vraćen: {obj_name} - Trajanje otkaza: {duration:.0f}s")
        
        # Ukloni iz tracking-a i ručnih vrednosti
        del outage_tracking[obj_name]
        if obj_name in location_consumption:
            del location_consumption[obj_name]

def outage_simulation_loop():
    """Glavni loop za simulaciju otkaza"""
    global OUTAGE_SIMULATION_ENABLED
    
    print("[SIMULACIJA] Pokrenuta automatska simulacija otkaza")
    
    while True:
        if OUTAGE_SIMULATION_ENABLED:
            # Čekaj random interval
            wait_time = randint(OUTAGE_MIN_INTERVAL, OUTAGE_MAX_INTERVAL)
            sleep(wait_time)
            
            if not OUTAGE_SIMULATION_ENABLED:
                continue
            
            # Izaberi random objekat
            objects = get_all_objects_for_simulation()
            if objects:
                obj = choice(objects)
                
                # Izbegavaj objekte koji već imaju aktivan otkaz
                if obj["name"] not in outage_tracking:
                    cause = choice(OUTAGE_CAUSES)
                    duration = randint(OUTAGE_MIN_DURATION, OUTAGE_MAX_DURATION)
                    simulate_outage(obj["name"], obj["type"], cause, duration)
        else:
            sleep(5)  # Pauza kada je simulacija isključena

# Thread se pokreće u startup_event() handleru iznad

def detect_outage(name: str, current_consumption: float, obj_type: str) -> bool:
    """
    Detektuj da li je došlo do otkaza.
    Otka je ako je potrošnja pala na 0 ili drastično (>95%) u odnosu na prosek.
    """
    global outage_tracking, consumption_history
    
    # Ažuriraj istoriju potrošnje
    if name not in consumption_history:
        consumption_history[name] = []
    
    # Dodaj trenutnu vrednost u istoriju (čuvaj poslednjih 10)
    if current_consumption > 0:
        consumption_history[name].append(current_consumption)
        if len(consumption_history[name]) > 10:
            consumption_history[name].pop(0)
    
    # Izračunaj prosečnu potrošnju
    if len(consumption_history[name]) < 3:
        return False  # Nemamo dovoljno podataka
    
    avg_consumption = sum(consumption_history[name]) / len(consumption_history[name])
    
    # Ako je potrošnja pala na 0 ili <5% proseka - OTKAZ
    if current_consumption == 0 or (avg_consumption > 0 and current_consumption < avg_consumption * 0.05):
        # Proveri da li već pratimo ovaj otkaz
        if name not in outage_tracking:
            outage_tracking[name] = {
                "start_time": datetime.now(),
                "consumption_before": avg_consumption,
                "type": obj_type,
                "detected_at": datetime.now().isoformat()
            }
            # Zabeleži početak otkaza u bazu
            record_outage_start(name, obj_type, avg_consumption)
            return True
    else:
        # Potrošnja se vratila - otkaz je rešen
        if name in outage_tracking:
            resolve_outage(name)
    
    return False

def record_outage_start(name: str, obj_type: str, consumption_before: float):
    """Zabeleži početak otkaza u bazu"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO outage_data (name, type, outage_type, consumption_before, is_resolved)
        VALUES (?, ?, 'automatic', ?, 0)
    ''', (name, obj_type, consumption_before))
    conn.commit()
    conn.close()

def resolve_outage(name: str):
    """Zabeleži kraj otkaza"""
    global outage_tracking
    
    if name in outage_tracking:
        start_time = outage_tracking[name]["start_time"]
        duration = (datetime.now() - start_time).total_seconds()
        
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('''
            UPDATE outage_data 
            SET is_resolved = 1, resolved_at = ?, duration_seconds = ?
            WHERE name = ? AND is_resolved = 0
        ''', (datetime.now().isoformat(), duration, name))
        conn.commit()
        conn.close()
        
        del outage_tracking[name]

def manual_outage(name: str, obj_type: str, consumption_before: float):
    """Ručno beleženje otkaza (kada korisnik isključi objekat)"""
    global outage_tracking
    
    if name not in outage_tracking:
        outage_tracking[name] = {
            "start_time": datetime.now(),
            "consumption_before": consumption_before,
            "type": obj_type,
            "detected_at": datetime.now().isoformat(),
            "manual": True
        }
        
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO outage_data (name, type, outage_type, consumption_before, is_resolved, cause)
            VALUES (?, ?, 'manual', ?, 0, 'Ručno isključenje')
        ''', (name, obj_type, consumption_before))
        conn.commit()
        conn.close()

# SCADA Real-time state - bazne vrednosti koje se čuvaju između poziva
# Ovo omogućava stabilnost + male varijacije za real-time efekat
scada_state = {
    "last_update": 0,
    "base_consumptions": {},      # Bazna potrošnja po objektu (stabilna)
    "base_productions": {},       # Bazna proizvodnja po elektrani (stabilna)
    "powerplant_efficiencies": {} # Efikasnost elektrana (sporije se menja)
}

def get_scada_variation():
    """Vraća malu varijaciju za real-time efekat (±2%)"""
    return uniform(0.98, 1.02)

def update_scada_base_values():
    """Ažuriraj bazne vrednosti svakih 30 sekundi"""
    global scada_state
    now = time()
    
    # Ažuriraj bazne vrednosti svakih 30 sekundi
    if now - scada_state["last_update"] > 30:
        scada_state["last_update"] = now
        
        # Postepeno menjaj efikasnost elektrana (±1-3% od prethodne)
        for plant_name in POWERPLANT_CAPACITY:
            if plant_name in scada_state["powerplant_efficiencies"]:
                old_eff = scada_state["powerplant_efficiencies"][plant_name]
                # Lagana promena ±3%
                change = uniform(-0.03, 0.03)
                new_eff = max(0.4, min(0.95, old_eff + change))
                scada_state["powerplant_efficiencies"][plant_name] = new_eff
        
        return True
    return False


# Endpoint za ručni unos potrošnje
@app.put("/api/set-consumption")
def set_consumption(name: str = Body(...), consumption: float = Body(...)):
    location_consumption[name] = consumption
    return {"status": "ok", "name": name, "consumption": consumption}

# Endpoint za ručni unos proizvodnje
@app.put("/api/set-production")
def set_production(name: str = Body(...), production: float = Body(...)):
    location_production[name] = production
    return {"status": "ok", "name": name, "production": production}


# Endpoint za isključenje potrošača
from fastapi import Request

# Endpoint za isključenje potrošača (prihvata JSON telo)
@app.put("/api/disconnect-consumer")
async def disconnect_consumer(request: Request):
    body = await request.json()
    name = body.get("name")
    
    # Pronađi prethodnu potrošnju za ovaj objekat
    consumption_before = consumption_history.get(name, [0])
    avg_consumption = sum(consumption_before) / len(consumption_before) if consumption_before else 0
    
    # Pronađi tip objekta
    data_path = os.path.join(os.path.dirname(__file__), "data.json")
    with open(data_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    obj_type = "unknown"
    for obj in data.get("objects", []):
        if obj.get("name") == name:
            obj_type = obj.get("type", "unknown")
            break
    
    # Zabeleži otkaz kao ručni
    manual_outage(name, obj_type, avg_consumption)
    
    location_consumption[name] = 0
    return {"status": "disconnected", "name": name, "outage_recorded": True}

# API za dobijanje aktivnih otkaza
@app.get("/api/outages/active")
def get_active_outages():
    """Vraća listu trenutno aktivnih otkaza"""
    active = []
    for name, info in outage_tracking.items():
        elapsed = (datetime.now() - info["start_time"]).total_seconds()
        planned_duration = info.get("duration", 60)  # Planirano trajanje otkaza
        remaining = max(0, planned_duration - elapsed)
        
        active.append({
            "name": name,
            "type": info["type"],
            "consumption_before": info["consumption_before"],
            "started_at": info["detected_at"],
            "duration_seconds": elapsed,
            "duration_formatted": format_duration(elapsed),
            "planned_duration": planned_duration,
            "remaining_seconds": remaining,
            "remaining_formatted": format_duration(remaining) if remaining > 0 else "Uskoro",
            "is_manual": info.get("manual", False),
            "cause": info.get("cause", "Nepoznat uzrok"),
            "auto_recover": not info.get("manual", False)  # Automatski oporavak ako nije ručno
        })
    return {"active_outages": active, "count": len(active)}

def format_duration(seconds: float) -> str:
    """Formatira trajanje u čitljiv format"""
    if seconds < 60:
        return f"{int(seconds)} sek"
    elif seconds < 3600:
        return f"{int(seconds // 60)} min {int(seconds % 60)} sek"
    else:
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        return f"{hours}h {minutes}min"

# API za istoriju otkaza
@app.get("/api/outages/history")
def get_outage_history(days: int = 7):
    """Vraća istoriju otkaza za poslednjih N dana"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Dohvati otkaze iz poslednjih N dana
    cursor.execute('''
        SELECT id, timestamp, name, type, outage_type, duration_seconds, 
               consumption_before, is_resolved, resolved_at, cause
        FROM outage_data
        WHERE timestamp >= datetime('now', ?)
        ORDER BY timestamp DESC
    ''', (f'-{days} days',))
    
    rows = cursor.fetchall()
    conn.close()
    
    history = []
    for row in rows:
        history.append({
            "id": row[0],
            "timestamp": row[1],
            "name": row[2],
            "type": row[3],
            "outage_type": row[4],
            "duration_seconds": row[5],
            "duration_formatted": format_duration(row[5]) if row[5] else "U toku",
            "consumption_before": row[6],
            "is_resolved": bool(row[7]),
            "resolved_at": row[8],
            "cause": row[9]
        })
    
    return {"history": history, "count": len(history), "days": days}

# API za statistiku otkaza
@app.get("/api/outages/stats")
def get_outage_stats():
    """Vraća statistiku otkaza"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Ukupan broj otkaza
    cursor.execute('SELECT COUNT(*) FROM outage_data')
    total_outages = cursor.fetchone()[0]
    
    # Prosečno trajanje
    cursor.execute('SELECT AVG(duration_seconds) FROM outage_data WHERE duration_seconds IS NOT NULL')
    avg_duration = cursor.fetchone()[0] or 0
    
    # Otkazi po tipu objekta
    cursor.execute('''
        SELECT type, COUNT(*) as count 
        FROM outage_data 
        GROUP BY type 
        ORDER BY count DESC
    ''')
    by_type = [{"type": row[0], "count": row[1]} for row in cursor.fetchall()]
    
    # Otkazi po danu (poslednjih 30 dana)
    cursor.execute('''
        SELECT DATE(timestamp) as date, COUNT(*) as count
        FROM outage_data
        WHERE timestamp >= datetime('now', '-30 days')
        GROUP BY DATE(timestamp)
        ORDER BY date
    ''')
    by_day = [{"date": row[0], "count": row[1]} for row in cursor.fetchall()]
    
    # Najčešći objekti sa otkazima
    cursor.execute('''
        SELECT name, COUNT(*) as count, AVG(duration_seconds) as avg_duration
        FROM outage_data
        GROUP BY name
        ORDER BY count DESC
        LIMIT 10
    ''')
    frequent = [{"name": row[0], "count": row[1], "avg_duration": row[2] or 0} for row in cursor.fetchall()]
    
    conn.close()
    
    return {
        "total_outages": total_outages,
        "avg_duration_seconds": avg_duration,
        "avg_duration_formatted": format_duration(avg_duration),
        "active_outages": len(outage_tracking),
        "by_type": by_type,
        "by_day": by_day,
        "frequent_objects": frequent
    }

# ML Predikcija otkaza
@app.get("/api/outages/prediction")
def predict_outages():
    """
    ML model za predviđanje verovatnoće otkaza na ULICAMA.
    Koristi istorijske podatke o otkazima na ulicama.
    
    FAKTORI RIZIKA:
    1. Bazni rizik - jednak za sve ulice (6%)
    2. Istorija otkaza - svaki otkaz povećava rizik eksponencijalno
    3. Učestalost otkaza - ako se otkazi dešavaju često, rizik raste
    4. Vreme od poslednjeg otkaza - nedavni otkaz = veći rizik
    5. Doba dana - pik sati imaju veći rizik
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Dohvati istoriju otkaza SAMO za ulice (type='street')
    cursor.execute('''
        SELECT name, type, COUNT(*) as outage_count, 
               AVG(duration_seconds) as avg_duration,
               MAX(timestamp) as last_outage,
               MIN(timestamp) as first_outage
        FROM outage_data
        WHERE type = 'street'
        GROUP BY name
    ''')
    outage_history = {row[0]: {
        "type": row[1],
        "count": row[2],
        "avg_duration": row[3] or 0,
        "last_outage": row[4],
        "first_outage": row[5]
    } for row in cursor.fetchall()}
    conn.close()
    
    # Učitaj ULICE iz data.json (streets sekcija)
    data_path = os.path.join(os.path.dirname(__file__), "data.json")
    with open(data_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    # Dohvati sve ulice
    streets = []
    for street in data.get("streets", []):
        street_name = street.get("street")
        if street_name and street_name != "streets":  # Preskoči header
            streets.append(street_name)
    
    predictions = []
    
    # Bazni rizik za ulice (6%)
    BASE_RISK = 0.06
    
    for street_name in streets:
        # Dohvati istoriju za ovu ulicu
        history = outage_history.get(street_name, {})
        outage_count = history.get("count", 0)
        
        # FAKTOR 1: Broj otkaza - eksponencijalno raste
        # 1 otkaz = +8%, 2 = +15%, 3 = +22%, 4 = +28%, 5+ = +35%
        if outage_count == 0:
            history_factor = 0
        elif outage_count == 1:
            history_factor = 0.08
        elif outage_count == 2:
            history_factor = 0.15
        elif outage_count == 3:
            history_factor = 0.22
        elif outage_count == 4:
            history_factor = 0.28
        else:
            history_factor = min(0.35 + (outage_count - 5) * 0.05, 0.60)  # Max 60%
        
        # FAKTOR 2: Učestalost otkaza (koliko često se dešavaju)
        frequency_factor = 0
        if outage_count >= 2 and history.get("first_outage") and history.get("last_outage"):
            try:
                first = datetime.fromisoformat(history["first_outage"].replace('Z', '+00:00'))
                last = datetime.fromisoformat(history["last_outage"].replace('Z', '+00:00'))
                days_span = max((last - first).days, 1)
                outages_per_day = outage_count / days_span
                # Ako ima više od 1 otkaza dnevno - kritično
                if outages_per_day > 1:
                    frequency_factor = 0.25
                elif outages_per_day > 0.5:
                    frequency_factor = 0.15
                elif outages_per_day > 0.1:
                    frequency_factor = 0.08
            except:
                pass
        
        # FAKTOR 3: Vreme od poslednjeg otkaza
        recency_factor = 0
        if history.get("last_outage"):
            try:
                last_outage_time = datetime.fromisoformat(history["last_outage"].replace('Z', '+00:00'))
                hours_since = (datetime.now() - last_outage_time.replace(tzinfo=None)).total_seconds() / 3600
                # Ako je otkaz bio u poslednjih sat vremena - visok rizik
                if hours_since < 1:
                    recency_factor = 0.20
                elif hours_since < 6:
                    recency_factor = 0.12
                elif hours_since < 24:
                    recency_factor = 0.06
            except:
                pass
        
        # FAKTOR 4: Doba dana - pik sati
        hour = datetime.now().hour
        if (hour >= 18 and hour <= 21) or (hour >= 7 and hour <= 9):
            time_factor = 0.05
        elif hour >= 22 or hour <= 5:
            time_factor = 0.02  # Noć - manja aktivnost
        else:
            time_factor = 0.03
        
        # UKUPNA VEROVATNOĆA
        total_probability = min(
            BASE_RISK + history_factor + frequency_factor + recency_factor + time_factor, 
            0.95
        )
        
        # Predvidi vreme do mogućeg otkaza (u satima)
        if outage_count == 0:
            estimated_hours = 720  # 30 dana ako nema otkaza
        elif outage_count == 1:
            estimated_hours = 336  # 14 dana
        elif outage_count == 2:
            estimated_hours = 168  # 7 dana
        elif outage_count <= 5:
            estimated_hours = max(48, 168 - (outage_count * 24))  # 2-7 dana
        else:
            estimated_hours = max(12, 48 - (outage_count * 4))  # 12-48 sati
        
        # Određivanje nivoa rizika
        if total_probability >= 0.40:
            risk_level = "CRITICAL"
        elif total_probability >= 0.25:
            risk_level = "HIGH"
        elif total_probability >= 0.12:
            risk_level = "MEDIUM"
        else:
            risk_level = "LOW"
        
        predictions.append({
            "name": street_name,
            "type": "street",
            "risk_probability": round(total_probability * 100, 1),
            "risk_level": risk_level,
            "estimated_hours_to_failure": estimated_hours,
            "historical_outages": outage_count,
            "avg_outage_duration": format_duration(history.get("avg_duration", 0)),
            "factors": {
                "base_risk": round(BASE_RISK * 100, 1),
                "history": round(history_factor * 100, 1),
                "frequency": round(frequency_factor * 100, 1),
                "recency": round(recency_factor * 100, 1),
                "time_of_day": round(time_factor * 100, 1)
            }
        })
    
    # Sortiraj po verovatnoći otkaza
    predictions.sort(key=lambda x: x["risk_probability"], reverse=True)
    
    # Statistika po riziku - kritičan, visok, srednji, nizak
    critical_risk = len([p for p in predictions if p["risk_level"] == "CRITICAL"])
    high_risk = len([p for p in predictions if p["risk_level"] == "HIGH"])
    medium_risk = len([p for p in predictions if p["risk_level"] == "MEDIUM"])
    low_risk = len([p for p in predictions if p["risk_level"] == "LOW"])
    
    return {
        "predictions": predictions[:20],  # Top 20 najrizičnijih ulica
        "all_predictions": predictions,
        "summary": {
            "critical_risk_count": critical_risk,
            "high_risk_count": high_risk,
            "medium_risk_count": medium_risk,
            "low_risk_count": low_risk,
            "total_streets": len(predictions)
        },
        "model_info": {
            "algorithm": "Street Risk Factor Analysis",
            "factors": ["historical_outages", "outage_frequency", "recency", "time_of_day"],
            "description": "ML model analizira istoriju otkaza na ulicama i predviđa verovatnoću kvara",
            "updated_at": datetime.now().isoformat()
        }
    }

# Endpoint za ponovno uključenje objekta
@app.put("/api/reconnect-consumer")
async def reconnect_consumer(request: Request):
    body = await request.json()
    name = body.get("name")
    
    # Ukloni iz ručno postavljenih (vrati na automatsko)
    if name in location_consumption:
        del location_consumption[name]
    
    # Reši otkaz
    resolve_outage(name)
    
    return {"status": "reconnected", "name": name}

# ============================================================================
# API ZA KONTROLU SIMULACIJE OTKAZA
# ============================================================================
@app.get("/api/outages/simulation/status")
def get_simulation_status():
    """Vraća status simulacije otkaza"""
    return {
        "enabled": OUTAGE_SIMULATION_ENABLED,
        "min_interval": OUTAGE_MIN_INTERVAL,
        "max_interval": OUTAGE_MAX_INTERVAL,
        "min_duration": OUTAGE_MIN_DURATION,
        "max_duration": OUTAGE_MAX_DURATION,
        "active_outages": len(outage_tracking)
    }

@app.post("/api/outages/simulation/toggle")
async def toggle_simulation(request: Request):
    """Uključi/isključi simulaciju otkaza"""
    global OUTAGE_SIMULATION_ENABLED
    body = await request.json()
    OUTAGE_SIMULATION_ENABLED = body.get("enabled", not OUTAGE_SIMULATION_ENABLED)
    return {
        "enabled": OUTAGE_SIMULATION_ENABLED,
        "message": "Simulacija otkaza " + ("uključena" if OUTAGE_SIMULATION_ENABLED else "isključena")
    }

@app.post("/api/outages/simulation/config")
async def configure_simulation(request: Request):
    """Konfiguriši parametre simulacije"""
    global OUTAGE_MIN_INTERVAL, OUTAGE_MAX_INTERVAL, OUTAGE_MIN_DURATION, OUTAGE_MAX_DURATION
    body = await request.json()
    
    if "min_interval" in body:
        OUTAGE_MIN_INTERVAL = max(10, body["min_interval"])
    if "max_interval" in body:
        OUTAGE_MAX_INTERVAL = max(OUTAGE_MIN_INTERVAL + 10, body["max_interval"])
    if "min_duration" in body:
        OUTAGE_MIN_DURATION = max(5, body["min_duration"])
    if "max_duration" in body:
        OUTAGE_MAX_DURATION = max(OUTAGE_MIN_DURATION + 5, body["max_duration"])
    
    return {
        "min_interval": OUTAGE_MIN_INTERVAL,
        "max_interval": OUTAGE_MAX_INTERVAL,
        "min_duration": OUTAGE_MIN_DURATION,
        "max_duration": OUTAGE_MAX_DURATION,
        "message": "Konfiguracija ažurirana"
    }

@app.post("/api/outages/simulation/trigger")
async def trigger_random_outage():
    """Ručno pokreni random otkaz odmah"""
    objects = get_all_objects_for_simulation()
    if not objects:
        return {"error": "Nema dostupnih objekata"}
    
    # Izaberi random objekat koji nema aktivan otkaz
    available = [obj for obj in objects if obj["name"] not in outage_tracking]
    if not available:
        return {"error": "Svi objekti već imaju aktivan otkaz"}
    
    obj = choice(available)
    cause = choice(OUTAGE_CAUSES)
    duration = randint(OUTAGE_MIN_DURATION, OUTAGE_MAX_DURATION)
    
    simulate_outage(obj["name"], obj["type"], cause, duration)
    
    return {
        "status": "triggered",
        "object": obj["name"],
        "type": obj["type"],
        "cause": cause,
        "duration": duration
    }

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/energy-status")
def get_energy_status():
    # Koristi istu logiku kao /api/map-data
    map_data = get_map_data()
    summary = map_data.get("summary", {})
    return {
        "timestamp": int(time()),
        "consumption": summary.get("city_consumption", 0),
        "production": summary.get("city_production", 0),
        "flow": summary.get("city_flow", 0)
    }

@app.get("/api/map-data")
def get_map_data():
    """
    SCADA Real-time sistem za praćenje električne mreže Smedereva.
    
    LOGIKA:
    1. Proizvodnja = elektrane (98-99%) + minimalno od drugih
    2. Potrošnja po objektima = realistično po tipu i vremenu
    3. Ukupna potrošnja se skalira na 95-98% proizvodnje (protok >= 0)
    4. Ručni override može uzrokovati protok < 0 → ALARM
    5. Isključeni objekti → poseban alarm
    
    SCADA varijacije:
    - Male varijacije (±2%) pri svakom pozivu za real-time efekat
    - Bazne vrednosti se menjaju svakih 30 sekundi
    """
    
    # Ažuriraj SCADA bazne vrednosti ako je prošlo 30 sekundi
    update_scada_base_values()
    
    data_path = os.path.join(os.path.dirname(__file__), "data.json")
    with open(data_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    # Trenutni uslovi
    period = get_current_period()
    tariff_type, tariff_price = get_current_tariff()
    is_wknd = is_weekend()
    is_hday = is_holiday()
    transmission_loss_rate = get_transmission_loss()
    
    # ============================================================
    # KORAK 1: Izračunaj PROIZVODNJU od elektrana
    # ============================================================
    total_production = 0
    total_production_full = 0  # Puna proizvodnja u Srbiji
    powerplants_data = []
    
    for obj in data.get("objects", []):
        if obj.get("type") == "powerplant":
            name = obj.get("name")
            
            # Proveri da li je elektrana ručno isključena
            if name in location_consumption and location_consumption[name] == 0:
                powerplants_data.append({
                    "name": name,
                    "lat": obj.get("lat"),
                    "lon": obj.get("lon"),
                    "production": 0,
                    "full_production": 0,
                    "consumption": 0,
                    "is_disconnected": True,
                    "cost_rsd_per_mwh": 0,
                    "production_cost_rsd_per_hour": 0
                })
                continue
            
            # Proizvodnja
            if name in location_production:
                production = location_production[name]
                full_production = production * 50
                smederevo_share = 2.0
                cost_rsd_per_mwh = 4500  # Default
                production_cost_rsd_per_hour = production * cost_rsd_per_mwh
                self_consumption = full_production * 0.08  # 8% default
            else:
                full_production, production, smederevo_share, cost_rsd_per_mwh, production_cost_rsd_per_hour, self_consumption = get_powerplant_production(name)
            
            total_production += production
            total_production_full += full_production
            
            plant_info = POWERPLANT_CAPACITY.get(name, {})
            
            # Sopstvena potrošnja elektrane (5-10% od bruto proizvodnje)
            # Ovo je potrošnja cele elektrane, NE ulazi u potrošnju Smedereva
            if plant_info.get("type") == "thermal":
                self_consumption_percent = uniform(0.07, 0.10)  # 7-10% za termoelektrane
            else:
                self_consumption_percent = uniform(0.05, 0.07)  # 5-7% za hidroelektrane
            
            plant_self_consumption = full_production * self_consumption_percent
            plant_net_production = full_production - plant_self_consumption
            
            # Faktor opterećenja = neto proizvodnja / kapacitet (ono što se ranije zvalo "efikasnost")
            capacity = plant_info.get("capacity", 1)
            load_factor = (plant_net_production / capacity * 100) if capacity else 0
            
            # Prava efikasnost (termička za TE, hidraulička za HE)
            real_efficiency_min = plant_info.get("real_efficiency_min", 35)
            real_efficiency_max = plant_info.get("real_efficiency_max", 40)
            real_efficiency = uniform(real_efficiency_min, real_efficiency_max)
            
            # Elektrane nisu u Smederevu - consumption = 0 za Smederevo
            powerplants_data.append({
                "name": name,
                "lat": obj.get("lat"),
                "lon": obj.get("lon"),
                "production": round(production, 4),  # Koliko Smederevo dobija
                "full_production": round(full_production, 2),  # Bruto proizvodnja cele elektrane
                "consumption": round(plant_self_consumption, 2),  # Sopstvena potrošnja (za prikaz)
                "consumption_percent": round(self_consumption_percent * 100, 1),  # % sopstvene potrošnje
                "net_production": round(plant_net_production, 2),  # Neto proizvodnja cele elektrane
                "capacity": capacity,
                "plant_type": plant_info.get("type", "unknown"),
                "fuel": plant_info.get("fuel", ""),
                "location": plant_info.get("location", ""),
                "smederevo_share_percent": round(smederevo_share, 2),
                # ISPRAVLJENO:
                "load_factor": round(load_factor, 1),  # Faktor opterećenja (neto/kapacitet) %
                "efficiency": round(real_efficiency, 1),  # Prava efikasnost (termička/hidraulička) %
                "efficiency_range": f"{real_efficiency_min}-{real_efficiency_max}%",  # Opseg efikasnosti
                "is_disconnected": False,
                "cost_rsd_per_mwh": round(cost_rsd_per_mwh, 0),
                "cost_eur_per_mwh": round(cost_rsd_per_mwh / EUR_TO_RSD, 2),
                "production_cost_rsd_per_hour": round(production_cost_rsd_per_hour, 0)
            })
    
    # ============================================================
    # KORAK 2: Raspodela potrošnje po FIKSNIM PROCENTIMA sa ±10% varijacijom
    # ============================================================
    # Target procenti po kategorijama:
    # - Industrija: 45% (±10% = 40.5-49.5%)
    # - Zdravstvo: 1% (±10%)
    # - Državne institucije: 1% (±10%)
    # - Sport: 1% (±10%)
    # - Obrazovanje: 2% (±10%)
    # - Trgovina i ugostiteljstvo: 3% (±10%)
    # - Transport: 0.5% (±10%)
    # - Kultura: 0.5% (±10%)
    # - Parkovi: 0.1% (±10%)
    # - Ulice: ostatak (~46%)
    
    CATEGORY_PERCENTAGES = {
        "factory": 0.45,           # Industrija 45%
        "health": 0.02,            # Zdravstvo 2% (hospital, health, ambulance) - duplo
        "government": 0.02,        # Državne institucije 2% (municipality, government, police, fire_station, court, prosecution) - duplo
        "sport": 0.01,             # Sport 1% (sports_center, stadium, sports_hall, pool)
        "education": 0.02,         # Obrazovanje 2% (school, kindergarten, library)
        "commerce": 0.03,          # Trgovina i ugostiteljstvo 3% (market, shopping, store, restaurant)
        "transport": 0.005,        # Transport 0.5% (bus_station, train_station, port, post)
        "culture": 0.01,           # Kultura 1% (culture, museum, fortress, landmark) - duplo
        "parks": 0.002,            # Parkovi 0.2% (park) - duplo
        # Ulice: ostatak
    }
    
    # Mapiranje tipova objekata na kategorije
    TYPE_TO_CATEGORY = {
        "factory": "factory",
        "hospital": "health", "health": "health", "ambulance": "health",
        "municipality": "government", "government": "government", "police": "government",
        "fire_station": "government", "court": "government", "prosecution": "government",
        "sports_center": "sport", "stadium": "sport", "sports_hall": "sport", "pool": "sport",
        "school": "education", "kindergarten": "education", "library": "education",
        "market": "commerce", "shopping": "commerce", "store": "commerce", "restaurant": "commerce",
        "bus_station": "transport", "train_station": "transport", "port": "transport", "post": "transport",
        "culture": "culture", "museum": "culture", "fortress": "culture", "landmark": "culture",
        "park": "parks",
    }
    
    # Izračunaj target ukupnu potrošnju (95-98% proizvodnje)
    target_total_consumption = total_production * uniform(0.95, 0.98)
    
    # Izračunaj target potrošnju po kategorijama sa ±10% varijacijom
    category_targets = {}
    for cat, base_pct in CATEGORY_PERCENTAGES.items():
        variation = uniform(0.90, 1.10)  # ±10% varijacija
        category_targets[cat] = target_total_consumption * base_pct * variation
    
    # Ostatak ide na ulice
    allocated = sum(category_targets.values())
    category_targets["street"] = target_total_consumption - allocated
    
    # Prikupi sve objekte i ulice sa njihovim "težinama" (relativna potrošnja unutar kategorije)
    natural_consumptions = []
    category_weights = {cat: [] for cat in list(CATEGORY_PERCENTAGES.keys()) + ["street", "other"]}
    
    # Objekti (ne-elektrane)
    for obj in data.get("objects", []):
        if obj.get("type") != "powerplant":
            name = obj.get("name")
            obj_type = obj.get("type", "other")
            category = TYPE_TO_CATEGORY.get(obj_type, "other")
            
            # Računaj relativnu težinu unutar kategorije
            weight = get_realistic_consumption(obj_type, period, is_wknd, is_hday, obj_name=name)
            
            item = {
                "item_type": "object",
                "name": name,
                "obj_type": obj_type,
                "category": category,
                "weight": weight,
                "lat": obj.get("lat"),
                "lon": obj.get("lon"),
                "priority": PRIORITY_ORDER.get(obj_type, 30)
            }
            natural_consumptions.append(item)
            category_weights[category].append(item)
    
    # Ulice - potrošnja proporcionalna dužini ulice
    for street in data.get("streets", []):
        if isinstance(street, dict):
            name = street.get("street") or street.get("name")
            lat = street.get("lat")
            lon = street.get("lon")
            length = street.get("length", 200)
        else:
            name = str(street)
            lat = lon = None
            length = 200
        
        if not name or name == "streets":
            continue
        
        # Broj domaćinstava proporcionalan dužini ulice
        households_per_meter = uniform(0.01, 0.015)
        base_households = length * households_per_meter
        variation = uniform(0.90, 1.10)
        num_households = max(1, int(base_households * variation))
        
        # Težina = relativna potrošnja (broj domaćinstava)
        weight = num_households + (length / 60 * 0.04)  # domaćinstva + ulična rasveta
        
        item = {
            "item_type": "street",
            "name": name,
            "obj_type": "street",
            "category": "street",
            "weight": weight,
            "lat": lat,
            "lon": lon,
            "length": length,
            "num_households": num_households,
            "priority": PRIORITY_ORDER.get("street", 15)
        }
        natural_consumptions.append(item)
        category_weights["street"].append(item)
    
    # ============================================================
    # KORAK 3: Raspodeli potrošnju po kategorijama proporcionalno težinama
    # ============================================================
    for item in natural_consumptions:
        category = item.get("category", "other")
        
        # Ukupna težina u kategoriji
        total_weight_in_category = sum(i["weight"] for i in category_weights.get(category, []))
        
        if total_weight_in_category > 0 and category in category_targets:
            # Proporcionalni deo kategorije za ovaj objekat
            proportion = item["weight"] / total_weight_in_category
            item["natural"] = category_targets[category] * proportion
        else:
            # Ako kategorija nije definisana, koristi weight kao fallback
            item["natural"] = item["weight"]
    
    # Dodaj "Ostala industrija" da dopuni industrijsku kategoriju ako treba
    existing_factory_consumption = sum(item["natural"] for item in natural_consumptions if item["obj_type"] == "factory")
    factory_target = category_targets.get("factory", 0)
    
    if factory_target > existing_factory_consumption:
        other_industry = (factory_target - existing_factory_consumption) * get_scada_variation()
        natural_consumptions.append({
            "item_type": "object",
            "name": "Ostala industrija (manje fabrike, radionice, zanatstvo)",
            "obj_type": "factory",
            "category": "factory",
            "weight": other_industry,
            "natural": other_industry,
            "lat": 44.6650,
            "lon": 20.9400,
            "priority": PRIORITY_ORDER.get("factory", 45)
        })
    
    # Ukupna prirodna potrošnja
    total_natural = sum(item["natural"] for item in natural_consumptions)
    
    # ============================================================
    # KORAK 4: Primeni ručne override-e
    # ============================================================
    objects = []
    streets = []
    total_consumption = 0
    total_cost = 0
    disconnected_items = []
    overspend_items = []
    manual_delta = 0

    for item in natural_consumptions:
        name = item["name"]
        obj_type = item["obj_type"]
        
        # Default potrošnja
        base_consumption = item["natural"]
        
        # Proveri ručni override
        if name in location_consumption:
            manual_value = location_consumption[name]
            
            if manual_value == 0:
                # Isključeno - nema potrošnje
                consumption = 0
                disconnected_items.append({
                    "name": name,
                    "type": obj_type,
                    "lat": item.get("lat"),
                    "lon": item.get("lon"),
                    "priority": item.get("priority", 30)
                })
            else:
                # Ručno postavljena vrednost ALI sa SCADA varijacijom (±3%)
                # Tako da vrednost varira oko postavljene vrednosti, nije fiksna
                scada_variation = uniform(0.97, 1.03)  # ±3% varijacija
                consumption = manual_value * scada_variation
                manual_delta += (manual_value - base_consumption)
        else:
            consumption = base_consumption
        
        # Gubici i troškovi
        obj_loss = consumption * transmission_loss_rate
        consumption_kwh = consumption * 1000 / 3600
        cost_per_second = calculate_cost(consumption_kwh, tariff_price)
        
        is_disconnected = consumption == 0
        flow = -consumption  # Objekti troše, ne proizvode
        
        # Izračunaj detalje računa - prosledi dužinu ulice ako je tip street
        street_length = item.get("length") if item["item_type"] == "street" else None
        billing = calculate_billing_details(consumption, obj_type, street_length=street_length)
        
        obj_data = {
            "name": name,
            "type": obj_type,
            "consumption": round(consumption, 4),
            "production": 0,
            "flow": round(flow, 4),
            "transmission_loss": round(obj_loss, 4),
            "lat": item["lat"],
            "lon": item["lon"],
            "is_disconnected": is_disconnected,
            "priority": item["priority"],
            "tariff_type": tariff_type,
            "tariff_price": tariff_price,
            "cost_per_second": round(cost_per_second, 4),
            "cost_per_hour": round(cost_per_second * 3600, 2),
            "billing": billing
        }
        
        # Dodaj length i num_households za ulice
        if item["item_type"] == "street":
            obj_data["length"] = item.get("length", 200)
            obj_data["num_households"] = item.get("num_households", 30)
        
        if item["item_type"] == "object":
            objects.append(obj_data)
        else:
            streets.append(obj_data)
        
        total_consumption += consumption
        total_cost += cost_per_second
    
    # Dodaj elektrane u objekte
    for plant in powerplants_data:
        plant["type"] = "powerplant"
        # Elektrane NISU u Smederevu - sopstvena potrošnja je samo informativna
        # consumption prikazuje Smederevov proporcionalni deo sopstvene potrošnje
        plant_consumption = plant.get("consumption", 0)  # Već proporcionalno skaliran
        plant["flow"] = plant["production"]  # Sve što proizvode ide u mrežu
        plant["transmission_loss"] = round(plant["production"] * transmission_loss_rate, 4)
        plant["priority"] = 100
        plant["tariff_type"] = tariff_type
        plant["tariff_price"] = tariff_price
        plant["cost_per_second"] = 0  # Elektrane ne plaćaju potrošnju Smederevu
        plant["cost_per_hour"] = 0
        
        # NE dodajemo sopstvenu potrošnju elektrana u ukupnu potrošnju Smedereva
        # jer elektrane nisu u Smederevu - to je potrošnja na lokaciji elektrane
        
        if plant["is_disconnected"]:
            disconnected_items.append({
                "name": plant["name"],
                "type": "powerplant",
                "lat": plant["lat"],
                "lon": plant["lon"],
                "priority": 100
            })
        
        objects.append(plant)
    
    # ============================================================
    # KORAK 5: Proveri da li ručni override uzrokuje PROTOK < 0
    # ============================================================
    city_flow = total_production - total_consumption
    
    if city_flow < 0:
        # Protok je negativan - pronađi koji ručni override je uzrok
        for name in location_consumption:
            manual_value = location_consumption[name]
            if manual_value > 0:  # Nije isključen, nego povećan
                # Pronađi objekat
                for obj in objects + streets:
                    if obj["name"] == name:
                        overspend_items.append({
                            "name": name,
                            "type": obj["type"],
                            "lat": obj["lat"],
                            "lon": obj["lon"],
                            "consumption": manual_value,
                            "reason": "Ručno povećana potrošnja uzrokuje deficit"
                        })
                        break
    
    # ============================================================
    # KORAK 6: Generiši summary
    # ============================================================
    # ISPRAVLJENO: Gubici prenosa su razlika između proizvodnje i potrošnje
    # (kada Smederevo dobija više nego što troši, razlika su gubici + rezerva)
    if city_flow > 0:
        # Protok je pozitivan = Smederevo dobija više nego što troši
        # Deo te razlike su gubici (3-5%), ostatak je rezerva
        actual_loss_rate = uniform(TRANSMISSION_LOSS_MIN, TRANSMISSION_LOSS_MAX)
        total_transmission_loss = total_production * actual_loss_rate
        # Ali gubici ne mogu biti veći od viška
        total_transmission_loss = min(total_transmission_loss, city_flow * 0.8)
    else:
        # Protok je negativan = deficit, gubici su minimalni
        total_transmission_loss = total_production * TRANSMISSION_LOSS_MIN
    
    # Procenat gubitaka
    transmission_loss_percent = (total_transmission_loss / total_production * 100) if total_production > 0 else 0
    serbia_share = (total_production / total_production_full * 100) if total_production_full > 0 else 0
    
    summary = {
        "city_consumption": round(total_consumption, 2),
        "city_production": round(total_production, 2),
        "city_flow": round(city_flow, 2),
        "transmission_loss": round(total_transmission_loss, 4),
        "transmission_loss_percent": round(transmission_loss_percent, 2),
        
        "serbia_grid": {
            "total_production": round(total_production_full, 2),
            "smederevo_share_percent": round(serbia_share, 2),
            "smederevo_consumption_mw": round(total_consumption, 2),
            "description": f"Smederevo troši {round(serbia_share, 2)}% ukupne proizvodnje Srbije"
        },
        
        "tariff": {
            "type": tariff_type,
            "price": tariff_price,
            "description": "Jeftina tarifa (noćna)" if tariff_type == "NT" else "Skupa tarifa (dnevna)"
        },
        "total_cost_per_second": round(total_cost, 4),
        "total_cost_per_hour": round(total_cost * 3600, 2),
        "total_cost_per_day_estimate": round(total_cost * 3600 * 24, 2),
        "time_info": {
            "period": period,
            "period_name": {
                "night": "Noć (00-06)",
                "morning": "Jutro (06-09)", 
                "day": "Dan (09-17)",
                "evening_peak": "Večernji pik (17-22)",
                "late_evening": "Kasno veče (22-00)"
            }.get(period, period),
            "is_weekend": is_wknd,
            "is_holiday": is_hday,
            "is_slava_period": is_slava_period(),
            "hour": datetime.now().hour
        },
        "powerplants": powerplants_data,
        "disconnected_items": disconnected_items,
        "overspend_items": overspend_items
    }
    
    return {
        "streets": streets,
        "objects": objects,
        "summary": summary
    }

def save_energy_data(objects, streets, summary):
    """Save energy data to SQLite database"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Save city-level data sa tarifama i gubicima
        cursor.execute('''
            INSERT INTO city_data (
                production, consumption, flow, transmission_loss,
                tariff_type, tariff_price, total_cost, period, is_weekend, is_holiday
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            summary["city_production"],
            summary["city_consumption"],
            summary["city_flow"],
            summary.get("transmission_loss", 0),
            summary.get("tariff", {}).get("type", "VT"),
            summary.get("tariff", {}).get("price", TARIFF_ZONES["blue"]["vt"]),
            summary.get("total_cost_per_hour", 0),
            summary.get("time_info", {}).get("period", "day"),
            1 if summary.get("time_info", {}).get("is_weekend") else 0,
            1 if summary.get("time_info", {}).get("is_holiday") else 0
        ))
        
        # Save object-level data sa prioritetom i troškovima
        for obj in objects:
            cursor.execute('''
                INSERT INTO object_data (
                    name, type, production, consumption, flow,
                    transmission_loss, tariff_type, tariff_price, cost, priority
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                obj["name"],
                obj["type"],
                obj["production"],
                obj["consumption"],
                obj["flow"],
                obj.get("transmission_loss", 0),
                obj.get("tariff_type", "VT"),
                obj.get("tariff_price", TARIFF_ZONES["blue"]["vt"]),
                obj.get("cost_per_hour", 0),
                obj.get("priority", 30)
            ))
        
        # Save street-level data
        for street in streets:
            cursor.execute('''
                INSERT INTO object_data (
                    name, type, production, consumption, flow,
                    transmission_loss, tariff_type, tariff_price, cost, priority
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                street["name"],
                "street",
                street["production"],
                street["consumption"],
                street["flow"],
                street.get("transmission_loss", 0),
                street.get("tariff_type", "VT"),
                street.get("tariff_price", TARIFF_ZONES["blue"]["vt"]),
                street.get("cost_per_hour", 0),
                street.get("priority", 15)
            ))
        
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Error saving data to database: {e}")

# Background thread for saving data every 5 minutes (300 seconds)
def background_save():
    import time as time_module
    while True:
        time_module.sleep(300)  # 5 minuta = 300 sekundi
        try:
            if RECORDING_ENABLED:
                data = get_map_data()
                save_energy_data(data["objects"], data["streets"], data["summary"])
                print(f"Data saved to database at {datetime.now().strftime('%H:%M:%S')}")
            else:
                print(f"Recording disabled - skipping save at {datetime.now().strftime('%H:%M:%S')}")
        except Exception as e:
            print(f"Error in background save: {e}")

# Start background thread
save_thread = threading.Thread(target=background_save, daemon=True)
save_thread.start()

# ============================================================================
# RECORDING CONTROL - Kontrola snimanja u bazu
# ============================================================================

@app.get("/api/recording/status")
def get_recording_status():
    """Dobij trenutni status snimanja"""
    return {
        "enabled": RECORDING_ENABLED,
        "message": "Snimanje je uključeno" if RECORDING_ENABLED else "Snimanje je isključeno"
    }

@app.post("/api/recording/toggle")
def toggle_recording(enabled: bool = Body(..., embed=True)):
    """Uključi/isključi snimanje u bazu"""
    global RECORDING_ENABLED
    RECORDING_ENABLED = enabled
    return {
        "enabled": RECORDING_ENABLED,
        "message": "Snimanje je uključeno" if RECORDING_ENABLED else "Snimanje je isključeno"
    }

@app.post("/api/recording/save-now")
def save_now():
    """Ručno snimi trenutne podatke u bazu"""
    try:
        data = get_map_data()
        save_energy_data(data["objects"], data["streets"], data["summary"])
        return {
            "success": True,
            "message": f"Podaci snimljeni u {datetime.now().strftime('%H:%M:%S')}"
        }
    except Exception as e:
        return {
            "success": False,
            "message": f"Greška: {str(e)}"
        }

@app.get("/api/historical-trends")
def get_historical_trends(period: str = "1h"):
    """
    Dohvati istorijske trendove za vizualizaciju.
    period: 1h, 6h, 24h, 7d, 30d
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Mapiranje perioda na SQL interval i grupisanje
        period_config = {
            "1h": {"interval": "1 hour", "group": "%Y-%m-%d %H:%M", "label": "1 sat"},
            "6h": {"interval": "6 hours", "group": "%Y-%m-%d %H:%M", "label": "6 sati"},
            "24h": {"interval": "24 hours", "group": "%Y-%m-%d %H:00", "label": "24 sata"},
            "7d": {"interval": "7 days", "group": "%Y-%m-%d %H:00", "label": "7 dana"},
            "30d": {"interval": "30 days", "group": "%Y-%m-%d", "label": "30 dana"},
        }
        
        config = period_config.get(period, period_config["1h"])
        
        # Dohvati agregirane podatke za grad
        cursor.execute(f'''
            SELECT 
                strftime('{config["group"]}', timestamp) as time,
                AVG(production) as production,
                AVG(consumption) as consumption,
                AVG(flow) as flow,
                AVG(transmission_loss) as loss,
                AVG(tariff_price) as price,
                COUNT(*) as samples
            FROM city_data
            WHERE timestamp > datetime('now', '-{config["interval"]}')
            GROUP BY time
            ORDER BY time
        ''')
        city_trends = [dict(row) for row in cursor.fetchall()]
        
        # Dohvati statistike po kategorijama (poslednji zapis za svaki objekat)
        cursor.execute(f'''
            SELECT 
                type,
                SUM(consumption) as total_consumption,
                COUNT(DISTINCT name) as object_count
            FROM object_data
            WHERE timestamp = (SELECT MAX(timestamp) FROM object_data)
            GROUP BY type
            ORDER BY total_consumption DESC
        ''')
        category_stats = [dict(row) for row in cursor.fetchall()]
        
        # Dohvati top 10 potrošača
        cursor.execute(f'''
            SELECT 
                name,
                type,
                AVG(consumption) as avg_consumption,
                MAX(consumption) as max_consumption,
                MIN(consumption) as min_consumption
            FROM object_data
            WHERE timestamp > datetime('now', '-{config["interval"]}')
            GROUP BY name
            ORDER BY avg_consumption DESC
            LIMIT 10
        ''')
        top_consumers = [dict(row) for row in cursor.fetchall()]
        
        # Dohvati statistiku gubitaka
        cursor.execute(f'''
            SELECT 
                AVG(transmission_loss) as avg_loss,
                AVG(transmission_loss * 100.0 / NULLIF(consumption, 0)) as avg_loss_percent,
                SUM(transmission_loss) as total_loss
            FROM city_data
            WHERE timestamp > datetime('now', '-{config["interval"]}')
        ''')
        loss_stats = dict(cursor.fetchone())
        
        # Dohvati potrošnju po tarifama
        cursor.execute(f'''
            SELECT 
                tariff_type,
                AVG(consumption) as avg_consumption,
                AVG(tariff_price) as avg_price,
                COUNT(*) as samples
            FROM city_data
            WHERE timestamp > datetime('now', '-{config["interval"]}')
            GROUP BY tariff_type
        ''')
        tariff_stats = [dict(row) for row in cursor.fetchall()]
        
        # Dohvati min/max/avg statistike
        cursor.execute(f'''
            SELECT 
                MIN(production) as min_production,
                MAX(production) as max_production,
                AVG(production) as avg_production,
                MIN(consumption) as min_consumption,
                MAX(consumption) as max_consumption,
                AVG(consumption) as avg_consumption,
                MIN(flow) as min_flow,
                MAX(flow) as max_flow,
                AVG(flow) as avg_flow,
                COUNT(*) as total_samples
            FROM city_data
            WHERE timestamp > datetime('now', '-{config["interval"]}')
        ''')
        overall_stats = dict(cursor.fetchone())
        
        conn.close()
        
        return {
            "period": period,
            "period_label": config["label"],
            "city_trends": city_trends,
            "category_stats": category_stats,
            "top_consumers": top_consumers,
            "loss_stats": loss_stats,
            "tariff_stats": tariff_stats,
            "overall_stats": overall_stats
        }
    except Exception as e:
        return {"error": str(e)}

@app.get("/api/energy-history")
def get_energy_history(limit: int = 100):
    """Get historical energy data"""
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Get city data
        cursor.execute('''
            SELECT timestamp, production, consumption, flow FROM city_data
            ORDER BY timestamp DESC LIMIT ?
        ''', (limit,))
        city_data = [dict(row) for row in cursor.fetchall()]
        
        # Get object data
        cursor.execute('''
            SELECT timestamp, name, type, production, consumption, flow FROM object_data
            ORDER BY timestamp DESC LIMIT ?
        ''', (limit * 10,))
        object_data = [dict(row) for row in cursor.fetchall()]
        
        conn.close()
        
        return {
            "city_data": city_data,
            "object_data": object_data
        }
    except Exception as e:
        return {"error": str(e)}

@app.get("/api/object-history/{object_name}")
def get_object_history(object_name: str, limit: int = 100):
    """Get historical data for a specific object"""
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT timestamp, name, type, production, consumption, flow FROM object_data
            WHERE name = ?
            ORDER BY timestamp DESC LIMIT ?
        ''', (object_name, limit))
        object_data = [dict(row) for row in cursor.fetchall()]
        
        conn.close()
        
        return {
            "object_name": object_name,
            "data": object_data
        }
    except Exception as e:
        return {"error": str(e)}

@app.get("/api/city-statistics")
def get_city_statistics(minutes: int = 60):
    """Get city-level statistics for the last N minutes"""
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT 
                COUNT(*) as samples,
                AVG(production) as avg_production,
                AVG(consumption) as avg_consumption,
                AVG(flow) as avg_flow,
                MAX(production) as max_production,
                MIN(production) as min_production,
                MAX(consumption) as max_consumption,
                MIN(consumption) as min_consumption
            FROM city_data
            WHERE timestamp > datetime('now', '-' || ? || ' minutes')
        ''', (minutes,))
        stats = dict(cursor.fetchone())
        
        conn.close()
        
        return stats
    except Exception as e:
        return {"error": str(e)}

@app.get("/api/object-analytics/{object_name}")
def get_object_analytics(object_name: str, hours: int = 24):
    """Get analytics for a specific object - average values and hourly data"""
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Get overall statistics
        cursor.execute('''
            SELECT 
                COUNT(*) as samples,
                AVG(production) as avg_production,
                AVG(consumption) as avg_consumption,
                AVG(flow) as avg_flow,
                MAX(production) as max_production,
                MIN(production) as min_production,
                MAX(consumption) as max_consumption,
                MIN(consumption) as min_consumption,
                MAX(flow) as max_flow,
                MIN(flow) as min_flow
            FROM object_data
            WHERE name = ? AND timestamp > datetime('now', '-' || ? || ' hours')
        ''', (object_name, hours))
        stats = dict(cursor.fetchone())
        
        # Get hourly aggregated data
        cursor.execute('''
            SELECT 
                strftime('%Y-%m-%d %H:00', timestamp) as hour,
                AVG(production) as avg_production,
                AVG(consumption) as avg_consumption,
                AVG(flow) as avg_flow
            FROM object_data
            WHERE name = ? AND timestamp > datetime('now', '-' || ? || ' hours')
            GROUP BY hour
            ORDER BY hour
        ''', (object_name, hours))
        hourly_data = [dict(row) for row in cursor.fetchall()]
        
        # Get time series data (all samples)
        cursor.execute('''
            SELECT timestamp, production, consumption, flow
            FROM object_data
            WHERE name = ? AND timestamp > datetime('now', '-' || ? || ' hours')
            ORDER BY timestamp
        ''', (object_name, hours))
        time_series = [dict(row) for row in cursor.fetchall()]
        
        conn.close()
        
        # Pronađi tip objekta i trenutnu potrošnju iz map-data
        map_data = get_map_data()
        obj_type = "other"
        current_consumption = stats.get("avg_consumption", 0) or 0
        street_length = None
        
        # Traži u objektima
        for obj in map_data.get("objects", []):
            if obj.get("name") == object_name:
                obj_type = obj.get("type", "other")
                current_consumption = obj.get("consumption", current_consumption)
                break
        
        # Traži u ulicama
        for street in map_data.get("streets", []):
            if street.get("name") == object_name:
                obj_type = "street"
                current_consumption = street.get("consumption", current_consumption)
                street_length = street.get("length")
                break
        
        # Izračunaj billing podatke
        billing = calculate_billing_details(current_consumption, obj_type, street_length=street_length)
        
        return {
            "object_name": object_name,
            "object_type": obj_type,
            "statistics": stats,
            "hourly_data": hourly_data,
            "time_series": time_series,
            "billing": billing
        }
    except Exception as e:
        return {"error": str(e)}

@app.get("/api/object-export/{object_name}")
def export_object_to_xlsx(object_name: str, hours: int = 24):
    """Export object analytics to XLSX file"""
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Get hourly data
        cursor.execute('''
            SELECT 
                strftime('%Y-%m-%d %H:00', timestamp) as hour,
                AVG(production) as avg_production,
                AVG(consumption) as avg_consumption,
                AVG(flow) as avg_flow
            FROM object_data
            WHERE name = ? AND timestamp > datetime('now', '-' || ? || ' hours')
            GROUP BY hour
            ORDER BY hour
        ''', (object_name, hours))
        hourly_data = cursor.fetchall()
        
        conn.close()
        
        # Create workbook
        wb = Workbook()
        ws = wb.active
        ws.title = "Analytics"
        
        # Add title
        ws['A1'] = f"Energy Analytics - {object_name}"
        ws['A1'].font = Font(bold=True, size=14)
        ws.merge_cells('A1:D1')
        
        # Add headers
        headers = ['Час', 'Просечна производња (MW)', 'Просечна потрошња (MW)', 'Просечан проток (MW)']
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=3, column=col)
            cell.value = header
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
            cell.alignment = Alignment(horizontal="center", vertical="center")
        
        # Add data
        for row_idx, row_data in enumerate(hourly_data, 4):
            ws.cell(row=row_idx, column=1).value = row_data['hour']
            ws.cell(row=row_idx, column=2).value = round(row_data['avg_production'] or 0, 2)
            ws.cell(row=row_idx, column=3).value = round(row_data['avg_consumption'] or 0, 2)
            ws.cell(row=row_idx, column=4).value = round(row_data['avg_flow'] or 0, 2)
        
        # Adjust column widths
        ws.column_dimensions['A'].width = 20
        ws.column_dimensions['B'].width = 25
        ws.column_dimensions['C'].width = 25
        ws.column_dimensions['D'].width = 25
        
        # Save to temporary file
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.xlsx')
        wb.save(temp_file.name)
        temp_file.close()
        
        return FileResponse(
            temp_file.name,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            filename=f"{object_name}_analytics.xlsx"
        )
    except Exception as e:
        return {"error": str(e)}

# ============================================================================
# BILLING ENDPOINT - Proračun računa za struju
# ============================================================================

@app.get("/api/billing-estimate")
def get_billing_estimate(hours: int = 720):
    """Proceni mesečni račun za struju za ceo grad Smederevo"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Dobij potrošnju po tarifi
        cursor.execute('''
            SELECT 
                tariff_type,
                SUM(consumption) as total_consumption_mw,
                AVG(tariff_price) as avg_price,
                SUM(total_cost) as total_cost
            FROM city_data
            WHERE timestamp > datetime('now', ?)
            GROUP BY tariff_type
        ''', (f'-{hours} hours',))
        
        tariff_data = cursor.fetchall()
        conn.close()
        
        # Učitaj podatke o ulicama da prebrojimo domaćinstva
        data_path = os.path.join(os.path.dirname(__file__), "data.json")
        with open(data_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # Prebroj ukupan broj domaćinstava
        total_households = 0
        for street in data.get("streets", []):
            length = street.get("length", 200)
            # Na svakih 15m jedna kuća, sa obe strane ulice
            households = int((length / 15) * 2)
            households = max(households, 2)
            total_households += households
        
        # Dodaj individualna domaćinstva iz objekata
        for obj in data.get("objects", []):
            if obj.get("type") == "house":
                total_households += 1
        
        # Izračunaj račun
        bill_items = []
        total_bill = 0
        total_consumption_kwh = 0
        
        for row in tariff_data:
            tariff_type = row[0]
            consumption_mw = row[1] or 0
            price = row[2] or 0
            cost = row[3] or 0
            
            # Konvertuj MW samples u kWh
            # Svaki sample je 5 sekundi, potrošnja je u MW
            # kWh = MW * sati = MW * (5/3600) * 1000
            consumption_kwh = consumption_mw * (5 / 3600) * 1000
            
            bill_items.append({
                "tariff": "Jeftina (NT) 23:00-07:00" if tariff_type == "NT" else "Skupa (VT) 07:00-23:00",
                "consumption_kwh": round(consumption_kwh, 2),
                "price_per_kwh": price,
                "cost": round(cost, 2)
            })
            
            total_bill += cost
            total_consumption_kwh += consumption_kwh
        
        # Odredi blok zonu na osnovu mesečne potrošnje
        if total_consumption_kwh <= BLOCK_GREEN_LIMIT:
            block_zone = "green"
            block_name = "Zelena zona (do 350 kWh) - najjeftinija"
        elif total_consumption_kwh <= BLOCK_BLUE_LIMIT:
            block_zone = "blue"
            block_name = "Plava zona (350-1200 kWh) - srednja"
        else:
            block_zone = "red"
            block_name = "Crvena zona (preko 1200 kWh) - najskuplja"
        
        # Primeni blok multiplikator
        block_multiplier = BLOCK_MULTIPLIERS[block_zone]
        adjusted_cost = total_bill * block_multiplier
        
        # ============================================================
        # NAKNADE - detaljno razdvojene
        # ============================================================
        
        # TV pretplata - 255 RSD po domaćinstvu
        tv_fee = 255 * total_households
        
        # Naknada za mrežu - 0.5 din/kWh za domaćinstva, 0.3 za industriju
        # Pretpostavljamo 70% industrija, 30% domaćinstva
        grid_fee = total_consumption_kwh * 0.4  # prosek
        
        # Naknada za obnovljive izvore - 0.3 din/kWh
        renewable_fee = total_consumption_kwh * 0.3
        
        # Akciza - 0.15 din/kWh
        akciza = total_consumption_kwh * 0.15
        
        total_fees = tv_fee + grid_fee + renewable_fee + akciza
        
        # Ukupno pre PDV-a
        total_before_pdv = adjusted_cost + total_fees
        
        # PDV (20%)
        pdv = total_before_pdv * 0.20
        
        grand_total = total_before_pdv + pdv
        
        return {
            "period_hours": hours,
            "period_days": round(hours / 24, 1),
            "consumption_breakdown": bill_items,
            "total_consumption_kwh": round(total_consumption_kwh, 2),
            "block_zone": block_name,
            "block_multiplier": block_multiplier,
            
            # Struja
            "electricity_cost_rsd": round(adjusted_cost, 2),
            
            # Naknade (detaljno)
            "total_households": total_households,
            "tv_fee_rsd": round(tv_fee, 2),
            "tv_fee_description": f"{total_households} domaćinstava x 255 RSD",
            "grid_fee_rsd": round(grid_fee, 2),
            "renewable_fee_rsd": round(renewable_fee, 2),
            "akciza_rsd": round(akciza, 2),
            "total_fees_rsd": round(total_fees, 2),
            
            # Ukupno
            "total_before_pdv_rsd": round(total_before_pdv, 2),
            "pdv_rsd": round(pdv, 2),
            "grand_total_rsd": round(grand_total, 2),
            "grand_total_eur": round(grand_total / EUR_TO_RSD, 2)
        }
    except Exception as e:
        return {"error": str(e)}

@app.get("/api/city-statistics")
def get_city_statistics(hours: int = 24):
    """Dobij statistiku grada"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Ukupna statistika
        cursor.execute('''
            SELECT 
                AVG(consumption) as avg_consumption,
                MAX(consumption) as max_consumption,
                MIN(consumption) as min_consumption,
                AVG(production) as avg_production,
                MAX(production) as max_production,
                AVG(flow) as avg_flow,
                SUM(total_cost) as total_cost,
                AVG(transmission_loss) as avg_loss,
                COUNT(*) as samples
            FROM city_data
            WHERE timestamp > datetime('now', ?)
        ''', (f'-{hours} hours',))
        
        stats = cursor.fetchone()
        
        # Podela po tarifama
        cursor.execute('''
            SELECT 
                tariff_type,
                AVG(consumption) as avg_consumption,
                SUM(total_cost) as total_cost,
                COUNT(*) as samples
            FROM city_data
            WHERE timestamp > datetime('now', ?)
            GROUP BY tariff_type
        ''', (f'-{hours} hours',))
        
        tariff_breakdown = cursor.fetchall()
        
        # Vikend vs radni dan
        cursor.execute('''
            SELECT 
                is_weekend,
                AVG(consumption) as avg_consumption,
                SUM(total_cost) as total_cost
            FROM city_data
            WHERE timestamp > datetime('now', ?)
            GROUP BY is_weekend
        ''', (f'-{hours} hours',))
        
        weekend_breakdown = cursor.fetchall()
        
        # Po periodu dana
        cursor.execute('''
            SELECT 
                period,
                AVG(consumption) as avg_consumption,
                AVG(production) as avg_production,
                COUNT(*) as samples
            FROM city_data
            WHERE timestamp > datetime('now', ?)
            GROUP BY period
        ''', (f'-{hours} hours',))
        
        period_breakdown = cursor.fetchall()
        
        conn.close()
        
        return {
            "hours": hours,
            "statistics": {
                "avg_consumption_mw": round(stats[0] or 0, 2),
                "max_consumption_mw": round(stats[1] or 0, 2),
                "min_consumption_mw": round(stats[2] or 0, 2),
                "avg_production_mw": round(stats[3] or 0, 2),
                "max_production_mw": round(stats[4] or 0, 2),
                "avg_flow_mw": round(stats[5] or 0, 2),
                "total_cost_rsd": round(stats[6] or 0, 2),
                "avg_transmission_loss_mw": round(stats[7] or 0, 4),
                "samples": stats[8] or 0
            },
            "tariff_breakdown": [{
                "tariff": "Jeftina (NT)" if row[0] == "NT" else "Skupa (VT)",
                "avg_consumption_mw": round(row[1] or 0, 2),
                "total_cost_rsd": round(row[2] or 0, 2),
                "samples": row[3]
            } for row in tariff_breakdown],
            "weekend_breakdown": [{
                "type": "Vikend" if row[0] else "Radni dan",
                "avg_consumption_mw": round(row[1] or 0, 2),
                "total_cost_rsd": round(row[2] or 0, 2)
            } for row in weekend_breakdown],
            "period_breakdown": [{
                "period": row[0],
                "period_name": {
                    "night": "Noć (00-06)",
                    "morning": "Jutro (06-09)",
                    "day": "Dan (09-17)",
                    "evening_peak": "Večernji pik (17-22)",
                    "late_evening": "Kasno veče (22-00)"
                }.get(row[0], row[0]),
                "avg_consumption_mw": round(row[1] or 0, 2),
                "avg_production_mw": round(row[2] or 0, 2),
                "samples": row[3]
            } for row in period_breakdown]
        }
    except Exception as e:
        return {"error": str(e)}


# ============================================================================
# ML PREDVIĐANJE - API ENDPOINTS
# ============================================================================

@app.get("/api/ml/features-info")
def get_ml_features_info():
    """
    Vraća informacije o svim feature-ima koji se koriste za ML treniranje.
    """
    return {
        "success": True,
        "features": {
            "time_features": {
                "description": "Osnovni vremenski feature-i",
                "count": 8,
                "features": [
                    {"name": "hour", "description": "Sat u danu (0-23)"},
                    {"name": "day_of_week", "description": "Dan u nedelji (0=ponedeljak, 6=nedelja)"},
                    {"name": "day_of_month", "description": "Dan u mesecu (1-31)"},
                    {"name": "month", "description": "Mesec (1-12)"},
                    {"name": "is_weekend", "description": "Da li je vikend"},
                    {"name": "is_night", "description": "Da li je noć (22h-6h)"},
                    {"name": "is_morning_peak", "description": "Da li je jutarnji pik (6h-9h)"},
                    {"name": "is_evening_peak", "description": "Da li je večernji pik (17h-22h)"},
                ]
            },
            "cyclic_features": {
                "description": "Ciklični feature-i (sin/cos encoding)",
                "count": 8,
                "features": [
                    {"name": "hour_sin/cos", "description": "Ciklični sat"},
                    {"name": "day_sin/cos", "description": "Ciklični dan"},
                    {"name": "month_sin/cos", "description": "Ciklični mesec"},
                    {"name": "day_of_year_sin/cos", "description": "Ciklični dan godine"},
                ]
            },
            "holiday_features": {
                "description": "Praznici i kalendar",
                "count": 3,
                "features": [
                    {"name": "is_holiday", "description": "Da li je praznik"},
                    {"name": "holiday_type", "description": "Tip praznika (0=nije, 1=državni, 2=verski, 3=produženi vikend)"},
                    {"name": "is_school_break", "description": "Da li je školski raspust"},
                ]
            },
            "tariff_features": {
                "description": "Tarifni periodi",
                "count": 2,
                "features": [
                    {"name": "tariff_code", "description": "Tarifni kod (0=NT, 1=VT)"},
                    {"name": "is_winter_season", "description": "Da li je zimska sezona (nov-mart)"},
                ]
            },
            "industrial_features": {
                "description": "Industrijski faktori",
                "count": 3,
                "features": [
                    {"name": "industrial_activity", "description": "Nivo industrijske aktivnosti (0-1)"},
                    {"name": "is_working_hours", "description": "Da li su radni sati"},
                    {"name": "is_industrial_peak", "description": "Da li je industrijski pik (9h-12h radnim danima)"},
                ]
            },
            "sunlight_features": {
                "description": "Sunčevo svetlo",
                "count": 3,
                "features": [
                    {"name": "day_length_hours", "description": "Dužina dana u satima"},
                    {"name": "is_daylight", "description": "Da li je dnevno svetlo"},
                    {"name": "sun_position", "description": "Pozicija sunca (0-1, gde 0.5 je podne)"},
                ]
            },
            "weather_features": {
                "description": "Meteorološki podaci (Open-Meteo API)",
                "count": 12,
                "features": [
                    {"name": "temperature", "description": "Temperatura (°C)"},
                    {"name": "humidity", "description": "Relativna vlažnost (%)"},
                    {"name": "wind_speed", "description": "Brzina vetra (m/s)"},
                    {"name": "cloud_cover", "description": "Oblačnost (%)"},
                    {"name": "pressure", "description": "Atmosferski pritisak (hPa)"},
                    {"name": "precipitation", "description": "Padavine (mm)"},
                    {"name": "heating_degree", "description": "Stepen dana za grejanje"},
                    {"name": "cooling_degree", "description": "Stepen dana za hlađenje"},
                    {"name": "is_cold", "description": "Da li je hladno (<5°C)"},
                    {"name": "is_hot", "description": "Da li je vruće (>28°C)"},
                    {"name": "is_rainy", "description": "Da li ima padavina"},
                    {"name": "is_cloudy", "description": "Da li je oblačno (>70%)"},
                ]
            },
            "lag_features": {
                "description": "Istorijski podaci o potrošnji (lag features)",
                "count": 11,
                "features": [
                    {"name": "lag_1h", "description": "Potrošnja pre 1 sat"},
                    {"name": "lag_2h", "description": "Potrošnja pre 2 sata"},
                    {"name": "lag_3h", "description": "Potrošnja pre 3 sata"},
                    {"name": "lag_6h", "description": "Potrošnja pre 6 sati"},
                    {"name": "lag_12h", "description": "Potrošnja pre 12 sati"},
                    {"name": "lag_24h", "description": "Potrošnja pre 24 sata (isti sat prethodnog dana)"},
                    {"name": "lag_168h", "description": "Potrošnja pre 168 sati (isti sat prošle nedelje)"},
                    {"name": "rolling_avg_6h", "description": "Pokretni prosek poslednjih 6 sati"},
                    {"name": "rolling_avg_24h", "description": "Pokretni prosek poslednjih 24 sata"},
                    {"name": "rolling_std_24h", "description": "Standardna devijacija poslednjih 24 sata"},
                    {"name": "trend_6h", "description": "Trend poslednjih 6 sati"},
                ]
            }
        },
        "total_features": 50,
        "algorithms_supported": ["random_forest", "gradient_boosting", "ridge", "linear"],
        "serbian_holidays": [
            "Nova godina (1-2. januar)",
            "Božić (7. januar)",
            "Dan državnosti (15-16. februar)",
            "Praznik rada (1-2. maj)",
            "Dan primirja (11. novembar)",
            "Vaskrs (pokretni praznik)"
        ],
        "tariff_info": {
            "VT": {"description": "Viša tarifa", "price_rsd_kwh": 9.613},
            "NT": {"description": "Niža tarifa", "price_rsd_kwh": 3.041}
        }
    }


@app.get("/api/ml/trainable-objects")
def get_trainable_objects():
    """
    Dohvati listu svih objekata i ulica koji imaju dovoljno podataka za treniranje.
    Uključuje i podatke o gradu.
    """
    try:
        objects = ml_prediction.get_all_trainable_objects()
        city_data = ml_prediction.get_city_data_count()
        
        return {
            "success": True,
            "city": city_data,
            "objects": objects,
            "total_objects": len(objects)
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.post("/api/ml/train")
def train_ml_model(
    object_name: Optional[str] = Body(None, description="Ime objekta ili None za grad"),
    hours: int = Body(168, description="Broj sati podataka za treniranje"),
    algorithm: str = Body("random_forest", description="Algoritam: random_forest, gradient_boosting, linear, ridge"),
    include_weather: bool = Body(True, description="Uključi vremenske podatke"),
    include_lag: bool = Body(True, description="Uključi lag feature-e (istorijski podaci)")
):
    """
    Treniraj ML model za predviđanje potrošnje i proizvodnje.
    
    - object_name: Ime objekta/ulice ili None za ceo grad
    - hours: Broj sati istorijskih podataka za treniranje (default 168 = 7 dana)
    - algorithm: Algoritam za treniranje
    - include_weather: Uključi vremenske podatke (temperatura, vlažnost, itd.)
    - include_lag: Uključi lag feature-e (istorijski podaci o potrošnji)
    """
    try:
        result = ml_prediction.train_model(
            hours=hours, 
            object_name=object_name, 
            algorithm=algorithm,
            include_weather=include_weather,
            include_lag=include_lag
        )
        return result
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.get("/api/ml/predict/{object_name}")
def predict_for_object(object_name: str, hours_ahead: int = 24):
    """
    Predvidi potrošnju i proizvodnju za specifični objekat.
    """
    try:
        result = ml_prediction.predict_energy(object_name=object_name, hours_ahead=hours_ahead)
        return result
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.get("/api/ml/predict-city")
def predict_for_city(hours_ahead: int = 24):
    """
    Predvidi potrošnju i proizvodnju za ceo grad Smederevo.
    """
    try:
        result = ml_prediction.predict_energy(object_name=None, hours_ahead=hours_ahead)
        return result
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.delete("/api/ml/model/{object_name}")
def delete_ml_model(object_name: str):
    """
    Obriši sačuvani model za objekat.
    """
    try:
        result = ml_prediction.delete_model(object_name=object_name if object_name != "city" else None)
        return result
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.get("/api/ml/train-all")
def train_all_models(hours: int = 168, algorithm: str = "random_forest"):
    """
    Treniraj modele za sve objekte koji imaju dovoljno podataka.
    """
    try:
        results = []
        
        # Treniraj za grad
        city_result = ml_prediction.train_model(hours=hours, object_name=None, algorithm=algorithm)
        results.append({
            "name": "Grad Smederevo",
            "type": "city",
            "result": city_result
        })
        
        # Treniraj za sve objekte
        objects = ml_prediction.get_all_trainable_objects()
        for obj in objects[:50]:  # Limit na 50 objekata
            obj_result = ml_prediction.train_model(hours=hours, object_name=obj['name'], algorithm=algorithm)
            results.append({
                "name": obj['name'],
                "type": obj['type'],
                "result": obj_result
            })
        
        successful = sum(1 for r in results if r['result'].get('success', False))
        
        return {
            "success": True,
            "total_trained": len(results),
            "successful": successful,
            "failed": len(results) - successful,
            "results": results
        }
    except Exception as e:
        return {"success": False, "error": str(e)}
