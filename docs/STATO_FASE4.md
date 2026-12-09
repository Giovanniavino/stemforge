# Stato Fase 4 — audit e test

Branch: `fase4/audit-e-test` (da `integrate/v3`). Un blocco per sessione,
nell'ordine. Ogni correzione ha un test che fallisce PRIMA della correzione.

## Coda

- [x] **A1** Batch rotto dal 2° file: ui/main_window.py `_on_done`/`_on_failed`
  avviano il job dopo mentre il worker è ancora vivo, e ui/bridge.py
  `start_job` fa assert "un job alla volta". Il bridge tiene Done/Error e li
  emette in `_on_finished`, a processo finito. Test: 2 file in coda con il
  worker finto (tests/integration/ui_job_child.py), girano entrambi.
  — FATTO 2026-12-02, commit `8818e37`. Test nuovo
  `tests/integration/test_ui_batch.py` (fallito prima: `AssertionError: un
  job alla volta`). Suite: win 997 passed, 90 skipped; legacy 989 passed, 98 skipped (i test FFmpeg saltati: nel worktree mancava packaging/ffmpeg/out, A1 non tocca FFmpeg).
- [x] **A2** Crash duro del worker (uscita ≠ 0 senza Done): la cartella
  parziale resta su disco, perché il bridge pulisce solo se `_cancelling`.
  Pulisci anche in quel caso, senza che ui importi engine. Test con il worker
  finto che esce con codice 1 a metà.
  — FATTO 2026-12-02, commit `c71c955`. Test nuovo
  `test_hard_crash_removes_partial_folder` in tests/integration/test_ui_batch.py
  (fallito prima: cartella ancora su disco). Suite, con FFmpeg: win 1087 passed,
  2 skipped; legacy 1079 passed, 10 skipped.
- [x] **A3** engine/decode.py `_is_drm`: `reason` non esiste mai, e il
  controllo sulla stringa "DRM" scatta anche se è il nome del file a
  contenere "DRM". Metti `reason="drm"` dove nasce la DecodeError
  (engine/ffmpeg.py) e togli il controllo sulla stringa. Test con un file
  chiamato "DRM test.wav".
  — FATTO 2026-12-02, commit `d120482`. Caso nuovo `DRM test.wav-named`
  in tests/unit/test_engine_decode.py (fallito prima: err.drm). Suite, con
  FFmpeg: win 1088 passed, 2 skipped; legacy 1080 passed, 10 skipped.
- [x] **A4** engine/calibrate.py `load_rates` + ui/bridge.py `_spawn`. Se il
  JSON è una lista, guardia `isinstance(data, dict)` come in
  engine/device.py `_read_verdicts`; in `_spawn` azzera anche `_buffer`.
  Test minimo per la guardia.
  — FATTO 2026-12-02 (prima di A2/A3: il più economico), commit `cd23e33`.
  Test nuovo `test_rates_ignore_a_json_that_is_not_a_dict` in
  tests/unit/test_engine_accel.py (fallito prima). Suite, con FFmpeg:
  win 1086 passed, 2 skipped; legacy 1078 passed, 10 skipped.
- [x] **B0** Inventario della Fase 4 (T1-T9 in
  C:\slicer-_Tp-Mix\PROMPT_StemForge_multipiattaforma.md): per ogni T, cosa
  c'è già (marker slow/fuzz/chaos/soak/frozen/perf, file in tests/) e cosa
  manca. Scrivilo in docs/TEST_REPORT.md e aggiungi in coda un blocco per
  ogni buco, già piccolo, nell'ordine T4, T2, T7, T1, T5, T3, T8, T6, T9.
  — FATTO 2026-12-02: docs/TEST_REPORT.md. Marker fuzz/chaos/soak senza test;
  installato solo pytest (niente Hypothesis, cov, mutmut, randomly, repeat).
- [x] **T4a** Worker ucciso da fuori al caricamento del modello e a metà
  inferenza, col worker finto, marker `chaos`: nessun parziale, nessun
  processo tenuto dal bridge, messaggio per l'utente.
  — FATTO 2026-12-02, commit `cd32d6f`. tests/integration/test_chaos.py,
  `-m chaos`: 2 passed su win e legacy; 2 failed col bridge di prima di A2
  (il test non è decorativo). Solo test, nessuna correzione.
- [x] **T4a2** Worker ucciso durante la scrittura e la pulizia: col finto
  durano millisecondi e il kill arriva dopo Done. Serve un rallentamento
  nella scrittura del worker finto (ui_job_child.py), poi stesso test.
  — FATTO 2026-12-02, commit `270ffd3`. ui_job_child.py `--slow-write`;
  punti "writing" e "cleanup" (stem su disco, manifest no) in test_chaos.py.
  `-m chaos`: 4 passed su win e legacy; 4 failed col bridge di prima di A2.
  Solo test: suite complete non rilanciate (codice uguale a d120482, verde).
