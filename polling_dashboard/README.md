# Peilingen Dashboard

Dit project bevat een interactief dashboard én een statische website waarmee je peilingen van meerdere bronnen kunt combineren tot één overzicht. Het gebruikt voorbeelddata om te demonstreren hoe verschillende formaten (CSV en JSON) samengevoegd kunnen worden tot één dataset.

## Functionaliteiten

- Combineert meerdere peilingsbronnen in één dataset.
- Ondersteuning voor CSV en JSON (met geneste resultaten).
- Dashboard met filters op race, bron en periode.
- Dynamische samenvattende kaarten met waarnemingen, unieke peilingen, bronnen en koploper.
- Downloadknop om de gecombineerde dataset als CSV te exporteren.
- Samenvattende tabellen met gemiddelden, medianen en laatste peildatum.
- Lijngrafiek met de ontwikkeling van de steun per partij.
- **Nieuwe statische website** die zonder Python-dependencies dezelfde dataset visualiseert.

## Snel starten: statische website

Heb je geen Python-omgeving met Dash beschikbaar? Gebruik dan de statische site in `site/`:

```bash
cd polling_dashboard
python -m http.server 8000
```

Navigeer vervolgens naar <http://127.0.0.1:8000/polling_dashboard/site/> om het dashboard in de browser te bekijken. De pagina laadt rechtstreeks de voorbeelddata (`data/site_a.csv` en `data/site_b.json`), waardoor je zonder extra installatie direct een overzicht hebt.

De filters (race, bronnen en periode), grafiek, tabel en downloadfunctie werken volledig client-side.

## Installatie van de Dash-app

1. Maak een virtuele omgeving en activeer deze.
2. Ga naar de projectmap en installeer de afhankelijkheden:

```bash
cd polling_dashboard
pip install -r requirements.txt
```

## Gebruik (Dash)

Start het dashboard met:

```bash
python app.py
```

Standaard wordt het dashboard bereikbaar op `http://127.0.0.1:8050/`.

Gebruik de knop **Download dataset** om de huidige dataset als CSV-bestand te exporteren.

## Data configureren

Bronnen worden beheerd via `config/sources.yaml`. Elke bron heeft:

- `name`: label voor weergave in het dashboard.
- `type`: `csv` of `json`.
- `path`: pad naar het databestand (relatief ten opzichte van de configmap).
- `field_mapping`: mapping van bronnaam naar standaardkolommen (`date`, `race`, `pollster`, `sample_size`, `candidate`, `party`, `support`).
- `json_structure` (optioneel): voor geneste JSON. De waarde `nested_results` verwacht een lijst van peilingen met een `results`-lijst per peiling.

Je kunt eenvoudig nieuwe bronnen toevoegen door het YAML-bestand uit te breiden of bestaande paden te vervangen door URL's naar externe datasets (zorg dan voor een geschikte downloadstap in `_load_csv` of `_load_json`).

## Voorbeelddata

De map `data/` bevat twee voorbeeldbestanden:

- `site_a.csv`: tabelvormige peilingen van een fictieve bron "PeilerNL".
- `site_b.json`: geneste resultaten van de fictieve bron "DataPeil".

Deze data illustreert hoe verschillende bronnen geharmoniseerd worden.
