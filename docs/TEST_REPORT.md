# Rapporto test — Fase 4

Inventario B0 (2026-12-02) dei test T1-T9 del piano di lavoro. Fonte: nomi dei
test, marker in `pyproject.toml`, grep su `tests/`. Non è una lettura riga per
riga: dove scrivo "parziale" il blocco che lo chiude verifica prima cosa c'è.

## Stato generale

- Marker dichiarati: `slow`, `compat`, `fuzz`, `chaos`, `soak`, `frozen`, `perf`.
- Marker **senza nessun test**: `fuzz`, `chaos`, `soak`.
- Plugin installati in `.venv-win`: solo `pytest`. Mancano Hypothesis,
  pytest-cov, mutmut, pytest-randomly, pytest-repeat (e pytest-qt: i test UI
  usano QTest diretto). Ognuno, se entra, va in THIRD_PARTY_NOTICES come
  dipendenza di sviluppo.
- Suite veloce al 2026-12-02: win 1088 passati, legacy 1080 passati.

## T1-T9

| T | Cosa c'è già | Cosa manca |
|---|---|---|
| T1 Proprietà ed esaustività | `test_planner.py`: ~16 casi scelti a mano (sotto-modelli, 6s, derivati, dereverb). `test_model.py`, `test_protocol.py`, collisione di cartella in `test_blocks_naming.py`. | Enumerazione **completa** stem × preset × opzioni (nessun `itertools.product`). Nessun Hypothesis su model, manifest, naming, protocollo. |
| T2 Corpus audio estremo | `test_engine_formats.py` (formati, sample rate, layout fino a 5.1/7.1, non finiti), `test_ffmpeg_*` (codec, demuxer, ADTS, Matroska, errori, zero byte), `test_engine_disk.py`. | Lunghezze limite (0 e 1 campione, segmento ±1, 29:59/30:00/30:01). DC, clipping oltre 0 dBFS, impulso singolo, rumore a fondo scala. File troncati ed estensione sbagliata in modo sistematico. Tag ID3 enormi o corrotti (nessun test). MP3 VBR contro CBR. |
| T3 Mutation testing | Niente. | mutmut (o equivalente) sui moduli puri, punteggio ≥ 90%. mutmut 3 non gira su Windows nativo: probabilmente WSL o CI Linux. |
| T4 Guasti e caos | `test_cancel.py` (kill entro 1 s e pulizia), `test_ui_batch.py` (crash duro, A2), `test_engine_disk.py` (disco pieno a metà scrittura), `test_engine_ram.py`, `test_engine_accel.py`/`test_quality_device.py` (calibrazione e `device.json` corrotti, acceleratore inesatto). | Marker `chaos` vuoto. Worker ucciso in punti diversi (caricamento modello, inferenza, scrittura, pulizia). Rete che cade nel download. Pesi con SHA-256 errato. Acceleratore che fallisce **a metà** job. Due istanze. Annulla 50 volte di fila e durante il caricamento. Cartella d'uscita in sola lettura o cancellata a metà. Controllo dei processi orfani. |
| T5 Utenti simulati sulla UI | `test_ui_smoke`, `_keyboard`, `_access`, `_density`, `_i18n`, `_theme`, `_platform`, `_responsiveness`, `test_daw_mime.py`/`_clipboard.py`. | Test a stati (sequenze casuali: drop, separa, annulla, indietro, nuovo drop durante il job, chiusura a metà). Pseudo-lingua +40% e scala 100/150/200%: da verificare quanto coprono `_density` e `_access`. |
| T6 Macchine simulate | Due venv (`.venv-win`, `.venv-legacy`) già usate per ogni suite. `test_engine_ram.py` simula poca RAM via stima. | RAM davvero limitata (Job Object su Windows) a 4 e 8 GB, 2 core, disco lento; stima onesta (reale ≤ stima) e niente swap. |
| T7 Sicurezza | Collisione di cartella (`test_blocks_naming.py`). `weights_only` e SHA nei test `compat` (slow). Niente shell nel "mostra nella cartella" (`test_guards.py`, `test_ui_platform.py`). | Traversal e caratteri vietati nei nomi d'uscita; unicode, emoji, percorsi lunghi Windows. Hash verificato **prima** del caricamento nel giro veloce. Download solo HTTPS con certificati verificati. File malevoli verso FFmpeg: PyAV è vietato, il rischio va documentato sul FFmpeg LGPL dell'app. |
| T8 Instabilità e durata | Niente (marker `soak` vuoto). | Suite 50 volte in ordine casuale. Soak: batch di 20 brani e brano da 29 minuti con RSS, file aperti e processi figli monitorati. |
| T9 App impacchettata | `test_ci_frozen.py` (marker `frozen`): selftest offline, file corrotto, m4a nel pacchetto, kill entro 1 s. | Sottoinsieme di T2 e T4 contro l'exe. Batteria Mac lanciabile con un comando. |

## Rischi residui di sicurezza (T7b)

- **FFmpeg e file malevoli.** L'audio non fidato si decodifica con libsndfile
  nel worker (processo separato dalla UI) e, se serve, con un FFmpeg a parte.
  La build riduce la superficie (`packaging/ffmpeg/build.sh`):
  `--disable-everything --disable-network --disable-autodetect`, protocolli
  solo `file,pipe`, nove demuxer, decoder solo audio, statico, LGPL. A runtime
  (`engine/ffmpeg.py`): percorso passato come `file:<assoluto>` (niente
  `concat:`/`pipe:` dal nome), nessuna shell, `-nostdin`, timeout 30/300/120 s
  con kill garantito, durata controllata dall'header prima di decodificare.
  Restano: una falla in un demuxer/decoder abilitato esegue codice con i
  permessi dell'utente (nessuna sandbox del sistema); l'uscita di FFmpeg si
  legge tutta in memoria fino al timeout. Mitigazione: aggiornare
  `packaging/ffmpeg/VERSION` a ogni CVE sui componenti abilitati.
- **Hash dei pesi a 32 bit.** Il nome del checkpoint porta 8 caratteri
  esadecimali di SHA-256: basta finché HTTPS è verificato e la cartella dei
  pesi non è scrivibile da altri. Alternativa: fissare nel codice gli SHA-256
  completi dei 5 checkpoint.
- **Redirect https → http** seguiti da urllib: l'integrità resta affidata al
  prefisso dell'hash.

## Copertura dei rami

Non ancora misurata: blocco C1.

## Da verificare sulla macchina vera

- macOS e Linux: nessun test di questa fase eseguito lì (T6, T9 Mac).
