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
| T3 Mutation testing | Niente. | mutmut 3.10.0 in WSL Ubuntu su model/, engine/planner.py, worker/protocol.py: 501/508 mutanti uccisi (98,6%); vedi "Mutation testing". |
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

## Mutation testing (T3)

mutmut 3 vuole fork: gira in WSL/Linux/macOS, non su Windows nativo. Eseguito
il 2026-12-02 in WSL Ubuntu (Python 3.12) con questo pyproject in una copia di
`src/` e dei test unitari dei moduli puri (test_model, test_planner,
test_planner_exhaustive, test_protocol, test_properties):

```toml
[tool.mutmut]
paths_to_mutate = ["src/stemforge/model/", "src/stemforge/engine/planner.py", "src/stemforge/worker/protocol.py"]
also_copy = ["src/stemforge/__init__.py", "src/stemforge/engine/__init__.py", "src/stemforge/engine/contract.py", "src/stemforge/worker/__init__.py", "src/stemforge/export/"]
tests_dir = ["tests/unit/"]
pytest_add_cli_args = ["-p", "no:randomly", "-p", "no:cacheprovider"]
```

Risultato: 460/508 al primo giro, 501/508 (98,6%) dopo i test aggiunti. I 7
sopravvissuti: `Manifest.to_json` indent 2→None/3/default (solo forma del
file), messaggio dell'errore di schema → None (il tipo d'errore resta),
`data.get("dereverb", False)`→None/default (bool() li rende uguali,
equivalenti), "XX…XX" attorno a "nessuno stem richiesto" (match è una
ricerca, equivalente per il test).

### T3b e T3c: altri moduli, e come rifarli

Stessa ricetta, una cartella per giro in WSL (~/sfmut3b, ~/sfmut3c) con una
copia di `src/` e dei test che servono; il venv è ~/sfmut/.venv (mutmut
3.10.0; per T3c anche torch/torchaudio CPU, solo per i test). Due trappole:

- `also_copy` va dato a **cartelle intere** (`src/stemforge/model/`,
  `engine/`, `worker/`, `export/`) più `__init__.py` e `cli.py`: un elenco
  di file singoli non veniva copiato. I file mutati sovrascrivono le copie.
- I "sospetti" (🤔) non sono uccisi: sono mutanti sotto cui i test hanno
  cambiato durata (Hypothesis). Si verificano uno per uno con
  `mutmut apply <nome>` su una **copia** della cartella di lavoro (mai nel
  worktree: `apply` scrive nei sorgenti), poi pytest, poi `git checkout`.

T3b (blocks, messages, folder; solo test unitari): 342/403 uccisi (85%),
91% esclusi i 27 senza test in WSL. T3c (assemble, passes, con i test di
pipeline): vedi STATO_FASE4.

Altre tre trappole viste in T3c:

- Il tempo limite di mutmut è in secondi di CPU, e torch/numpy usano tutti
  i core: 122 mutanti su 136 risultavano "timeout" anche se il test falliva
  in 14 s. Si lancia con `OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
  OPENBLAS_NUM_THREADS=1` e `timeout_constant = 30.0` in `[tool.mutmut]`.
- Nella copia vanno TUTTI i file di test che arrivano alle funzioni mutate
  (grep di `run_job`, `worker.passes`, ...): mancavano test_platform e
  test_chaos_faults, e 34 mutanti del ripiego su CPU risultavano vivi.
- Il disco virtuale di WSL sta su C: e cresce a ogni scrittura (73,7 ->
  78,1 GB in mezz'ora di mutmut) senza restringersi da solo: con C: quasi
  pieno mutmut muore di SIGBUS (exit 135). Su questa macchina i mutanti
  rimasti sono stati verificati a mano su Windows: copia di `src/`, una
  sostituzione per volta, pytest con PYTHONPATH sulla copia.

## Copertura dei rami

C1, 2026-12-02, Windows (`.venv-win`), suite veloce in ordine casuale
(pytest-randomly), `--cov-branch`; esclusi i backend di inferenza vera
(`engine/demucs4.py`, `dereverb.py`, `drumsplit.py`, `vocalsplit.py`).

| Pacchetto | Rami+righe |
|---|---|
| model/ | 97% |
| engine/ | 93% |
| worker/ | 91% |
| export/ | 95% |
| totale | 92% (era 89% prima di test_runner.py e test_selftest_roundtrip.py) |

Motivi principali delle righe scoperte: rami di piattaforma diversa da Windows
(`engine/device.py`, `engine/paths.py`, `engine/ffmpeg.py`: macOS/Linux, da
misurare sulla macchina vera); controlli del selftest che chiedono rete o un
acceleratore (`worker/selftest.py`); rami di errore rari dei backend. Il codice
eseguito solo nei processi figli (worker finto) non è contato: per questo
`runner.py` ha ora test in-process. Elenco completo (comando: vedi sopra,
`coverage report -m --skip-covered`):

```
Name                                  Stmts   Miss Branch BrPart  Cover   Missing
---------------------------------------------------------------------------------
src\stemforge\worker\launch.py           14      3      4      0    72%   20-23
src\stemforge\engine\calibrate.py        91     21     16      2    79%   42-43, 48->47, 62, 84-87, 91-102, 155-164
src\stemforge\worker\selftest.py        187     25     60     14    83%   101, 105, 112, 116-121, 134, 136, 138, 210, 212, 215, 252, 253->256, 282->285, 291-296, 301-302, 306
src\stemforge\engine\registry.py         29      5      6      1    83%   17-19, 29-31, 68
src\stemforge\worker\planning.py         44      5      4      2    85%   81, 87, 91-93
src\stemforge\engine\device.py          147     16     36      5    89%   55-56, 73-75, 79-82, 98, 226, 233-240, 247, 277
src\stemforge\engine\compat.py           96     12     18      1    89%   118-119, 156, 197-207
src\stemforge\worker\i18n.py             44      5     12      1    89%   60-64
src\stemforge\worker\passes.py          104      9     22      2    90%   182-184, 192-198
src\stemforge\engine\ffmpeg.py          203     14     66      8    91%   75-77, 230, 245-246, 252, 283, 287, 298-299, 342, 354, 358
src\stemforge\model\job.py               48      2     12      2    93%   35, 37
src\stemforge\worker\diagnostics.py      80      4     12      2    93%   69, 102-103, 127
src\stemforge\export\folder.py           79      3      8      1    95%   87, 91-92
src\stemforge\worker\messages.py         30      1     16      1    96%   52
src\stemforge\worker\pipeline.py         99      4     18      1    96%   146, 168-169, 180
src\stemforge\worker\assemble.py         87      1     42      4    96%   53->52, 58->48, 78, 114->116
src\stemforge\worker\protocol.py         51      2      4      0    96%   77-78
src\stemforge\worker\runner.py           56      1      6      1    97%   93
src\stemforge\engine\blocks.py           52      0     12      1    98%   100->106
---------------------------------------------------------------------------------
TOTAL                                  2000    133    468     49    92%

16 files skipped due to complete coverage.
```

Da rifare con il punteggio di mutazione (T3), che dice se questi rami sono
anche controllati e non solo eseguiti.

## Da verificare sulla macchina vera

- macOS e Linux: nessun test di questa fase eseguito lì (T6, T9 Mac).
