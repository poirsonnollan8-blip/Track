# Système de suivi opérationnel (Police) - Version HTML

Ce projet fournit une **application web HTML locale** pour le suivi d'incidents,
d'enquêtes et d'assignations d'agents.

> ⚖️ Le prototype est limité à la gestion de dossiers et au partage explicite d'un dossier. Il n'inclut pas d'accès distant à une caméra ni de surveillance intrusive.

## Fonctionnalités

- Interface HTML pour créer et consulter des dossiers.
- Affectation d'un agent responsable.
- Mise à jour de statut (`ouvert`, `en_cours`, `clos`).
- Ajout de notes horodatées.
- Journal d'audit des actions.
- Persistance locale en JSON (`data/store.json`).
- Création d'un lien de partage temporaire de dossier.
- Import d'un dossier reçu via un lien de partage.

## Lancer l'application HTML

```bash
python3 app.py --host 127.0.0.1 --port 8000
```

Puis ouvrir: `http://127.0.0.1:8000`

## Tests

```bash
python3 -m unittest discover -s tests -v
```
