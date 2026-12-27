# Changelog

Formato [Keep a Changelog](https://keepachangelog.com/it/1.1.0/), in italiano, col perché.

## [2.17.0] agente PVE, [2.19.1] agente PBS — 2026-12-27

### Corretto
- **`PVE_BACKUP_JOB` porta tutte le VM del lavoro**, con `backup_recent` (vero, falso, nullo se lo storage non si legge) e
  l'elenco `vms_without_backup`. Partivano solo le VM con un backup nelle ultime ore: un lavoro in cui non ne riusciva
  nessuno non mandava niente, e uno in cui ne riusciva una su dieci era «success» con una VM. Lo stato viene dalle VM:
  «failed» se non ne ha nessuna o se una verifica è fallita, «warning» se ne manca qualcuna. «Recente» segue la
  pianificazione: un lavoro del sabato non risulta mancato il lunedì.
- **Un backup con la verifica fallita è «failed»**: la data, che c'è sempre, si guardava per prima.
- **PBS: un task finito con un errore qualsiasi è «failed»**, anche se il testo non contiene «error» (per esempio
  «connection timed out»); «warning» resta per `WARNINGS: n`.

## [2.16.4] agente PVE — 2026-12-26

### Corretto
- L'esito dei backup si legge da `status`, dove l'elenco dei task di Proxmox lo tiene davvero, e non
  da `exitstatus`, che lì non c'è: un backup riuscito e uno fallito uscivano tutti e due «warning».
- Il rapporto giornaliero conta i task finiti. Teneva solo quelli con `status` uguale a «stopped»,
  che nell'elenco non compare mai: diceva zero lavori e «success» anche con backup falliti.
- La funzione è quella di ProxReporter, dove lo stesso difetto è stato corretto il 05/10.

## [2.17.0] agente PBS — 2026-10-20

### Aggiunto
- `pbs_monitor.py --prova`: prova l'API del PBS col token e la connessione TCP al syslog; esce 2
  (API) o 3 (syslog) se non vanno, 0 se va tutto. È la prova finale del comando unico di DA-Link:
  il monitor esce sempre 0 perché ogni raccolta e ogni invio scrivono l'errore nel log e
  continuano, quindi un token sbagliato non si vedeva all'installazione.

### Cambiato
- Le chiamate all'API del PBS hanno un timeout di 30 secondi (prima nessuno: una raccolta poteva
  restare appesa).
