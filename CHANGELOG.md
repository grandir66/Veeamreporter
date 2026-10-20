# Changelog

Formato [Keep a Changelog](https://keepachangelog.com/it/1.1.0/), in italiano, col perché.

## [2.17.0] agente PBS — 2026-10-20

### Aggiunto
- `pbs_monitor.py --prova`: prova l'API del PBS col token e la connessione TCP al syslog; esce 2
  (API) o 3 (syslog) se non vanno, 0 se va tutto. È la prova finale del comando unico di DA-Link:
  il monitor esce sempre 0 perché ogni raccolta e ogni invio scrivono l'errore nel log e
  continuano, quindi un token sbagliato non si vedeva all'installazione.

### Cambiato
- Le chiamate all'API del PBS hanno un timeout di 30 secondi (prima nessuno: una raccolta poteva
  restare appesa).
