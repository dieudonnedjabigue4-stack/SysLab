/* SysLab : saisie d'une fonction de transfert écrite en entier.
   Fonctionne pour chaque <form data-fonction>. Les deux champs visibles
   indiquent dans data-cible le champ caché qui reçoit les coefficients. */
(function () {
    "use strict";

    var EXPOSANTS = "⁰¹²³⁴⁵⁶⁷⁸⁹";
    var DEGRE_MAX = 29;
    var AIDE = "Exemples : p² + 4p + 25, ou (p + 1)(p + 2). Pour p², tapez p^2.";

    /* ---------- Calcul sur les polynômes ----------
       Un polynôme est un tableau : la case i contient le coefficient de p^i. */

    function additionner(a, b, signe) {
        var r = [];
        for (var i = 0; i < Math.max(a.length, b.length); i++) {
            r.push((a[i] || 0) + signe * (b[i] || 0));
        }
        return r;
    }

    function multiplier(a, b) {
        if (a.length + b.length - 2 > DEGRE_MAX) {
            throw new Error("le degré maximal est " + DEGRE_MAX + ".");
        }
        var r = new Array(a.length + b.length - 1).fill(0);
        a.forEach(function (x, i) {
            b.forEach(function (y, j) { r[i + j] += x * y; });
        });
        return r;
    }

    /* Lit une expression comme 2(p + 1)² + 3p et renvoie son polynôme. */
    function lire(texte) {
        var t = texte.trim().replace(/[−–]/g, "-");

        if (!t) {
            throw new Error("ce champ est vide.");
        }

        // Ancienne saisie par coefficients : « 1 4 25 » ou « 1, 4, 25 ».
        if (!/[ps()*^+/]/i.test(t.replace(/e[+-]?\d+/gi, ""))) {
            var morceaux = /^-?\d+,\d+$/.test(t) ? [t] : t.split(/[;,\s]+/).filter(Boolean);
            var nombres = morceaux.map(function (m) { return Number(m.replace(",", ".")); });
            if (morceaux.length > 1 && nombres.every(isFinite)) {
                return nombres.reverse();
            }
        }

        // « .5p » est lu comme « 0.5p ».
        t = t.replace(/(^|\D)([.,]\d)/g, function (tout, avant, suite) { return avant + "0" + suite; });

        var jetons = t.match(/\d+(?:[.,]\d+)?(?:e[+-]?\d+)?|[⁰¹²³⁴⁵⁶⁷⁸⁹]+|\S/gi);
        var i = 0;

        function somme() {
            var signe = 1;
            if (jetons[i] === "+" || jetons[i] === "-") {
                signe = jetons[i++] === "-" ? -1 : 1;
            }
            var r = additionner([0], produit(), signe);
            while (jetons[i] === "+" || jetons[i] === "-") {
                signe = jetons[i++] === "-" ? -1 : 1;
                r = additionner(r, produit(), signe);
            }
            return r;
        }

        function produit() {
            var r = puissance();
            while (i < jetons.length) {
                if (/^[*·×]$/.test(jetons[i])) {
                    i++;
                    r = multiplier(r, puissance());
                } else if (/^[ps(]$/i.test(jetons[i])) {
                    r = multiplier(r, puissance());
                } else if (/^\d/.test(jetons[i])) {
                    throw new Error("il manque un signe avant « " + jetons[i] + " ». Pour une puissance, écrivez p^" + jetons[i][0] + ".");
                } else {
                    break;
                }
            }
            return r;
        }

        function puissance() {
            var base = element();
            var n = null;
            if (jetons[i] === "^") {
                i++;
                n = Number(jetons[i++]);
            } else if (jetons[i] && EXPOSANTS.indexOf(jetons[i][0]) >= 0) {
                n = Number(jetons[i++].split("").map(function (c) { return EXPOSANTS.indexOf(c); }).join(""));
            }
            if (n === null) {
                return base;
            }
            if (!Number.isInteger(n) || n < 0 || n > DEGRE_MAX) {
                throw new Error("la puissance doit être un nombre entier entre 0 et " + DEGRE_MAX + ".");
            }
            var r = [1];
            while (n-- > 0) {
                r = multiplier(r, base);
            }
            return r;
        }

        function element() {
            var j = jetons[i++];
            if (j === undefined) {
                throw new Error("l’expression n’est pas terminée.");
            }
            if (/^\d/.test(j)) {
                return [Number(j.replace(",", "."))];
            }
            if (/^[ps]$/i.test(j)) {
                return [0, 1];
            }
            if (j === "(") {
                var r = somme();
                if (jetons[i++] !== ")") {
                    throw new Error("il manque une parenthèse « ) ».");
                }
                return r;
            }
            throw new Error("« " + j + " » n’est pas attendu ici.");
        }

        var resultat = somme();
        if (i < jetons.length) {
            throw new Error("« " + jetons[i] + " » n’est pas attendu ici.");
        }
        return resultat;
    }

    /* Coefficients par puissances décroissantes, sans zéros inutiles devant. */
    function coefficients(polynome) {
        var c = polynome.map(function (x) { return Number(x.toPrecision(12)); }).reverse();
        while (c.length > 1 && c[0] === 0) {
            c.shift();
        }
        return c;
    }

    function ecrire(c) {
        var texte = "";
        c.forEach(function (x, k) {
            var n = c.length - 1 - k;
            if (x === 0) {
                return;
            }
            var module = Math.abs(x);
            var nombre = module === 1 && n > 0 ? "" : String(module).replace(".", ",");
            var lettre = n === 0 ? "" : "p" + (n === 1 ? "" : String(n).split("").map(function (d) { return EXPOSANTS[d]; }).join(""));
            var signe = x < 0 ? "−" : "+";
            texte += texte ? " " + signe + " " + nombre + lettre : (x < 0 ? "−" : "") + nombre + lettre;
        });
        return texte || "0";
    }

    /* ---------- Un formulaire ---------- */

    function preparer(formulaire) {
        var champs = formulaire.querySelectorAll("[data-cible]");
        var haut = champs[0];
        var bas = champs[1];
        var duree = formulaire.querySelector("[name=duration]");
        var aide = formulaire.querySelector(".aide");
        var dernierChamp = bas;

        function cible(champ) {
            return document.getElementById(champ.dataset.cible);
        }

        /* ---------- Fraction entière : 10/(p² + 4p + 25) ---------- */

        function separer() {
            var position = haut.value.indexOf("/");
            if (position < 0) {
                return;
            }
            var parties = [haut.value.slice(0, position), haut.value.slice(position + 1)].map(function (x) { return x.trim(); });

            parties = parties.map(function (partie) {
                var niveau = 0, somme = false, ferme = -1;
                for (var k = 0; k < partie.length; k++) {
                    if (partie[k] === "(") { niveau++; }
                    if (partie[k] === ")" && --niveau === 0 && ferme < 0) { ferme = k; }
                    if (niveau === 0 && k > 0 && /[+\-−]/.test(partie[k])) { somme = true; }
                }
                if (somme) {
                    throw new Error("mettez le numérateur et le dénominateur entre parenthèses, par exemple 10/(p² + 4p + 25).");
                }
                return partie[0] === "(" && ferme === partie.length - 1 ? partie.slice(1, -1).trim() : partie;
            });

            haut.value = parties[0];
            bas.value = parties[1];
        }

        /* ---------- Vérification et messages ---------- */

        function afficher(message, erreur) {
            aide.textContent = message;
            aide.classList.toggle("erreur", Boolean(erreur));
        }

        function verifier() {
            var noms = [[haut, "Numérateur"], [bas, "Dénominateur"]];
            haut.removeAttribute("aria-invalid");
            bas.removeAttribute("aria-invalid");

            var c = noms.map(function (paire) {
                try {
                    if (paire[0] === haut) {
                        separer();
                    }
                    return coefficients(lire(paire[0].value));
                } catch (erreur) {
                    paire[0].setAttribute("aria-invalid", "true");
                    erreur.message = paire[1] + " : " + erreur.message;
                    erreur.champ = paire[0];
                    throw erreur;
                }
            });

            if (c[1].length === 1 && c[1][0] === 0) {
                bas.setAttribute("aria-invalid", "true");
                throw Object.assign(new Error("Dénominateur : il ne peut pas être nul."), { champ: bas });
            }
            if (c[0].length > c[1].length) {
                haut.setAttribute("aria-invalid", "true");
                throw Object.assign(new Error("Numérateur : son degré ne doit pas dépasser celui du dénominateur."), { champ: haut });
            }
            return c;
        }

        function actualiser() {
            if (!haut.value.trim() || !bas.value.trim()) {
                afficher(AIDE);
                return;
            }
            try {
                verifier();
                afficher("");
            } catch (erreur) {
                afficher(erreur.message, true);
            }
        }

        /* Remplace p^2 par p² pendant la frappe. */
        function embellir(champ) {
            var avant = champ.value;
            var apres = avant.replace(/\^([2-9])/g, function (tout, d) { return EXPOSANTS[d]; });
            if (apres !== avant) {
                var curseur = champ.selectionStart - (avant.length - apres.length);
                champ.value = apres;
                champ.setSelectionRange(curseur, curseur);
            }
        }

        [haut, bas].forEach(function (champ) {
            champ.addEventListener("focus", function () { dernierChamp = champ; });
            champ.addEventListener("input", function () {
                embellir(champ);
                champ.removeAttribute("aria-invalid");
                afficher(AIDE);
            });
            champ.addEventListener("change", actualiser);
        });

        formulaire.querySelectorAll(".touches button").forEach(function (bouton) {
            bouton.addEventListener("mousedown", function (e) { e.preventDefault(); });
            bouton.addEventListener("click", function () {
                dernierChamp.focus();
                dernierChamp.setRangeText(bouton.dataset.texte, dernierChamp.selectionStart, dernierChamp.selectionEnd, "end");
                embellir(dernierChamp);
            });
        });

        formulaire.addEventListener("submit", function (e) {
            try {
                var c = verifier();
                var secondes = duree ? Number(duree.value) : 1;
                if (!(secondes >= 0.2 && secondes <= 100)) {
                    throw Object.assign(new Error("Durée : entrez un nombre entre 0,2 et 100 secondes."), { champ: duree });
                }
                cible(haut).value = c[0].join(", ");
                cible(bas).value = c[1].join(", ");
            } catch (erreur) {
                e.preventDefault();
                afficher(erreur.message, true);
                if (erreur.champ) {
                    erreur.champ.focus();
                }
            }
        });

        /* Au chargement, réécrit les anciens coefficients sous forme de fonction. */
        [haut, bas].forEach(function (champ) {
            var valeur = cible(champ).value;
            if (valeur.trim()) {
                try {
                    champ.value = ecrire(coefficients(lire(valeur)));
                } catch (erreur) {
                    champ.value = valeur;
                }
            }
        });
        actualiser();
    }

    document.querySelectorAll("form[data-fonction]").forEach(preparer);
})();