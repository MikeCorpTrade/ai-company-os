# ADR-0022 — Audit des profils d'agents sans leur contenu

- **Statut** : Accepté (principe validé par le CEO le 2026-12-31)
- **Date** : 2026-12-31
- **Décideur** : CEO (sur proposition du PO)
- **Précise** : ADR-0021 §8 ; le reste de l'ADR-0021 ne change pas

## Contexte

L'ADR-0021 gardait l'avant/après des champs du profil dans `audit_log`, comme le demande le CA4
d'US-012. Le PO demande que TS-072 ne garde en clair que des métadonnées minimales. Or `audit_log`
ne permet ni correction ni suppression : une donnée personnelle ou un secret saisi par erreur dans
une description y resterait pour toujours.

## Décision

Pour la création et la modification d'un profil, `audit_log` contient :

- l'acteur, la date, l'agent, le `correlation_id` ;
- le **nom** des champs modifiés ;
- la version de l'agent avant et après.

Il ne contient ni la valeur des champs, ni leur empreinte : le hash d'un texte court, comme un nom
ou un poste, se retrouve par essais. Instructions, livrables et messages gardent la règle de
l'ADR-0021 : référence et SHA-256.

Les états, codes de capacité, codes de Business Unit et montants de budget restent en clair : ce sont
des valeurs contrôlées, pas du texte libre.

## Conséquences

- On sait qui a changé quel champ et quand, mais **plus l'ancienne valeur**. Le CA4 d'US-012 (« audit
  avant/après ») n'est plus rempli pour les valeurs : le PO doit adapter son texte.
- La règle s'applique avec TS-072. D'ici là, les logs d'audit gardent l'avant/après actuel : ne
  jamais saisir de secret dans un profil.
- Si l'ancienne valeur devient nécessaire, elle ira dans une table de versions effaçable, comme pour
  les instructions, jamais dans `audit_log`.
