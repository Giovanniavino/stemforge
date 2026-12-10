# Prontezza al rilascio (BUILD_SPEC §M7)

Stato al 2026-12-02, branch `fase4/audit-e-test`. Ogni criterio dice come
è stato controllato:

- **ESEGUITO**: lanciato davvero, qui, con l'esito scritto accanto;
- **STATICO**: c'è il codice o il test, ma qui non è stato eseguito
  (di solito perché gira solo in CI o su un'altra macchina);
- **A MANO**: va provato da una persona, su una macchina precisa.

Nessuna release è stata pubblicata e main non è stato toccato.

## Verdetto

**Non pronto per il rilascio.** Su Windows il codice e il pacchetto
reggono la batteria eseguita qui: test veloci, test lenti con Demucs vero,
batteria `frozen` sull'exe, installer installato e disinstallato sul
dev-box. Per macOS e Linux la Release #11 di release.yml (run 47317950959, b1d9cfd, branch pacchetti/prova), verde, letta su GitHub Actions il 2026-12-04: build, selftest, batteria `frozen`,
test lenti e controllo del macOS minimo sui runner di GitHub, pacchetti
pubblicati nella pre-release `prova-b1d9cfd`. Restano da fare: le prove
sulle macchine vere (nessun runner ha la GPU Apple né macOS 10.15) e le
prove a mano della checklist. Scelte dell'utente del 2026-12-03, già in
questo branch: stem WAV in float 32 bit quando un picco supera 0 dBFS (FLAC
a 24 bit con avviso), MP3 con intestazione Xing corrotta lasciati così e
documentati nel README, stem dei brani lunghi su disco durante i blocchi.

## Criteri di M7

| Criterio | Profilo | Stato | Dettaglio |
|---|---|---|---|
| Test veloci verdi | win-x64 | ESEGUITO | win (Py3.12, torch 2.10) e legacy (Py3.11, torch 2.2.2) sul dev-box Windows, ultimo giro 2026-12-02 con l'exe costruito nel worktree: win 1253 passed/4 skipped, legacy 1245/12, più l'unico rosso (scansione TLS che leggeva anche packaging/dist) corretto e rilanciato a parte su entrambe (10 passed). 12 giri in ordine casuale (T8a). |
| Test veloci verdi | mac-arm64, legacy-intel, linux-x64 | ESEGUITO (CI) | giro #123 di ci.yml su 2b51229 verde su tutti i job (macos-15, macos-15-intel, ubuntu-24.04, windows-2022, compat legacy e moderno), letto su GitHub Actions il 2026-12-02. Era rossa dal #93 (hypothesis non installato dalla CI), corretto in d40135e. Runner GitHub, non le macchine vere. |
| Test lenti (Demucs vero) verdi | win-x64 | ESEGUITO | 2026-12-03 sul dev-box, `-m slow` con i pesi veri: win 9 passed (5 min 15 s), legacy 9 passed (8 min 54 s, il 6s rilanciato a parte dopo aver copiato i pesi nella cartella privata del Python dello Store, che vede un %LOCALAPPDATA% suo). Pesi veri caricati da compat, sotto-modello uguale all'ensemble, scalabilità del singolo stem. |
| Test lenti (Demucs vero) verdi | mac-arm64, legacy-intel, linux-x64 | ESEGUITO (CI) | `-m slow` nei job di release.yml: Release #11 di release.yml (run 47317950959, b1d9cfd, branch pacchetti/prova), verde, letta su GitHub Actions il 2026-12-04. Runner GitHub, non le macchine vere; `make test-machine` lì non eseguito. |
| Lock valido | tutti | ESEGUITO (CI) | job `locks` di ci.yml (`gen_locks.py --check` e "Lock installabili senza compilare") verde nel giro #152 su integrate/v3 (4102658), letto il 2026-12-03. `make lock-check` sulle macchine vere non eseguito. |
| Lock legacy-intel identico nei pin al campo | legacy-intel | STATICO | pin vincolati (Py3.11, torch/torchaudio 2.2.2, numpy<2, demucs 4.0.1, PySide6 6.4.3); test_ci_compat_stack. Il confronto col Mac mini sul campo è A MANO. |
| Pacchetto costruito | win-x64 | ESEGUITO | PyInstaller 6.22.3 dal worktree, FFmpeg LGPL incluso, 2026-12-02. L'installer Inno Setup compila (test_pkg_windows_compile; una caduta non riprodotta in T8a). |
| Pacchetto costruito | mac-arm64, legacy-intel, linux-x64 | ESEGUITO (CI) | Release #11 di release.yml (run 47317950959, b1d9cfd, branch pacchetti/prova), verde, letta su GitHub Actions il 2026-12-04: DMG arm64 155 MB (minimo macOS 14), DMG Intel 238 MB (sox di torchaudio escluso per restare a 10.15), AppImage 272 MB. |
| `--selftest` verde sull'app | win-x64 | ESEGUITO | test_selftest_offline_passes contro l'exe costruito oggi. |
| `--selftest` sul pacchetto come lo riceve l'utente | win-x64 | ESEGUITO | 2026-12-02 sul dev-box: installer Inno Setup compilato dall'exe del worktree (137,7 MiB), packaging/ci/verify_windows_installer.py in una cartella di prova con spazi e accenti: installazione silenziosa per utente, menu Start, "Apri con" per 12 estensioni senza cambiare le predefinite, app aperta su un wav viva dopo 10 s, --selftest dell'app installata riuscito, disinstallazione pulita (registro, menu Start, cartella), modelli dell'utente intatti. --matrix (cartella predefinita, spazi e accenti, percorso oltre 200 caratteri) eseguito in CI su windows-2025 nella Release #11 di release.yml (run 47317950959, b1d9cfd, branch pacchetti/prova), verde, letta su GitHub Actions il 2026-12-04. |
| `--selftest` e batteria `frozen` | mac, linux | ESEGUITO (CI) | release.yml sul DMG montato e sull'AppImage: Release #11 di release.yml (run 47317950959, b1d9cfd, branch pacchetti/prova), verde, letta su GitHub Actions il 2026-12-04. |
| Batteria `frozen` (T9) | win-x64 | ESEGUITO | 10 passed contro l'exe ricostruito dopo la correzione di allocate_out_dir: selftest, file rotti, m4a nel pacchetto, kill entro 1 s, nomi ostili, cartella di uscita impossibile. |
| Nessun binario Mac oltre il macOS promesso | mac | ESEGUITO (CI) | `make check-min-os` (14.0 arm64, 10.15 Intel): Release #11 di release.yml (run 47317950959, b1d9cfd, branch pacchetti/prova), verde, letta su GitHub Actions il 2026-12-04. Il controllo ha trovato libomp/numpy a 14 (minimo arm64 portato a 14, scelta dell'utente) e sox di torchaudio a 12 (escluso dal bundle Intel). |
| Installare, separare un brano vero, trascinarlo, disinstallare | win-x64 | A MANO | dev-box Windows, utente. |
| DMG Intel sul Mac mini 2012 (come lo zip) | legacy-intel | A MANO | utente, sul Mac mini. |
| DMG arm64 su Apple Silicon, verdetto MPS positivo | mac-arm64 | A MANO | utente, su un Mac Apple Silicon. |
| Drag verso le DAW di §7.2.1 | tutti | A MANO | utente, checklist in docs/daw/. |

## Sul Mac e su Linux: un comando

```
make dev && make build && make test-machine
```

`make test-machine` lancia tutte le famiglie (veloci, compat, slow, chaos,
fuzz, soak, perf, frozen), non si ferma alla prima rossa e scrive il
rapporto in `packaging/build/machine-report-<profilo>.txt`. Se una
famiglia è rossa esce rosso. Il rapporto va riportato su Windows.
Da guardare in particolare: il picco di RAM sul brano da 29 minuti col
modello vero sul Mac Intel da 8 GB. Il test di soak per ora misura solo
su Windows.

## Cosa ha trovato la Fase 4 (Windows)

Bug corretti, ognuno con un test che falliva prima: batch dal secondo
file, cartella a metà dopo un crash, DRM riconosciuto dal nome del file,
calibrazione corrotta, finestra chiusa a metà job, cartella di uscita
in sola lettura o sparita, due job sulla stessa cartella, nomi di
cartella ostili, pesi caricati senza il loader verificato (sicurezza),
limite di RAM del Job Object ignorato, decode del protocollo con un tipo
non stringa, copie intere nella scrittura degli stem (−1,3 GB su 29
minuti), worker appeso con una cartella di uscita che è un file
(regressione di T4d, vista solo contro il pacchetto).

Rischi residui e decisioni aperte: docs/dev/TEST_REPORT.md e docs/dev/STATO_FASE4.md.
