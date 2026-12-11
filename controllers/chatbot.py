# -*- coding: utf-8 -*-
"""Chatbot Seconde Vie : français, arabe (MSA) et darija tunisienne (écriture arabe ou arabizi).

Où modifier quoi :
  * Les phrases de réponse           -> dictionnaire T
  * Les mots qui déclenchent un sujet -> dictionnaire KW
  * La détection de langue            -> detect_lang() (DZ_AR / DZ_LATIN / FR_HINTS)
  * Les synonymes de produits         -> SYN_GROUPS
  * Le modèle entraîné (ML)           -> intent_model.json, créé par train.py ; route() l'utilise d'abord,
                                         les règles KW ne servent que si le modèle hésite ou est absent
"""
import re
import unicodedata

from odoo import http
from odoo.http import request

from .intent_ml import get_model          # modèle d'intentions entraîné (intent_model.json)
from .main import published_domain

LANGS = ('fr', 'ar', 'dz')   # fr = français, ar = arabe standard, dz = darija tunisienne
RTL = ('ar', 'dz')

# --------------------------------------------------------------------------- normalisation
_AR_DIAC = re.compile('[\u064B-\u0652\u0640]')            # voyelles brèves + tatweel
_AR_MAP = str.maketrans({
    'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ى': 'ي', 'ة': 'ه', 'ؤ': 'و', 'ئ': 'ي',
    '٠': '0', '١': '1', '٢': '2', '٣': '3', '٤': '4', '٥': '5', '٦': '6', '٧': '7', '٨': '8', '٩': '9',
    '۰': '0', '۱': '1', '۲': '2', '۳': '3', '۴': '4', '۵': '5', '۶': '6', '۷': '7', '۸': '8', '۹': '9',
})
_AR_RE = re.compile('[\u0600-\u06FF]')


def norm(text):
    """Minuscules, sans accents français, lettres arabes unifiées, chiffres arabes -> 0-9."""
    text = _AR_DIAC.sub('', text or '').translate(_AR_MAP)
    text = unicodedata.normalize('NFKD', text)
    text = ''.join(c for c in text if not unicodedata.combining(c)).lower()
    return re.sub(r'\s+', ' ', text).strip()


def _n(items):
    """Normalise une série de termes et renvoie le résultat sous forme de tuple."""
    return tuple(norm(i) for i in items)


# --------------------------------------------------------------------------- mots-clés par sujet
KW = {k: _n(v) for k, v in {
    'human': (
        'conseiller', 'humain', 'agent', 'parler a quelqu', 'rappel', 'rappeler', 'telephoner', 'appelez', 'contactez',
        'مستشار', 'موظف', 'شخص حقيقي', 'اتصلوا', 'اتصل بي', 'كلموني', 'عيطولي', 'عيطو لي', 'عيطلي', 'نحب نحكي', 'نحب نكلم',
        'kalemni', 'kalmouni', '3ayetli', '3ayetouli', '3aytouli', 'conseiller', 'nheb nahki', 'n7eb n7ki', 'nheb n7ki'),
    'tracking': (
        'ma commande', 'mes commandes', 'suivi', 'suivre', 'ou est ma', 'statut commande', 'etat de ma commande',
        'طلبيتي', 'طلبياتي', 'طلبي', 'تتبع', 'حالة الطلب', 'كوموندي', 'كوماندي', 'الكوموند متاعي', 'وين الكوموند', 'وينو الكوموند',
        'commandti', 'commande mte3i', 'wine commande', 'win commande', 'suivi'),
    'delivery': (
        'livraison', 'livrer', 'expedition', 'frais de port', 'delai', 'aramex', 'first delivery', 'poste', 'retrait',
        'توصيل', 'التوصيل', 'شحن', 'التسليم', 'مدة التوصيل', 'ترسلو', 'توصلو',
        'tawsil', 'twasel', 'twassel', 'tawsel', 'livraison', 'chhal el livraison'),
    'payment': (
        'paiement', 'payer', 'carte bancaire', 'virement', 'espece', 'contre remboursement', 'a la livraison',
        'دفع', 'الدفع', 'ندفع', 'نخلص', 'الخلاص', 'خلاص', 'كيفاش نخلص', 'بالبطاقة', 'عند الاستلام',
        'khlas', 'nkhalles', 'nkhalas', 'n5alles', 'nkhallas', 'paiement'),
    'warranty': (
        'garantie', 'retour', 'rembours', 'echange', 'sav', 'qualite', 'defaut', 'etat des',
        'ضمان', 'الضمان', 'ارجاع', 'استرجاع', 'استبدال', 'جودة', 'الجودة', 'عيب', 'نرجع',
        'dhaman', 'daman', 'garentie', 'garantie', 'nraja3', 'nrajja3', 'retour'),
    'how': (
        'comment ca marche', 'fonctionne', 'fonctionnement', 'comment commander', 'comment acheter',
        'كيف يعمل', 'كيف اشتري', 'كيف اطلب', 'كيفاش تخدم', 'كيفاش نشري', 'كيفاش نطلب', 'كيفاش نكوموندي',
        'kifech nechri', 'kifech nakhdem', 'kifech ncommandi', 'kifech tekhdem'),
    'sell': (
        'vendre', 'vendeur', 'fournisseur', 'devenir', 'publier', 'deposer', 'mettre en vente', 'annonce',
        'بيع', 'ابيع', 'نبيع', 'بائع', 'مورد', 'تاجر', 'اعلان',
        'nbi3', 'nbii3', 'nbee3', 'nbi3', 'nbi3ou', 'bayaa', 'fournisseur'),
    'thanks': (
        'merci', 'thanks', 'shokran', 'barakallah',
        'شكرا', 'شكرًا', 'يعطيك الصحة', 'يعيشك', 'عيشك', 'بارك الله',
        'yaatik essa7a', 'ya3tik essa7a', 'yaichek', 'y3ayechek', 'ya3ichek', 'shokrane'),
    'bye': (
        'au revoir', 'bye', 'a bientot',
        'مع السلامة', 'بالسلامة', 'الى اللقاء', 'الى لقاء',
        'bslema', 'besslema', 'bslama', 'besslama', 'bsslema'),
}.items()}

