package fr.awen.app

import android.app.AlarmManager
import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.os.SystemClock
import android.os.VibrationAttributes
import android.os.VibrationEffect
import android.os.VibratorManager
import android.view.View
import android.widget.RemoteViews
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

/**
 * Le widget « Salle » : ce qu'il sait de la séance, et comment il la dessine.
 *
 * La séance arrive de deux côtés, sous la même forme (voir routes/widget.py) :
 * la page de séance ouverte dans l'application, par le pont JavaScript, à
 * chaque série ; et GET /api/widget/salle quand le widget se rafraîchit.
 * Le widget y ajoute deux choses à lui : l'exercice affiché (touché dans
 * la liste quand la machine est prise) et la fin du repos en cours.
 *
 * Sans séance, le même widget montre la recherche d'emploi (GET
 * /api/widget/emploi) et lance l'analyse des offres (POST /api/widget/analyser).
 */
object Salle {
    const val ACTION_CHRONO = "fr.awen.app.CHRONO"
    const val ACTION_CHOISIR = "fr.awen.app.CHOISIR"
    const val EXTRA_EXO = "exo"
    const val ACTION_FIN_REPOS = "fr.awen.app.FIN_REPOS"
    const val ACTION_ANALYSER = "fr.awen.app.ANALYSER"
    const val ACTION_RELIRE = "fr.awen.app.RELIRE"

    private const val PREFS = "salle"

    class Serie(val reps: Int, val v: Double)

    class Exo(
        val id: Int, val nom: String, val faites: Int, val prevues: Int, val repos: Int,
        val secondes: Boolean, val charge: Double?, val assist: Boolean,
        val series: List<Serie>, val avant: List<Serie>, val avantLe: String,
        val objectifs: List<Int>,
    ) {
        val fini get() = prevues in 1..faites
    }

    private fun prefs(c: Context) = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    /** La recherche d'emploi, à part : la fin d'une séance n'efface qu'elle. */
    private fun prefsEmploi(c: Context) = c.getSharedPreferences("emploi", Context.MODE_PRIVATE)

    private fun emploi(c: Context): JSONObject? =
        prefsEmploi(c).getString("etat", null)?.let { runCatching { JSONObject(it) }.getOrNull() }

    private fun garderEmploi(c: Context, j: JSONObject) {
        prefsEmploi(c).edit().putString("etat", j.toString())
            .putLong("lu_le", System.currentTimeMillis()).apply()
        // Une analyse tourne : revenir voir dans trois minutes.
        if (j.optBoolean("en_cours")) relireDans(c, 3 * 60_000L)
    }

    private fun series(a: org.json.JSONArray?): List<Serie> =
        if (a == null) emptyList()
        else (0 until a.length()).map { a.getJSONObject(it).let { s -> Serie(s.optInt("reps"), s.optDouble("v", 0.0)) } }

    private fun exercices(seance: JSONObject?): List<Exo> {
        val a = seance?.optJSONArray("exercices") ?: return emptyList()
        return (0 until a.length()).map {
            val e = a.getJSONObject(it)
            val obj = e.optJSONArray("objectifs")
            Exo(e.getInt("id"), e.optString("nom"), e.optInt("faites"), e.optInt("prevues"),
                e.optInt("repos", 60), e.optString("unite") == "sec",
                if (e.isNull("charge")) null else e.optDouble("charge"),
                e.optBoolean("assist"), series(e.optJSONArray("series")),
                series(e.optJSONArray("avant")), e.optString("avant_le"),
                if (obj == null) emptyList() else (0 until obj.length()).map { i -> obj.optInt(i) })
        }
    }

    private fun seance(c: Context): JSONObject? =
        prefs(c).getString("seance", null)?.let { runCatching { JSONObject(it) }.getOrNull() }

    /** L'exercice affiché : celui choisi (dans la page ou par « Autre »),
     *  sinon le premier commencé, sinon le premier à faire, comme la page. */
    private fun focus(c: Context, exos: List<Exo>): Exo? {
        val choisi = prefs(c).getInt("focus", -1)
        return exos.firstOrNull { it.id == choisi }
            ?: exos.firstOrNull { it.faites in 1 until it.prevues }
            ?: exos.firstOrNull { !it.fini }
            ?: exos.firstOrNull()
    }

