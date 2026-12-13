# ADR-0005 — Couche fournisseurs LLM

- **Statut** : Accepté
- **Date** : 2026-12-13
- **Décideur** : CEO (sur proposition du CTO)

## Contexte

Le système doit fonctionner sans GPU, sans Ollama et sans fournisseur payant, et chaque agent doit pouvoir changer de modèle sans modification de code.

## Décision

- Une interface `LLMProvider` (chat, tool-calling, streaming optionnel, mesure des tokens).
- Un adaptateur **OpenAI-compatible** couvre Ollama (`/v1`), llama.cpp server, Groq, OpenRouter, Mistral, etc. D'autres adaptateurs pourront être ajoutés si nécessaire.
- Un routeur choisit le fournisseur selon la configuration de l'agent et de l'environnement, sous le contrôle du Cost Guard (ADR-0007).
- Ollama est un profil Compose optionnel. Aucun modèle n'est téléchargé automatiquement.
- **Point ouvert** : le choix du fournisseur free tier du MVP (TS-030).

## Conséquences

- (+) Portabilité et indépendance vis-à-vis des fournisseurs.
- (−) Le plus petit dénominateur commun OpenAI peut masquer des fonctions propres à certains fournisseurs ; c'est acceptable.
