#!/bin/bash
# Avvio rapido di SlatGen su macOS (doppio clic su questo file).
# Al primo avvio crea la venv e installa le dipendenze.
cd "$(dirname "$0")" || exit 1

if [ ! -x ".venv/bin/python" ]; then
    echo "Creazione ambiente virtuale e installazione dipendenze..."
    if ! python3 -m venv .venv; then
        echo
        echo "Python 3.10+ non trovato. Installalo da https://www.python.org/downloads/"
        read -r -p "Premi Invio per chiudere..."
        exit 1
    fi
    .venv/bin/python -m pip install --upgrade pip
    if ! .venv/bin/python -m pip install -r requirements.txt; then
        echo
        echo "Installazione dipendenze non riuscita (serve connessione internet)."
        read -r -p "Premi Invio per chiudere..."
        exit 1
    fi
fi

exec .venv/bin/python -m streamlit run app.py