    // ------------------------------------------------------------------
    // Ce qui change l'état

    /** Depuis la page de séance (pont JavaScript). */
    fun depuisLaPage(c: Context, json: String) {
        val j = runCatching { JSONObject(json) }.getOrNull() ?: return
        val p = prefs(c)
        val e = p.edit()
        if (p.getInt("seance_id", -1) != j.optInt("id")) {
            e.putInt("seance_id", j.optInt("id")).putLong("deadline", 0)
        }
        e.putString("seance", json)
        if (!j.isNull("focus")) e.putInt("focus", j.getInt("focus"))
        // Le chrono de la page et celui du widget sont deux boutons du même
        // repos : le plus tardif gagne, sauf si la page vient de le passer.
        val page = j.optLong("deadline")
        when {
            j.optBoolean("passe") -> e.putLong("deadline", 0).putBoolean("reparti", true)
            page > p.getLong("deadline", 0) -> e.putLong("deadline", page).putBoolean("reparti", false)
        }
        e.apply()
        programmerFin(c)
        dessiner(c)
    }

    /** La séance est terminée ou annulée dans la page. */
    fun fin(c: Context) {
        prefs(c).edit().clear().apply()
        programmerFin(c)
        dessiner(c)
    }

    /** Depuis le serveur. Renvoie false s'il n'a pas répondu. */
    fun rafraichir(c: Context): Boolean {
        val j = Api.salle() ?: return false
        val s = j.optJSONObject("seance")
        val p = prefs(c)
        if (s == null) {
            p.edit().clear().apply()
            Api.emploi()?.let { garderEmploi(c, it) }
        } else {
            val e = p.edit().putString("seance", s.toString())
            if (p.getInt("seance_id", -1) != s.optInt("id")) {
                e.putInt("seance_id", s.optInt("id")).remove("focus").putLong("deadline", 0)
            }
            e.apply()
        }
        programmerFin(c)
        dessiner(c)
        return true
    }

    /** Toucher le chrono : lance la récup de l'exercice affiché, ou l'arrête. */
    fun toucherChrono(c: Context) {
        val p = prefs(c)
        if (p.getLong("deadline", 0) > System.currentTimeMillis()) {
            p.edit().putLong("deadline", 0).putBoolean("reparti", true).apply()
        } else {
            val exo = focus(c, exercices(seance(c))) ?: return
            p.edit().putLong("deadline", System.currentTimeMillis() + exo.repos * 1000L)
                .putBoolean("reparti", false).apply()
        }
        programmerFin(c)
        dessiner(c)
    }

    /** Un exercice touché dans la liste : la machine est prise, on en fait un autre. */
    fun choisir(c: Context, id: Int) {
        if (exercices(seance(c)).none { it.id == id }) return
        prefs(c).edit().putInt("focus", id).apply()
        dessiner(c)
    }

    /** Le bouton « Lancer l'analyse » : à appeler hors du fil principal. */
    fun analyser(c: Context) {
        prefsEmploi(c).edit().putBoolean("lancement", true).apply()
        dessiner(c)
        val j = Api.analyser()
        prefsEmploi(c).edit().putBoolean("lancement", false).apply()
        if (j != null) garderEmploi(c, j)
        dessiner(c)
    }

    private fun relireDans(c: Context, ms: Long) {
        val am = c.getSystemService(AlarmManager::class.java) ?: return
        am.setAndAllowWhileIdle(AlarmManager.RTC, System.currentTimeMillis() + ms,
            action(c, ACTION_RELIRE, 4))
    }

    /** L'alarme de fin de repos : vibrer, et repasser en attente. */
    fun finDuRepos(c: Context) {
        val p = prefs(c)
        val d = p.getLong("deadline", 0)
        if (d == 0L || d > System.currentTimeMillis() + 1500) return   // repos relancé entre-temps
        p.edit().putLong("deadline", 0).putBoolean("reparti", true).apply()
        val v = c.getSystemService(VibratorManager::class.java)?.defaultVibrator
        v?.vibrate(VibrationEffect.createWaveform(longArrayOf(0, 350, 150, 350, 150, 600), -1),
            VibrationAttributes.createForUsage(VibrationAttributes.USAGE_ALARM))
        dessiner(c)
    }

