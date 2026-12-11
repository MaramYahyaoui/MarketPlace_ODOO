# -*- coding: utf-8 -*-
"""Classifieur d'intentions du chatbot Seconde Vie — inférence en Python pur.

Le modèle est entraîné avec scikit-learn (train.py) puis exporté dans intent_model.json.
Ce fichier relit ce JSON et refait le même calcul (TF-IDF caractères + régression logistique)
sans aucune dépendance : il fonctionne donc dans le Python d'Odoo sans installer scikit-learn.
"""
import json
import math
import os
import re
import unicodedata

# --------------------------------------------------------------------------- normalisation
# (identique à norm() de controllers/chatbot.py : l'entraînement et l'utilisation voient le même texte)
_AR_DIAC = re.compile('[\u064B-\u0652\u0640]')
_AR_MAP = str.maketrans({
    'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ى': 'ي', 'ة': 'ه', 'ؤ': 'و', 'ئ': 'ي',
    '٠': '0', '١': '1', '٢': '2', '٣': '3', '٤': '4', '٥': '5', '٦': '6', '٧': '7', '٨': '8', '٩': '9',
    '۰': '0', '۱': '1', '۲': '2', '۳': '3', '۴': '4', '۵': '5', '۶': '6', '۷': '7', '۸': '8', '۹': '9',
})


def norm(text):
    """Normalise le texte pour aligner l'inférence sur le prétraitement du modèle."""
    text = _AR_DIAC.sub('', text or '').translate(_AR_MAP)
    text = unicodedata.normalize('NFKD', text)
    text = ''.join(c for c in text if not unicodedata.combining(c)).lower()
    return re.sub(r'\s+', ' ', text).strip()


# --------------------------------------------------------------------------- n-grammes (comme scikit-learn, analyzer='char_wb')
_WS = re.compile(r'\s\s+')


def char_wb_ngrams(text, ngram_range):
    """Génère les n-grammes de caractères délimités par les espaces des mots."""
    min_n, max_n = ngram_range
    text = _WS.sub(' ', text.lower())
    out = []
    for w in text.split():
        w = ' ' + w + ' '
        w_len = len(w)
        for n in range(min_n, max_n + 1):
            offset = 0
            out.append(w[offset:offset + n])
            while offset + n < w_len:
                offset += 1
                out.append(w[offset:offset + n])
            if offset == 0:
                break
    return out


class IntentModel(object):
    def __init__(self, data):
        """Initialise les paramètres du classifieur exportés au format JSON."""
        self.classes = data['classes']
        self.ngram_range = tuple(data['ngram_range'])
        self.intercept = data['intercept']
        self.vocab = data['vocab']              # ngramme -> [idf, poids_classe_0, poids_classe_1, ...]
        self.meta = data.get('meta', {})

    @classmethod
    def load(cls, path):
        """Charge un classifieur depuis un fichier JSON."""
        with open(path, encoding='utf-8') as f:
            return cls(json.load(f))

    def predict_proba(self, text):
        """Retourne {intention: probabilité}. `text` est déjà normalisé avec norm()."""
        counts = {}
        for g in char_wb_ngrams(text, self.ngram_range):
            if g in self.vocab:
                counts[g] = counts.get(g, 0) + 1
        k = len(self.classes)
        scores = list(self.intercept)
        if counts:
            vec = {g: (1.0 + math.log(c)) * self.vocab[g][0] for g, c in counts.items()}
            nrm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
            for g, v in vec.items():
                x = v / nrm
                w = self.vocab[g]
                for i in range(k):
                    scores[i] += x * w[i + 1]
        m = max(scores)
        exps = [math.exp(s - m) for s in scores]
        z = sum(exps)
        return dict(zip(self.classes, (e / z for e in exps)))

    def predict(self, text):
        """(intention, confiance) — (None, 0.0) si le texte est vide."""
        if not text:
            return None, 0.0
        probs = self.predict_proba(text)
        best = max(probs, key=probs.get)
        return best, probs[best]


_MODEL = None
_MODEL_TRIED = False
DEFAULT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'intent_model.json')


def get_model(path=None):
    """Charge le modèle une seule fois ; None s'il est absent (le chatbot retombe alors sur les règles)."""
    global _MODEL, _MODEL_TRIED
    if path:
        return IntentModel.load(path)
    if not _MODEL_TRIED:
        _MODEL_TRIED = True
        try:
            _MODEL = IntentModel.load(DEFAULT_PATH)
        except Exception:
            _MODEL = None
    return _MODEL