GREETING_WORDS = set(_n((
    'bonjour', 'bonsoir', 'salut', 'salam', 'aslema', 'asslema', '3aslema', 'hello', 'hi', 'coucou', 'ahla', 'marhba',
    'مرحبا', 'اهلا', 'سلام', 'عسلامه', 'هلا', 'صباح', 'مساء')))
GREETING_PHRASES = _n(('السلام عليكم', 'صباح الخير', 'مساء الخير', 'اهلا بيك', 'sbah el khir', 'msa el khir', 'ahla bik'))
NEWEST = _n(('nouveau', 'dernier', 'recent', 'جديد', 'احدث', 'نوفوتي', 'jdid', 'jdida'))
LIKE_NEW = _n(('comme neuf', 'كانه جديد', 'كيف الجديد', 'كالجديد', 'كيف جديد', 'ka2ennou jdid', 'kif jdid'))
CHEAP = _n(('pas cher', 'رخيص', 'ارخص', 'rkhis', 'rkhiss', 'arkhas'))
PRICE_RE = re.compile(
    r'(?:moins de|max(?:imum)?|budget|sous|jusqu a|inferieur a|<=?|اقل من|اقل|تحت|ميزانيه|ميزانيتي|ما يفوتش|مايفوتش|ماكس|'
    r'ta7t|a9al men|a9al|ma yfout|mayfoutch|ma yfoutch)\s*(\d+)')

# --------------------------------------------------------------------------- détection de langue
DZ_AR = _n((
    'شنوا', 'شنيه', 'شنيا', 'كيفاش', 'برشا', 'نحب', 'نحوس', 'باهي', 'فما', 'فمه', 'قداش', 'علاش', 'توا', 'ياسر', 'عسلامه',
    'موش', 'شكون', 'وين', 'وقتاش', 'بيش', 'متاعي', 'متاعك', 'يعيشك', 'عيشك', 'برك', 'هاك', 'هكا', 'كيما', 'ديما', 'ماهوش',
    'ماعنديش', 'نجم', 'تنجم', 'نخلص', 'كوموند', 'كوماند', 'باش', 'حاب', 'عندكم'))
DZ_LATIN = set(_n((
    'chnowa', 'chnia', 'chneya', 'kifech', 'kifeh', 'barcha', 'behi', 'nheb', 'n7eb', 'nhebb', 'nhawes', 'n7awes', '3andkom',
    '3andek', 'fama', 'famma', 'wine', 'win', '9adech', '9dech', 'chhal', 'mte3i', 'mte3ek', 'yaatik', 'yaichek', 'ya3tik',
    'essa7a', 'sa7a', 'brabi', 'bech', 'mrigel', 'tawa', 'taw', '3aslema', 'aslema', 'asslema', 'ahla', 'marhba', 'sbah', 'msa',
    'labes', 'labess', '3ayetli', 'kalemni', 'tawsil', 'khlas', 'nkhalles', 'n5alles', 'dhaman', 'nbi3', 'nbii3', 'nbee3',
    'jdid', 'jdida', 'rkhis', 'a9al', 'ta7t', 'commandti', 'bslema', 'besslema', 'bslama')))
FR_HINTS = set(_n((
    'je', 'tu', 'vous', 'le', 'la', 'les', 'un', 'une', 'des', 'du', 'de', 'pour', 'avec', 'bonjour', 'bonsoir', 'salut', 'merci',
    'livraison', 'garantie', 'commande', 'cherche', 'veux', 'voudrais', 'comment', 'quel', 'quelle', 'combien', 'avez', 'est',
    'sont', 'mon', 'ma', 'mes', 'prix', 'moins', 'paiement', 'produit', 'article', 'conseiller', 'rappel', 'quels', 'quelles')))


