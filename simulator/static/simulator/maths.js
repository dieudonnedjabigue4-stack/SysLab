/* SysLab : affiche les formules avec de vraies fractions, racines et indices.
   Il suffit de mettre class="maths" sur un élément contenant une formule. */
(function () {
    "use strict";

    var LETTRE = /[A-Za-zÀ-ÿœα-ωΑ-Ω’']/;
    var EXPOSANTS = "⁰¹²³⁴⁵⁶⁷⁸⁹";

    function proteger(t) {
        return t.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    }

    /* Parenthèse ou barre, collée à son contenu. */
    function borne(c) {
        return '<mo lspace="0" rspace="0">' + c + "</mo>";
    }

    /* Position de la fin d'un groupe ( ... ) ou | ... | qui commence en i. */
    function finGroupe(t, i) {
        if (t[i] === "|") {
            var j = t.indexOf("|", i + 1);
            return j < 0 ? t.length - 1 : j;
        }
        var niveau = 0;
        for (var k = i; k < t.length; k++) {
            if (t[k] === "(") { niveau++; }
            if (t[k] === ")" && --niveau === 0) { return k; }
        }
        return t.length - 1;
    }

    /* Coupe aux espaces, sans couper l'intérieur des groupes. */
    function morceaux(t) {
        var r = [], debut = 0;
        for (var i = 0; i <= t.length; i++) {
            if (i === t.length || t[i] === " ") {
                if (i > debut) { r.push(t.slice(debut, i)); }
                debut = i + 1;
            } else if (t[i] === "(" || t[i] === "|") {
                i = finGroupe(t, i);
            }
        }
        return r;
    }

    /* Un morceau sans espace : 0,1p²   y_max   √|Δ|   H(p) */
    function morceau(t) {
        var r = [], i = 0;

        function element() {
            var c = t[i], m;
            if ((m = /^\d+(?:,\d+)?/.exec(t.slice(i)))) {
                i += m[0].length;
                return "<mn>" + m[0] + "</mn>";
            }
            if (c === "(" || c === "|") {
                var fin = finGroupe(t, i), dedans = t.slice(i + 1, fin);
                i = fin + 1;
                return "<mrow>" + borne(c) + suite(dedans) + borne(c === "(" ? ")" : "|") + "</mrow>";
            }
            if (c === "√") {
                i++;
                return "<msqrt>" + element() + "</msqrt>";
            }
            if (LETTRE.test(c)) {
                var fin2 = i;
                while (fin2 < t.length && LETTRE.test(t[fin2])) { fin2++; }
                var mot = t.slice(i, fin2);
                if (mot.length > 1 && mot !== "ac" && mot !== "ωn") {
                    i = fin2;
                    return "<mtext>" + proteger(mot) + "</mtext>";
                }
                i++;
                var lettre = "<mi>" + c + "</mi>", indice = null;
                if ((m = /^_([A-Za-z]+)/.exec(t.slice(i)))) {
                    indice = m[1].length > 1 ? "<mtext>" + m[1] + "</mtext>" : "<mi>" + m[1] + "</mi>";
                } else if (/[pz]/.test(c) && (m = /^\d+/.exec(t.slice(i)))) {
                    indice = "<mn>" + m[0] + "</mn>";
                } else if ((m = /^∞/.exec(t.slice(i))) || (c === "ω" && (m = /^n/.exec(t.slice(i))))) {
                    indice = "<mi>" + m[0] + "</mi>";
                }
                if (indice) {
                    i += m[0].length;
                    return "<msub>" + lettre + indice + "</msub>";
                }
                return lettre;
            }
            i++;
            if (c === "∞") { return "<mi>∞</mi>"; }
            if (c === "×") { return '<mo lspace="0.2em" rspace="0.2em">×</mo>'; }
            return /[.:;%°]/.test(c) ? "<mtext>" + c + "</mtext>" : "<mo>" + proteger(c) + "</mo>";
        }

        while (i < t.length) {
            var e = element(), m;
            if (EXPOSANTS.indexOf(t[i]) >= 0 && i < t.length) {
                var n = "";
                while (i < t.length && EXPOSANTS.indexOf(t[i]) >= 0) { n += EXPOSANTS.indexOf(t[i++]); }
                e = "<msup>" + e + "<mn>" + n + "</mn></msup>";
            } else if ((m = /^\^([−-]?\d+)/.exec(t.slice(i)))) {
                i += m[0].length;
                e = "<msup>" + e + "<mn>" + m[1] + "</mn></msup>";
            }
            r.push(e);
        }
        return "<mrow>" + r.join("") + "</mrow>";
    }

    function sansParentheses(t) {
        return t[0] === "(" && finGroupe(t, 0) === t.length - 1 ? suite(t.slice(1, -1)) : morceau(t);
    }

    /* Une suite de morceaux séparés par des espaces, avec ses fractions. */
    function suite(t) {
        var p = morceaux(t), r = [], signe;
        for (var i = 0; i < p.length; i++) {
            if (p[i + 1] === "/" && p[i + 2]) {
                signe = p[i].length > 1 && p[i][0] === "−" ? "<mo>−</mo>" : "";
                r.push("<mrow>" + signe + "<mfrac><mrow>" + sansParentheses(signe ? p[i].slice(1) : p[i]) + "</mrow><mrow>" + sansParentheses(p[i + 2]) + "</mrow></mfrac></mrow>");
                i += 2;
            } else {
                var texte = /^[A-Za-zÀ-ÿœ’']{2,}$/.test(p[i]) || /^[.:;%·]$/.test(p[i]) || (p[i] === "s" && /\d$/.test(p[i - 1] || ""));
                var avant = i > 0 && !/^[=+−±×<>≤≥]$/.test(p[i - 1]) && !/^[=+−±×<>≤≥]$/.test(p[i]);
                r.push((avant ? '<mspace width="0.28em"></mspace>' : "") + (texte ? "<mtext>" + proteger(p[i]) + "</mtext>" : morceau(p[i])));
            }
        }
        return r.join("");
    }

    function formule(t) {
        t = t.trim().replace(/\s+/g, " ");

        // Les phrases restent du texte normal.
        var mots = t.match(/[A-Za-zÀ-ÿœ’']{2,}/g) || [];
        if (mots.length >= 3 && t.indexOf("=") < 0) {
            return proteger(t);
        }

        // Un nombre négatif après un signe prend des parenthèses : 4 × (−3).
        t = t.replace(/([×−+]) −(\d+(?:,\d+)?(?:×10\^−?\d+)?)/g, "$1 (−$2)")
             .replace(/= (−\d+(?:,\d+)?|−?\d+(?:,\d+)?×10\^−?\d+)² −/g, "= ($1)² −");

        // Une balise par égalité, pour pouvoir passer à la ligne.
        return t.split(" = ").map(function (partie, k) {
            return '<math displaystyle="true">' + (k ? '<mo lspace="0" rspace="0.3em">=</mo>' : "") + suite(partie) + "</math>";
        }).join(" ");
    }

    function convertir() {
        document.querySelectorAll(".maths").forEach(function (e) {
            var texte = e.textContent;
            e.innerHTML = formule(texte);
            e.setAttribute("data-texte", texte.trim());
        });
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", convertir);
    } else {
        convertir();
    }
})();