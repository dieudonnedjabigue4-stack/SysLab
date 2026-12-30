/* SysLab : graphiques avec un curseur pour lire les valeurs.
   Une page contient <div data-graphe="nom"></div> et les données dans
   <script id="traces" type="application/json">. Il peut y en avoir
   plusieurs : tous les identifiants qui commencent par « traces ». */
(function () {
    "use strict";
 
    var SVG = "http://www.w3.org/2000/svg";
    var INVITE = "Placez la souris sur la courbe pour lire une valeur.";
    var graphes = [];
 
    /* ---------- Outils ---------- */
 
    function creer(nom, attributs, parent, texte) {
        var e = document.createElementNS(SVG, nom);
        Object.keys(attributs || {}).forEach(function (cle) { e.setAttribute(cle, attributs[cle]); });
        if (texte !== undefined) { e.textContent = texte; }
        if (parent) { parent.appendChild(e); }
        return e;
    }
 
    /* Nombre en français : 0,6858   1,5×10⁻⁵ */
    function nombre(x, chiffres) {
        if (Math.abs(x) < 1e-12) { return "0"; }
        var t = String(Number(x.toPrecision(chiffres || 4)));
        t = t.replace(/e\+?(-?\d+)/, function (tout, n) {
            return "×10" + n.split("").map(function (c) { return c === "-" ? "⁻" : "⁰¹²³⁴⁵⁶⁷⁸⁹"[c]; }).join("");
        });
        return t.replace(".", ",").replace("-", "−");
    }
 
    function avecUnite(axe, x) {
        return axe.nom + " = " + nombre(x) + (axe.unite ? (axe.unite === "°" ? "" : " ") + axe.unite : "");
    }
 
    /* Graduations « rondes » entre a et b. */
    function graduations(a, b, nombreVoulu) {
        var brut = (b - a) / nombreVoulu;
        var puissance = Math.pow(10, Math.floor(Math.log10(brut)));
        var pas = [1, 2, 2.5, 5, 10].map(function (m) { return m * puissance; })
            .filter(function (p) { return p >= brut * 0.999; })[0];
        var r = [];
        for (var k = Math.ceil(a / pas - 1e-9); k * pas <= b + pas * 1e-9; k++) {
            r.push(Number((k * pas).toPrecision(12)));
        }
        return r;
    }
 
    /* Pas habituels en automatique : 20 dB, 45°, 90°… */
    function pasUsuel(unite, a, b, nombreMax) {
        var liste = unite === "°" ? [1, 2, 5, 10, 15, 30, 45, 90, 180, 360] : [0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 40, 60, 80, 100, 200];
        return liste.filter(function (p) { return (b - a) / p <= nombreMax; })[0] || 720;
    }
 
    function multiples(a, b, pas) {
        var r = [];
        for (var k = Math.ceil(a / pas - 1e-9); k * pas <= b + pas * 1e-9; k++) { r.push(Number((k * pas).toPrecision(12))); }
        return r;
    }
 
    /* ---------- Un graphique ---------- */
 
    function Graphe(boite, trace) {
        this.boite = boite;
        this.trace = trace;
        this.groupe = boite.dataset.groupe || "";
        this.limites = null;
        this.position = null;
 
        boite.classList.add("graphe");
        this.lecture = document.createElement("p");
        this.lecture.className = "graphe-lecture";
        this.svg = creer("svg", { tabindex: "0", role: "img", "aria-label": trace.titre + ". Flèches gauche et droite pour déplacer le curseur." });
        boite.appendChild(this.lecture);
        boite.appendChild(this.svg);
 
        var g = this;
        this.svg.addEventListener("pointermove", function (e) { g.viser(e); });
        this.svg.addEventListener("pointerdown", function (e) { g.viser(e); });
        this.svg.addEventListener("pointerleave", function (e) {
            if (e.pointerType === "mouse") { g.partager(null); }
        });
        this.svg.addEventListener("keydown", function (e) { g.clavier(e); });
        new ResizeObserver(function () { g.dessiner(); }).observe(boite);
        this.dessiner();
    }
 
    Graphe.prototype.bornes = function () {
        var t = this.trace, x = t.xlim ? t.xlim.slice() : null, y = t.ylim ? t.ylim.slice() : null;
        if (this.limites) { x = this.limites.slice(); }
 
        function etendre(borne, v) {
            return borne ? [Math.min(borne[0], v), Math.max(borne[1], v)] : [v, v];
        }
 
        if (!x) {
            t.series.forEach(function (s) { s.x.forEach(function (v) { if (v !== null) { x = etendre(x, v); } }); });
        }
        if (!y) {
            t.series.forEach(function (s) {
                s.y.forEach(function (v, i) {
                    if (v !== null && s.x[i] >= x[0] && s.x[i] <= x[1]) { y = etendre(y, v); }
                });
            });
            y = y || [0, 1];
            if (!this.limites || !t.x.log) {
                (t.lignes || []).forEach(function (l) { if (l.y !== undefined) { y = etendre(y, l.y); } });
            }
            var marge = (y[1] - y[0]) * 0.06 || Math.abs(y[0]) * 0.1 || 1;
            // Une courbe qui n'est jamais négative commence à 0.
            var depuisZero = !t.x.log && t.zero && y[0] >= -1e-9 * y[1];
            y = [depuisZero ? 0 : y[0] - marge, y[1] + marge];
        }
        return [x, y];
    };
 
    Graphe.prototype.dessiner = function () {
        var g = this, t = this.trace, svg = this.svg;
        var L = Math.round(this.boite.clientWidth);
        if (!L) { return; }
        var H = Math.round(Math.max(210, L * (t.forme || 0.5)));
        var petit = L < 380;
        var m = { g: petit ? 46 : 62, d: 14, h: 10, b: 44 };
        var b = this.bornes(), x = b[0], y = b[1];
        var l = L - m.g - m.d, h = H - m.h - m.b;
 
        // Gain en dB et phase : l'axe commence et finit sur une graduation.
        var pasY = /^(dB|°)$/.test(t.y.unite) ? pasUsuel(t.y.unite, y[0], y[1], Math.max(3, h / 26)) : 0;
        if (pasY && !t.ylim) {
            y = [Math.floor(y[0] / pasY + 0.02) * pasY, Math.ceil(y[1] / pasY - 0.02) * pasY];
        }
 
        if (t.egal) {      // même échelle sur les deux axes
            var k = Math.max((x[1] - x[0]) / l, (y[1] - y[0]) / h);
            var cx = (x[0] + x[1]) / 2, cy = (y[0] + y[1]) / 2;
            x = [cx - k * l / 2, cx + k * l / 2];
            y = [cy - k * h / 2, cy + k * h / 2];
        }
 
        var log = t.x.log, x0 = log ? Math.log10(x[0]) : x[0], x1 = log ? Math.log10(x[1]) : x[1];
        this.px = function (v) { return m.g + ((log ? Math.log10(v) : v) - x0) / (x1 - x0) * l; };
        this.py = function (v) { return m.h + (y[1] - v) / (y[1] - y[0]) * h; };
        this.versX = function (p) {
            var v = x0 + (p - m.g) / l * (x1 - x0);
            return log ? Math.pow(10, v) : v;
        };
        this.cadre = { g: m.g, d: m.g + l, h: m.h, b: m.h + h, x: x };
 
        svg.replaceChildren();
        svg.setAttribute("width", L);
        svg.setAttribute("height", H);
 
        var idCoupe = "coupe-" + graphes.indexOf(this) + "-" + this.boite.dataset.graphe;
        creer("rect", { x: m.g, y: m.h, width: l, height: h }, creer("clipPath", { id: idCoupe }, creer("defs", {}, svg)));
 
        if (t.zone) {      // moitié gauche : zone stable
            creer("rect", { x: m.g, y: m.h, width: Math.max(0, Math.min(l, this.px(0) - m.g)), height: h, fill: "#ECFDF5" }, svg);
        }
 
        /* Quadrillage et graduations */
        function vertical(v, texte) {
            var p = g.px(v);
            creer("line", { x1: p, x2: p, y1: m.h, y2: m.h + h, class: "grille-trait" }, svg);
            if (texte) { creer("text", { x: p, y: m.h + h + 18, "text-anchor": "middle" }, svg, texte); }
        }
        if (log) {
            var decades = Math.floor(x1) - Math.ceil(x0) + 1;
            for (var n = Math.floor(x0); n <= Math.ceil(x1); n++) {
                for (var c = 1; c < 10; c++) {
                    var v = c * Math.pow(10, n);
                    if (v < x[0] * 0.9999 || v > x[1] * 1.0001) { continue; }
                    var ecrire = c === 1 ? (decades <= 8 || n % 2 === 0) : decades < 3 && (c === 2 || c === 5);
                    vertical(v, ecrire ? nombre(v, 2) : "");
                }
            }
        } else {
            (t.x.unite === "°" ? multiples(x[0], x[1], pasUsuel("°", x[0], x[1], 7)) : graduations(x[0], x[1], petit ? 4 : 8)).forEach(function (v) { vertical(v, nombre(v, 6)); });
        }
        (pasY ? multiples(y[0], y[1], pasY) : graduations(y[0], y[1], Math.max(3, h / 48))).forEach(function (v) {
            var p = g.py(v);
            creer("line", { x1: m.g, x2: m.g + l, y1: p, y2: p, class: "grille-trait" }, svg);
            creer("text", { x: m.g - 8, y: p + 4, "text-anchor": "end" }, svg, nombre(v, 6));
        });
 
        /* Axes qui passent par zéro */
        if (y[0] < 0 && y[1] > 0) { creer("line", { x1: m.g, x2: m.g + l, y1: this.py(0), y2: this.py(0), class: "grille-zero" }, svg); }
        if (!log && x[0] < 0 && x[1] > 0) { creer("line", { x1: this.px(0), x2: this.px(0), y1: m.h, y2: m.h + h, class: "grille-zero" }, svg); }
        creer("path", { d: "M" + m.g + " " + m.h + "V" + (m.h + h) + "H" + (m.g + l), class: "grille-axe" }, svg);
 
        creer("text", { x: m.g + l / 2, y: H - 5, "text-anchor": "middle", class: "grille-nom" }, svg, t.x.titre);
        creer("text", { x: 0, y: 0, transform: "translate(12 " + (m.h + h / 2) + ") rotate(-90)", "text-anchor": "middle", class: "grille-nom" }, svg, t.y.titre);
 
        /* Lignes de repère, courbes et points */
        var dessin = creer("g", { "clip-path": "url(#" + idCoupe + ")" }, svg);
        (t.lignes || []).forEach(function (ligne) {
            var a = ligne.y !== undefined ? { x1: m.g, x2: m.g + l, y1: g.py(ligne.y), y2: g.py(ligne.y) } : { x1: g.px(ligne.x), x2: g.px(ligne.x), y1: m.h, y2: m.h + h };
            a.stroke = ligne.couleur; a["stroke-width"] = 1.5; a["stroke-dasharray"] = "7 4";
            creer("line", a, dessin);
        });
        t.series.forEach(function (s) {
            var d = "", leve = true;
            for (var i = 0; i < s.x.length; i++) {
                if (s.x[i] === null || s.y[i] === null || (log && s.x[i] <= 0)) { leve = true; continue; }
                d += (leve ? "M" : "L") + g.px(s.x[i]).toFixed(1) + " " + g.py(s.y[i]).toFixed(1);
                leve = false;
            }
            creer("path", { d: d, fill: "none", stroke: s.couleur, "stroke-width": s.tiret ? 1.8 : 2.4, "stroke-dasharray": s.tiret || "none", "stroke-linejoin": "round" }, dessin);
        });
        (t.points || []).forEach(function (p) { symbole(p, g.px(p.x), g.py(p.y), svg); });
 
        this.marque = creer("g", { class: "graphe-curseur" }, svg);
        this.legende();
        this.montrer(this.position);
    };
 
    function symbole(p, x, y, parent) {
        var d = p.forme === "croix" ? "M" + (x - 5.5) + " " + (y - 5.5) + "l11 11m0 -11l-11 11" :
            p.forme === "carre" ? "M" + (x - 4.5) + " " + (y - 4.5) + "h9v9h-9z" :
            p.forme === "losange" ? "M" + x + " " + (y - 6) + "l6 6l-6 6l-6 -6z" : null;
        if (d) {
            creer("path", { d: d, stroke: p.couleur, "stroke-width": p.forme === "croix" ? 2.6 : 1, fill: p.forme === "croix" ? "none" : p.couleur }, parent);
        } else {
            creer("circle", { cx: x, cy: y, r: 5.5, fill: "#FFFFFF", stroke: p.couleur, "stroke-width": 2.4 }, parent);
        }
    }
 
    /* Légende sous le graphique, seulement s'il y a plusieurs éléments nommés. */
    Graphe.prototype.legende = function () {
        if (this.boite.querySelector(".graphe-legende")) { return; }
        var t = this.trace, vus = {}, elements = [];
        t.series.concat(t.lignes || [], t.points || []).forEach(function (e) {
            if (e.nom && !vus[e.nom]) { vus[e.nom] = true; elements.push(e); }
        });
        if (elements.length < 2 && !(t.points || []).length) { return; }
        var ul = document.createElement("ul");
        ul.className = "graphe-legende";
        elements.forEach(function (e) {
            var li = document.createElement("li");
            var s = creer("svg", { width: 24, height: 14, "aria-hidden": "true" });
            if (e.forme) { symbole(e, 12, 7, s); }
            else { creer("line", { x1: 0, x2: 24, y1: 7, y2: 7, stroke: e.couleur, "stroke-width": 2.4, "stroke-dasharray": e.tiret || (e.x === undefined || e.y === undefined ? "7 4" : "none") }, s); }
            li.append(s, e.nom);
            ul.appendChild(li);
        });
        this.boite.appendChild(ul);
    };
 
    /* ---------- Curseur ---------- */
 
    Graphe.prototype.viser = function (e) {
        var r = this.svg.getBoundingClientRect();
        var x = e.clientX - r.left, y = e.clientY - r.top, c = this.cadre;
        if (x < c.g - 12 || x > c.d + 12 || y < c.h - 12 || y > c.b + 12) {
            this.partager(null);
            return;
        }
        if (this.trace.curseur === "x") {
            this.partager({ x: this.versX(Math.max(c.g, Math.min(c.d, x))) });
        } else {
            this.partager(this.plusProche(x, y));
        }
    };
 
    /* Point de la courbe le plus proche de la souris. */
    Graphe.prototype.plusProche = function (x, y) {
        var g = this, mieux = null, record = Infinity;
        function essayer(px, py, position, bonus) {
            var d = Math.hypot(px - x, py - y) - bonus;
            if (d < record) { record = d; mieux = position; }
        }
        this.trace.series.forEach(function (s, k) {
            if (!s.lire) { return; }
            for (var i = 0; i < s.x.length; i++) {
                if (s.x[i] !== null) { essayer(g.px(s.x[i]), g.py(s.y[i]), { serie: k, i: i }, 0); }
            }
        });
        (this.trace.points || []).forEach(function (p, i) {
            if (p.texte) { essayer(g.px(p.x), g.py(p.y), { point: i }, 6); }
        });
        return mieux;
    };
 
    Graphe.prototype.partager = function (position) {
        var g = this;
        graphes.forEach(function (autre) {
            if (autre === g || (g.groupe && autre.groupe === g.groupe)) {
                autre.position = position;
                autre.montrer(position);
            }
        });
    };
 
    /* Valeur exacte entre deux points calculés. */
    function interpoler(s, x, log) {
        var a = 0, b = s.x.length - 1;
        if (x <= s.x[a]) { return s.y[a]; }
        if (x >= s.x[b]) { return s.y[b]; }
        while (b - a > 1) {
            var c = (a + b) >> 1;
            if (s.x[c] <= x) { a = c; } else { b = c; }
        }
        if (s.y[a] === null || s.y[b] === null) { return null; }
        var f = log ? Math.log(x / s.x[a]) / Math.log(s.x[b] / s.x[a]) : (x - s.x[a]) / (s.x[b] - s.x[a]);
        return s.y[a] + f * (s.y[b] - s.y[a]);
    }
 
    Graphe.prototype.montrer = function (position) {
        var g = this, t = this.trace, c = this.cadre, morceaux = [];
        if (!this.marque) { return; }
        this.marque.replaceChildren();
 
        function trait(x1, y1, x2, y2) { creer("line", { x1: x1, y1: y1, x2: x2, y2: y2 }, g.marque); }
        function rond(x, y, couleur) {
            if (y >= c.h - 1 && y <= c.b + 1) { creer("circle", { cx: x, cy: y, r: 5, fill: couleur, stroke: "#FFFFFF", "stroke-width": 1.5 }, g.marque); }
        }
 
        if (position && t.curseur === "x") {
            var px = this.px(position.x);
            trait(px, c.h, px, c.b);
            morceaux.push([avecUnite(t.x, position.x)]);
            t.series.forEach(function (s) {
                var v = interpoler(s, position.x, t.x.log);
                if (v === null) { return; }
                if (s.lire) {
                    trait(c.g, g.py(v), px, g.py(v));
                    rond(px, g.py(v), s.couleur);
                }
                morceaux.push([avecUnite({ nom: s.nom || t.y.nom, unite: t.y.unite }, v), s.couleur]);
            });
        } else if (position && position.point !== undefined) {
            var p = t.points[position.point];
            creer("circle", { cx: this.px(p.x), cy: this.py(p.y), r: 11, fill: "none", stroke: p.couleur, "stroke-width": 1.8 }, this.marque);
            morceaux.push([p.texte, p.couleur]);
        } else if (position) {
            var s = t.series[position.serie], i = position.i;
            trait(c.g, this.py(s.y[i]), this.px(s.x[i]), this.py(s.y[i]));
            trait(this.px(s.x[i]), c.b, this.px(s.x[i]), this.py(s.y[i]));
            rond(this.px(s.x[i]), this.py(s.y[i]), s.couleur);
            morceaux.push([avecUnite(s.parametre, s.parametre.valeurs[i])], [avecUnite(t.x, s.x[i])], [avecUnite(t.y, s.y[i])]);
        }
 
        this.lecture.replaceChildren();
        this.lecture.classList.toggle("vide", !morceaux.length);
        if (!morceaux.length) {
            this.lecture.textContent = t.series.length ? INVITE : "Placez la souris sur un pôle ou un zéro.";
        }
        morceaux.forEach(function (m) {
            var b = document.createElement("b");
            b.textContent = m[0];
            if (m[1]) { b.style.color = m[1]; }
            g.lecture.appendChild(b);
        });
    };
 
    Graphe.prototype.clavier = function (e) {
        var sens = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
        if (!sens) { return; }
        e.preventDefault();
        var c = this.cadre, pas = e.shiftKey ? 10 : 1;
        if (this.trace.curseur === "x") {
            var depart = this.position ? this.px(this.position.x) : (c.g + c.d) / 2;
            this.partager({ x: this.versX(Math.max(c.g, Math.min(c.d, depart + sens * pas))) });
            return;
        }
        var k = this.trace.series.findIndex(function (s) { return s.lire; });
        var lus = this.trace.points || [];
        if (k < 0) {
            if (lus.length) {
                var n = this.position ? this.position.point + sens : 0;
                this.partager({ point: (n + lus.length) % lus.length });
            }
            return;
        }
        var s = this.trace.series[k], p = this.position && this.position.i !== undefined ? this.position : { serie: k, i: s.x.length >> 1 };
        s = this.trace.series[p.serie];
        var i = Math.max(0, Math.min(s.x.length - 1, p.i + sens * pas));
        while (s.x[i] === null && i > 0 && i < s.x.length - 1) { i += sens; }
        if (s.x[i] !== null) { this.partager({ serie: p.serie, i: i }); }
    };
 
    /* ---------- Limites de Bode : <form data-limites="groupe"> ---------- */
 
    function preparerLimites(formulaire) {
        var concernes = graphes.filter(function (g) { return g.groupe === formulaire.dataset.limites; });
        if (!concernes.length) { return; }
        var champs = formulaire.querySelectorAll("input");
        var message = formulaire.querySelector("[data-message]");
        var x = concernes[0].trace.series[0].x;
        var total = [x[0], x[x.length - 1]];
 
        function ecrire(bornes) {
            champs[0].value = nombre(bornes[0], 6);
            champs[1].value = nombre(bornes[1], 6);
        }
        function appliquer(bornes) {
            concernes.forEach(function (g) {
                g.limites = bornes;
                g.position = null;
                g.dessiner();
            });
        }
        function lire(champ) {
            var t = champ.value.trim().replace(",", ".").replace("−", "-");
            t = t.replace(/×10([⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+)/, function (tout, n) {
                return "e" + n.split("").map(function (c) { return c === "⁻" ? "-" : "⁰¹²³⁴⁵⁶⁷⁸⁹".indexOf(c); }).join("");
            }).replace(/^10\^(-?\d+)$/, "1e$1");
            return t ? Number(t) : NaN;
        }
 
        formulaire.addEventListener("submit", function (e) {
            e.preventDefault();
            var a = lire(champs[0]), b = lire(champs[1]);
            if (!(a > 0 && b > a)) {
                message.textContent = "ω min doit être plus grand que 0 et plus petit que ω max.";
                return;
            }
            var bornes = [Math.max(a, total[0]), Math.min(b, total[1])];
            if (bornes[1] <= bornes[0]) { bornes = total; }
            message.textContent = bornes[0] !== a || bornes[1] !== b ?
                "La courbe est calculée de " + nombre(total[0]) + " à " + nombre(total[1]) + " rad/s." : "";
            ecrire(bornes);
            appliquer(bornes);
        });
        formulaire.querySelector("[data-tout]").addEventListener("click", function () {
            message.textContent = "";
            ecrire(total);
            appliquer(null);
        });
        ecrire(total);
    }
 
    /* ---------- Style et démarrage ---------- */
 
    var style = document.createElement("style");
    style.textContent =
        ".graphe svg{display:block;max-width:100%;touch-action:pan-y;cursor:crosshair}" +
        ".graphe text{fill:#3B4A6B;font:12px var(--sans)}" +
        ".graphe .grille-nom{font-size:13px}" +
        ".graphe .grille-trait{stroke:#E6E9EF}" +
        ".graphe .grille-zero{stroke:#8791A5}" +
        ".graphe .grille-axe{fill:none;stroke:#3B4A6B}" +
        ".graphe-curseur{pointer-events:none}" +
        ".graphe-curseur line{stroke:#00104A;stroke-dasharray:3 3}" +
        ".graphe-lecture{display:flex;flex-wrap:wrap;align-items:center;gap:2px 20px;min-height:26px;margin:0 0 8px;font-size:15px;font-variant-numeric:tabular-nums}" +
        ".graphe-lecture.vide{color:var(--muted);font-size:13.5px}" +
        ".graphe-legende{display:flex;flex-wrap:wrap;gap:4px 20px;margin:6px 0 0;padding:0;color:#3B4A6B;font-size:13px;list-style:none}" +
        ".graphe-legende li{display:flex;align-items:center;gap:7px}" +
        ".graphe-legende svg{cursor:auto}";
    document.head.appendChild(style);
 
    var donnees = document.querySelectorAll("script[type='application/json'][id^='traces']");
    if (donnees.length) {
        var traces = {};
        donnees.forEach(function (d) { Object.assign(traces, JSON.parse(d.textContent)); });
        document.querySelectorAll("[data-graphe]").forEach(function (boite) {
            var trace = traces[boite.dataset.graphe];
            if (trace) { graphes.push(new Graphe(boite, trace)); }
        });
        document.querySelectorAll("form[data-limites]").forEach(preparerLimites);
    }
})();
 