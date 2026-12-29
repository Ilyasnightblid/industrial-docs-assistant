# Le trajet d'une question, fichier par fichier

Exemple : « P-204 vibre : qu'est-ce qui a déjà été fait, et que dit le manuel ? »

## 1. Navigateur (`web/`)

- `src/Chat.tsx` : `submit` crée la conversation au besoin puis appelle `api.ask`.
- `src/api.ts` : envoie un `POST` avec `fetch` et lit la réponse comme un flux. `EventSource`
  ne convient pas : il ne sait envoyer ni `POST` ni en-tête `Authorization`.
- `nginx.conf` : relaie `/api/` vers `api`, sans mise en tampon.

## 2. API métier (`api/`, Spring Boot)

- `security/SecurityConfig.java` : vérifie le jeton JWT.
- `chat/ChatController.java` : vérifie que la conversation appartient à l'utilisateur, applique
  la limite de débit, puis calcule les espaces autorisés **depuis la base, à chaque question**
  (`space/SpaceAccess.java`). Le navigateur ne les envoie jamais.
- `chat/AiClient.java` : appelle `ai` sur `/internal/chat` avec le jeton de service.

## 3. Service IA (`ai/`, FastAPI et LangGraph)

- `main.py` puis `chat.py` : lancent le graphe et transforment ses messages en événements SSE.
- `graph.py`, dans l'ordre :
  1. `analyse` : un appel au LLM dit s'il faut chercher dans les documents, consulter les
     équipements (code `P-204`, dates) ou refuser. Réponse illisible : recherche simple.
  2. `route` : choisit les branches. Ici, les deux, en parallèle. La branche équipements
     n'existe que si l'utilisateur peut lire l'espace Maintenance.
  3. `documents` : recherche, puis **une seule** reformulation si le meilleur passage est trop
     faible (seuil sur la similarité cosinus).
  4. `equipment` : appelle les outils MCP.
  5. `generate` : numérote les passages et le résultat d'outil, puis diffuse la réponse.
  6. `verify` : du code simple vérifie que chaque `[n]` désigne un élément envoyé. Sinon la
     réponse est retirée (`retract`) et remplacée par le message de refus.

## 4. Recherche (`ai/src/ai_service/search.py`)

- Vecteurs : BGE-M3 (`embeddings.py`), les 20 plus proches par cosinus.
- Texte : une requête `OR` construite à partir des lexèmes français. `text.py` ajoute le jeton
  `p204` pour que la référence soit retrouvée entière.
- Fusion RRF, 5 passages. Les deux requêtes filtrent sur `space_id`.

## 5. Outils MCP (`ai/.../equipment.py` puis `mcp/`)

- `equipment.py` : `MCPAdapter` de `langchain[mcp]` appelle `get_equipment` puis
  `get_equipment_history`.
- `mcp/src/mcp_service/server.py` : vérifie le jeton. L'identité vient du jeton, jamais d'un
  argument.
- `data.py` : requêtes en lecture seule. Les totaux sont calculés par SQL, pas par le modèle.

## 6. Retour

- `ChatController.relay` retransmet chaque événement au navigateur, puis enregistre la réponse
  et ses sources (`chat/Conversations.java`). Après un `retract`, seul le refus est enregistré.
- `web/src/Answer.tsx` transforme `[1]` en bouton ; `Viewer.tsx` ouvre le document à la page.

## Et avant : l'arrivée d'un document

`document/DocumentController.java` contrôle le droit, le type réel et la taille, puis écrit le
document et une tâche dans la même transaction. `worker/jobs.py` prend la tâche
(`FOR UPDATE SKIP LOCKED`), `parsing.py` lit le fichier avec Docling, `chunking.py` découpe par
section, `ai` calcule les vecteurs, et les passages sont remplacés en une seule transaction.