    private fun programmerFin(c: Context) {
        val am = c.getSystemService(AlarmManager::class.java) ?: return
        val pi = PendingIntent.getBroadcast(c, 3,
            Intent(c, SalleWidget::class.java).setAction(ACTION_FIN_REPOS),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        am.cancel(pi)
        val d = prefs(c).getLong("deadline", 0)
        if (d <= System.currentTimeMillis()) return
        if (am.canScheduleExactAlarms()) {
            am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, d, pi)
        } else {
            am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, d, pi)
        }
    }

    // ------------------------------------------------------------------
    // Le dessin

    private val BLOCS = intArrayOf(R.id.b1, R.id.b2, R.id.b3, R.id.b4, R.id.b5, R.id.b6)
    private val LIGNES = intArrayOf(R.id.r1, R.id.r2, R.id.r3, R.id.r4, R.id.r5, R.id.r6, R.id.r7, R.id.r8)
    private val NOMS = intArrayOf(R.id.r1_nom, R.id.r2_nom, R.id.r3_nom, R.id.r4_nom,
        R.id.r5_nom, R.id.r6_nom, R.id.r7_nom, R.id.r8_nom)
    private val DETAILS = intArrayOf(R.id.r1_det, R.id.r2_det, R.id.r3_det, R.id.r4_det,
        R.id.r5_det, R.id.r6_det, R.id.r7_det, R.id.r8_det)
    private val NOMBRES = intArrayOf(R.id.r1_n, R.id.r2_n, R.id.r3_n, R.id.r4_n,
        R.id.r5_n, R.id.r6_n, R.id.r7_n, R.id.r8_n)

    private const val ACCENT = 0xFF6EE7B7.toInt()
    private const val FOND = 0xFF0F1115.toInt()
    private const val TEXTE = 0xFFE6E6E6.toInt()
    private const val DOUX = 0xFFA8B0BF.toInt()
    private const val DISCRET = 0xFF8B93A3.toInt()

    fun dessiner(c: Context) {
        val am = AppWidgetManager.getInstance(c)
        val ids = am.getAppWidgetIds(ComponentName(c, SalleWidget::class.java))
        if (ids.isEmpty()) return
        val v = vue(c)
        ids.forEach { am.updateAppWidget(it, v) }
    }

    private fun pluriel(n: Int, mot: String) = "$n $mot" + if (n > 1) "s" else ""

    private fun mmss(s: Int) = "%d:%02d".format(s / 60, s % 60)

    /** 22,68 → « 22,7 » ; 41.0 → « 41 », comme sur la pile. */
    private fun kg(v: Double): String {
        val r = Math.round(v * 10) / 10.0
        return if (r == Math.floor(r)) r.toLong().toString() else r.toString().replace('.', ',')
    }

    /** « 13-12-12-12 à 22,7 kg », ou série par série si la charge a bougé. */
    private fun ecrire(series: List<Serie>, secondes: Boolean): String {
        if (series.isEmpty()) return ""
        val u = if (secondes) " s" else ""
        val charges = series.map { kg(it.v) }.distinct()
        return when {
            series.all { it.v <= 0.0 } -> series.joinToString("-") { "${it.reps}" } + u
            charges.size == 1 -> series.joinToString("-") { "${it.reps}" } + u + " à " + charges[0] + " kg"
            else -> series.joinToString(" · ") { "${it.reps}×${kg(it.v)}" }
        }
    }

    private fun vue(c: Context): RemoteViews {
        val s = seance(c)
        val exos = exercices(s)
        val exo = focus(c, exos)
        if (s == null || exo == null) return vueEmploi(c)
        val v = RemoteViews(c.packageName, R.layout.widget_salle)

        // La séance : nom, séries, durée qui défile toute seule.
        val faites = s.optInt("faites")
        val prevues = s.optInt("prevues")
        v.setTextViewText(R.id.seance, s.optString("seance").uppercase())
        v.setTextViewText(R.id.compte, "%d / %d séries".format(faites, prevues))
        val debut = s.optLong("debut")
        if (debut > 0) {
            v.setViewVisibility(R.id.duree, View.VISIBLE)
            v.setChronometer(R.id.duree,
                SystemClock.elapsedRealtime() - (System.currentTimeMillis() - debut), "⏱ %s", true)
        } else {
            v.setViewVisibility(R.id.duree, View.GONE)
        }
        v.setViewVisibility(R.id.barre, View.VISIBLE)
        v.setProgressBar(R.id.barre, prevues.coerceAtLeast(1), faites.coerceAtMost(prevues), false)
        v.setOnClickPendingIntent(R.id.racine, ouvrir(c, "/workouts/session", 12))

        // L'exercice affiché : la série en cours, ce qu'il y a à battre.
        val n = exo.faites
        val unite = if (exo.secondes) "s" else "reps"
        val charge = exo.charge?.let { kg(it) + if (exo.assist) " kg d'assist." else " kg" }
        v.setTextViewText(R.id.nom, exo.nom)
        v.setTextViewText(R.id.objectif, when {
            exo.fini -> listOfNotNull("Terminé : " + ecrire(exo.series, exo.secondes)).joinToString()
            n < exo.objectifs.size ->
                listOfNotNull("Série ${n + 1}/${exo.prevues}", "à battre ${exo.objectifs[n]} $unite", charge)
                    .joinToString(" · ")
            else -> listOfNotNull("Série ${n + 1}/${exo.prevues}", charge).joinToString(" · ")
        })
        v.setOnClickPendingIntent(R.id.tete, ouvrir(c, "/workouts/session?exo=${exo.id}", 11))

        // Le chrono : un compte à rebours que le lanceur fait tourner seul.
        val p = prefs(c)
        val reste = p.getLong("deadline", 0) - System.currentTimeMillis()
        val reparti = p.getBoolean("reparti", false)
        if (reste > 0) {
            v.setViewVisibility(R.id.attente, View.GONE)
            v.setViewVisibility(R.id.chrono, View.VISIBLE)
            v.setChronometer(R.id.chrono, SystemClock.elapsedRealtime() + reste, null, true)
            v.setChronometerCountDown(R.id.chrono, true)
            v.setTextViewText(R.id.etiquette, "RÉCUP · TOUCHE POUR ARRÊTER")
            v.setInt(R.id.racine, "setBackgroundResource", R.drawable.bg_carte_repos)
        } else {
            v.setViewVisibility(R.id.chrono, View.GONE)
            v.setViewVisibility(R.id.attente, View.VISIBLE)
            v.setTextViewText(R.id.attente, "▶ " + mmss(exo.repos))
            v.setTextViewText(R.id.etiquette, when {
                exo.fini -> "EXERCICE BOUCLÉ"
                reparti -> "C'EST REPARTI · SÉRIE ${n + 1}"
                else -> "LANCER LA RÉCUP"
            })
            v.setInt(R.id.racine, "setBackgroundResource",
                if (reparti && !exo.fini) R.drawable.bg_carte_go else R.drawable.bg_carte)
        }
        v.setOnClickPendingIntent(R.id.zone_chrono, action(c, ACTION_CHRONO, 2))

        // Une case par série : les reps faites, la suivante entourée, les
        // autres avec ce qu'il y a à battre.
        v.setViewVisibility(R.id.blocs, View.VISIBLE)
        BLOCS.forEachIndexed { i, id ->
            val visible = i < exo.prevues.coerceIn(1, BLOCS.size)
            v.setViewVisibility(id, if (visible) View.VISIBLE else View.GONE)
            if (!visible) return@forEachIndexed
            val faite = exo.series.getOrNull(i)
            val but = exo.objectifs.getOrNull(i)
            when {
                faite != null -> {
                    v.setTextViewText(id, "${faite.reps}")
                    v.setTextColor(id, FOND)
                    v.setInt(id, "setBackgroundResource", R.drawable.bloc_plein)
                }
                i == n -> {
                    v.setTextViewText(id, but?.toString() ?: "•")
                    v.setTextColor(id, ACCENT)
                    v.setInt(id, "setBackgroundResource", R.drawable.bloc_suivant)
                }
                else -> {
                    v.setTextViewText(id, but?.toString() ?: "")
                    v.setTextColor(id, DISCRET)
                    v.setInt(id, "setBackgroundResource", R.drawable.bloc_vide)
                }
            }
        }

        // La dernière fois.
        if (exo.avant.isNotEmpty()) {
            v.setViewVisibility(R.id.avant, View.VISIBLE)
            v.setTextViewText(R.id.avant,
                (if (exo.avantLe.isNotBlank()) "Le ${exo.avantLe} : " else "Dernière fois : ") +
                    ecrire(exo.avant, exo.secondes))
        } else {
            v.setViewVisibility(R.id.avant, View.VISIBLE)
            v.setTextViewText(R.id.avant, "Première fois sur cet exercice")
        }

        // La liste : l'exercice affiché surligné, les finis cochés.
        v.setViewVisibility(R.id.liste, View.VISIBLE)
        LIGNES.forEachIndexed { i, ligne ->
            val e = exos.getOrNull(i)
            v.setViewVisibility(ligne, if (e == null) View.GONE else View.VISIBLE)
            if (e == null) return@forEachIndexed
            val actif = e.id == exo.id
            v.setTextViewText(NOMS[i], (if (e.fini) "✓ " else "") + e.nom)
            v.setTextColor(NOMS[i], when { actif -> ACCENT; e.fini -> DISCRET; else -> DOUX })
            // Commencé : ses séries du jour ; sinon, la charge et ce qu'il y a à battre.
            v.setTextViewText(DETAILS[i], when {
                e.series.isNotEmpty() -> ecrire(e.series, e.secondes)
                else -> listOfNotNull(e.charge?.let { kg(it) + " kg" },
                    e.objectifs.firstOrNull()?.let { "objectif $it" }).joinToString(" · ")
            })
            v.setTextColor(DETAILS[i], if (actif) DOUX else DISCRET)
            v.setTextViewText(NOMBRES[i], "${e.faites}/${e.prevues}")
            v.setTextColor(NOMBRES[i], if (actif) ACCENT else DISCRET)
            v.setInt(ligne, "setBackgroundResource", if (actif) R.drawable.ligne_active else R.drawable.ligne)
            v.setOnClickPendingIntent(ligne, PendingIntent.getBroadcast(c, 100 + i,
                Intent(c, SalleWidget::class.java).setAction(ACTION_CHOISIR).putExtra(EXTRA_EXO, e.id),
                PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT))
        }
        return v
    }

    private val OFFRES = intArrayOf(R.id.o1, R.id.o2, R.id.o3, R.id.o4)
    private val TITRES = intArrayOf(R.id.o1_titre, R.id.o2_titre, R.id.o3_titre, R.id.o4_titre)
    private val SOUS = intArrayOf(R.id.o1_sous, R.id.o2_sous, R.id.o3_sous, R.id.o4_sous)
    private val SCORES = intArrayOf(R.id.o1_score, R.id.o2_score, R.id.o3_score, R.id.o4_score)

    /** Hors séance : les trois chiffres, les offres à regarder, le bouton. */
    private fun vueEmploi(c: Context): RemoteViews {
        val v = RemoteViews(c.packageName, R.layout.widget_emploi)
        val j = emploi(c)
        val lancement = prefsEmploi(c).getBoolean("lancement", false)
        v.setOnClickPendingIntent(R.id.racine, ouvrir(c, "/jobs/?vue=selection", 20))
        v.setOnClickPendingIntent(R.id.tete, action(c, ACTION_RELIRE, 21))

        val enCours = lancement || j?.optBoolean("en_cours") == true
        v.setTextViewText(R.id.analyser, if (enCours) "Analyse en cours…" else "Lancer l'analyse")
        v.setInt(R.id.analyser, "setBackgroundResource",
            if (enCours) R.drawable.bouton_attente else R.drawable.bouton)
        v.setTextColor(R.id.analyser, if (enCours) ACCENT else FOND)
        v.setOnClickPendingIntent(R.id.analyser, action(c, ACTION_ANALYSER, 22))

        if (j == null) {
            v.setViewVisibility(R.id.offres, View.GONE)
            v.setViewVisibility(R.id.vide, View.VISIBLE)
            v.setTextViewText(R.id.vide, "Awen ne répond pas encore : touche ↻ pour réessayer")
            return v
        }
        v.setTextViewText(R.id.recuperees, j.optInt("recuperees").toString())
        v.setTextViewText(R.id.pour_claude, j.optInt("pour_claude").toString())
        v.setTextViewText(R.id.pour_toi, j.optInt("pour_toi").toString())
        val lu = prefsEmploi(c).getLong("lu_le", 0)
        v.setTextViewText(R.id.maj, if (lu > 0) "↻ " + java.text.SimpleDateFormat("HH:mm",
            java.util.Locale.FRANCE).format(java.util.Date(lu)) else "↻")

        val offres = j.optJSONArray("offres")
        val n = offres?.length() ?: 0
        v.setViewVisibility(R.id.offres, if (n == 0) View.GONE else View.VISIBLE)
        v.setViewVisibility(R.id.vide, if (n == 0) View.VISIBLE else View.GONE)
        v.setTextViewText(R.id.vide, "Rien à regarder pour l'instant")
        OFFRES.forEachIndexed { i, ligne ->
            val o = if (i < n) offres!!.getJSONObject(i) else null
            v.setViewVisibility(ligne, if (o == null) View.GONE else View.VISIBLE)
            if (o == null) return@forEachIndexed
            v.setTextViewText(TITRES[i], o.optString("intitule"))
            v.setTextViewText(SOUS[i], listOf(o.optString("entreprise"), o.optString("site"))
                .filter { it.isNotBlank() }.joinToString(" · "))
            v.setTextViewText(SCORES[i], if (o.isNull("score")) "" else o.optInt("score").toString())
            v.setTextColor(SCORES[i], if (o.optString("verdict") == "postuler") ACCENT else DOUX)
            v.setOnClickPendingIntent(ligne,
                ouvrir(c, "/jobs/?vue=selection#collectee-${o.optInt("id")}", 30 + i))
        }

        val t = j.optJSONObject("dernier_tri")
        v.setTextViewText(R.id.dernier, when {
            t == null -> "Aucune analyse encore"
            t.optString("etat") == "erreur" -> "${t.optString("debut")} : l'analyse a échoué"
            t.optString("etat") == "en_cours" -> "Lancée le ${t.optString("debut")}"
            else -> "${t.optString("debut")} : " + listOf(
                pluriel(t.optInt("nouvelles"), "nouvelle"), pluriel(t.optInt("jugees"), "jugée"),
                pluriel(t.optInt("retenues"), "retenue")).joinToString(", ")
        })
        return v
    }

    private fun action(c: Context, a: String, code: Int): PendingIntent =
        PendingIntent.getBroadcast(c, code, Intent(c, SalleWidget::class.java).setAction(a),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)

    private fun ouvrir(c: Context, chemin: String, code: Int): PendingIntent =
        PendingIntent.getActivity(c, code,
            Intent(c, MainActivity::class.java).putExtra(MainActivity.EXTRA_CHEMIN, chemin)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
}

/** Le serveur Awen : par Tailscale d'abord, par le réseau local en secours. */
object Api {
    fun bases() = listOf(BuildConfig.AWEN_URL, BuildConfig.AWEN_URL_LAN).filter { it.isNotBlank() }

    fun salle(): JSONObject? = lire("/api/widget/salle")
    fun emploi(): JSONObject? = lire("/api/widget/emploi")
    fun analyser(): JSONObject? = lire("/api/widget/analyser", post = true)

    private fun lire(chemin: String, post: Boolean = false): JSONObject? {
        for (base in bases()) {
            val r = runCatching {
                val cx = URL(base.trimEnd('/') + chemin).openConnection() as HttpURLConnection
                cx.connectTimeout = 3000
                cx.readTimeout = 4000
                cx.setRequestProperty("X-API-Key", BuildConfig.WIDGET_KEY)
                if (post) {
                    cx.requestMethod = "POST"
                    cx.readTimeout = 15000
                }
                try {
                    if (cx.responseCode == 200) JSONObject(cx.inputStream.bufferedReader().readText()) else null
                } finally {
                    cx.disconnect()
                }
            }.getOrNull()
            if (r != null) return r
        }
        return null
    }
}
