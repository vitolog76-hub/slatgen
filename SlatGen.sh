#!/bin/bash
# Avvio rapido di SlatGen su Linux.
# Doppio clic (se il file manager lo permette) oppure: ./SlatGen.sh
cd "$(dirname "$0")" || exit 1

if [ ! -x ".venv/bin/python" ]; then
    echo "Creazione ambiente virtuale e installazione dipendenze..."
    if ! python3 -m venv .venv; then
        echo
        echo "Python 3.10+ non trovato. Installalo dal gestore pacchetti della tua distro."
        exit 1
    fi
    .venv/bin/python -m pip install --upgrade pip
    if ! .venv/bin/python -m pip install -r requirements.txt; then
        echo
        echo "Installazione dipendenze non riuscita (serve connessione internet)."
        exit 1
    fi
fi

exec .venv/bin/python -m streamlit run app.py