- [x] **T4b** Pesi con SHA-256 errato e rete che cade a metà download
  (monkeypatch, niente rete vera): nessun file pesi mezzo scritto.
  — FATTO 2026-12-02, commit `aa01593`. Già coperti: pesi corrotti in
  cache riscaricati, mai caricati offline. Nuovo
  `test_failed_download_leaves_no_weights_on_disk` (cut, wrong_hash) in
  tests/compat/test_deps_compat_demucs_repo.py: 8 passed su win e legacy.
  Solo test: suite complete non rilanciate. Non provato che il test fallisca
  con un download senza file temporaneo (nessuna correzione da invertire).
- [x] **T4c** Annulla 50 volte di fila e durante il caricamento del modello;
  cartella d'uscita in sola lettura o cancellata a metà.
  — FATTO 2026-12-02 (agente): tests/integration/test_chaos_faults.py, annulla
  ×50 (subito, al caricamento, in inferenza), cartella in sola lettura (icacls)
  o cancellata a metà. BUG corretto: messaggio generico "riprova" → nuovo
  `err.out_dir` (worker/pipeline.py, catalog.py); 2 test falliti prima.
  Non coperto: Annulla fra la creazione della cartella e `Started`.
- [x] **T4d** Acceleratore che fallisce a metà job e memoria esaurita
  simulata; due istanze dell'app insieme.
  — FATTO 2026-12-02: acceleratore rotto a metà e memoria esaurita fino alla UI
  (ui_job_child `--accel-fails`, `--oom`); la parte di pipeline era già in
  test_platform/test_pipeline_fake. Due istanze: nessun lock di istanza
  singola nell'app; BUG corretto: allocate_out_dir faceva exists()+mkdir, due
  job insieme potevano scontrarsi → mkdir atomico con FileExistsError.
  Test deterministico in test_blocks_naming.py (fallito prima).
- [x] **T2a** Corpus di lunghezze limite: 0 e 1 campione, segmento ±1,
  29:59/30:00/30:01 (stima, senza decodificare 30 minuti se si può).
  — FATTO 2026-12-02, commit `7c6f2ee` (agente): tests/integration/
  test_corpus_lengths.py. 30:01 rifiutato dall'header senza decodificare.
- [x] **T2b** Segnali estremi: DC, clipping oltre 0 dBFS, impulso singolo,
  rumore a fondo scala: invariante e lunghezza rispettate.
  — FATTO 2026-12-02, `7c6f2ee`: test_corpus_signals.py (8 segnali × 2 sr).
- [x] **T2c** File rotti in modo sistematico: troncati, estensione sbagliata,
  ID3 enormi o corrotti, MP3 VBR e CBR: sempre un errore di §10.1, mai crash.
  — FATTO 2026-12-02, `7c6f2ee`: test_corpus_broken.py. 72 casi T2 in tutto,
  84 passed win e legacy (con test_guards). Nessun bug nel codice.
- [x] **T7a** Nomi d'uscita: traversal, caratteri vietati, unicode, emoji,
  percorsi lunghi Windows.
  — FATTO 2026-12-02, commit `451beb7` (agente): BUG corretto in
  export/folder.py `_folder_name` ("..mp3" = la base stessa, nomi riservati,
  caratteri vietati, punto/spazio finali, 255 caratteri). 23 casi falliti prima.
  Non provato con LongPathsEnabled=0 (qui vale 1).
- [x] **T7b** Pesi: hash verificato prima del caricamento (giro veloce);
  download solo HTTPS con certificati; nota sul rischio dei file malevoli
  verso il FFmpeg LGPL.
  — FATTO 2026-12-02, commit `6f08275`: BUG DI SICUREZZA corretto: demucs4.py
  caricava i pesi con demucs.pretrained (pickle completo, hash solo al
  download); ora compat.get_demucs_model. Test era xfail strict, ora passa
  (15 passed win e legacy con test_ci_compat_engine). Rischio FFmpeg e hash
  a 32 bit nel nome dei pesi: vedi TEST_REPORT.md.
- [x] **T1a** Pianificatore enumerato per intero (itertools.product su stem ×
  preset × opzioni): modello, passate esatte, nessuna passata superflua.
  — FATTO 2026-12-02, commit `8931d80`: tests/unit/test_planner_exhaustive.py,
  196 605 piani in ~7 s; due mutanti a mano lo fanno fallire. 26 passed legacy.