def detect_lang(message, lang_auto=None):
    """Retourne 'fr', 'ar' ou 'dz', ou None si le message n'a aucun indice (ex. « iphone »)."""
    n = norm(message)
    if _AR_RE.search(n):
        if any(m in n for m in DZ_AR):
            return 'dz'
        return lang_auto if lang_auto in RTL else 'ar'
    words = set(re.findall(r'[a-z0-9]+', n))
    if words & DZ_LATIN or re.search(r'\b[379][a-z]{2,}\b', n):
        return 'dz'                     # arabizi : on répond en darija (écriture arabe)
    if words & FR_HINTS:
        return 'fr'
    return None


def resolve_lang(message, forced, lang_auto):
    """Langue de la réponse. Si le visiteur a choisi une langue (forced), on la garde,
    sauf si le message est clairement dans une autre famille (français <-> arabe/darija)."""
    detected = detect_lang(message, lang_auto if lang_auto in LANGS else 'fr')
    if forced in LANGS:
        if detected == 'fr' and forced in RTL:
            return 'fr'
        if detected in RTL and forced == 'fr':
            return detected
        return forced
    return detected or (lang_auto if lang_auto in LANGS else 'fr')


def classify(n):
    """Sujet pratique reconnu dans le message normalisé (ou None)."""
    for key in ('human', 'tracking', 'delivery', 'payment', 'warranty', 'how', 'sell'):
        if any(k in n for k in KW[key]):
            return key
    return None


def social(n):
    """Détecte les formules de politesse dans un message normalisé."""
    words = set(n.split())
    if words & GREETING_WORDS or any(p in n for p in GREETING_PHRASES):
        return 'greeting'
    for key in ('thanks', 'bye'):
        if any(k in n for k in KW[key]):
            return key
    return None


# --------------------------------------------------------------------------- modèle d'intentions entraîné
ML_MIN_CONF = 0.50                      # en dessous, le modèle hésite -> on retombe sur les règles
TOPICS = ('human', 'tracking', 'delivery', 'payment', 'warranty', 'how', 'sell')
SOCIAL_INTENTS = ('greeting', 'thanks', 'bye')


def route(n):
    """(intention, source) pour le message normalisé n.

    source = 'ml'    : prédiction du modèle entraîné (confiance >= ML_MIN_CONF)
    source = 'rules' : modèle absent ou hésitant -> anciennes règles par mots-clés
    intention : un des TOPICS, greeting/thanks/bye, product_search, fallback, ou None.
    """
    model = get_model()
    if model is not None:
        try:
            intent, conf = model.predict(n)
        except Exception:
            intent, conf = None, 0.0
        if intent and conf >= ML_MIN_CONF:
            return intent, 'ml'
    return (classify(n) or social(n)), 'rules'


# --------------------------------------------------------------------------- recherche produit
STOPWORDS = set(_n("""
je tu il elle on nous vous ils elles le la les un une des du de d l au aux et ou a en y ce cet cette ces mon ma mes ton ta tes
son sa ses pour par sur sous avec sans dans chez que qui quoi dont est es suis sont ai as avez avons voudrais veux cherche chercher
recherche trouver trouve besoin voir montre montrer moi me te se ne pas plus moins cher chers cheres bon bonne svp stp merci
si il y a-t-il quel quelle quels quelles combien comment est-ce article articles produit produits prix tnd dt dinar dinars
vend vendez avez-vous disponible disponibles budget max maximum entre
نحب نحوس عندكم عندك فما فمه شنوا شنيا شنيه في من على الى هل عن باهي اريد ابحث بدي نبي ان ما هو هي لي لا برشا بالله يعيشك
اعطيني وريني ممكن اي كل عند شي حاجه حاجة سلعه دينار تونسي رخيص ميزانيه اقل تحت
nheb n7eb nhebb nhawes n7awes 3andkom 3andek fama famma chnowa chnia kifech bech barcha behi chkoun brabi yaatik essa7a ya3tik
win wine 9adech 9dech chhal a3tini werini nchri nechri nikhdem rkhis rkhiss ta7t a9al men mta3 mte3
رخيصه ارخص مرحبا اهلا
""".split()))

