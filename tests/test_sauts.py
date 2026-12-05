"""Sauts de compteur impossibles : ignorés et signalés. Correction des
jours déjà clôturés du mois en cours."""

from __future__ import annotations

from datetime import timedelta

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.setup import async_setup_component

from custom_components.luminus_comfy.const import DOMAIN

from .conftest import (
    INJECTION_JOUR,
    PRELEVEMENT_JOUR,
    SOURCES,
    aller_a,
    demarrer,
    heure_locale,
    installer,
    laisser_tourner,
    nombre,
    notifications,
    regler,
    regler_source,
)

CONSO = "sensor.luminus_conso_jour"
INJECTION = "sensor.luminus_injection_jour"
MATIN = "2026-12-03 10:00:00"
ENERGIE = 27.0444
RESEAU = 18.6666
FIXE = 0.216


@pytest.fixture
def expected_lingering_timers() -> bool:
    """Les utility_meter gardent leur prochain reset programmé."""
    return True


async def test_index_qui_repart_de_zero(hass: HomeAssistant, entry, freezer) -> None:
    """Capteur source = index du compteur. Le lecteur P1 redémarre : 0,
    puis l'index revient. Seule la vraie consommation est comptée, sauf
    les 0,1 kWh tirés pendant les 10 secondes du redémarrage."""
    freezer.move_to(heure_locale(MATIN))
    for entity_id in SOURCES.values():
        regler_source(hass, entity_id, 0)
    regler_source(hass, PRELEVEMENT_JOUR, 12000.0)
    await installer(hass, entry)

    await regler(hass, PRELEVEMENT_JOUR, 12001.5)
    freezer.tick(timedelta(seconds=5))
    await regler(hass, PRELEVEMENT_JOUR, 0)
    freezer.tick(timedelta(seconds=5))
    await regler(hass, PRELEVEMENT_JOUR, 12001.6)
    freezer.tick(timedelta(minutes=10))
    await regler(hass, PRELEVEMENT_JOUR, 12002.0)

    assert nombre(hass, CONSO) == 1.9
    alerte = notifications(hass)[f"luminus_saut_{PRELEVEMENT_JOUR}"]
    assert "12001.6 kWh" in alerte["message"]
    assert "03/12/2026" in alerte["message"]


async def test_utility_meter_gonfle_par_un_redemarrage_du_lecteur_p1(
    hass: HomeAssistant, entry, freezer
) -> None:
    """Le scénario réel de décembre : un utility_meter journalier (réglage
    par défaut "periodically_resetting") sur l'index du compteur. Quand
    l'index passe par 0, l'utility_meter compte ensuite tout l'index
    comme de la consommation du jour. L'intégration écarte ce saut ; la
    journée est clôturée correctement à minuit."""
    attributs = {"unit_of_measurement": "kWh", "device_class": "energy"}
    freezer.move_to(heure_locale(MATIN))
    hass.states.async_set("sensor.index_prelevement", "21000", attributs)
    hass.states.async_set("sensor.index_injection", "16000", attributs)
    await laisser_tourner(hass)
    assert await async_setup_component(
        hass,
        "utility_meter",
        {
            "utility_meter": {
                "daily_energy_delivered": {
                    "source": "sensor.index_prelevement",
                    "cycle": "daily",
                    "tariffs": ["peak", "offpeak"],
                },
                "daily_energy_returned": {
                    "source": "sensor.index_injection",
                    "cycle": "daily",
                    "tariffs": ["peak", "offpeak"],
                },
            }
        },
    )
    await laisser_tourner(hass)
    await installer(hass, entry)

    async def index(entity_id: str, valeur: str) -> None:
        freezer.tick(timedelta(seconds=10))
        hass.states.async_set(entity_id, valeur, attributs)
        await laisser_tourner(hass)

    await index("sensor.index_prelevement", "21010")
    await index("sensor.index_injection", "16002")
    for entity_id, valeur in (("sensor.index_prelevement", "21010"), ("sensor.index_injection", "16002")):
        await index(entity_id, "0")
        await index(entity_id, valeur)
    await index("sensor.index_prelevement", "21012")

    # Les utility_meter, eux, ont bien compté tout l'index.
    assert nombre(hass, "sensor.daily_energy_delivered_peak") > 20000
    assert nombre(hass, "sensor.daily_energy_returned_peak") > 15000
    # L'intégration non.
    assert nombre(hass, CONSO) == 12
    assert nombre(hass, INJECTION) == 2
    assert "luminus_saut_sensor.daily_energy_delivered_peak" in notifications(hass)
    assert "luminus_saut_sensor.daily_energy_returned_peak" in notifications(hass)

    await aller_a(hass, freezer, "2026-12-04 00:00:01")
    await aller_a(hass, freezer, "2026-12-04 00:00:31")

    etat = entry.runtime_data.etat
    assert etat.derniere_cloture == "2026-12-03"
    assert etat.conso_mois_kwh == 12
    assert etat.injection_mois_kwh == 2
    assert etat.accumulateur_mois == pytest.approx(
        (10 * ENERGIE + 12 * RESEAU) / 100 + FIXE, abs=1e-3
    )


