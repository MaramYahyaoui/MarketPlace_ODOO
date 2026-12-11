# Seconde Vie - Marketplace de produits d'occasion (Odoo 18)

Module Odoo 18 (Community ou Enterprise) : site e-commerce de seconde main avec 3 rôles
(Admin, Fournisseur, Client) et chatbot. Vos 7 fichiers Excel sont intégrés dans `data/` et chargés à l'installation.

## Installation
1. Copiez le dossier `second_hand_marketplace` dans le dossier d'addons d'Odoo (ex. `/opt/odoo/custom-addons`).
2. Vérifiez que ce dossier figure dans `addons_path` de `odoo.conf`, puis redémarrez Odoo.
3. Mode développeur > Applications > **Mettre à jour la liste des applications**.
4. Cherchez **Seconde Vie** et cliquez sur **Activer**.
   Ou en ligne de commande : `odoo -d MA_BASE -i second_hand_marketplace --stop-after-init`

Utilisez de préférence une **base neuve** (ou une base sur laquelle vous n'avez pas déjà importé ces fichiers Excel),
sinon vous aurez des doublons de catégories, produits et clients.

Dépendances (installées automatiquement) : website_sale, website_sale_delivery, website_sale_stock,
sale_management, stock, delivery, crm.

## Comptes de démonstration (à changer avant la production)
| Rôle | Identifiant | Mot de passe |
|---|---|---|
| Admin marketplace | admin@secondevie.tn | Admin#SecondeVie18 |
| Fournisseur 1 (électronique) | fournisseur1@secondevie.tn | Fournisseur#1Tech |
| Fournisseur 2 (mode) | fournisseur2@secondevie.tn | Fournisseur#2Mode |
| Fournisseur 3 (maison, beauté) | fournisseur3@secondevie.tn | Fournisseur#3Maison |
| Fournisseur 4 (sport) | fournisseur4@secondevie.tn | Fournisseur#4Sport |
| Client | client@secondevie.tn | Client#SecondeVie18 |

## Les 3 rôles
- **Admin** (groupe *Administrateur marketplace*) : menu **Marketplace** dans le backend : annonces à valider,
  fournisseurs, commandes, ventes par fournisseur (commission et net), prospects CRM, conversations du chatbot.
- **Fournisseur** (utilisateur Portail + groupe *Fournisseur*) : après connexion il arrive sur `/my/supplier` :
  tableau de bord, mes annonces, création / modification d'annonce (photo, état, prix neuf, stock, garantie), mes ventes.
  Chaque annonce créée ou modifiée passe en *En attente* et n'est publiée qu'après validation de l'admin.
- **Client** : visiteur ou utilisateur Portail standard (panier, commande, `/my/orders`).

Pour créer un nouveau fournisseur : Contacts > cocher *Fournisseur marketplace* sur la société, puis l'inviter au portail
et lui ajouter le groupe *Marketplace Seconde Vie / Fournisseur* (Paramètres > Utilisateurs).
Les candidatures reçues via `/devenir-fournisseur` arrivent dans le CRM avec l'étiquette *Candidature fournisseur*.

## Site web
`/` accueil, `/shop` boutique, fiche produit avec bloc « Fiche occasion », `/comment-ca-marche`, `/devenir-fournisseur`.
Le menu du site est remplacé à l'installation (Accueil, Boutique, Comment ça marche, Vendre chez nous, Contact).
Le design est dans `static/src/scss/marketplace.scss` ; le texte des pages dans `views/website_templates.xml`.

## Chatbot multilingue (v1.1)
Widget en bas à droite du site : `static/src/js/chatbot.js` (interface) + `controllers/chatbot.py` (cerveau).
- **Langues** : français, arabe standard, darija tunisienne (écriture arabe **et** arabizi : « n7eb telifoun », « 9adech el livraison »).
  La langue est détectée automatiquement message par message ; le visiteur peut aussi la forcer avec les boutons Auto / FR / العربية / دارجة.
  L'interface passe en mode droite-à-gauche (RTL) pour l'arabe et la darija.
- **Il sait faire** : chercher un produit (mot-clé, « comme neuf », budget : « laptop اقل من 2000 »), livraison et tarifs,
  paiement, garantie et état, comment ça marche, devenir fournisseur, suivi de commande (client connecté), demande de rappel (crée un lead CRM).
- **Où modifier** (tout est commenté en tête de `controllers/chatbot.py`) :
  `T` = phrases de réponse, `KW` = mots qui déclenchent un sujet, `SYN_GROUPS` = synonymes de produits (ex. « تلفون » = smartphone),
  `DZ_AR` / `DZ_LATIN` = indices de détection de la darija. Ajouter une langue : ajouter sa clé dans `LANGS`, `T`, `CONDITION`, `STATE`, `QUICK` et `UI` (JS).
- **Suivi** : Marketplace > Conversations chatbot (colonne Langue, filtre « Questions non comprises ») pour enrichir les mots-clés.
- Les textes en darija sont une première version à faire relire par un locuteur natif.

## Ce que fait l'installation avec vos données
- 10 catégories (+ catégories e-commerce), 39 produits, 200 clients, 4 modes de livraison, 120 leads CRM.
- Stock initial (fichier 05) appliqué à WH/Stock ; 400 commandes (fichier 06) importées avec leur statut et leur date.
- Les fichiers n'ont ni fournisseur, ni état, ni photo : le module répartit les produits entre 4 fournisseurs par catégorie,
  attribue un état et une garantie, un prix neuf de référence (prix barré) et génère une image provisoire par produit.
  Remplacez-les par vos vraies données et photos.
- La société passe en TND si aucune écriture comptable n'existe déjà.

## Après installation
- Paramètres > Langues : ajoutez le français pour l'interface standard d'Odoo.
- Site web > Configuration > Paiement : activez le ou les modes de paiement voulus.
- Les produits à stock 0 s'affichent « Vendu » et ne sont pas commandables (modifiable par produit).


## Stock (v18.0.1.2.0)
* Le site affiche le stock sur la boutique, les cartes et la fiche produit : « En stock », « Plus que N en stock » (3 ou moins), « Rupture de stock » (bandeau rouge).
* Stock = quantité libre (en stock moins les réservations des commandes confirmées). À 0 : article retiré du panier, commande et paiement impossibles.
* Mise à jour d'une base existante : `-u second_hand_marketplace` (le script migrations/18.0.1.2.0 règle les produits existants).
* Les livraisons des commandes importées sont annulées à l'installation pour ne pas réserver le stock.