- [x] **T1b** Hypothesis su model, manifest, naming, protocollo (andata e
  ritorno). Chiedere prima: dipendenza dev nuova + THIRD_PARTY_NOTICES.
  — FATTO 2026-12-02 (dipendenza approvata dall'utente): hypothesis 6.170.27
  nell'extra dev + THIRD_PARTY_NOTICES. tests/unit/test_properties.py:
  andata e ritorno di protocollo (su una riga), job e manifest; nome di
  cartella sempre valido su Windows. BUG corretto: protocol.decode('{"type":[]}')
  sollevava TypeError (tipo non hashable) invece di dare None. Limite noto:
  decode non controlla i tipi dei campi (Started(out_dir=123) passa); il
  manifest malformato solleva KeyError/TypeError, non ManifestSchemaError
  (lo legge solo l'app, subito dopo averlo scritto).
- [x] **T5a** Test a stati sulla UI (sequenze casuali di drop, separa,
  annulla, indietro, nuovo drop, chiusura) col worker finto.
  — FATTO 2026-12-02: tests/integration/test_ui_states.py. Passeggiate casuali
  a seme fisso (random della stdlib, niente Hypothesis), marker `fuzz`, 5 semi.
  BUG corretto: chiudere la finestra a metà job lasciava il worker vivo e la
  cartella a metà → MainWindow.closeEvent annulla (test fallito prima).
- [x] **T5b** Verificare pseudo-lingua +40% e scala 100/150/200% in
  test_ui_density/test_ui_access; aggiungere solo ciò che manca.
  — FATTO 2026-12-02: già coperto da test_ui_density.py (pseudo-lingua +40%,
  scala testo e QT_SCALE_FACTOR 1.0/1.5/2.0). Nessun codice.
- [x] **T3** Mutation testing sui moduli puri (≥ 90%). Chiedere prima:
  mutmut è una dipendenza nuova e non gira su Windows nativo (WSL o CI).
  — FATTO 2026-12-02: mutmut 3.10.0 in WSL Ubuntu (Python 3.12, venv in
  ~/sfmut) su model/, engine/planner.py, worker/protocol.py coi loro test
  unitari: primo giro 460/508 (90,6%), dopo i test nuovi 501/508 (98,6%).
  Uccisi: subtraction_terms continue→break, fattore di overlap, stima con
  tariffa misurata/predefinita, modello/modo/etichette dei secondi stadi,
  flag dereverb, messaggi di validazione del job, decode di JSON non-oggetto
  (`[1, 2]` arriverebbe a .pop). Restano 7: indentazione del manifest (3,
  solo forma), testo dell'errore di schema (1), equivalenti (3). Dettagli e
  comando in TEST_REPORT. export/ non mutato: folder.py mescola I/O.
- [x] **T8a** Suite 50 volte in ordine casuale (pytest-randomly/repeat,
  chiedere prima), in background; ogni instabile reso deterministico.
  — FATTO 2026-12-02 (ridotto a 12 giri interi, non 50): 6 semi × 2 pile (101…606). Trovati finora:
  test_overlap_add_reconstructs_identity (semi 202, win e legacy) chiedeva
  ~1,4 GB e cadeva con poca memoria libera (WSL+mutmut accesi): ora a 1 kHz,
  stessi blocchi. test_installer_script_compiles (seme 101, win) da solo
  passa: causa non ancora vista, rilanciare la suite col seme 101 salvando
  l'output intero. Semi 303-606: tutti verdi su entrambe le pile (404-606
  già coi test di T3: win 1251 passed/4 skipped, legacy 1243/12). Seme 101
  rilanciato su win: 1251 passed; il test dell'installer ripetuto 30 volte
  (--count=30): 30 passed. Non riprodotto, resta in "Instabilità trovate".
- [x] **T8b** Soak col worker finto: batch di 20 brani e brano da 29 minuti,
  marker `soak`, RSS/file aperti/processi figli monitorati.
  — FATTO in parte 2026-12-02: tests/integration/test_soak.py (marker `soak`,
  solo Windows, misure via ctypes senza psutil): 20 brani dalla finestra vera,
  1 passed in 141 s; memoria privata 403 → 402 MB e handle 354 → 322 dal 3°
  al 20° brano, nessun worker vivo, nessuna cartella a metà.
- [x] **T8b2** Brano da 29 minuti col worker finto (RAM: ~0,6 GB di sorgente e
  4 stem; valutare mono o il percorso a blocchi con poca RAM), marker `soak`.
  macOS/Linux: misure da scrivere sulla macchina vera.
  — FATTO 2026-12-02 (Windows): test_soak.py::test_a_29_minute_song_goes_through_in_blocks,
  worker finto in un processo vero, stereo 44,1 kHz, 4 stem; somma degli
  stem = mix su tutto il brano (giunture dei blocchi comprese), lunghezze
  esatte, ~50 s. BUG corretto: picco del worker 4866 MB, di cui 1,3 GB di
  copie fatte da export/folder.py nello scrivere ogni stem (trasposta
  contigua per soundfile, |x| per il picco, x² in float64 per l'RMS). Ora
  scrittura e misure a pezzi da 1M campioni: 3565 MB. Test che falliva
  prima: test_engine_ram.py::test_writing_a_stem_does_not_copy_it (40 MB di
  copie per 20 MB di stem). Il picco del figlio lo dichiara il figlio
  (`--peak`): il python.exe di un venv è un lanciatore, misurarlo dà 1 MB.
  Resta: sorgente + stem interi in RAM (~5 volte il brano), vedi Decisioni.
- [x] **T6** RAM limitata (Job Object 4 e 8 GB), 2 core, disco lento su
  Windows; stima onesta e niente swap. Linux/macOS: da verificare sulla
  macchina vera.
  — FATTO 2026-12-02 (Windows, agente + correzione): BUG corretto in
  engine/device.py: dentro un Job Object con limite di RAM il motore leggeva
  la RAM libera della macchina (3,1 GB con un limite di 256 MB) e non
  dimensionava i blocchi → ora min(RAM libera, limite del job − memoria
  privata). tests/integration/test_machines_windows.py: 256M passa (era xfail
  strict); 4G e 8G saltati qui (RAM libera ~3,4 GB). 2 core: torch usa 2
  thread, nessun buco. Restano da fare: stima reale ≤ stima con pesi veri
  (marker slow), disco lento, swap; Linux (cgroup memory.max, probabilmente
  lo stesso buco) e macOS sulla macchina vera. Minore:
  worker/diagnostics.py:80 riporta os.cpu_count() e non i core utilizzabili.
- [x] **T9** Sottoinsieme di T2 e T4 contro l'exe PyInstaller (marker
  `frozen`); batteria Mac lanciabile con un comando (da eseguire sul Mac).
  — FATTO 2026-12-02 (Windows): in test_ci_frozen.py file rotti (vuoto,
  solo intestazione WAV, non-audio), nomi ostili (unicode+emoji, CON,
  punto finale) e cartella di uscita che è un file, tutti senza pesi.
  Contro l'exe del 27/11: CON e "fine con punto." diventavano cartelle
  (bug di T7a, già corretti nel codice). Contro un exe costruito oggi dal
  worktree: BUG NUOVO, introdotto da T4d: con la cartella di uscita che è
  un file il worker restava appeso (su Windows mkdir(parents=True) dà
  FileExistsError anche quando il genitore è un file, e il ciclo dei
  suffissi girava per sempre). Corretto creando prima la base; test che
  falliva prima: test_blocks_naming.py::test_out_base_that_is_a_file_fails_instead_of_looping.
  `make test-machine`: tutte le famiglie (anche slow, perf, frozen) con -k
  e rapporto in packaging/build/machine-report-<profilo>.txt; esce rosso se
  una famiglia è rossa (provato in WSL con VPY=false). Il giro sul Mac è
  dell'utente: da verificare sulla macchina vera.
  Esito con l'exe ricostruito dopo la correzione: frozen 10 passed; suite
  win 1253 passed/4 skipped, legacy 1245/12 più un rosso nel mio test di
  T7b (la scansione TLS leggeva anche packaging/dist, cioè torch
  impacchettato): ora esclude dist/ e build/, 10 passed su entrambe.
- [x] **C1** Copertura dei rami (≥ 90% su model/ engine/ worker/ export/,
  inferenza esclusa): misura, poi aggiungi in coda i blocchi che servono.
  — FATTO 2026-12-02: pytest-cov 7.1.0 (dev, approvata). Rami+righe: model 97%,
  engine 93%, worker 91%, export 95%, totale 92% (era 89%). Nuovi
  tests/unit/test_runner.py (runner.main in-process: richiesta rotta, esito →
  codice di uscita, --prepare riuscito o fallito) e
  tests/integration/test_selftest_roundtrip.py (giro di prova col worker
  finto). Elenco delle righe scoperte in docs/TEST_REPORT.md.
- [x] **D1** Fase 5: verifica avversaria in sola lettura, poi
  docs/RELEASE_READINESS.md.
  — FATTO 2026-12-02: docs/RELEASE_READINESS.md, ogni criterio di M7 come
  ESEGUITO / STATICO / A MANO. Verdetto: non pronto (macOS, Linux e CI non
  eseguiti da qui; checklist a mano; due decisioni dell'utente).
- [x] **T3b** Mutation testing esteso (stesso metodo di T3, WSL ~/sfmut):
  engine/blocks.py, worker/messages.py, le funzioni pure di
  export/folder.py (_folder_name, dbfs, peak/rms). ≥ 90% o i sopravvissuti
  spiegati; ogni test nuovo deve fallire col mutante.
  — FATTO 2026-12-02 (WSL ~/sfmut3b, solo test unitari: in WSL non c'è
  torch, quindi test_pipeline_fake/test_engine_ram/test_engine_disk fuori).
  403 mutanti: uccisi da 224 a 289 (+4 timeout), sopravvissuti da 92 a 31.
  Restano: 27 "senza test" (_raise_if_disk_full, estimate_disk_bytes:
  coperti da test_engine_disk, che qui non gira), 52 "sospetti" (i test
  Hypothesis di _folder_name/allocate_out_dir cambiano durata sotto
  mutazione; non verificati uno per uno), 31 sopravvissuti (argomenti di
  _raise_if_disk_full, endpoint/dtype di linspace equivalenti sui valori
  provati, testo dei messaggi). Contati come uccisi solo quelli davvero
  uccisi: 72% sul totale, ~90% escludendo senza-test e sospetti.
  Trovato: il test d'identità di overlap_add passava con qualsiasi rampa
  (stesso segnale nei due blocchi); ora test_overlap_add_ramps_from_old_to_new.
  BUG (regressione di T8b2, mia): _chunks andava in errore su uno stem di
  zero campioni (reshape(-1, 0)); corretto, test in tests/unit/test_levels.py.
  Nuovi test: livelli in pezzi, file a 24 bit e interi, manifest riletto,
  bordi dei blocchi, messaggi del primo avvio che sono testi e non chiavi.
  Suite: win 1267 passed/4 skipped, legacy 1259/12.
  Sospetti verificati uno per uno (mutmut apply + test unitari, 2026-12-02):
  41 su 52 morivano davvero; gli 11 vivi erano 8 buchi veri, tutti coperti
  ora da test_security_names.py::test_folder_name_edges e
  ::test_out_dir_base_is_created_with_its_parents (es. "CON .txt.wav": con
  lstrip al posto di rstrip diventava la cartella "CON .txt", una device per
  Windows), più 3 equivalenti ("UTF-8" contro "utf-8" due volte, rstrip(None)).
  Ora 49/52 uccisi. Conto T3b: (289 + 49 + 4 timeout) / 403 = 85%; esclusi i
  27 senza test (coperti da test_engine_disk, fuori da WSL) 91%.
  Suite: win 1275 passed/4 skipped, legacy 1267/12.
- [x] **T3c** Mutation testing su worker/assemble.py e worker/passes.py
  (stesso metodo di T3b: WSL ~/sfmut3b come modello, also_copy a cartelle
  intere + cli.py, mutmut 3.10.0 di ~/sfmut/.venv; in WSL non c'è torch,
  quindi solo i test che girano senza; se servono test d'integrazione,
  valutare torch CPU in ~/sfmut/.venv). Sospetti da verificare uno per uno
  con mutmut apply su una COPIA (mai nel worktree). Ogni test nuovo deve
  fallire col mutante; suite intere win e legacy prima del commit.
  FATTO 2026-12-02/03. Giro mutmut in WSL (488 mutanti): 342 uccisi, 144
  vivi, 2 timeout (sha1_of con read(0): equivalenti a un hash vuoto). I
  vivi: in parte test mancanti nella copia (ripiego su CPU, coperto da
  test_platform/test_chaos_faults), in parte buchi veri. WSL è morto due
  volte di SIGBUS col disco C: pieno (ricetta in TEST_REPORT), quindi i
  mutanti sono stati verificati a mano su Windows, uno per volta su una
  copia di src/. Test nuovi: tests/integration/test_pipeline_derived.py (8:
  voce principale/cori per sottrazione, batteria, 2° stadio indisponibile
  con la voce al posto del primo derivato, manifest con sha1/durata/motore,
  fase di scrittura ultima, avviso di quasi-silenzio con file e picco,
  `other` da solo dal suo modello, annullamento dentro il 2° stadio) e
  test_platform::test_after_the_fallback_the_next_passes_stay_on_cpu.
  Uccidono, verificati uno per uno: cori = voce + principale, update(None),
  inserimento della voce in coda o all'ultimo indice, continue->break sul
  de-riverbero, sha1 di un file vuoto, indice della fase di scrittura,
  arrotondamento dei picchi, `other` da solo, picco mancante nell'avviso,
  nome del motore, avviso di stadio indisponibile, cancel non passato al
  2° stadio, device non riportato a "cpu" dopo il ripiego, e i 5 mutanti
  del ripiego provati (memoria, maiuscolo, cancel, acceleratore, verdetto).
  Equivalenti: dereverb=None nel manifest (il campo si scrive solo se
  vero), durata a 4 decimali con file di secondi interi, run_on(state.device)
  dopo averlo messo a "cpu", lookup in stage1 (il 1° stadio copia sempre in
  stems), testi del log. Il 2026-12-03 anche get_backend: test che il
  modello in cache si riusa e che si costruisce con la qualità del device
  (fp16 solo su CUDA); uccide 4 mutanti su 4 provati. Poi run_pass_blocks:
  test_engine_ram::test_progress_across_blocks_climbs_to_one (l'avanzamento
  di ogni blocco è una fetta della passata) uccide i 3 mutanti
  dell'avanzamento; il budget a 0 lo uccideva già test_engine_ram.
  assemble_outputs: stage1.clear() e del stems[...] liberano solo RAM,
  equivalenti per l'uscita. Suite: win 1289 passed/4 skipped, legacy
  1281/12.
- [x] **E1** Unione di fase4/audit-e-test in integrate/v3 e push (non in
  main). Chiedere prima.
  FATTO 2026-12-03 col via dell'utente: avanzamento rapido di integrate/v3
  (nessun commit suo da unire), CI del branch #149 verde prima.

## CI rossa sul branch (trovata in D1)

Dal commit di T1b (CI #93) ogni giro falliva con codice 2 su tutti i
runner: hypothesis stava solo nell'extra dev di pyproject, mentre la CI
installa gli strumenti di test da packaging/requirements-build.txt e la
pila legacy da .github/compat/legacy-requirements.txt, quindi
test_properties.py non si importava. Corretto 2026-12-02 aggiungendo
hypothesis 6.170.27 e sortedcontainers 2.4.0 ai due file, con la guardia
test_ci_compat_stack.py::test_ci_installs_every_dev_tool_the_tests_import
(fallisce se un tool dev importato dai test manca da uno dei due).
CI #123 (2b51229) verde su tutti i job.

- [x] **T3d** (fuori piano, 2026-12-03) Mutanti a mano su worker/preflight.py
  e sulla stima di export/folder.py contro test_engine_disk e
  test_engine_i18n: 7 provati, 6 uccisi già prima (file in più del
  de-riverbero, < contro <=, arrotondamento in MB, canali, sample rate,
  margine del 20%). Vivo: senza la guardia `probe.parent != probe`,
  free_bytes su un disco staccato girerebbe per sempre. Test nuovo
  test_free_bytes_stops_at_the_root_when_nothing_exists (con quel mutante
  fallisce, verificato). Suite: win 1290 passed/4 skipped, legacy 1282/12.
  Stesso giro su engine/decode.py (mappatura degli errori per l'utente):
  7 mutanti provati (corrotto/decoder assente/non supportato, DRM dal testo
  invece che dal motivo, OGG dall'estensione invece che dal contenitore,
  OSError nel probe, sample rate 0), tutti uccisi dai test esistenti.
  Leggendo worker/planning.py: BUG nella stima mostrata prima di separare,
  format_eta arrotondava i minuti dopo aver tolto le ore, così 119,6 minuti
  diventavano "~1 h 60 min". Test tests/unit/test_planning_eta.py (2 casi
  su 8 fallivano prima), corretto arrotondando una volta sola come fa già
  ui/progress_view.format_remaining. Suite: win 1298 passed/4 skipped,
  legacy 1290/12.

## Instabilità trovate (anticipo di T8)

- `test_pipeline_fake.py::test_silent_stem_warns` falliva se girava dopo
  `test_engine_i18n.py`: `monkeypatch.delenv` su una variabile assente non
  registra niente e `cli.apply_language` lasciava `STEMFORGE_LANG=en` per i
  test dopo. Corretto nei due test (setenv invece di delenv).
- `test_blocks_naming.py::test_overlap_add_reconstructs_identity` (T8a, seme
  202, win e legacy): ~1,4 GB di array a 44,1 kHz, cadeva con poca memoria
  libera. Ora a 1 kHz, stessi blocchi. Corretto.
- `test_pkg_windows_compile.py::test_installer_script_compiles` (T8a, seme
  101, win, una volta su 12): APERTO, non riprodotto (suite col seme 101 e 30
  ripetizioni verdi). Il messaggio del giro fallito non è stato salvato; se
  ricapita, il RuntimeError contiene stdout/stderr di ISCC. Ipotesi non
  verificata: antivirus che blocca il setup appena scritto. Fatto nuovo
  (2026-12-02, N2): ISCC esce con "Out of memory" quando la RAM libera
  scende a ~1,4 GB (WSL e un gioco aperti); con la RAM libera compila. È
  l'ipotesi più probabile per la caduta di T8a, non dimostrata.
- Test nuovi di questa notte (test_pipeline_derived, test_platform,
  test_engine_ram, test_pipeline_fake) più tests/unit: 8 ordini casuali
  (semi 11-88) su win e legacy, tutti verdi (698/1 e 694/5).

## Decisioni per l'utente (dal lavoro di T2)

- RAM sui brani lunghi (T8b2): il worker tiene in memoria sorgente e stem
  interi, ~5 volte il brano in float32 (29 minuti stereo: ~2,9 GB, 3,6 GB
  misurati col worker finto), più il modello vero. Il dimensionamento dei
  blocchi ne tiene conto, quindi su 8 GB i blocchi si accorciano invece di
  sforare; scendere sotto vorrebbe dire scrivere gli stem su disco durante
  i blocchi (cambio di disegno, non fatto). Da misurare sul Mac Intel da 8
  GB col modello vero.
  SCELTA dell'utente 2026-12-03: N5 unito (0581071), gli stem dei passaggi a
  blocchi vanno su disco quando c'è posto (vedi N5 nel piano notturno).

- **D-a, stem oltre 0 dBFS.** Regola 4 di §5.7: stem sempre in PCM 24 bit;
  §10.2: la somma degli stem deve rifare il mix. Uno stem che supera 0 dBFS
  (succede anche da un master normale: due componenti in fase, o il residuo
  `other`) satura in scrittura e la somma non torna più. Riprodotto a
  +12 dBFS; oggi nessun avviso. Scelte:
  A) WAV in float 32 bit solo per i job con uno stem oltre 0 dBFS, più un
     avviso; FLAC (che il float non lo fa) resta a 24 bit con l'avviso.
     L'invariante regge; file +33%; ogni DAW di §7.2.1 legge WAV float.
  B) Sempre 24 bit, più un avviso "stem saturato" (il picco è già nel
     manifest). Minimo, ma la somma non torna su quei campioni.
  C) Abbassare il guadagno di tutti gli stem: vietato da §5.7 regola 5.
  Raccomandazione: **A** (è l'unica che tiene l'invariante, cuore di §10.2).
  FATTO 2026-12-02 l'avviso, che serve sia ad A sia a B: "warn.clipped" per
  ogni stem con picco oltre 0 dBFS (test_pipeline_fake.py::
  test_stem_over_full_scale_warns, falliva prima). Suite: win 1278 passed/4 skipped, legacy 1270/12.
  SCELTA dell'utente 2026-12-03: **A**. `fase4/da-float32` unito in questo
  branch (615abcd).
- **D-b, MP3 con intestazione Xing che mente.** libsndfile si fida del
  conteggio dei frame: se è in eccesso un file di 2 s esce "troppo lungo",
  se è in difetto l'audio si accorcia senza avviso (88200 → 43272 campioni).
  Nessun crash. Il FFmpeg LGPL che impacchettiamo decodifica già l'MP3
  (decoder mp3/mp3float) e conta i frame veri. Scelte:
  A) MP3 sempre dal FFmpeg impacchettato (cambia §5.7 regola 1); un
     processo in più per file MP3.
  B) libsndfile come ora, ma se la durata non torna con quella del FFmpeg
     si ridecodifica con FFmpeg: tocca solo i file guasti, più codice.
  C) Lasciare così, documentato.
  Raccomandazione: **A** (più semplice di B e corretta per costruzione).
  RIVISTA 2026-12-02 dopo la prova (N4): A NON è corretta per costruzione.
  Con l'MP3 sempre dal FFmpeg dell'app, misurato sul dev-box:
  - conteggio Xing dimezzato: lunghezza giusta (88200) ma FFmpeg taglia il
    padding finale dove l'intestazione dice che finisce il brano, cioè a
    metà (campione 43272): da lì l'audio è sfasato. Peggio di oggi, perché
    non si vede dalla lunghezza;
  - conteggio raddoppiato: FFmpeg e libsndfile danno lo stesso (88751, il
    padding del codificatore resta in coda, 12 ms): nessun guadagno;
  - tag ID3 con la dimensione non syncsafe: FFmpeg non trova l'intestazione
    LAME e non toglie il ritardo del codificatore (91008 campioni, silenzio
    in testa), dove libsndfile oggi legge giusto (test esistente
    test_mp3_behind_a_huge_or_broken_id3_tag_reads_whole[not_syncsafe]).
  Branch `fase4/db-mp3-ffmpeg` quindi non pubblicato. Nuova
  raccomandazione: **C** (documentato: solo MP3 con intestazione guasta,
  nessun crash, e oggi il caso "in eccesso" costa 12 ms di coda), oppure
  una B ridotta a un avviso ("lunghezza dell'MP3 incerta") quando FFmpeg e
  libsndfile non concordano di più di un frame, che costa una decodifica
  in più per ogni MP3.
  SCELTA dell'utente 2026-12-03: **C**. Nessun codice; la voce è nella
  tabella Troubleshooting del README (rifare il file o convertirlo in WAV).

