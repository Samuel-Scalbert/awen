package fr.awen.app

import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.Context
import android.content.Intent

/** Le widget « Salle » sur l'écran d'accueil. Toute la logique est dans Salle. */
class SalleWidget : AppWidgetProvider() {

    override fun onUpdate(c: Context, am: AppWidgetManager, ids: IntArray) = relire(c)

    /** Dessiner tout de suite ce qu'on sait, puis demander au serveur. */
    private fun relire(c: Context) {
        Salle.dessiner(c)
        val fini = goAsync()
        Thread {
            try {
                Salle.rafraichir(c)
            } finally {
                fini.finish()
            }
        }.start()
    }

    override fun onReceive(c: Context, intent: Intent) {
        when (intent.action) {
            Salle.ACTION_CHRONO -> Salle.toucherChrono(c)
            Salle.ACTION_CHOISIR -> Salle.choisir(c, intent.getIntExtra(Salle.EXTRA_EXO, -1))
            Salle.ACTION_FIN_REPOS -> Salle.finDuRepos(c)
            Intent.ACTION_MY_PACKAGE_REPLACED -> relire(c)
            Salle.ACTION_RELIRE -> relire(c)
            Salle.ACTION_ANALYSER -> {
                val fini = goAsync()
                Thread {
                    try {
                        Salle.analyser(c)
                    } finally {
                        fini.finish()
                    }
                }.start()
            }
            else -> super.onReceive(c, intent)
        }
    }
}
