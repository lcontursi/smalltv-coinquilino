"""La voce di prova: quella italiana gia' dentro Windows, senza rete. Nella casa vera la fara' Home Assistant."""
import base64
import subprocess
from xml.sax.saxutils import escape

HZ = 16000
# il testo entra dallo standard input: mai dentro il comando
COMANDO = """
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$testo = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String([Console]::In.ReadToEnd()))
$v = New-Object System.Speech.Synthesis.SpeechSynthesizer
$v.SelectVoiceByHints('NotSet', 'NotSet', 0, [Globalization.CultureInfo]'it-IT')
if ($v.Voice.Culture.Name -ne 'it-IT') { throw 'manca la voce italiana' }
$m = New-Object IO.MemoryStream
$v.SetOutputToAudioStream($m, (New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000, 'Sixteen', 'Mono')))
$v.SpeakSsml($testo)
[Console]::Out.Write([Convert]::ToBase64String($m.ToArray()))
"""
TONO = {"ragazzo": "+15%", "bimbo": "+35%"}


def parla(testo, eta="ragazzo"):
    """La frase in PCM 16 bit mono a 16 kHz, o None: allora resta scritta e basta."""
    ssml = ('<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="it-IT">'
            f'<prosody pitch="{TONO[eta]}">{escape(testo)}</prosody></speak>')
    try:
        r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", COMANDO],
                           input=base64.b64encode(ssml.encode()), capture_output=True, timeout=15, check=True)
        pcm = base64.b64decode(r.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    return pcm[:len(pcm) // 2 * 2] or None