## Da verificare sulla macchina vera

- macOS e Linux: nessun blocco di questa fase è stato eseguito lì.
- Sul Mac (e su Linux): `make dev`, `make build`, poi `make test-machine`;
  riportare packaging/build/machine-report-<profilo>.txt. Da guardare in
  particolare: il picco di RAM del brano da 29 minuti col modello vero sul
  Mac Intel da 8 GB (test_soak per ora misura solo su Windows).

## Piano notturno 2-3 dicembre (l'utente: tutto l'uso fino alle 08:00)

Tre finestre: ~21:20-02:20, ~02:20-07:20, 07:20-08:00. In ordine, un pezzo
alla volta, ognuno col suo test che fallisce prima, suite intere e push:

1. FATTO T3c (mutmut su assemble/passes, in corso) e avviso di saturazione (fatto,
   da committare dopo le suite).
2. N1 Test lenti veri su Windows: `-m slow` (Demucs vero su CPU, scarica i
   pesi la prima volta) su win e legacy, in background. Riga "Test lenti" di
   RELEASE_READINESS da STATICO a ESEGUITO per win-x64.
   FATTO 2026-12-03: win 9 passed, legacy 9 passed (il test del 6s era
   saltato perché il Python dello Store di .venv-legacy vede un
   %LOCALAPPDATA% privato senza quei pesi: copiati lì, rilanciato, verde).
