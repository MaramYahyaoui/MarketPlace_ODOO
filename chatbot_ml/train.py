# -*- coding: utf-8 -*-
"""Entraînement du modèle d'intentions du chatbot Seconde Vie.

  python train.py                              -> entraîne, affiche l'accuracy, écrit intent_model.json
  python train.py --export C:\\...\\controllers  -> écrit aussi le modèle dans le dossier du module Odoo
  python train.py --chat                       -> discuter avec le modèle dans le cmd

Données :
  base_phrases.csv  phrases écrites à la main (message,intent) : c'est LE fichier à agrandir
  test_manual.csv   phrases indépendantes, jamais utilisées pour l'entraînement (test honnête)
Le fichier dataset.csv (base + variantes automatiques) est régénéré à chaque exécution.
"""
import argparse, csv, json, os, random, sys
from collections import Counter

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split

from intent_ml import IntentModel, norm

HERE = os.path.dirname(os.path.abspath(__file__))
SEED = 42
NGRAM = (2, 5)
C = 20.0
SOCIAL = ('greeting', 'thanks', 'bye', 'fallback')
POLITE_FR = ['bonjour ', 'salut ', 'bonsoir ', 'svp ', "excusez-moi ", 'hello ', 'salam ', 'aslema ', 'dites-moi ']
POLITE_AR = ['السلام عليكم ', 'مرحبا ', 'لو سمحت ', 'من فضلك ', 'عسلامة ']
SUFFIX = [' ?', ' svp', " s'il vous plait", ' merci', ' !', ' بالله', ' من فضلك', ' merci beaucoup']


def is_ar(s):
    return any('\u0600' <= c <= '\u06ff' for c in s)


def typo(word, rng):
    if len(word) < 4 or not word.isascii():
        return word
    i = rng.randrange(1, len(word) - 1)
    k = rng.choice(('del', 'dup', 'swap'))
    if k == 'del':
        return word[:i] + word[i + 1:]
    if k == 'dup':
        return word[:i] + word[i] + word[i:]
    return word[:i] + word[i + 1] + word[i] + word[i + 2:]


def augment(msg, intent, rng):
    """Variantes automatiques d'une phrase de base (utilisées uniquement pour l'entraînement)."""
    out = {msg}
    ar = is_ar(msg)
    practical = intent not in SOCIAL
    for _ in range(2):                                       # fautes de frappe
        words = msg.split()
        if words:
            j = rng.randrange(len(words))
            words[j] = typo(words[j], rng)
            out.add(' '.join(words))
    if practical:                                            # politesse autour d'une vraie demande
        out.add(rng.choice(POLITE_AR if ar else POLITE_FR) + msg)
        out.add(rng.choice(POLITE_AR if ar else POLITE_FR) + msg)
        out.add(msg + rng.choice(SUFFIX))
        out.add(rng.choice(POLITE_AR if ar else POLITE_FR) + msg + rng.choice(SUFFIX))
        out.add(msg.lower())
        out.add(msg.upper() if not ar else msg)
    elif intent in ('thanks', 'bye', 'greeting'):
        out.add(msg + ' !')
        out.add(msg.lower())
    return out


def keyboard_mash(rng):
    letters = 'azertyuiopqsdfghjklmwxcvbn'
    return ''.join(rng.choice(letters) for _ in range(rng.randint(3, 9)))


def build_train(base_df, rng):
    rows = []
    for m, i in zip(base_df['message'], base_df['intent']):
        for v in augment(m, i, rng):
            rows.append((v, i))
    for _ in range(40):                                      # charabia -> fallback
        rows.append((keyboard_mash(rng), 'fallback'))
    return pd.DataFrame(rows, columns=['message', 'intent']).drop_duplicates()


def make_model():
    vec = TfidfVectorizer(analyzer='char_wb', ngram_range=NGRAM, sublinear_tf=True, min_df=2, max_features=40000)
    clf = LogisticRegression(C=C, max_iter=3000, class_weight='balanced')
    return vec, clf


def fit(df):
    vec, clf = make_model()
    X = vec.fit_transform(df['message'].map(norm))
    clf.fit(X, df['intent'])
    return vec, clf


def predict(vec, clf, msgs):
    return clf.predict(vec.transform([norm(m) for m in msgs]))


def read(path):
    df = pd.read_csv(path, encoding='utf-8-sig').dropna(subset=['message', 'intent'])
    df['message'] = df['message'].astype(str).str.strip()
    return df.drop_duplicates(subset='message').reset_index(drop=True)


def export(vec, clf, path, meta):
    idf = vec.idf_
    vocab = {}
    for g, idx in vec.vocabulary_.items():
        vocab[g] = [round(float(idf[idx]), 4)] + [round(float(w), 4) for w in clf.coef_[:, idx]]
    data = {'classes': [str(c) for c in clf.classes_], 'ngram_range': list(NGRAM),
            'intercept': [round(float(b), 4) for b in clf.intercept_], 'vocab': vocab, 'meta': meta}
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
    return os.path.getsize(path)


