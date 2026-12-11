# -*- coding: utf-8 -*-
"""Évaluation du chatbot Seconde Vie en ligne de commande (sans Odoo, sans base de données).

Usage (depuis le dossier qui contient second_hand_marketplace/) :
    python eval_chatbot.py                      # jeu de test intégré
    python eval_chatbot.py --csv mon_test.csv   # votre propre jeu (colonnes : message,intent,lang)
    python eval_chatbot.py --module C:\\chemin\\vers\\second_hand_marketplace
"""
import argparse, csv, importlib.util, os, sys, types
from collections import Counter, defaultdict


def load_chatbot(module_dir):
    """Charge controllers/chatbot.py en simulant le module odoo."""
    odoo = types.ModuleType('odoo')
    http = types.ModuleType('odoo.http')
    http.Controller = object
    http.route = lambda *a, **k: (lambda f: f)
    http.request = None
    odoo.http = http
    sys.modules.update({'odoo': odoo, 'odoo.http': http})
    pkg = types.ModuleType('shm'); pkg.__path__ = []
    ctl = types.ModuleType('shm.controllers'); ctl.__path__ = []
    main = types.ModuleType('shm.controllers.main'); main.published_domain = lambda: []
    sys.modules.update({'shm': pkg, 'shm.controllers': ctl, 'shm.controllers.main': main})
    ml_path = os.path.join(module_dir, 'controllers', 'intent_ml.py')
    if os.path.exists(ml_path):                       # moteur du modèle entraîné (si présent)
        ml_spec = importlib.util.spec_from_file_location('shm.controllers.intent_ml', ml_path)
        ml_mod = importlib.util.module_from_spec(ml_spec)
        sys.modules['shm.controllers.intent_ml'] = ml_mod
        ml_spec.loader.exec_module(ml_mod)
    else:
        stub = types.ModuleType('shm.controllers.intent_ml'); stub.get_model = lambda path=None: None
        sys.modules['shm.controllers.intent_ml'] = stub
    path = os.path.join(module_dir, 'controllers', 'chatbot.py')
    spec = importlib.util.spec_from_file_location('shm.controllers.chatbot', path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules['shm.controllers.chatbot'] = mod
    spec.loader.exec_module(mod)
    return mod


def predict_intent(bot, ctrl, message):
    """Prédit l'intention d'un message, avec recherche produit ou repli si nécessaire."""
    n = bot.norm(message)
    if hasattr(bot, 'route'):                          # chatbot avec modèle entraîné : modèle puis règles
        intent, _src = bot.route(n)
    else:                                              # ancien chatbot : règles seulement
        intent = bot.classify(n) or bot.social(n)
    return intent or ('product_search' if ctrl._tokens(n) else 'fallback')


# message, intent attendue, langue attendue
TESTS = [
    ("Bonjour", "greeting", "fr"), ("salut", "greeting", "fr"), ("مرحبا", "greeting", "ar"),
    ("aslema", "greeting", "dz"), ("Merci beaucoup", "thanks", "fr"), ("يعيشك", "thanks", "dz"),
    ("au revoir", "bye", "fr"), ("bslema", "bye", "dz"), ("مع السلامة", "bye", "ar"),
    ("Quels sont les frais de livraison ?", "delivery", "fr"), ("chhal el livraison", "delivery", "dz"),
    ("ما هي مدة التوصيل", "delivery", "ar"), ("tawsil 9adech", "delivery", "dz"),
    ("Comment puis-je payer ?", "payment", "fr"), ("كيفاش نخلص", "payment", "dz"),
    ("الدفع بالبطاقة", "payment", "ar"), ("paiement à la livraison possible ?", "payment", "fr"),
    ("Y a-t-il une garantie ?", "warranty", "fr"), ("هل يوجد ضمان", "warranty", "ar"),
    ("dhaman 3andkom", "warranty", "dz"), ("je veux un remboursement", "warranty", "fr"),
    ("Comment ça marche ?", "how", "fr"), ("كيفاش تخدم", "how", "dz"), ("كيف اشتري", "how", "ar"),
    ("kifech nechri", "how", "dz"), ("comment commander", "how", "fr"),
    ("Je veux devenir fournisseur", "sell", "fr"), ("nbi3 produit", "sell", "dz"),
    ("نحب نبيع حاجة", "sell", "dz"), ("كيف أصبح بائعا", "sell", "ar"),
    ("Où est ma commande ?", "tracking", "fr"), ("وين الكوموند متاعي", "tracking", "dz"),
    ("تتبع طلبي", "tracking", "ar"), ("suivi de commande", "tracking", "fr"),
    ("Je veux parler à un conseiller", "human", "fr"), ("نحب نحكي مع مستشار", "human", "dz"),
    ("rappelez-moi s'il vous plaît", "human", "fr"), ("3ayetli", "human", "dz"),
    ("iphone", "product_search", None), ("Je cherche un laptop", "product_search", "fr"),
    ("laptop اقل من 2000", "product_search", "ar"), ("nheb telifoun", "product_search", "dz"),
    ("نحب تلفون", "product_search", "dz"), ("robe comme neuf", "product_search", "fr"),
    ("baskets moins de 100", "product_search", "fr"), ("عندكم كمبيوتر", "product_search", "dz"),
    ("montre pas chère", "product_search", "fr"), ("voir les nouveautés", "product_search", "fr"),
    ("ok", "fallback", None), ("؟؟", "fallback", None), ("hmm", "fallback", None),
]


def main():
    """Exécute le jeu de tests intégré ou les exemples fournis dans un fichier CSV."""
    ap = argparse.ArgumentParser()
    ap.add_argument('--csv'); ap.add_argument('--module', default='second_hand_marketplace')
    ap.add_argument('--verbose', action='store_true', help='afficher aussi les bonnes réponses')
    a = ap.parse_args()
    bot = load_chatbot(a.module)
    ctrl = bot.MarketplaceChatbot()
    if hasattr(bot, 'get_model'):
        print('Moteur : %s' % ('modèle entraîné (intent_model.json) + règles de secours' if bot.get_model() else 'règles seulement (modèle absent)'))
    tests = TESTS
    if a.csv:
        with open(a.csv, encoding='utf-8-sig', newline='') as f:
            tests = [(r['message'], r['intent'], (r.get('lang') or None)) for r in csv.DictReader(f)]

    ok = 0; per = defaultdict(lambda: [0, 0]); conf = Counter(); errors = []
    lang_ok = lang_tot = 0; lang_errors = []
    for msg, exp, exp_lang in tests:
        got = predict_intent(bot, ctrl, msg)
        per[exp][1] += 1
        if got == exp:
            ok += 1; per[exp][0] += 1
            if a.verbose: print('OK  ', msg, '->', got)
        else:
            conf[(exp, got)] += 1; errors.append((msg, exp, got))
        if exp_lang:
            lang_tot += 1
            gl = bot.detect_lang(msg, 'fr') or 'fr'
            if gl == exp_lang: lang_ok += 1
            else: lang_errors.append((msg, exp_lang, gl))

    print('=' * 60)
    print('ÉVALUATION DU CHATBOT (%d messages)' % len(tests))
    print('=' * 60)
    print('Accuracy intention : %d/%d = %.1f %%' % (ok, len(tests), 100.0 * ok / len(tests)))
    if lang_tot:
        print('Accuracy langue    : %d/%d = %.1f %%' % (lang_ok, lang_tot, 100.0 * lang_ok / lang_tot))
    print('\nPar intention :')
    for k in sorted(per):
        g, t = per[k]; print('  %-15s %2d/%-2d  %5.1f %%' % (k, g, t, 100.0 * g / t))
    if errors:
        print('\nErreurs d\'intention :')
        for m, e, g in errors: print('  "%s"  attendu=%s  obtenu=%s' % (m, e, g))
    if lang_errors:
        print('\nErreurs de langue :')
        for m, e, g in lang_errors: print('  "%s"  attendu=%s  obtenu=%s' % (m, e, g))


if __name__ == '__main__':
    main()