3. N2 Installer sul dev-box: compilare con ISCC dall'exe del worktree,
   installare in silenzio in una cartella di prova, --selftest sull'app
   installata, disinstallare, nessun residuo. Solo cartelle di prova.
   FATTO 2026-12-02: installer 137,7 MiB, verify_windows_installer.py senza
   --matrix in una cartella con spazi e accenti: COLLAUDO RIUSCITO,
   INSTALLER COLLAUDATO, nessun residuo. ISCC va lanciato con RAM libera
   (con WSL e un gioco aperti dava "Out of memory").
4. N3 Branch `fase4/da-float32` (da fase4/audit-e-test): opzione A di D-a,
   WAV float 32 bit quando uno stem supera 0 dBFS. Pushato, NON unito.
   FATTO 2026-12-02: 47ca71d su `fase4/da-float32`. Tutto il brano in WAV
   float quando uno stem supera 0 dBFS, manifest bit_depth 32, FLAC a 24
   bit con l'avviso; regola 4 di BUILD_SPEC e README aggiornati sul branch.
   Test test_wav_over_full_scale_goes_float_and_still_adds_up (falliva
   prima). Suite sul branch: win 1281 passed/4 skipped, legacy 1273/12.
5. N4 Branch `fase4/db-mp3-ffmpeg`: opzione A di D-b, MP3 dal FFmpeg
   impacchettato. Pushato, NON unito.
   PROVATO 2026-12-02 e scartato: A introduce due regressioni (vedi D-b);
   test e misure nella nota di D-b, branch non pubblicato.
