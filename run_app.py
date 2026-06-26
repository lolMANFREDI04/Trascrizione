"""Entry point per l'eseguibile impacchettato (PyInstaller).

Mantiene l'avvio reale dentro il package, cosi' lo stesso codice gira sia da
sorgente (`python -m trascrizione.app.main`) sia da .exe.
"""
from trascrizione.app.main import main

if __name__ == "__main__":
    main()
