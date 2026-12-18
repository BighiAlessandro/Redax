import pytest

from services.motore.riconoscimento import crea_analizzatore

# scope="session": il modello si carica una volta sola per tutti i test, non a ogni test

@pytest.fixture(scope="session")
def analizzatore():
    return crea_analizzatore()