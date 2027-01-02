"""La voce di Alessio in casa: numeri a parole, ritocco e taglio della rincorsa. Pocket TTS qui e' finto."""
import pathlib
import sys

import pytest

np = pytest.importorskip("numpy")
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "servizi" / "cosette"))
import cosette  # noqa: E402
import giovane  # noqa: E402
from parole import a_parole, intero  # noqa: E402

HZ = cosette.HZ


@pytest.mark.parametrize("scritto, letto", [
    ("In salotto 21,5° e fuori 8°.", "In salotto ventuno virgola cinque gradi e fuori otto gradi."),
    ("È al 12%.", "È al dodici per cento."), ("minima -2°C", "minima meno due gradi"),
    ("21.5 °C", "ventuno virgola cinque gradi"),
    ("alle 7:30 e all'1:00", "alle sette e trenta e all'una"),
    ("il 1 gennaio 2027", "il primo gennaio duemilaventisette"),
    ("45 km/h, 1 kWh, 1.250 W", "quarantacinque chilometri all'ora, un chilowattora, milleduecentocinquanta watt"),
    ("€ 12,50 e 3,00 €", "dodici euro e cinquanta e tre euro"), ("0,05 mm", "zero virgola zero cinque millimetri"),
    ("volo AZ1234, B737-800", "volo AZ uno due tre quattro, B sette tre sette otto zero zero"),
    ("1 h e 2 h", "un'ora e due ore"), ("2 mele, 3-4 luci", "due mele, tre-quattro luci"), ("Ciao 😀!", "Ciao!"),
    ("Senza numeri, tutto uguale.", "Senza numeri, tutto uguale.")])
def test_a_parole(scritto, letto):
    assert a_parole(scritto) == letto


def test_intero():
    assert [intero(n) for n in (0, 21, 23, 28, 100, 108, 180, 1001, 2000, 123456)] == [
        "zero", "ventuno", "ventitré", "ventotto", "cento", "centootto", "centoottanta", "milleuno", "duemila",
        "centoventitremilaquattrocentocinquantasei"]


def voce(secondi, nota=190):
    t = np.arange(int(secondi * HZ)) / HZ
    return sum(np.sin(2 * np.pi * nota * k * t) / k for k in range(1, 12)) * .2


def zitto(secondi):
    return np.zeros(int(secondi * HZ))


def test_giovane_alza_la_nota_e_lascia_la_durata():
    y = giovane.giovane(voce(1), HZ, 245, 1.08)
    F, _ = giovane.note(y, HZ)
    assert len(y) == HZ and abs(np.median(F[F > 0]) - 245) < 8
    assert not giovane.giovane(zitto(.5), HZ, 245, 1.08).any()


def test_rincorsa_tagliata_solo_dove_deve():
    buona = np.concatenate([zitto(.3), voce(.55), zitto(.3), voce(1)])
    assert 1 <= len(giovane.senza_rincorsa(buona, HZ)) / HZ < 1.1
    attaccata = np.concatenate([zitto(.3), voce(1.3), zitto(.3), voce(.5)])      # la pausa arriva dopo parole vere
    assert giovane.senza_rincorsa(attaccata, HZ) is None
    assert giovane.senza_rincorsa(np.zeros(0), HZ) is None


def test_alessio_rifa_la_frase_se_non_sa_dove_tagliare():
    chieste = []

    def pocket(testo):
        chieste.append(testo)
        return voce(1.5)
    pcm = cosette.Alessio(pocket)("Sono 2 pacchi.")
    assert chieste == ["Allora. Sono due pacchi.", "Sono due pacchi."] and len(pcm) == 2 * int(1.5 * HZ)
    assert cosette.Alessio(pocket)(" … 😀") == b"" and len(chieste) == 2


def test_manca_un_file(tmp_path):
    with pytest.raises(SystemExit, match="manca"):
        cosette.Pocket(tmp_path / "pocket-tts", tmp_path)
