# Word du dossier de cadrage

Les Markdown de `docs/sigrh/` font foi. Les Word se régénèrent depuis eux :

```powershell
.\docs\sigrh\word\actualiser.ps1
```

Il faut Word et `uv` sur le poste, et aucun de ces documents ouvert. Tous les documents partent du même modèle
(`modele/modele-cadrage.docx`, repris du dossier e-MINADERPV : page de garde, fiche de contrôle, styles, en-tête
et pied de page). Le corps est reconstruit depuis le Markdown ; la version et la date viennent de l'en-tête du
Markdown ; l'intitulé, l'objet, les documents liés et la diffusion se règlent dans `DOCS`, en tête de `generer_word.py`.

Les guides CAD-08 et CAD-09 et le cas d'usage CAD-12 sont aussi exportés en PDF.
Les documents 05 (backend) et 07 (conventions) restent en Markdown.

Réserve : le modèle contient encore les armoiries et la mise en forme d'e-MINADERPV ; le logo est remplacé par
`client/public/logo.png`. Vérifier la page de garde (décision ouverte).

## Où sont les fichiers générés

Les `.docx` et `.pdf` ne sont plus suivis dans le dépôt (45 Mo, audit D3) : le Markdown est la source. Les versions du 19 décembre 2026 sont archivées dans `..\SIGRH-archives\word`. Pour les produire de nouveau, lancer `generer_word.py` (ils sont ignorés par Git) ; ceux à remettre au client se publient à part (espace documentaire ou *release*).