_SYN_GROUPS = [
    (('telephone', 'tel', 'mobile', 'portable', 'gsm', 'تلفون', 'تلفونات', 'هاتف', 'موبايل', 'تيليفون', 'تليفون', 'جوال',
      'telifoun', 'tilifoun'), ['smartphone', 'iphone', 'galaxy', 'redmi', 'honor', 'infinix']),
    (('ordinateur', 'pc', 'ordi', 'كمبيوتر', 'حاسوب', 'لابتوب', 'كومبيوتر', 'kompiutar'), ['laptop', 'macbook']),
    (('casque', 'ecouteur', 'ecouteurs', 'سماعات', 'سماعه', 'كاسك'), ['couteur']),
    (('chaussure', 'chaussures', 'sneakers', 'basket', 'حذاء', 'صباط', 'سباط', 'كوتشي', 'احذيه', 'sabbat', 'sebbat'),
     ['baskets', 'escarpins']),
    (('فستان', 'روبه', 'robe'), ['robe']),
    (('قميص', 'كميجه', 'تيشرت', 'tshirt'), ['chemise', 'shirt']),
    (('جاكيت', 'فيستا', 'فيست', 'veste'), ['veste']),
    (('حقيبه', 'ساك', 'شنطه', 'sac'), ['sac']),
    (('ساعه', 'مونتر', 'مونتره', 'montre'), ['montre']),
    (('عطر', 'برفان', 'parfum', 'barfan'), ['parfum']),
    (('جينز', 'جين', 'jean'), ['jean']),
    (('مكنسه',), ['aspirateur']), (('خلاط',), ['mixeur']), (('قهوه',), ['cafetiere']), (('غلايه',), ['bouilloire']),
    (('طنجره', 'قدور'), ['casserole']), (('كوره', 'بالون', 'foot'), ['ballon']), (('يوغا',), ['yoga']),
    (('مكياج', 'ماكياج'), ['maquillage']), (('شامبو',), ['shampoing']), (('كريم',), ['creme']),
    (('maison', 'cuisine', 'منزل', 'دار', 'مطبخ', 'كوزينه'), ['kitchen', 'mixeur', 'casserole', 'bouilloire', 'cafetiere', 'aspirateur']),
    (('beaute', 'جمال', 'تجميل'), ['beauty', 'creme', 'parfum', 'shampoing', 'maquillage']),
    (('mode', 'موضه'), ['fashion']),
    (('vetement', 'vetements', 'ملابس', 'لبسه', 'حوايج', 'حوائج'), ['shirt', 'jean', 'veste', 'chemise', 'robe', 'blouse']),
    (('sport', 'رياضه', 'سبور'), ['sport', 'yoga', 'halteres', 'ballon', 'montre']),
    (('electronique', 'الكترونيات'), ['electronics']),
]
SYNONYMS = {}
for _keys, _targets in _SYN_GROUPS:
    for _k in _keys:
        SYNONYMS.setdefault(norm(_k), []).extend(_targets)

