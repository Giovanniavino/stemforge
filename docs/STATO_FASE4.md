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
- [ ] **B0** Inventario della Fase 4 (T1-T9 in
  C:\slicer-_Tp-Mix\PROMPT_StemForge_multipiattaforma.md): per ogni T, cosa
  c'è già (marker slow/fuzz/chaos/soak/frozen/perf, file in tests/) e cosa
  manca. Scrivilo in docs/TEST_REPORT.md e aggiungi in coda un blocco per
  ogni buco, già piccolo, nell'ordine T4, T2, T7, T1, T5, T3, T8, T6, T9.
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

B0: inventario T1-T9 (C:\slicer-_Tp-Mix\PROMPT_StemForge_multipiattaforma.md,
solo la sezione della Fase 4) contro i marker in pyproject.toml e i file in
tests/; scrivere docs/TEST_REPORT.md e un blocco in coda per ogni buco.