async def test_consommation_reelle_apres_un_long_arret_acceptee(
    hass: HomeAssistant, entry, freezer
) -> None:
    """Index qui a avancé de 300 kWh pendant 20 h d'arrêt : plausible."""
    freezer.move_to(heure_locale(MATIN))
    for entity_id in SOURCES.values():
        regler_source(hass, entity_id, 0)
    regler_source(hass, PRELEVEMENT_JOUR, 12000.0)
    await installer(hass, entry)
    assert await hass.config_entries.async_unload(entry.entry_id)

    freezer.tick(timedelta(hours=20))
    regler_source(hass, PRELEVEMENT_JOUR, 12300.0)
    await installer(hass, entry)

    etat = entry.runtime_data.etat
    assert etat.conso_mois_kwh + etat.prelevement_en_cours == 300
    assert not any(cle.startswith("luminus_saut_") for cle in notifications(hass))


async def test_premiere_installation_valeur_du_jour_impossible(
    hass: HomeAssistant, entry, freezer
) -> None:
    """Compteur journalier qui affiche déjà un index entier à
    l'installation, 10 h après son reset : pas repris."""
    freezer.move_to(heure_locale(MATIN))
    reset = "2026-12-02T23:00:00+00:00"
    regler_source(hass, PRELEVEMENT_JOUR, 21000, last_reset=reset, last_period="40")
    regler_source(hass, INJECTION_JOUR, 1.5, last_reset=reset, last_period="3")
    await installer(hass, entry)

    assert nombre(hass, CONSO) == 0
    assert nombre(hass, INJECTION) == 1.5
    await regler(hass, PRELEVEMENT_JOUR, 21002, last_reset=reset, last_period="40")
    assert nombre(hass, CONSO) == 2


async def corriger(hass: HomeAssistant, conso: float, production: float) -> None:
    await hass.services.async_call(
        DOMAIN,
        "corriger_mois_en_cours",
        {"consommation_kwh": conso, "production_kwh": production},
        blocking=True,
    )


async def test_corriger_mois_en_cours(hass: HomeAssistant, entry, freezer) -> None:
    """Décembre gonflé par un saut compté avant la version 2.1 : 21 726
    kWh prélevés et 16 664 injectés en 4 jours. MyOres donne 190 et 10.
    Le coût fixe (4 jours) et une correction manuelle de 5 € déjà
    appliquée sont conservés ; aujourd'hui n'est pas touché."""
    await demarrer(hass, entry, freezer, "2026-12-05 08:00:00")
    etat = entry.runtime_data.etat
    cumul_debut = 4000.0
    etat.conso_mois_kwh = 21726.0
    etat.injection_mois_kwh = 16664.0
    etat.net_cumule_periode = cumul_debut + 21726 - 16664
    faux = (5062 * ENERGIE + 21726 * RESEAU) / 100
    etat.accumulateur_mois = round(faux + 4 * FIXE + 5, 4)
    await regler(hass, PRELEVEMENT_JOUR, 7)

    await corriger(hass, 190, 10)

    assert etat.conso_mois_kwh == 190
    assert etat.injection_mois_kwh == 10
    assert etat.net_cumule_periode == cumul_debut + 180
    assert etat.accumulateur_mois == pytest.approx(
        (180 * ENERGIE + 190 * RESEAU) / 100 + 4 * FIXE + 5, abs=1e-3
    )
    assert etat.prelevement_en_cours == 7
    attendu = etat.accumulateur_mois + (7 * ENERGIE + 7 * RESEAU) / 100 + FIXE
    assert nombre(hass, "sensor.luminus_cout_total_mois") == round(attendu, 2)
    assert nombre(hass, "sensor.luminus_cout_total_annee") == round(attendu, 2)
    assert "luminus_mois_en_cours_corrige" in notifications(hass)


async def test_corriger_mois_avec_cumul_negatif(hass: HomeAssistant, entry, freezer) -> None:
    """Cumul de période négatif (beaucoup d'injection en été) : le
    plafonnement à 0 s'applique aussi au recalcul."""
    await demarrer(hass, entry, freezer, "2026-12-05 08:00:00")
    etat = entry.runtime_data.etat
    etat.conso_mois_kwh = 1000.0
    etat.injection_mois_kwh = 0.0
    etat.net_cumule_periode = -500.0 + 1000
    etat.accumulateur_mois = round((500 * ENERGIE + 1000 * RESEAU) / 100, 4)

    await corriger(hass, 300, 0)

    assert etat.net_cumule_periode == -200
    assert etat.accumulateur_mois == pytest.approx(300 * RESEAU / 100, abs=1e-3)


async def test_corriger_mois_valeurs_negatives_refusees(
    hass: HomeAssistant, entry, freezer
) -> None:
    await demarrer(hass, entry, freezer, "2026-12-05 08:00:00")
    with pytest.raises(ServiceValidationError):
        await corriger(hass, -1, 0)
