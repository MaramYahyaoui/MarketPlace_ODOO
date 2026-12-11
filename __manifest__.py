{
    'name': 'Seconde Vie - Marketplace de produits d\'occasion',
    'version': '18.0.1.2.1',
    'category': 'Website/Website',
    'summary': 'Site e-commerce de vente de produits de seconde main avec 3 rôles (Admin, Fournisseur, Client) et chatbot',
    'description': """
Marketplace de produits d'occasion (type Dabchy) pour Odoo 18
=============================================================
* 3 rôles : Administrateur marketplace, Fournisseur (portail), Client (portail / public)
* Site web complet : accueil, boutique, fiche produit "occasion", comment ça marche, devenir fournisseur
* Espace fournisseur : tableau de bord, mes annonces, ajout / modification, ventes et commissions
* Validation des annonces par l'administrateur avant publication
* Chatbot intégré : recherche de produits, livraison, suivi de commande, capture de leads CRM
* Données importées depuis vos fichiers Excel (catégories, produits, clients, livraison, stock, commandes, leads)
""",
    'author': 'Seconde Vie',
    'license': 'LGPL-3',
    'depends': [
        'base', 'web', 'mail', 'portal', 'website', 'website_sale',
        'website_sale_stock', 'sale_management',
        'stock', 'delivery', 'crm',
    ],
    'data': [
        'security/marketplace_security.xml',
        'security/ir.model.access.csv',
        'data/categories.xml',
        'data/suppliers.xml',
        'data/customers.xml',
        'data/delivery.xml',
        'data/products.xml',
        'data/leads.xml',
        'data/users.xml',
        'data/cron.xml',
        'views/product_views.xml',
        'views/partner_views.xml',
        'views/chatbot_views.xml',
        'views/menus.xml',
        'views/website_templates.xml',
        'views/portal_templates.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'second_hand_marketplace/static/src/scss/marketplace.scss',
            'second_hand_marketplace/static/src/js/chatbot.js',
        ],
    },
    'post_init_hook': 'post_init_hook',
    'installable': True,
    'application': True,
    'icon': '/second_hand_marketplace/static/description/icon.png',
}
