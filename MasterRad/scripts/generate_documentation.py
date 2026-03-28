#!/usr/bin/env python3
"""
Skripta za generisanje Word dokumentacije master rada.
"""

from docx import Document
from docx.shared import Inches, Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from datetime import datetime
import os

def set_cell_shading(cell, color):
    """Postavi boju pozadine ćelije"""
    shading = OxmlElement('w:shd')
    shading.set(qn('w:fill'), color)
    cell._tc.get_or_add_tcPr().append(shading)

def add_heading_with_number(doc, text, level=1):
    """Dodaj naslov sa numeracijom"""
    heading = doc.add_heading(text, level=level)
    return heading

def create_documentation():
    """Kreiraj Word dokumentaciju"""
    
    doc = Document()
    
    # Stilovi
    style = doc.styles['Normal']
    style.font.name = 'Times New Roman'
    style.font.size = Pt(12)
    style.paragraph_format.line_spacing = 1.5
    
    # ============================================================
    # NASLOVNA STRANA
    # ============================================================
    
    # Univerzitet
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("УНИВЕРЗИТЕТ У БЕОГРАДУ")
    run.bold = True
    run.font.size = Pt(14)
    
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("ФАКУЛТЕТ ОРГАНИЗАЦИОНИХ НАУКА")
    run.bold = True
    run.font.size = Pt(14)
    
    # Razmak
    for _ in range(6):
        doc.add_paragraph()
    
    # Naslov rada
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("МАСТЕР РАД")
    run.bold = True
    run.font.size = Pt(18)
    
    doc.add_paragraph()
    
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("Real-time Platforma za Monitoring i Upravljanje\nSmart Grid Mrežom korišćenjem\nCloud Tehnologija i AI Algoritama")
    run.bold = True
    run.font.size = Pt(16)
    
    # Razmak
    for _ in range(8):
        doc.add_paragraph()
    
    # Mentor i student
    p = doc.add_paragraph()
    p.add_run("Mentor: ").bold = True
    p.add_run("Prof. dr _______________")
    
    p = doc.add_paragraph()
    p.add_run("Student: ").bold = True
    p.add_run("Nikola Miljković")
    
    p = doc.add_paragraph()
    p.add_run("Broj indeksa: ").bold = True
    p.add_run("_______________")
    
    # Razmak
    for _ in range(4):
        doc.add_paragraph()
    
    # Datum
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run(f"Beograd, {datetime.now().strftime('%Y')}. godina")
    
    # Nova strana
    doc.add_page_break()
    
    # ============================================================
    # SADRŽAJ
    # ============================================================
    
    doc.add_heading("SADRŽAJ", 0)
    
    sadrzaj = [
        ("1. UVOD", 3),
        ("2. OPIS PROBLEMA", 4),
        ("3. CILJ RADA", 5),
        ("4. ARHITEKTURA SISTEMA", 6),
        ("   4.1 Backend (FastAPI)", 6),
        ("   4.2 Frontend (React)", 7),
        ("   4.3 Baza podataka (SQLite)", 8),
        ("   4.4 Machine Learning modul", 8),
        ("5. GLAVNE FUNKCIONALNOSTI", 9),
        ("   5.1 Real-time monitoring mreže", 9),
        ("   5.2 AI-Powered Analytics", 10),
        ("   5.3 Upravljanje mrežom", 11),
        ("   5.4 Istorijski trendovi i vizualizacija", 12),
        ("6. TEHNIČKA IMPLEMENTACIJA", 13),
        ("   6.1 Simulacija elektroenergetske mreže", 13),
        ("   6.2 Modeliranje potrošnje", 14),
        ("   6.3 ML predviđanje", 15),
        ("7. KORISNIČKO UPUTSTVO", 16),
        ("8. ZAKLJUČAK", 17),
        ("9. LITERATURA", 18),
    ]
    
    for item, page in sadrzaj:
        p = doc.add_paragraph()
        p.add_run(item)
        tab = "\t" * (6 - len(item) // 8)
        p.add_run(f"{tab}{page}")
    
    doc.add_page_break()
    
    # ============================================================
    # 1. UVOD
    # ============================================================
    
    doc.add_heading("1. UVOD", 1)
    
    doc.add_paragraph(
        "Savremene elektroenergetske mreže suočavaju se sa brojnim izazovima usled rastuće "
        "potrošnje električne energije, integracije obnovljivih izvora i potrebe za većom "
        "pouzdanošću snabdevanja. Tradicionalni sistemi za nadzor mreže često rade sa "
        "značajnim kašnjenjem i ne pružaju dubinsku analizu podataka u realnom vremenu, "
        "što otežava pravovremeno donošenje odluka i reakciju na potencijalne probleme."
    )
    
    doc.add_paragraph(
        "Smart Grid (pametna mreža) predstavlja evoluciju tradicionalne elektroenergetske "
        "mreže koja integriše napredne senzore, dvosmerne komunikacije i sofisticirane "
        "algoritme za upravljanje. Ovakvi sistemi omogućavaju efikasniju distribuciju "
        "energije, brže otkrivanje i reakciju na kvarove, kao i optimizaciju potrošnje "
        "na nivou celokupne mreže."
    )
    
    doc.add_paragraph(
        "Ovaj master rad predstavlja razvoj sveobuhvatne cloud-bazirane platforme koja "
        "omogućava real-time praćenje, analizu i upravljanje simuliranom pametnom "
        "elektroenergetskom mrežom grada Smedereva, korišćenjem naprednih AI algoritama "
        "za predikciju potrošnje i optimizaciju distribucije energije."
    )
    
    doc.add_page_break()
    
    # ============================================================
    # 2. OPIS PROBLEMA
    # ============================================================
    
    doc.add_heading("2. OPIS PROBLEMA", 1)
    
    doc.add_paragraph(
        "Današnje elektroenergetske mreže suočavaju se sa sve većim izazovima:"
    )
    
    # Lista problema
    problems = [
        ("Porast potrošnje", "Kontinuirani rast potrošnje električne energije zbog urbanizacije, "
         "elektrifikacije transporta i povećane upotrebe elektronskih uređaja."),
        ("Integracija obnovljivih izvora", "Solarne i vetro elektrane imaju varijabilnu proizvodnju "
         "koja zavisi od vremenskih uslova, što otežava balansiranje mreže."),
        ("Potreba za pouzdanošću", "Kritična infrastruktura zahteva neprekidno snabdevanje električnom "
         "energijom, a svaki prekid može imati značajne ekonomske posledice."),
        ("Zastareli sistemi", "Tradicionalni SCADA sistemi često ne pružaju dubinsku analizu podataka "
         "u realnom vremenu i nemaju mogućnost prediktivne analize."),
        ("Gubici u prenosu", "Prosečni gubici u elektrodistributivnoj mreži Srbije iznose 8-12%, "
         "što predstavlja značajan ekonomski gubitak."),
    ]
    
    for title, desc in problems:
        p = doc.add_paragraph(style='List Bullet')
        p.add_run(f"{title}: ").bold = True
        p.add_run(desc)
    
    doc.add_paragraph()
    doc.add_paragraph(
        "Grad Smederevo je izabran kao studija slučaja zbog svoje specifične strukture potrošnje. "
        "Železara Smederevo (HBIS Serbia) je jedan od najvećih industrijskih potrošača u Srbiji, "
        "sa prosečnom potrošnjom od 10-35 MW, što čini oko 45% ukupne potrošnje grada. "
        "Ovakva koncentracija potrošnje predstavlja poseban izazov za upravljanje mrežom."
    )
    
    doc.add_page_break()
    
    # ============================================================
    # 3. CILJ RADA
    # ============================================================
    
    doc.add_heading("3. CILJ RADA", 1)
    
    doc.add_paragraph(
        "Primarni cilj ovog master rada je razvoj sveobuhvatne cloud-bazirane platforme "
        "koja omogućava:"
    )
    
    goals = [
        "Real-time praćenje stanja cele elektroenergetske mreže",
        "Vizualizaciju proizvodnje, potrošnje i protoka energije",
        "Detekciju kvarova i anomalija u roku od nekoliko sekundi",
        "Geografski prikaz mreže sa statusom svakog kritičnog čvora",
        "AI-powered predikciju potrošnje korišćenjem Machine Learning algoritama",
        "Automatsko balansiranje opterećenja mreže",
        "Istorijsku analizu trendova i generisanje izveštaja",
        "Interaktivno upravljanje pojedinačnim objektima u mreži",
    ]
    
    for goal in goals:
        doc.add_paragraph(goal, style='List Bullet')
    
    doc.add_paragraph()
    doc.add_paragraph(
        "Sekundarni cilj je demonstracija praktične primene modernih web tehnologija "
        "(React, FastAPI) i Machine Learning algoritama (Random Forest, Gradient Boosting) "
        "u domenu energetike, što može poslužiti kao osnova za razvoj produkcijskih sistema."
    )
    
    doc.add_page_break()
    
    # ============================================================
    # 4. ARHITEKTURA SISTEMA
    # ============================================================
    
    doc.add_heading("4. ARHITEKTURA SISTEMA", 1)
    
    doc.add_paragraph(
        "Sistem je realizovan kao moderna web aplikacija sa jasno razdvojenom arhitekturom "
        "na tri glavne komponente: backend (server), frontend (klijentska aplikacija) i "
        "bazu podataka. Ovakva arhitektura omogućava nezavisni razvoj i skaliranje "
        "pojedinačnih komponenti."
    )
    
    # Dijagram arhitekture (tekstualni prikaz)
    doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("┌─────────────────────────────────────────────────────────┐\n")
    run.font.name = 'Courier New'
    run.font.size = Pt(9)
    run = p.add_run("│                    KORISNIK (Browser)                   │\n")
    run.font.name = 'Courier New'
    run.font.size = Pt(9)
    run = p.add_run("└────────────────────────┬────────────────────────────────┘\n")
    run.font.name = 'Courier New'
    run.font.size = Pt(9)
    run = p.add_run("                         │ HTTP/WebSocket                   \n")
    run.font.name = 'Courier New'
    run.font.size = Pt(9)
    run = p.add_run("┌────────────────────────▼────────────────────────────────┐\n")
    run.font.name = 'Courier New'
    run.font.size = Pt(9)
    run = p.add_run("│              FRONTEND (React + TypeScript)              │\n")
    run.font.name = 'Courier New'
    run.font.size = Pt(9)
    run = p.add_run("│  Dashboard │ MapView │ MLPrediction │ HistoricalTrends  │\n")
    run.font.name = 'Courier New'
    run.font.size = Pt(9)
    run = p.add_run("└────────────────────────┬────────────────────────────────┘\n")
    run.font.name = 'Courier New'
    run.font.size = Pt(9)
    run = p.add_run("                         │ REST API                         \n")
    run.font.name = 'Courier New'
    run.font.size = Pt(9)
    run = p.add_run("┌────────────────────────▼────────────────────────────────┐\n")
    run.font.name = 'Courier New'
    run.font.size = Pt(9)
    run = p.add_run("│               BACKEND (FastAPI + Python)                │\n")
    run.font.name = 'Courier New'
    run.font.size = Pt(9)
    run = p.add_run("│  Simulacija │ ML Modul │ API Endpoints │ Data Processing│\n")
    run.font.name = 'Courier New'
    run.font.size = Pt(9)
    run = p.add_run("└────────────────────────┬────────────────────────────────┘\n")
    run.font.name = 'Courier New'
    run.font.size = Pt(9)
    run = p.add_run("                         │ SQL                              \n")
    run.font.name = 'Courier New'
    run.font.size = Pt(9)
    run = p.add_run("┌────────────────────────▼────────────────────────────────┐\n")
    run.font.name = 'Courier New'
    run.font.size = Pt(9)
    run = p.add_run("│                 BAZA PODATAKA (SQLite)                  │\n")
    run.font.name = 'Courier New'
    run.font.size = Pt(9)
    run = p.add_run("│            city_data │ object_data │ models             │\n")
    run.font.name = 'Courier New'
    run.font.size = Pt(9)
    run = p.add_run("└─────────────────────────────────────────────────────────┘\n")
    run.font.name = 'Courier New'
    run.font.size = Pt(9)
    
    # 4.1 Backend
    doc.add_heading("4.1 Backend (FastAPI)", 2)
    
    doc.add_paragraph(
        "Backend aplikacija je razvijena korišćenjem FastAPI framework-a, koji pruža "
        "visoke performanse i automatsku generaciju OpenAPI dokumentacije. Glavne komponente "
        "backend-a su:"
    )
    
    backend_components = [
        ("main.py", "Glavni modul sa API endpoint-ima, simulacijom mreže i poslovnom logikom. "
         "Sadrži preko 2000 linija koda sa detaljnim modeliranjem elektroenergetske mreže Smedereva."),
        ("ml_prediction.py", "Machine Learning modul sa implementacijom Random Forest, "
         "Gradient Boosting, Linear i Ridge Regression algoritama za predikciju potrošnje."),
        ("data.json", "Konfiguracija mreže sa definicijama svih objekata (elektrane, fabrike, "
         "bolnice, škole, ulice) i njihovim geografskim koordinatama."),
    ]
    
    for component, desc in backend_components:
        p = doc.add_paragraph(style='List Bullet')
        p.add_run(f"{component}: ").bold = True
        p.add_run(desc)
    
    # 4.2 Frontend
    doc.add_heading("4.2 Frontend (React)", 2)
    
    doc.add_paragraph(
        "Frontend aplikacija je razvijena korišćenjem React biblioteke sa TypeScript-om "
        "za tipsku sigurnost. Koristi se Recharts biblioteka za vizualizaciju podataka i "
        "React-Leaflet za interaktivne mape. Glavne komponente su:"
    )
    
    frontend_components = [
        ("Dashboard.tsx", "Glavna kontrolna tabla sa prikazom ukupne proizvodnje, potrošnje, "
         "protoka i gubitaka u realnom vremenu."),
        ("MapView.tsx", "Interaktivna mapa grada sa prikazom svih objekata mreže. Koristi "
         "OpenStreetMap i Leaflet za vizualizaciju."),
        ("MLPrediction.tsx", "Komponenta za prikaz ML predikcija potrošnje sa grafičkim prikazom."),
        ("HistoricalTrends.tsx", "Komponenta za vizualizaciju istorijskih podataka sa različitim "
         "vremenskim periodima (1h, 6h, 24h, 7d, 30d)."),
        ("PowerGridDiagram.tsx", "Dijagram toka energije od proizvodnje do potrošnje sa "
         "prikazom gubitaka i troškova."),
    ]
    
    for component, desc in frontend_components:
        p = doc.add_paragraph(style='List Bullet')
        p.add_run(f"{component}: ").bold = True
        p.add_run(desc)
    
    # 4.3 Baza podataka
    doc.add_heading("4.3 Baza podataka (SQLite)", 2)
    
    doc.add_paragraph(
        "Za skladištenje podataka koristi se SQLite baza podataka koja je ugrađena u "
        "Python. Baza sadrži dve glavne tabele:"
    )
    
    p = doc.add_paragraph(style='List Bullet')
    p.add_run("city_data: ").bold = True
    p.add_run("Agregisani podaci na nivou grada (proizvodnja, potrošnja, protok, gubici, "
              "tarifni period, ukupni troškovi) sa vremenskim žigom.")
    
    p = doc.add_paragraph(style='List Bullet')
    p.add_run("object_data: ").bold = True
    p.add_run("Podaci po pojedinačnim objektima (ime, tip, proizvodnja, potrošnja, protok, "
              "prioritet, troškovi) sa vremenskim žigom.")
    
    # 4.4 ML modul
    doc.add_heading("4.4 Machine Learning modul", 2)
    
    doc.add_paragraph(
        "ML modul koristi scikit-learn biblioteku za implementaciju algoritama za predikciju "
        "potrošnje. Karakteristike modula:"
    )
    
    ml_features = [
        "Koristi više algoritama: Random Forest, Gradient Boosting, Linear Regression, Ridge Regression",
        "Feature engineering sa meteorološkim podacima (temperatura, vlažnost, vetar)",
        "Kalendarski faktori (dan u nedelji, sat, praznici, slava period)",
        "Lag features za hvatanje vremenskih obrazaca",
        "Automatski izbor najboljeg modela na osnovu R² score-a",
        "Čuvanje treniranih modela za kasniju upotrebu",
    ]
    
    for feature in ml_features:
        doc.add_paragraph(feature, style='List Bullet')
    
    doc.add_page_break()
    
    # ============================================================
    # 5. GLAVNE FUNKCIONALNOSTI
    # ============================================================
    
    doc.add_heading("5. GLAVNE FUNKCIONALNOSTI", 1)
    
    # 5.1 Real-time monitoring
    doc.add_heading("5.1 Real-time monitoring mreže", 2)
    
    doc.add_paragraph(
        "Sistem pruža kontinuirano praćenje stanja elektroenergetske mreže sa osvežavanjem "
        "podataka svakih 5 sekundi. Glavne karakteristike:"
    )
    
    monitoring_features = [
        ("Prikaz proizvodnje", "Ukupna proizvodnja svih elektrana u MW sa procentom kapaciteta"),
        ("Prikaz potrošnje", "Ukupna potrošnja svih objekata agregirano po kategorijama"),
        ("Protok energije", "Razlika između proizvodnje i potrošnje (viškovi ili deficiti)"),
        ("Gubici u prenosu", "Realistični gubici od 3-5% simulirani za lokalni prenos"),
        ("Tarifni periodi", "Automatska detekcija VT (dnevna) i NT (noćna) tarife"),
        ("Geografska vizualizacija", "Interaktivna mapa sa svim objektima i njihovim statusom"),
    ]
    
    for title, desc in monitoring_features:
        p = doc.add_paragraph(style='List Bullet')
        p.add_run(f"{title}: ").bold = True
        p.add_run(desc)
    
    # 5.2 AI Analytics
    doc.add_heading("5.2 AI-Powered Analytics", 2)
    
    doc.add_paragraph(
        "Sistem koristi Machine Learning algoritme za naprednu analitiku:"
    )
    
    ai_features = [
        ("Predikcija potrošnje", "Kratkoročno predviđanje potrošnje za narednih 1-24 sata. "
         "Model uzima u obzir vremenske uslove, dan u nedelji, sat i istorijske podatke."),
        ("Automatski izbor modela", "Sistem automatski bira najbolji algoritam (Random Forest, "
         "Gradient Boosting) na osnovu performansi na test podacima."),
        ("Feature importance", "Analiza koje karakteristike najviše utiču na potrošnju "
         "(temperatura, sat, dan u nedelji)."),
    ]
    
    for title, desc in ai_features:
        p = doc.add_paragraph(style='List Bullet')
        p.add_run(f"{title}: ").bold = True
        p.add_run(desc)
    
    # 5.3 Upravljanje mrežom
    doc.add_heading("5.3 Upravljanje mrežom", 2)
    
    doc.add_paragraph(
        "Sistem omogućava aktivno upravljanje mrežom kroz sledeće mogućnosti:"
    )
    
    management_features = [
        ("Ručno postavljanje potrošnje", "Operator može postaviti specifičnu potrošnju za "
         "bilo koji objekat u mreži."),
        ("Isključivanje objekata", "Mogućnost isključivanja pojedinačnih potrošača iz mreže."),
        ("Automatsko balansiranje", "Sistem automatski skalira potrošnju da održi ravnotežu "
         "sa proizvodnjom (95-98% iskorišćenosti)."),
        ("Alarming sistem", "Automatska detekcija isključenih objekata i preopterećenja."),
        ("Kontrola snimanja", "Mogućnost uključivanja/isključivanja snimanja podataka u bazu."),
    ]
    
    for title, desc in management_features:
        p = doc.add_paragraph(style='List Bullet')
        p.add_run(f"{title}: ").bold = True
        p.add_run(desc)
    
    # 5.4 Istorijski trendovi
    doc.add_heading("5.4 Istorijski trendovi i vizualizacija", 2)
    
    doc.add_paragraph(
        "Sistem čuva sve podatke u bazi i omogućava njihovu analizu:"
    )
    
    history_features = [
        ("Vremenski trendovi", "Grafikoni proizvodnje, potrošnje i protoka za različite periode"),
        ("Statistika po kategorijama", "Pie i bar grafikoni distribucije potrošnje po tipovima objekata"),
        ("Top potrošači", "Lista 10 najvećih potrošača sa min/max/avg vrednostima"),
        ("Analiza gubitaka", "Prosečni gubici u prenosu izraženi u MW i procentualno"),
        ("Tarifna statistika", "Poređenje potrošnje u dnevnoj vs noćnoj tarifi"),
        ("Export podataka", "Mogućnost izvoza podataka u Excel format"),
    ]
    
    for title, desc in history_features:
        p = doc.add_paragraph(style='List Bullet')
        p.add_run(f"{title}: ").bold = True
        p.add_run(desc)
    
    doc.add_page_break()
    
    # ============================================================
    # 6. TEHNIČKA IMPLEMENTACIJA
    # ============================================================
    
    doc.add_heading("6. TEHNIČKA IMPLEMENTACIJA", 1)
    
    # 6.1 Simulacija
    doc.add_heading("6.1 Simulacija elektroenergetske mreže", 2)
    
    doc.add_paragraph(
        "Sistem simulira elektroenergetsku mrežu grada Smedereva sa realističnim parametrima. "
        "Mreža se sastoji od sledećih komponenti:"
    )
    
    # Tabela elektrana
    doc.add_paragraph()
    p = doc.add_paragraph()
    p.add_run("Elektrane (proizvodnja):").bold = True
    
    table = doc.add_table(rows=5, cols=4)
    table.style = 'Table Grid'
    
    # Header
    header = table.rows[0].cells
    header[0].text = "Naziv"
    header[1].text = "Tip"
    header[2].text = "Kapacitet"
    header[3].text = "Udeo za Smederevo"
    for cell in header:
        set_cell_shading(cell, "4472C4")
        cell.paragraphs[0].runs[0].bold = True
    
    powerplants = [
        ("TE Kostolac A+B", "Termalna", "1180 MW", "~2%"),
        ("HE Đerdap I", "Hidro", "1058 MW", "~1.5%"),
        ("HE Đerdap II", "Hidro", "270 MW", "~1.5%"),
        ("EPS mreža", "Mešovito", "var.", "~95%"),
    ]
    
    for i, (name, tip, cap, udeo) in enumerate(powerplants, 1):
        row = table.rows[i].cells
        row[0].text = name
        row[1].text = tip
        row[2].text = cap
        row[3].text = udeo
    
    doc.add_paragraph()
    
    # Tabela kategorija potrošnje
    p = doc.add_paragraph()
    p.add_run("Raspodela potrošnje po kategorijama:").bold = True
    
    table = doc.add_table(rows=10, cols=3)
    table.style = 'Table Grid'
    
    header = table.rows[0].cells
    header[0].text = "Kategorija"
    header[1].text = "Procenat"
    header[2].text = "Opis"
    for cell in header:
        set_cell_shading(cell, "4472C4")
        cell.paragraphs[0].runs[0].bold = True
    
    categories = [
        ("Industrija", "43-47%", "Železara, fabrike, radionice"),
        ("Ulice", "~45%", "Domaćinstva i ulična rasveta"),
        ("Trgovina", "3%", "Marketi, tržni centri, restorani"),
        ("Obrazovanje", "2%", "Škole, vrtići, biblioteke"),
        ("Zdravstvo", "2%", "Bolnice, domovi zdravlja"),
        ("Državne inst.", "2%", "Opština, policija, sud"),
        ("Sport", "1%", "Sportski centri, bazeni"),
        ("Kultura", "1%", "Muzeji, kulturni centri"),
        ("Transport", "0.5%", "Autobuska, železnička stanica"),
    ]
    
    for i, (cat, pct, desc) in enumerate(categories, 1):
        row = table.rows[i].cells
        row[0].text = cat
        row[1].text = pct
        row[2].text = desc
    
    # 6.2 Modeliranje potrošnje
    doc.add_heading("6.2 Modeliranje potrošnje", 2)
    
    doc.add_paragraph(
        "Potrošnja svakog objekta se modelira na osnovu više faktora:"
    )
    
    consumption_factors = [
        ("Tip objekta", "Svaki tip ima definisanu baznu potrošnju (npr. bolnica 1.1 MW, škola 210 kW)"),
        ("Doba dana", "Jutro, dan, večernji pik, noć - različiti multiplikatori"),
        ("Vikend/praznik", "Smanjenje potrošnje za radne objekte"),
        ("Sezona", "Veća potrošnja zimi (grejanje) i leti (klima)"),
        ("SCADA varijacija", "±2% nasumična varijacija za realističan efekat"),
    ]
    
    for title, desc in consumption_factors:
        p = doc.add_paragraph(style='List Bullet')
        p.add_run(f"{title}: ").bold = True
        p.add_run(desc)
    
    doc.add_paragraph()
    doc.add_paragraph(
        "Posebna pažnja je posvećena modeliranju Železare Smederevo (HBIS Serbia) kao "
        "dominantnog potrošača. Železara ima prosečnu potrošnju od 10-20 MW sa pikovima "
        "do 35 MW, i radi 24/7 sa smanjenim kapacitetom vikendom i praznicima."
    )
    
    # 6.3 ML predviđanje
    doc.add_heading("6.3 Machine Learning predviđanje", 2)
    
    doc.add_paragraph(
        "ML modul koristi supervizovano učenje za predviđanje potrošnje. Proces se sastoji "
        "od sledećih koraka:"
    )
    
    ml_steps = [
        ("Prikupljanje podataka", "Istorijski podaci o potrošnji se čuvaju u SQLite bazi"),
        ("Feature engineering", "Kreiranje feature-a: sat, dan, mesec, temperatura, vikend, praznik"),
        ("Treniranje modela", "Treniranje više algoritama i izbor najboljeg"),
        ("Evaluacija", "Merenje performansi pomoću MAE, RMSE i R² metrika"),
        ("Predikcija", "Generisanje predikcija za narednih 1-24 sata"),
    ]
    
    for i, (step, desc) in enumerate(ml_steps, 1):
        p = doc.add_paragraph(style='List Number')
        p.add_run(f"{step}: ").bold = True
        p.add_run(desc)
    
    doc.add_page_break()
    
    # ============================================================
    # 7. KORISNIČKO UPUTSTVO
    # ============================================================
    
    doc.add_heading("7. KORISNIČKO UPUTSTVO", 1)
    
    doc.add_paragraph(
        "Za pokretanje sistema potrebno je izvršiti sledeće korake:"
    )
    
    doc.add_heading("Instalacija", 2)
    
    p = doc.add_paragraph(style='List Number')
    p.add_run("Klonirati repozitorijum ili preuzeti izvorni kod")
    
    p = doc.add_paragraph(style='List Number')
    p.add_run("Instalirati Python zavisnosti: ")
    run = p.add_run("pip install -r requirements.txt")
    run.font.name = 'Courier New'
    
    p = doc.add_paragraph(style='List Number')
    p.add_run("Instalirati Node.js zavisnosti: ")
    run = p.add_run("cd frontend && npm install")
    run.font.name = 'Courier New'
    
    doc.add_heading("Pokretanje", 2)
    
    doc.add_paragraph(
        "Najjednostavniji način pokretanja je korišćenjem run.sh skripte:"
    )
    
    p = doc.add_paragraph()
    run = p.add_run("./run.sh")
    run.font.name = 'Courier New'
    run.font.size = Pt(11)
    
    doc.add_paragraph(
        "Skripta će automatski pokrenuti backend server na portu 8000 i frontend na portu 3000."
    )
    
    doc.add_heading("Pristup aplikaciji", 2)
    
    access_points = [
        ("Frontend", "http://localhost:3000"),
        ("Backend API", "http://localhost:8000"),
        ("API dokumentacija", "http://localhost:8000/docs"),
    ]
    
    for name, url in access_points:
        p = doc.add_paragraph(style='List Bullet')
        p.add_run(f"{name}: ").bold = True
        run = p.add_run(url)
        run.font.name = 'Courier New'
    
    doc.add_page_break()
    
    # ============================================================
    # 8. ZAKLJUČAK
    # ============================================================
    
    doc.add_heading("8. ZAKLJUČAK", 1)
    
    doc.add_paragraph(
        "U okviru ovog master rada uspešno je razvijena real-time platforma za monitoring "
        "i upravljanje simuliranom Smart Grid mrežom grada Smedereva. Sistem demonstrira "
        "praktičnu primenu modernih web tehnologija i Machine Learning algoritama u domenu "
        "elektroenergetike."
    )
    
    doc.add_paragraph(
        "Glavna postignuća ovog rada su:"
    )
    
    achievements = [
        "Implementiran real-time monitoring sa osvežavanjem svakih 5 sekundi",
        "Razvijen realistični model potrošnje sa 700+ objekata",
        "Integrisani ML algoritmi za predikciju potrošnje",
        "Kreirana interaktivna mapa sa geografskim prikazom mreže",
        "Implementirana istorijska analiza sa više vremenskih perioda",
        "Omogućeno upravljanje pojedinačnim objektima u mreži",
    ]
    
    for achievement in achievements:
        doc.add_paragraph(achievement, style='List Bullet')
    
    doc.add_paragraph()
    doc.add_paragraph(
        "Sistem može poslužiti kao osnova za razvoj produkcijskih rešenja za elektrodistributivne "
        "kompanije, uz dodatnu integraciju sa realnim SCADA sistemima i senzorima. Potencijalna "
        "unapređenja uključuju implementaciju LSTM neuronskih mreža za predikciju, detekciju "
        "anomalija korišćenjem Isolation Forest algoritma, i integraciju obnovljivih izvora energije."
    )
    
    doc.add_page_break()
    
    # ============================================================
    # 9. LITERATURA
    # ============================================================
    
    doc.add_heading("9. LITERATURA", 1)
    
    references = [
        "[1] Fang, X., et al. (2012). Smart Grid — The New and Improved Power Grid: A Survey. "
        "IEEE Communications Surveys & Tutorials, 14(4), 944-980.",
        
        "[2] Hochreiter, S., & Schmidhuber, J. (1997). Long Short-Term Memory. "
        "Neural Computation, 9(8), 1735-1780.",
        
        "[3] Breiman, L. (2001). Random Forests. Machine Learning, 45(1), 5-32.",
        
        "[4] FastAPI Documentation. https://fastapi.tiangolo.com/",
        
        "[5] React Documentation. https://react.dev/",
        
        "[6] Scikit-learn: Machine Learning in Python. https://scikit-learn.org/",
        
        "[7] Elektroprivreda Srbije - EPS. https://www.eps.rs/",
        
        "[8] ENTSO-E Transparency Platform. https://transparency.entsoe.eu/",
        
        "[9] Open-Meteo Weather API. https://open-meteo.com/",
        
        "[10] Recharts - React Charting Library. https://recharts.org/",
    ]
    
    for ref in references:
        p = doc.add_paragraph(ref)
        p.paragraph_format.first_line_indent = Cm(-1)
        p.paragraph_format.left_indent = Cm(1)
    
    # Sačuvaj dokument
    output_path = os.path.join(os.path.dirname(__file__), "..", "MasterRad_Dokumentacija.docx")
    doc.save(output_path)
    print(f"✅ Dokumentacija sačuvana u: {output_path}")
    return output_path


if __name__ == "__main__":
    # Instaliraj python-docx ako nije instaliran
    try:
        from docx import Document
    except ImportError:
        import subprocess
        print("📦 Instaliram python-docx...")
        subprocess.check_call(['pip', 'install', 'python-docx'])
        from docx import Document
    
    create_documentation()
