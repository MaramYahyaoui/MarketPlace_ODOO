// Seconde Vie - widget chatbot multilingue (FR / العربية / دارجة), JavaScript natif
(function () {
    'use strict';
    if (window.__svChatLoaded) { return; }
    window.__svChatLoaded = true;
    var KEY = 'sv_chat_v2';

    var UI = {
        fr: { dir: 'ltr', title: 'Assistant Seconde Vie', sub: 'Articles, livraison, commandes', ph: 'Écrivez votre message…', send: 'Envoyer',
              open: 'Ouvrir le chat', close: 'Fermer le chat', welcome: "Bonjour ! Je suis l'assistant Seconde Vie. Que cherchez-vous aujourd'hui ?",
              quick: ['Voir les nouveautés', 'Livraison', 'Garantie et état', 'Suivre ma commande', 'Parler à un conseiller'],
              err: "Désolé, je n'arrive pas à répondre pour le moment. Réessayez dans un instant ou utilisez la page Contact.", contact: 'Page contact' },
        ar: { dir: 'rtl', title: 'مساعد Seconde Vie', sub: 'المنتجات، التوصيل، الطلبات', ph: 'اكتب رسالتك…', send: 'إرسال',
              open: 'فتح الدردشة', close: 'إغلاق الدردشة', welcome: 'مرحبًا! أنا مساعد Seconde Vie. ماذا تبحث عنه اليوم؟',
              quick: ['أحدث المنتجات', 'التوصيل', 'الضمان والحالة', 'تتبع طلبيتي', 'التحدث إلى مستشار'],
              err: 'عذرًا، لا أستطيع الرد حاليًا. أعد المحاولة بعد قليل أو استخدم صفحة الاتصال.', contact: 'صفحة الاتصال' },
        dz: { dir: 'rtl', title: 'مساعد Seconde Vie', sub: 'السلع، التوصيل، الكوموندات', ph: 'اكتب رسالتك…', send: 'ابعث',
              open: 'حل الدردشة', close: 'سكّر الدردشة', welcome: 'أهلا بيك! أنا مساعد Seconde Vie. شنوّا تحوّس عليه اليوم؟',
              quick: ['شنيا الجديد', 'التوصيل', 'الضمان', 'وين الكوموند متاعي', 'نحب نحكي مع مستشار'],
              err: 'سامحني، ما نجمتش نجاوب توّا. عاود بعد شوية ولا استعمل صفحة الاتصال.', contact: 'صفحة الاتصال' }
    };
    var LANG_BUTTONS = [['', 'Auto'], ['fr', 'FR'], ['ar', 'العربية'], ['dz', 'دارجة']];

    /** Exécute le rappel dès que le document est prêt. */
    function ready(fn) { if (document.readyState !== 'loading') { fn(); } else { document.addEventListener('DOMContentLoaded', fn); } }
    /** Crée un élément DOM et lui applique ses attributs de présentation facultatifs. */
    function el(tag, cls, text) { var n = document.createElement(tag); if (cls) { n.className = cls; } if (text !== undefined) { n.textContent = text; } return n; }
    /** Détermine la langue principale déclarée par la page. */
    function pageLang() {
        var l = (document.documentElement.lang || 'fr').slice(0, 2).toLowerCase();
        return l === 'ar' ? 'ar' : 'fr';
    }
    /** Restaure l'état du chat ou initialise une nouvelle session. */
    function load() {
        try { var s = JSON.parse(sessionStorage.getItem(KEY)); if (s && s.session) { return s; } } catch (e) { /* ignoré */ }
        return { session: 'sv' + Date.now().toString(36) + Math.random().toString(36).slice(2, 8), ctx: {}, items: [], quick: null, open: false, lang: '', auto: pageLang() };
    }
    /** Enregistre l'état du chat dans la session du navigateur. */
    function save(state) { try { sessionStorage.setItem(KEY, JSON.stringify(state)); } catch (e) { /* ignoré */ } }

    ready(function () {
        if (document.body.classList.contains('editor_enable') || document.querySelector('#oe_main_menu_navbar')) { return; }
        var state = load();
        /** Retourne les libellés de l'interface dans la langue active. */
        function cur() { return UI[state.lang || state.auto] || UI.fr; }

        var btn = el('button', null, '💬');
        btn.id = 'sv-chat-btn'; btn.type = 'button'; btn.setAttribute('aria-expanded', 'false');
        var panel = el('div'); panel.id = 'sv-chat'; panel.setAttribute('role', 'dialog');

        var head = el('div', 'sv-chat__head');
        var titleBox = el('div');
        var title = el('strong'); var sub = el('small');
        var langs = el('div', 'sv-chat__langs');
        titleBox.appendChild(title); titleBox.appendChild(sub); titleBox.appendChild(langs);
        var close = el('button', 'sv-chat__close', '×'); close.type = 'button';
        head.appendChild(titleBox); head.appendChild(close);

        var body = el('div', 'sv-chat__body'); body.setAttribute('aria-live', 'polite');
        var quick = el('div', 'sv-chat__quick');
        var form = el('form', 'sv-chat__form');
        var input = el('input'); input.type = 'text'; input.maxLength = 500; input.setAttribute('dir', 'auto');
        var send = el('button'); send.type = 'submit';
        form.appendChild(input); form.appendChild(send);
        panel.appendChild(head); panel.appendChild(body); panel.appendChild(quick); panel.appendChild(form);
        document.body.appendChild(panel); document.body.appendChild(btn);

        var langBtns = {};
        LANG_BUTTONS.forEach(function (lb) {
            var b = el('button', null, lb[1]); b.type = 'button';
            b.addEventListener('click', function () { setLang(lb[0]); });
            langBtns[lb[0]] = b; langs.appendChild(b);
        });

        /** Met à jour les textes et attributs accessibles de l'interface. */
        function applyUI() {
            var u = cur();
            panel.setAttribute('dir', u.dir);
            panel.setAttribute('aria-label', u.title);
            title.textContent = u.title; sub.textContent = u.sub;
            input.placeholder = u.ph; input.setAttribute('aria-label', u.ph);
            send.textContent = u.send; close.setAttribute('aria-label', u.close);
            btn.setAttribute('aria-label', state.open ? u.close : u.open);
            Object.keys(langBtns).forEach(function (k) { langBtns[k].classList.toggle('is-active', k === (state.lang || '')); });
        }
        /** Fait défiler la conversation jusqu'à son dernier message. */
        function scrollDown() { body.scrollTop = body.scrollHeight; }
        /** Affiche les boutons de réponse rapide fournis par le serveur. */
        function renderQuick(list) {
            quick.textContent = '';
            (list || []).forEach(function (label) {
                var b = el('button', null, label); b.type = 'button';
                b.addEventListener('click', function () { submit(label); });
                quick.appendChild(b);
            });
        }
        /** Affiche un message, ses produits éventuels et ses liens d'action. */
        function renderItem(item) {
            if (item.role === 'user') { var um = el('div', 'sv-msg sv-msg--user', item.text); um.setAttribute('dir', 'auto'); body.appendChild(um); return; }
            var bm = el('div', 'sv-msg sv-msg--bot', item.text); bm.setAttribute('dir', 'auto'); body.appendChild(bm);
            if (item.products && item.products.length) {
                var cards = el('div', 'sv-chat__cards');
                item.products.forEach(function (p) {
                    var a = el('a', 'sv-mini'); a.href = p.url;
                    var img = el('img'); img.src = p.image; img.alt = p.name;
                    var info = el('div');
                    info.appendChild(el('div', 'sv-mini__name', p.name));
                    info.appendChild(el('div', 'sv-mini__meta', p.condition + (p.in_stock ? '' : ' - ' + (p.sold_label || ''))));
                    var price = el('div', 'sv-mini__price', p.price);
                    if (p.old_price) { price.appendChild(el('span', 'sv-mini__old', p.old_price)); }
                    info.appendChild(price); a.appendChild(img); a.appendChild(info); cards.appendChild(a);
                });
                body.appendChild(cards);
            }
            if (item.buttons && item.buttons.length) {
                var actions = el('div', 'sv-chat__actions');
                item.buttons.forEach(function (b) { var a = el('a', null, b.label); a.href = b.url; actions.appendChild(a); });
                body.appendChild(actions);
            }
        }
        /** Ajoute un message à l'historique et actualise l'affichage persistant. */
        function push(item) {
            state.items.push(item); if (state.items.length > 40) { state.items.shift(); }
            renderItem(item); save(state); scrollDown();
        }
        /** Ajoute le message d'accueil et les suggestions initiales. */
        function welcome() { push({ role: 'bot', text: cur().welcome }); state.quick = cur().quick; renderQuick(state.quick); }

        /** Change la langue sélectionnée et réinitialise le contexte de conversation. */
        function setLang(l) {
            state.lang = l; state.ctx = {};
            applyUI(); save(state);
            if (state.open) { welcome(); }
        }
        /** Ouvre ou ferme le panneau et met à jour son état accessible. */
        function setOpen(open) {
            state.open = open; panel.classList.toggle('is-open', open);
            btn.setAttribute('aria-expanded', open ? 'true' : 'false');
            applyUI(); save(state);
            if (open) {
                if (!state.items.length) { welcome(); }
                setTimeout(function () { input.focus(); scrollDown(); }, 50);
            }
        }
        /** Envoie une requête JSON-RPC au contrôleur du chatbot. */
        function rpc(params) {
            return fetch('/marketplace/chatbot/message', {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ jsonrpc: '2.0', method: 'call', params: params, id: Date.now() })
            }).then(function (r) { return r.json(); }).then(function (j) { if (j.error || !j.result) { throw new Error('rpc'); } return j.result; });
        }
        /** Envoie un message, affiche la réponse ou un repli en cas d'erreur. */
        function submit(text) {
            text = (text || '').trim(); if (!text) { return; }
            push({ role: 'user', text: text }); input.value = ''; send.disabled = true; quick.textContent = '';
            var typing = el('div', 'sv-typing', '...'); body.appendChild(typing); scrollDown();
            rpc({ message: text, ctx: state.ctx, session: state.session, lang: state.lang, lang_auto: state.auto }).then(function (res) {
                typing.remove();
                state.ctx = res.ctx || {};
                if (!state.lang && res.lang) { state.auto = res.lang; applyUI(); }
                state.quick = res.quick;
                push({ role: 'bot', text: res.text, products: res.products, buttons: res.buttons });
                renderQuick(res.quick);
            }).catch(function () {
                typing.remove();
                push({ role: 'bot', text: cur().err, buttons: [{ label: cur().contact, url: '/contactus' }] });
                renderQuick(cur().quick);
            }).then(function () { send.disabled = false; input.focus(); });
        }

        btn.addEventListener('click', function () { setOpen(!state.open); });
        close.addEventListener('click', function () { setOpen(false); btn.focus(); });
        panel.addEventListener('keydown', function (e) { if (e.key === 'Escape') { setOpen(false); btn.focus(); } });
        form.addEventListener('submit', function (e) { e.preventDefault(); submit(input.value); });

        applyUI();
        state.items.forEach(renderItem);
        renderQuick(state.items.length ? (state.quick || cur().quick) : cur().quick);
        if (state.open) { setOpen(true); }
    });
})();