# --------------------------------------------------------------------------- textes
CONDITION = {
    'fr': {'like_new': 'Comme neuf', 'very_good': 'Très bon état', 'good': 'Bon état', 'fair': 'État correct'},
    'ar': {'like_new': 'كأنه جديد', 'very_good': 'حالة جيدة جدًا', 'good': 'حالة جيدة', 'fair': 'حالة مقبولة'},
    'dz': {'like_new': 'كيف الجديد', 'very_good': 'باهي برشا', 'good': 'باهي', 'fair': 'مقبول'},
}
STATE = {
    'fr': {'draft': 'Devis', 'sent': 'Devis envoyé', 'sale': 'Confirmée', 'cancel': 'Annulée'},
    'ar': {'draft': 'عرض سعر', 'sent': 'عرض سعر مرسل', 'sale': 'مؤكدة', 'cancel': 'ملغاة'},
    'dz': {'draft': 'عرض سعر', 'sent': 'عرض سعر مبعوث', 'sale': 'مأكدة', 'cancel': 'ملغاة'},
}
QUICK = {
    'fr': ['Voir les nouveautés', 'Livraison', 'Garantie et état', 'Suivre ma commande', 'Parler à un conseiller'],
    'ar': ['أحدث المنتجات', 'التوصيل', 'الضمان والحالة', 'تتبع طلبيتي', 'التحدث إلى مستشار'],
    'dz': ['شنيا الجديد', 'التوصيل', 'الضمان', 'وين الكوموند متاعي', 'نحب نحكي مع مستشار'],
}
T = {
    'welcome': {
        'fr': "Bonjour ! Je suis l'assistant Seconde Vie. Que cherchez-vous aujourd'hui ?",
        'ar': "مرحبًا! أنا مساعد Seconde Vie. ماذا تبحث عنه اليوم؟",
        'dz': "أهلا بيك! أنا مساعد Seconde Vie. شنوّا تحوّس عليه اليوم؟"},
    'greeting': {
        'fr': "Bonjour ! Je peux chercher un article, vous renseigner sur la livraison, la garantie ou suivre votre commande. Que cherchez-vous ?",
        'ar': "مرحبًا بك! يمكنني البحث عن منتج، أو شرح التوصيل والضمان، أو متابعة طلبك. ماذا تريد؟",
        'dz': "أهلا بيك! نجم نحوّسلك على منتج، ونفسرلك التوصيل والضمان، ونتبّعلك الكوموند. شنوّا تحب؟"},
    'ask_phone': {
        'fr': "Avec plaisir. Laissez-moi votre numéro de téléphone et un conseiller vous rappelle.",
        'ar': "بكل سرور. اترك لي رقم هاتفك وسيتصل بك أحد المستشارين.",
        'dz': "على رحبي. خليلي نمرة تليفونك وواحد من المستشارين يعيّطلك."},
    'phone_ok': {
        'fr': "Merci ! Un conseiller vous rappelle très bientôt sur {phone}. Vous pouvez continuer à parcourir la boutique en attendant.",
        'ar': "شكرًا! سيتصل بك أحد المستشارين قريبًا على {phone}. يمكنك متابعة تصفح المتجر في الأثناء.",
        'dz': "يعيشك! واحد من المستشارين يعيّطلك قريب على {phone}. تنجم تكمل تتفرج في الموقع في الأثناء."},
    'phone_cancel': {
        'fr': "D'accord, pas de souci. Que puis-je faire d'autre pour vous ?",
        'ar': "حسنًا، لا مشكلة. كيف يمكنني مساعدتك أيضًا؟",
        'dz': "بالله ما فماش مشكل. نجم نعاونك في حاجة أخرى؟"},
    'phone_bad': {
        'fr': "Je n'ai pas reconnu de numéro de téléphone. Écrivez-le sous la forme 20 123 456, ou répondez « annuler ».",
        'ar': "لم أتعرف على رقم هاتف. اكتبه بهذا الشكل: 20 123 456، أو اكتب «إلغاء».",
        'dz': "ما فهمتش النمرة. اكتبها هكا: 20 123 456، ولا اكتب «إلغاء»."},
    'cancel': {'fr': 'Annuler', 'ar': 'إلغاء', 'dz': 'إلغاء'},
    'track_login': {
        'fr': "Pour consulter vos commandes, connectez-vous à votre compte.",
        'ar': "للاطلاع على طلباتك، يرجى تسجيل الدخول إلى حسابك.",
        'dz': "باش تشوف الكوموندات متاعك، لازم تدخل لحسابك."},
    'track_none': {
        'fr': "Je ne trouve aucune commande sur votre compte pour le moment.",
        'ar': "لا أجد أي طلب في حسابك حاليًا.",
        'dz': "ما لقيت حتى كوموند في حسابك توّا."},
    'track_list': {'fr': "Vos dernières commandes :", 'ar': "آخر طلباتك:", 'dz': "آخر الكوموندات متاعك:"},
    'delivery_intro': {
        'fr': "Nous livrons partout en Tunisie. Modes disponibles :",
        'ar': "نوصّل إلى جميع أنحاء تونس. الطرق المتاحة:",
        'dz': "نوصلو لكل تونس. الطرق الموجودة:"},
    'delivery_outro': {
        'fr': "Le mode de livraison se choisit au moment de la commande.",
        'ar': "يتم اختيار طريقة التوصيل عند إتمام الطلب.",
        'dz': "طريقة التوصيل تختارها وقت ما تكمّل الكوموند."},
    'free': {'fr': 'gratuit', 'ar': 'مجاني', 'dz': 'ببلاش'},
    'payment': {
        'fr': "Les modes de paiement proposés s'affichent à l'étape de paiement de votre commande, après le choix de la livraison.",
        'ar': "تظهر طرق الدفع المتاحة في مرحلة الدفع من طلبك، بعد اختيار طريقة التوصيل.",
        'dz': "طرق الخلاص تلقاهم في مرحلة الدفع، بعد ما تختار التوصيل."},
    'warranty': {
        'fr': "Chaque annonce indique l'état de l'article (comme neuf, très bon état, bon état, état correct) et la durée de garantie en mois. "
              "Si un article ne correspond pas à son annonce, contactez-nous : un conseiller traite votre demande.",
        'ar': "يحدد كل إعلان حالة المنتج (كأنه جديد، حالة جيدة جدًا، حالة جيدة، حالة مقبولة) ومدة الضمان بالأشهر. "
              "إذا لم يطابق المنتج وصف الإعلان، تواصل معنا وسيعالج أحد المستشارين طلبك.",
        'dz': "كل إعلان فيه حالة السلعة (كيف الجديد، باهي برشا، باهي، مقبول) ومدّة الضمان بالأشهر. "
              "كان السلعة ما تطابقش الوصف، تنجم تتواصل معانا ومستشار يتكفل بيك."},
    'how': {
        'fr': "C'est simple : vous choisissez un article, vous commandez, puis vous recevez chez vous ou vous retirez en magasin.",
        'ar': "الأمر بسيط: تختار منتجًا، تطلبه، ثم تستلمه في منزلك أو تسحبه من المتجر.",
        'dz': "الشي بسيط: تختار سلعة، تطلبها، وبعد تستلمها في دارك ولا تاخذها من المحل."},
    'sell': {
        'fr': "Vous avez des articles à vendre ? Envoyez-nous votre candidature. Une fois votre compte fournisseur créé, vous publiez vos annonces et suivez vos ventes depuis votre espace.",
        'ar': "لديك منتجات للبيع؟ أرسل لنا طلبك. بعد إنشاء حساب المورّد تنشر إعلاناتك وتتابع مبيعاتك من فضائك الخاص.",
        'dz': "عندك حوايج تحب تبيعها؟ ابعثلنا الطلب متاعك. وقت ما نعملولك حساب مورّد، تنشر الإعلانات وتتبع المبيعات من فضاءك."},
    'found': {'fr': "Voici ce que j'ai trouvé", 'ar': "إليك ما وجدته", 'dz': "هاك شنوّا لقيت"},
    'found_new': {'fr': "Voici les dernières annonces", 'ar': "إليك آخر الإعلانات", 'dz': "هاو آخر الإعلانات"},
    'under': {'fr': " à moins de {max} {cur}", 'ar': " بأقل من {max} {cur}", 'dz': " بأقل من {max} {cur}"},
    'count': {'fr': " ({n} résultat{s}) :", 'ar': " ({n} نتيجة):", 'dz': " ({n} نتيجة):"},
    'none_found': {
        'fr': "Je n'ai trouvé aucun article correspondant pour le moment. Essayez un autre mot (par exemple « iphone », « laptop », « robe ») ou parcourez la boutique.",
        'ar': "لم أجد أي منتج مطابق حاليًا. جرّب كلمة أخرى (مثل «iphone» أو «laptop» أو «فستان») أو تصفح المتجر.",
        'dz': "ما لقيت حتى سلعة تطابق توّا. جرّب كلمة أخرى (مثلا «iphone» ولا «laptop» ولا «روبة») ولا تفرّج في المتجر."},
    'fallback': {
        'fr': "Je n'ai pas bien compris. Choisissez un sujet ci-dessous ou décrivez l'article que vous cherchez.",
        'ar': "لم أفهم جيدًا. اختر موضوعًا من الأسفل أو صف المنتج الذي تبحث عنه.",
        'dz': "ما فهمتش مليح. اختار موضوع من تحت ولا قلّي شنوّا تحوّس عليه."},
    'thanks': {
        'fr': "Avec plaisir ! N'hésitez pas si vous avez d'autres questions.",
        'ar': "على الرحب والسعة! لا تتردد إذا كانت لديك أسئلة أخرى.",
        'dz': "على رحبي! كان عندك أسئلة أخرى ما تتردّدش."},
    'bye': {
        'fr': "À bientôt sur Seconde Vie !",
        'ar': "إلى اللقاء على Seconde Vie!",
        'dz': "بالسلامة، نشوفوك قريب على Seconde Vie!"},
    'empty': {'fr': "Écrivez votre question ou choisissez un sujet.", 'ar': "اكتب سؤالك أو اختر موضوعًا.", 'dz': "اكتب سؤالك ولا اختار موضوع."},
    'sold': {'fr': 'Rupture de stock', 'ar': 'نفد المخزون', 'dz': 'ما عادش موجود'},
    # libellés de boutons
    'b_shop': {'fr': 'Voir la boutique', 'ar': 'تصفح المتجر', 'dz': 'تفرّج في المتجر'},
    'b_all': {'fr': 'Voir tous les résultats', 'ar': 'عرض كل النتائج', 'dz': 'شوف كل النتائج'},
    'b_login': {'fr': 'Me connecter', 'ar': 'تسجيل الدخول', 'dz': 'ادخل لحسابك'},
    'b_orders': {'fr': 'Toutes mes commandes', 'ar': 'كل طلباتي', 'dz': 'كل الكوموندات متاعي'},
    'b_contact': {'fr': 'Contacter un conseiller', 'ar': 'تواصل مع مستشار', 'dz': 'اتصل بمستشار'},
    'b_cart': {'fr': 'Mon panier', 'ar': 'سلتي', 'dz': 'السلة متاعي'},
    'b_how': {'fr': 'Comment ça marche', 'ar': 'كيف يعمل الموقع', 'dz': 'كيفاش تخدم'},
    'b_supplier': {'fr': 'Devenir fournisseur', 'ar': 'كن مورّدًا', 'dz': 'ولّي مورّد'},
}


