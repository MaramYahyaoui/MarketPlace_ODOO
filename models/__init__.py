"""Charge les extensions de modèles de la marketplace pour leur enregistrement dans Odoo."""
from . import res_partner      # Fournisseurs marketplace et informations associées aux contacts.
from . import product_template  # Champs, disponibilité et workflow de validation des produits.
from . import sale_order_line # Calcul de la commission marketplace et du revenu fournisseur sur les ventes.    
from . import chatbot_log # Historique des échanges du chatbot.
from . import stock_quant # Synchronisation des bandeaux produit lors des changements de quantités en stock.
from . import stock_move # Synchronisation des bandeaux après les changements d'état des mouvements de stock.