def show_errors(title, msgs, true, pred, limit=40):
    errs = [(m, t, p) for m, t, p in zip(msgs, true, pred) if t != p]
    if errs:
        print('\n%s (%d erreurs) :' % (title, len(errs)))
        for m, t, p in errs[:limit]:
            print('  "%s"  attendu=%s  obtenu=%s' % (m, t, p))


def train(args):
    rng = random.Random(SEED)
    base = read(os.path.join(HERE, 'base_phrases.csv'))
    test = read(os.path.join(HERE, 'test_manual.csv'))
    test = test[~test['message'].isin(base['message'])]
    print('Phrases de base : %d | intentions : %d' % (len(base), base['intent'].nunique()))
    print(base['intent'].value_counts().to_string())

    # 1) évaluation : on met 20 %% des phrases de base de côté AVANT de créer les variantes
    b_tr, b_te = train_test_split(base, test_size=0.2, random_state=SEED, stratify=base['intent'])
    tr = build_train(b_tr, rng)
    print('\nEntraînement : %d phrases (base + variantes) | test mis de côté : %d phrases jamais vues'
          % (len(tr), len(b_te)))
    vec, clf = fit(tr)

    p1 = predict(vec, clf, list(b_te['message']))
    p2 = predict(vec, clf, list(test['message']))
    a1 = accuracy_score(b_te['intent'], p1)
    a2 = accuracy_score(test['intent'], p2)
    print('=' * 64)
    print('ACCURACY test interne (20 %% des phrases de base) : %.1f %%  (%d phrases)' % (100 * a1, len(b_te)))
    print('ACCURACY test indépendant (test_manual.csv)       : %.1f %%  (%d phrases)' % (100 * a2, len(test)))
    print('=' * 64)
    print('\nRapport détaillé — test indépendant :')
    print(classification_report(test['intent'], p2, zero_division=0))
    probs = clf.predict_proba(vec.transform([norm(m) for m in test['message']]))
    conf = probs.max(axis=1)
    for th in (0.4, 0.5, 0.6, 0.7):
        mask = conf >= th
        if mask.sum():
            acc_th = (p2[mask] == test['intent'].values[mask]).mean()
            print('confiance >= %.1f : %.0f %% des messages traités, accuracy %.1f %%' % (th, 100 * mask.mean(), 100 * acc_th))
    show_errors('Erreurs test indépendant', test['message'], test['intent'], p2)
    show_errors('Erreurs test interne', b_te['message'], b_te['intent'], p1)

    # 2) modèle final : toutes les phrases de base + variantes
    full = build_train(base, random.Random(SEED))
    full.to_csv(os.path.join(HERE, 'dataset.csv'), index=False, encoding='utf-8-sig')
    vec, clf = fit(full)
    meta = {'accuracy_internal': round(a1, 4), 'accuracy_independent': round(a2, 4),
            'base_phrases': int(len(base)), 'train_rows': int(len(full))}
    outs = [os.path.join(HERE, 'intent_model.json')]
    if args.export:
        os.makedirs(args.export, exist_ok=True)
        outs.append(os.path.join(args.export, 'intent_model.json'))
    for o in outs:
        size = export(vec, clf, o, meta)
        print('\nModèle exporté : %s (%.0f Ko)' % (o, size / 1024.0))

    # 3) contrôle : le Python pur donne les mêmes réponses que scikit-learn
    pure = IntentModel.load(outs[0])
    msgs = list(test['message']) + list(b_te['message'])
    sk = predict(vec, clf, msgs)
    pp = [pure.predict(norm(m))[0] for m in msgs]
    same = sum(1 for a, b in zip(sk, pp) if a == b)
    print('Contrôle export : %d/%d réponses identiques entre scikit-learn et le moteur Python pur' % (same, len(msgs)))
    print('Dataset augmenté écrit : dataset.csv (%d lignes)' % len(full))


def chat():
    path = os.path.join(HERE, 'intent_model.json')
    if not os.path.exists(path):
        sys.exit("Aucun modèle : lancez d'abord  python train.py")
    model = IntentModel.load(path)
    print("Tapez un message (q pour quitter).")
    while True:
        try:
            msg = input('> ').strip()
        except EOFError:
            break
        if msg.lower() in ('q', 'quit', 'exit'):
            break
        if msg:
            label, conf = model.predict(norm(msg))
            print('   intention : %s  (confiance %.0f %%)' % (label, 100 * conf))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--chat', action='store_true')
    ap.add_argument('--export', help="dossier où copier intent_model.json (ex. controllers du module Odoo)")
    a = ap.parse_args()
    chat() if a.chat else train(a)
