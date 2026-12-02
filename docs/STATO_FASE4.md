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
- [ ] **T4c** Annulla 50 volte di fila e durante il caricamento del modello;
  cartella d'uscita in sola lettura o cancellata a metà.
- [ ] **T4d** Acceleratore che fallisce a metà job e memoria esaurita
  simulata; due istanze dell'app insieme.
- [ ] **T2a** Corpus di lunghezze limite: 0 e 1 campione, segmento ±1,
  29:59/30:00/30:01 (stima, senza decodificare 30 minuti se si può).
- [ ] **T2b** Segnali estremi: DC, clipping oltre 0 dBFS, impulso singolo,
  rumore a fondo scala: invariante e lunghezza rispettate.
- [ ] **T2c** File rotti in modo sistematico: troncati, estensione sbagliata,
  ID3 enormi o corrotti, MP3 VBR e CBR: sempre un errore di §10.1, mai crash.
- [ ] **T7a** Nomi d'uscita: traversal, caratteri vietati, unicode, emoji,
  percorsi lunghi Windows.
- [ ] **T7b** Pesi: hash verificato prima del caricamento (giro veloce);
  download solo HTTPS con certificati; nota sul rischio dei file malevoli
  verso il FFmpeg LGPL.
- [ ] **T1a** Pianificatore enumerato per intero (itertools.product su stem ×
  preset × opzioni): modello, passate esatte, nessuna passata superflua.
- [ ] **T1b** Hypothesis su model, manifest, naming, protocollo (andata e
  ritorno). Chiedere prima: dipendenza dev nuova + THIRD_PARTY_NOTICES.
- [ ] **T5a** Test a stati sulla UI (sequenze casuali di drop, separa,
  annulla, indietro, nuovo drop, chiusura) col worker finto.
- [ ] **T5b** Verificare pseudo-lingua +40% e scala 100/150/200% in
  test_ui_density/test_ui_access; aggiungere solo ciò che manca.
- [ ] **T3** Mutation testing sui moduli puri (≥ 90%). Chiedere prima:
  mutmut è una dipendenza nuova e non gira su Windows nativo (WSL o CI).
- [ ] **T8a** Suite 50 volte in ordine casuale (pytest-randomly/repeat,
  chiedere prima), in background; ogni instabile reso deterministico.
- [ ] **T8b** Soak col worker finto: batch di 20 brani e brano da 29 minuti,
  marker `soak`, RSS/file aperti/processi figli monitorati.
- [ ] **T6** RAM limitata (Job Object 4 e 8 GB), 2 core, disco lento su
  Windows; stima onesta e niente swap. Linux/macOS: da verificare sulla
  macchina vera.
- [ ] **T9** Sottoinsieme di T2 e T4 contro l'exe PyInstaller (marker
  `frozen`); batteria Mac lanciabile con un comando (da eseguire sul Mac).
- [ ] **C1** Copertura dei rami (≥ 90% su model/ engine/ worker/ export/,
  inferenza esclusa): misura, poi aggiungi in coda i blocchi che servono.
- [ ] **D1** Fase 5: verifica avversaria in sola lettura, poi
  docs/RELEASE_READINESS.md.
- [ ] **E1** Unione di fase4/audit-e-test in integrate/v3 e push (non in
  main). Chiedere prima.

## Da verificare sulla macchina vera

- macOS e Linux: nessun blocco di questa fase è stato eseguito lì.

## Prossimo passo

Prima delle suite, nel worktree: copiare packaging/ffmpeg/out dalla cartella
principale (non versionato), altrimenti ~88 test FFmpeg vengono saltati.

T4c: annulla 50 volte di fila e durante il caricamento del modello; cartella
d'uscita in sola lettura o cancellata a metà (bridge + worker finto). Nota: T1b, T3,
T8a e C1 chiedono dipendenze dev nuove (Hypothesis, mutmut,
pytest-randomly/repeat, pytest-cov): chiedere all'utente prima.
