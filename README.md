# Assistant documentaire industriel

Un assistant qui répond aux questions des techniciens à partir des documents d'une entreprise.
Chaque réponse cite son document et sa page. Quand les documents ne contiennent pas la réponse,
il le dit au lieu d'inventer.

> L'entreprise, les documents, les machines et les utilisateurs sont **fictifs**.

![Réponse avec source et page PDF ouverte](docs/screenshots/documents.png)

## Ce qu'il fait

- **Recherche hybride** : vecteurs (BGE-M3, en local) et plein texte, fusionnés par RRF.
- **Réponses citées** : chaque `[n]` est vérifié par du code ; `[1]` ouvre le document à la page.
- **Droits par espace** : le filtre fait partie de la requête SQL, calculé depuis la base à
  chaque question.
- **Agent LangGraph** : graphe fixe, une seule reformulation, puis refus si les preuves manquent.
- **Serveur MCP** : trois outils en lecture seule (machines, historique, recherche), protégés par
  jeton, utilisables par l'agent et par un client externe.

| Question sur les machines | Question hors documents |
| --- | --- |
| ![Outil MCP](docs/screenshots/equipement.png) | ![Refus](docs/screenshots/refus.png) |

## Architecture

```mermaid
flowchart TB
  web["web<br/>React + TypeScript"] -->|JWT| api["api<br/>Spring Boot"]
  api -->|HTTP + SSE| ai["ai<br/>FastAPI + LangGraph"]
  api --> files[("fichiers")]
  files --> worker["worker<br/>Docling"]
  worker -->|embeddings| ai
  ai -->|MCP| mcp["mcp<br/>outils en lecture seule"]
  mcp -->|recherche| ai
  ext["client MCP externe"] -->|jeton| mcp
  api --> pg[("PostgreSQL + pgvector")]
  worker --> pg
  ai --> pg
  mcp --> pg
```

Java 21, Spring Boot 4.2, Python 3.12, FastAPI, LangGraph, MCP, PostgreSQL 17 avec pgvector,
React, Docker Compose.

## Démarrer

Prérequis : Docker avec Docker Compose, environ 8 Go de mémoire et 15 Go de disque.

```bash
docker compose up -d
```

Le premier démarrage télécharge les modèles (plus de 2 Go). Puis ouvrir http://localhost:3000.

| Compte | Accès |
| --- | --- |
| `admin@demo.example` | les trois espaces |
| `technicien@demo.example` | Maintenance |
| `qualite@demo.example` | Qualité et Maintenance |

Mot de passe de démonstration : `demo-local-only`. Les valeurs par défaut de `compose.yaml` sont
réservées à un poste local : les changer dans `.env` (voir `.env.example`) avant tout autre usage.

Aucune clé n'est nécessaire : par défaut `LLM_FAKE=true`, un modèle **simulé** qui recopie le début
du premier passage. Pour un vrai modèle (toute API compatible OpenAI), renseigner `LLM_FAKE=false`,
`LLM_BASE_URL`, `LLM_API_KEY` et `LLM_MODEL` dans `.env`.

Client MCP externe :

```bash
docker compose exec mcp python -m mcp_service.demo P-204
```

## Résultats

**Résultats provisoires** : les questions ont été rédigées avec une IA et ne sont pas encore
relues. Chaque chiffre vient d'une exécution enregistrée dans [`eval/results/`](eval/results/)
(29 décembre 2026).

### Recherche (30 questions dont la réponse est dans les documents)

| Variante | Recall@5 | p95 de la recherche |
| --- | --- | --- |
| A : vecteurs seuls | 30/30 | 137 ms |
| B : hybride | 30/30 | 130 ms |
| C : hybride et reranker | non mesurée | |

**À lire avec prudence** : le corpus est petit (14 documents, 52 passages, et la recherche est
limitée à un espace). Un score de 100 % montre que la chaîne fonctionne, pas qu'elle tiendrait sur
un grand corpus. Il ne permet pas non plus de départager A et B.

### Réponses (50 questions, LLM simulé, variante B)

| Mesure | Résultat |
| --- | --- |
| Refus corrects (hors documents) | 8/10 |
| Faux refus (réponse présente) | 1/30 |
| Outil machine correct (arguments et valeur) | 10/10 |
| Fidélité de la réponse | non mesurée (demande un vrai modèle) |

Le seuil de refus (0,5562) est choisi sur 20 questions de calibration, différentes de celles
ci-dessus. Avec un LLM simulé, ces chiffres mesurent la recherche, le seuil et le graphe, pas la
qualité d'un modèle. La latence et le coût en jetons d'un vrai modèle ne sont pas mesurés.

## Limites connues

- **Question combinée** (« P-204 vibre : qu'est-ce qui a déjà été fait, et que dit le manuel ? ») :
  avec le LLM simulé, la réponse ne cite que les données machine. La question entière est trop
  éloignée des passages (similarité 0,50 sous le seuil 0,56). Le test navigateur correspondant
  échoue ; il est conservé tel quel.
- Le reranker et l'évaluation avec un vrai modèle n'ont pas été exécutés.
- Pas d'OCR : un PDF scanné est refusé.
- La vérification des citations prouve qu'une source existe, pas qu'elle soutient la phrase.
- Jetons MCP fixes et pas de limite sur les tentatives de connexion : suffisant pour une démo,
  pas pour la production.

## Tests

```bash
bash scripts/ci.sh      # lint et tests Java, Python et React, dans des conteneurs
bash scripts/e2e.sh     # navigateur (Playwright), pile démarrée
```

Dernière exécution locale (29 décembre 2026) : Java 9/9, Python 39 réussis et 1 ignoré (lecture
Docling, hors de ce script), React 5/5, navigateur 4/5 (voir les limites).

## Décisions et explications

- [`docs/adr/`](docs/adr/) : les choix principaux, avec leur conséquence.
- [`docs/WALKTHROUGH.md`](docs/WALKTHROUGH.md) : le trajet d'une question, fichier par fichier.
- [`docs/SPEC.md`](docs/SPEC.md) : la spécification.