6. N5 Branch `fase4/stem-su-disco` (prototipo): stem scritti su disco per
   blocco invece che tenuti interi in RAM; misurare il picco del brano da
   29 minuti (oggi 3,6 GB). Unito il 2026-12-03 su scelta dell'utente (0581071).
   FATTO 2026-12-02 (prototipo): 30511dd su `fase4/stem-su-disco`. Nei
   passaggi a blocchi gli stem si ricompongono in un file temporaneo
   mappato (np.memmap) invece che in RAM. Soak 29 minuti, stessa macchina,
   uno dopo l'altro: memoria privata del worker 3893 MB senza, 1774 MB con
   (-54%), 62 s invece di 51. Test: accumulatore su disco che non lascia
   file; tetto del soak abbassato a 2560 MB (misurato prima di abbassarlo,
   col tetto nuovo non ancora rilanciato). Suite sul branch: win 1279/4,
   legacy 1271/12. Rischio da chiudere prima di unire: lo spazio dei file
   temporanei non è nel controllo di spazio, e su macOS/Linux un disco
   pieno durante la scrittura di un file mappato dà SIGBUS invece di un
   errore.
   CHIUSO in parte 2026-12-03 sullo stesso branch: gli accumulatori vanno
   su file solo se la cartella temporanea ne contiene due volte la
   dimensione (posto anche per gli stem scritti dopo), altrimenti restano
   in RAM come oggi; test test_block_stems_go_to_disk_only_if_the_temp_
   volume_has_room. Resta: se un altro programma riempie il disco durante
   il job, macOS/Linux danno ancora SIGBUS (shortcut nel codice). Il soak
   con il tetto a 2560 MB vuole ~5 GB liberi in TEMP: con 3 GB liberi il
   worker si è fermato con "disco pieno" pulito (prima della guardia) e
   ora resterebbe in RAM. Suite: win 1280/4, legacy 1272/12.