def t(key, lang, **kw):
    """Retourne le texte traduit et applique les paramètres de format éventuels."""
    s = T[key].get(lang) or T[key]['fr']
    return s.format(**kw) if kw else s


def money(value, cur, lang):
    """Formate un montant avec le libellé de devise adapté à la langue."""
    num = ('%.3f' % value).rstrip('0').rstrip('.')
    label = 'دينار' if (cur == 'TND' and lang in RTL) else cur
    return '%s %s' % (num, label)


# --------------------------------------------------------------------------- contrôleur
class MarketplaceChatbot(http.Controller):
    """Contrôleur du chatbot : recherche catalogue, réponses pratiques et suivi de conversation.

    La route JSON publique reçoit les messages du widget, puis s'appuie sur les méthodes
    privées pour interpréter la demande, préparer la réponse et, si nécessaire, créer
    une piste CRM.
    """

    # ---- recherche catalogue
    def _tokens(self, n):
        """Extrait les mots utiles à la recherche en excluant les termes génériques."""
        raw = re.findall(r"[a-z0-9\-]+|[\u0621-\u064A]+", n)
        return [x for x in raw if (len(x) >= 3 or x in ('pc', 'tv')) and x not in STOPWORDS
                and x not in GREETING_WORDS and not x.isdigit()]

    def _alternatives(self, token):
        """Construit les variantes et synonymes à rechercher pour un terme."""
        alts = {token}
        base = token[2:] if token.startswith('ال') and len(token) > 4 else token   # article arabe « ال »
        alts.add(base)
        for key in {token, base, token.rstrip('s')}:
            alts.update(SYNONYMS.get(key, []))
        if len(base) > 3 and base.endswith('s'):
            alts.add(base[:-1])
        return {a for a in alts if a}

    def _product_card(self, p, lang):
        """Sérialise un produit en carte utilisable par le widget du chatbot."""
        cur = p.currency_id.name or 'TND'
        return {
            'name': p.name,
            'price': money(p.list_price, cur, lang),
            'old_price': money(p.compare_list_price, cur, lang) if p.compare_list_price > p.list_price else '',
            'url': p.website_url,
            'image': '/web/image/product.template/%d/image_256' % p.id,
            'condition': CONDITION[lang].get(p.condition, p.condition_label),
            'in_stock': p.sv_stock_status != 'out',
            'sold_label': t('sold', lang),
        }

    def _search_products(self, text, newest=False):
        """Recherche et classe les produits correspondant au texte et à ses filtres."""
        n = norm(text)
        Product = request.env['product.template'].sudo()
        domain = published_domain()
        like_new = any(k in n for k in LIKE_NEW)
        if like_new:
            domain.append(('condition', '=', 'like_new'))
        price_max = None
        m = PRICE_RE.search(n)
        if m:
            price_max = float(m.group(1))
            domain.append(('list_price', '<=', price_max))
        tokens = self._tokens(n)
        if newest or like_new:
            tokens = [x for x in tokens if not any(w in x for w in NEWEST + LIKE_NEW)]
        candidates = Product.search(domain, order='id desc', limit=1000)
        if newest and not tokens:
            ranked = candidates[:60]
        else:
            scored = []
            for p in candidates:
                hay = norm('%s %s %s' % (p.name, ' '.join(p.public_categ_ids.mapped('name')), p.categ_id.name or ''))
                score = sum(1 for x in tokens if any(a in hay for a in self._alternatives(x)))
                if score or (not tokens and (price_max or like_new)):
                    scored.append((score, p))
            if not scored:
                return Product.browse(), tokens, price_max
            best = max(s for s, _ in scored)
            ranked = Product.browse([p.id for s, p in scored if s == best])
        cheap_first = any(k in n for k in CHEAP) or price_max is not None
        ranked = ranked.sorted(key=lambda p: (p.sv_stock_status == 'out', p.list_price if cheap_first else 0))
        return ranked, tokens, price_max

    # ---- réponses
    def _reply(self, lang, text, intent, products=None, buttons=None, quick=None, ctx=None):
        """Construit la réponse structurée renvoyée par le service de conversation."""
        return {'text': text, 'intent': intent, 'products': products or [], 'buttons': buttons or [],
                'quick': QUICK[lang] if quick is None else quick, 'ctx': ctx or {}}

    def _answer(self, message, ctx, session, lang):
        """Traite le message et renvoie la réponse ainsi que le prospect créé éventuel."""
        n = norm(message)
        env = request.env
        user = env.user
        cur = env.company.currency_id.name or 'TND'
        B = lambda key, url: {'label': t(key, lang), 'url': url}

        # 0. Attente d'un numéro de téléphone (demande de rappel)
        if ctx.get('awaiting') == 'phone':
            digits_msg = (message or '').translate(_AR_MAP)
            phone = re.search(r'\+?\d[\d\s.\-]{6,}', digits_msg)
            if phone:
                number = phone.group(0).strip()
                lead = self._create_lead(session, number)
                return self._reply(lang, t('phone_ok', lang, phone=number), 'human', buttons=[B('b_shop', '/shop')]), lead
            if n in ('non', 'no', 'لا', 'annuler', 'الغاء', 'cancel') or 'laisse tomber' in n or 'ما نحبش' in n:
                return self._reply(lang, t('phone_cancel', lang), 'human'), None
            return self._reply(lang, t('phone_bad', lang), 'human', quick=[t('cancel', lang)], ctx=ctx), None

        intent, source = route(n)          # modèle entraîné d'abord, règles en secours
        topic = intent if intent in TOPICS else None

        if topic == 'human':
            return self._reply(lang, t('ask_phone', lang), 'human', quick=[t('cancel', lang)], ctx={'awaiting': 'phone'}), None

        if topic == 'tracking':
            if user._is_public():
                return self._reply(lang, t('track_login', lang), 'tracking', buttons=[B('b_login', '/web/login?redirect=/my/orders')]), None
            orders = env['sale.order'].sudo().search(
                [('partner_id', 'child_of', user.partner_id.commercial_partner_id.id), ('state', '!=', 'draft')],
                order='date_order desc', limit=3)
            if not orders:
                return self._reply(lang, t('track_none', lang), 'tracking', buttons=[B('b_shop', '/shop')]), None
            lines = ["%s : %s، %s" % (o.name, STATE[lang].get(o.state, o.state), money(o.amount_total, cur, lang)) if lang in RTL
                     else "%s : %s, %s" % (o.name, STATE[lang].get(o.state, o.state), money(o.amount_total, cur, lang)) for o in orders]
            return self._reply(lang, t('track_list', lang) + "\n" + "\n".join(lines), 'tracking', buttons=[B('b_orders', '/my/orders')]), None

        if topic == 'delivery':
            carriers = env['delivery.carrier'].sudo().search([('is_published', '=', True)], order='fixed_price, id')
            lines = ["%s : %s" % (c.name, money(c.fixed_price, cur, lang) if c.fixed_price else t('free', lang)) for c in carriers]
            return self._reply(lang, t('delivery_intro', lang) + "\n" + "\n".join(lines) + "\n" + t('delivery_outro', lang),
                               'delivery', buttons=[B('b_shop', '/shop')]), None
        if topic == 'payment':
            return self._reply(lang, t('payment', lang), 'payment', buttons=[B('b_cart', '/shop/cart')]), None
        if topic == 'warranty':
            return self._reply(lang, t('warranty', lang), 'warranty', buttons=[B('b_contact', '/contactus')]), None
        if topic == 'how':
            return self._reply(lang, t('how', lang), 'how', buttons=[B('b_how', '/comment-ca-marche')]), None
        if topic == 'sell':
            return self._reply(lang, t('sell', lang), 'sell', buttons=[B('b_supplier', '/devenir-fournisseur')]), None

        # Politesse reconnue par le modèle : réponse directe, sans recherche produit
        if source == 'ml' and intent in SOCIAL_INTENTS:
            return self._social_reply(lang, intent), None

        # Recherche de produits
        newest = any(w in n for w in NEWEST)
        found, tokens, price_max = self._search_products(message, newest=newest)
        if found:
            shown = found[:4]
            text = t('found_new' if newest else 'found', lang)
            if price_max:
                text += t('under', lang, max=int(price_max), cur=('دينار' if (cur == 'TND' and lang in RTL) else cur))
            text += t('count', lang, n=len(found), s='s' if len(found) > 1 else '')
            btn = []
            latin = [x for x in tokens if re.match(r'[a-z0-9\-]+$', x)]
            if latin:
                btn.append({'label': t('b_all', lang), 'url': '/shop?search=%s' % '+'.join(latin)})
            else:
                btn.append(B('b_all', '/shop'))
            return self._reply(lang, text, 'product_search', products=[self._product_card(p, lang) for p in shown], buttons=btn), None

        # Politesse
        soc = social(n)
        if soc:
            return self._social_reply(lang, soc), None

        if (tokens or price_max) and not (source == 'ml' and intent == 'fallback'):
            return self._reply(lang, t('none_found', lang), 'fallback', buttons=[B('b_shop', '/shop')]), None
        return self._reply(lang, t('fallback', lang), 'fallback'), None

    def _social_reply(self, lang, kind):
        """Construit la réponse localisée correspondant à une formule de politesse."""
        if kind == 'greeting':
            return self._reply(lang, t('greeting', lang), 'greeting')
        if kind == 'thanks':
            return self._reply(lang, t('thanks', lang), 'thanks')
        return self._reply(lang, t('bye', lang), 'bye', quick=[])

    def _create_lead(self, session, phone):
        """Crée une piste CRM de rappel avec le numéro et l'historique de session."""
        env = request.env
        user = env.user
        tag = env.ref('second_hand_marketplace.tag_chatbot', raise_if_not_found=False)
        history = env['marketplace.chat.log'].sudo().search([('session', '=', session)], order='id desc', limit=6)
        transcript = '\n'.join('Client : %s' % (h.message or '') for h in reversed(history))
        vals = {
            'name': 'Demande de rappel via le chatbot',
            'type': 'lead', 'phone': phone,
            'description': 'Conversation récente :\n%s' % transcript,
            'tag_ids': [(6, 0, tag.ids)] if tag else False,
        }
        if not user._is_public():
            vals.update({'partner_id': user.partner_id.id, 'contact_name': user.name})
        return env['crm.lead'].sudo().create(vals)

    # ---- endpoint JSON
    @http.route('/marketplace/chatbot/message', type='json', auth='public', website=True)
    def chatbot_message(self, message='', ctx=None, session='', lang='', lang_auto='', **kw):
        """Traite une requête JSON du widget et journalise l'échange utilisateur."""
        message = (message or '').strip()[:500]
        ctx = ctx if isinstance(ctx, dict) else {}
        lang_auto = lang_auto if lang_auto in LANGS else 'fr'
        used = resolve_lang(message, lang, lang_auto)
        if not message:
            reply = self._reply(used, t('empty', used), 'empty')
            lead = None
        else:
            reply, lead = self._answer(message, ctx, (session or '')[:64], used)
        reply['lang'] = used
        reply['dir'] = 'rtl' if used in RTL else 'ltr'
        if message:
            request.env['marketplace.chat.log'].sudo().create({
                'session': (session or '')[:64],
                'partner_id': False if request.env.user._is_public() else request.env.user.partner_id.id,
                'message': message, 'reply': reply['text'], 'intent': reply['intent'], 'lang': used,
                'lead_id': lead.id if lead else False,
            })
        return reply
