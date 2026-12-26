# Changelog

Formato [Keep a Changelog](https://keepachangelog.com/it/1.1.0/), in italiano, col perché.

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