7. Alla fine: RELEASE_READINESS e riepilogo per l'utente (cosa c'è su
   ciascun branch, numeri, cosa scegliere).

## Prima pre-release di prova (2026-12-04)

release.yml gira anche sui branch `pacchetti/**` e lascia una bozza di
pre-release; pubblicarla resta un click umano. Undici giri per arrivare al verde,
ognuno con un difetto vero e il suo test: minimo macOS (libomp/numpy a 14 →
arm64 da macOS 14; sox di torchaudio a 12 → escluso dal bundle Intel, libc++
tenuta per libtorchaudio.so), `CON.wav` che su Windows Server 2022 è la console
(caso saltato lì), "Apri con" senza `QT_QPA_PLATFORM=offscreen`, impronta dei
modelli misurata subito prima della disinstallazione, cartella di prova con i
nomi lunghi al posto dei corti 8.3 del runner. Release #11 verde su b1d9cfd,
pubblicata col via dell'utente come `prova-b1d9cfd`. README e documentazione per
l'utente portati su main (979ff9c, solo documentazione); sito su GitHub Pages
dal branch `gh-pages`.

## Prossimo passo

Prima delle suite, nel worktree: copiare packaging/ffmpeg/out dalla cartella
principale (non versionato), altrimenti ~88 test FFmpeg vengono saltati.
Con C: quasi pieno, lanciare le suite con `--basetemp` in una cartella da
cancellare dopo (il disco virtuale di WSL cresce e non si restringe).

Scelte dell'utente del 2026-12-03: D-a = A (unito, 615abcd), D-b = C
(documentato nel README), N5 unito (0581071). Suite dopo le unioni: win 1303 passed/4 skipped, legacy 1295/12.
E1 fatto (integrate/v3 = questo branch). Restano le prove sulla macchina
vera (vedi sopra) e le prove a mano di docs/RELEASE_READINESS.md. Main
non si tocca senza il via dell'utente.
CI del branch: ultima letta #149 su eac4d67 (dopo le unioni), verde. Dipendenze dev
approvate il 2026-12-02: una per volta col loro blocco (pyproject extra dev
+ THIRD_PARTY_NOTICES).
