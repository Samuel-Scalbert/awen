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
 * Le widget y ajoute deux choses à lui : l'exercice affiché (« Autre
 * exercice » quand la machine est prise) et la fin du repos en cours.
 */
object Salle {
    const val ACTION_CHRONO = "fr.awen.app.CHRONO"
    const val ACTION_AUTRE = "fr.awen.app.AUTRE"
    const val ACTION_FIN_REPOS = "fr.awen.app.FIN_REPOS"

    private const val PREFS = "salle"

    class Exo(val id: Int, val nom: String, val faites: Int, val prevues: Int, val repos: Int) {
        val fini get() = prevues in 1..faites
    }

    private fun prefs(c: Context) = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    private fun exercices(seance: JSONObject?): List<Exo> {
        val a = seance?.optJSONArray("exercices") ?: return emptyList()
        return (0 until a.length()).map {
            val e = a.getJSONObject(it)
            Exo(e.getInt("id"), e.optString("nom"), e.optInt("faites"),
                e.optInt("prevues"), e.optInt("repos", 60))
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

    /** « Autre exercice » : le suivant pas encore fini, dans l'ordre du programme. */
    fun autre(c: Context) {
        val exos = exercices(seance(c))
        val actuel = focus(c, exos) ?: return
        val i = exos.indexOf(actuel)
        val suivant = (1 until exos.size).map { exos[(i + it) % exos.size] }
            .firstOrNull { !it.fini } ?: return
        prefs(c).edit().putInt("focus", suivant.id).apply()
        dessiner(c)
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

    fun dessiner(c: Context) {
        val am = AppWidgetManager.getInstance(c)
        val ids = am.getAppWidgetIds(ComponentName(c, SalleWidget::class.java))
        if (ids.isEmpty()) return
        val v = vue(c)
        ids.forEach { am.updateAppWidget(it, v) }
    }

    private fun mmss(s: Int) = "%d:%02d".format(s / 60, s % 60)

    private fun vue(c: Context): RemoteViews {
        val v = RemoteViews(c.packageName, R.layout.widget_salle)
        val s = seance(c)
        val exos = exercices(s)
        val exo = focus(c, exos)

        if (s == null || exo == null) {
            v.setTextViewText(R.id.nom, "Pas de séance en cours")
            v.setTextViewText(R.id.sous, "Touche pour en commencer une")
            v.setViewVisibility(R.id.autre, View.GONE)
            v.setViewVisibility(R.id.chrono, View.GONE)
            v.setViewVisibility(R.id.attente, View.VISIBLE)
            v.setTextViewText(R.id.attente, "Awen")
            v.setTextViewText(R.id.etiquette, "SALLE")
            v.setViewVisibility(R.id.blocs, View.GONE)
            v.setViewVisibility(R.id.barre, View.GONE)
            v.setInt(R.id.racine, "setBackgroundResource", R.drawable.bg_carte)
            val ouvrir = ouvrir(c, "/workouts/", 10)
            v.setOnClickPendingIntent(R.id.racine, ouvrir)
            v.setOnClickPendingIntent(R.id.zone_chrono, ouvrir)
            v.setOnClickPendingIntent(R.id.tete, ouvrir)
            return v
        }

        val faites = s.optInt("faites")
        val prevues = s.optInt("prevues")
        val toutFini = exos.all { it.fini }
        v.setTextViewText(R.id.nom, if (toutFini) "Séance bouclée" else exo.nom)
        v.setTextViewText(R.id.sous, "%s · %d / %d séries".format(s.optString("seance"), faites, prevues))
        v.setOnClickPendingIntent(R.id.tete, ouvrir(c, "/workouts/session?exo=${exo.id}", 11))
        v.setOnClickPendingIntent(R.id.racine, ouvrir(c, "/workouts/session", 12))

        val autres = exos.count { !it.fini && it.id != exo.id }
        v.setViewVisibility(R.id.autre, if (autres > 0) View.VISIBLE else View.GONE)
        v.setOnClickPendingIntent(R.id.autre, action(c, ACTION_AUTRE, 1))

        // Le chrono : un compte à rebours que le lanceur fait tourner seul,
        // sans réveiller l'application chaque seconde.
        val p = prefs(c)
        val deadline = p.getLong("deadline", 0)
        val reste = deadline - System.currentTimeMillis()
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
            v.setTextViewText(R.id.etiquette,
                if (p.getBoolean("reparti", false)) "C'EST REPARTI" else "TOUCHE POUR LANCER LA RÉCUP")
            v.setInt(R.id.racine, "setBackgroundResource",
                if (p.getBoolean("reparti", false)) R.drawable.bg_carte_go else R.drawable.bg_carte)
        }
        v.setOnClickPendingIntent(R.id.zone_chrono, action(c, ACTION_CHRONO, 2))

        // Une case par série prévue de l'exercice affiché.
        v.setViewVisibility(R.id.blocs, View.VISIBLE)
        BLOCS.forEachIndexed { i, id ->
            v.setViewVisibility(id, if (i < exo.prevues.coerceAtMost(BLOCS.size)) View.VISIBLE else View.GONE)
            v.setInt(id, "setBackgroundResource",
                if (i < exo.faites) R.drawable.bloc_plein else R.drawable.bloc_vide)
        }
        v.setViewVisibility(R.id.barre, View.VISIBLE)
        v.setProgressBar(R.id.barre, prevues.coerceAtLeast(1), faites.coerceAtMost(prevues), false)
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

    private fun lire(chemin: String): JSONObject? {
        for (base in bases()) {
            val r = runCatching {
                val cx = URL(base.trimEnd('/') + chemin).openConnection() as HttpURLConnection
                cx.connectTimeout = 3000
                cx.readTimeout = 4000
                cx.setRequestProperty("X-API-Key", BuildConfig.WIDGET_KEY)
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
