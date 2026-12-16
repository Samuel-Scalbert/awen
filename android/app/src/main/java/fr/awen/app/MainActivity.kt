package fr.awen.app

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Bundle
import android.webkit.JavascriptInterface
import android.webkit.PermissionRequest
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient

/**
 * Awen, la même page que dans le navigateur, servie par Tailscale (ou le
 * réseau local en secours). La seule différence : la page reçoit
 * window.AwenWidget, qui prévient le widget « Salle » à chaque série.
 */
class MainActivity : Activity() {
    companion object {
        const val EXTRA_CHEMIN = "chemin"
    }

    private lateinit var web: WebView
    private var base = ""
    private var micEnAttente: PermissionRequest? = null

    /** Ce que la page de séance appelle (voir static/js/seance.js). */
    inner class Pont {
        @JavascriptInterface
        fun etat(json: String) = Salle.depuisLaPage(applicationContext, json)

        @JavascriptInterface
        fun fin() = Salle.fin(applicationContext)
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(etat: Bundle?) {
        super.onCreate(etat)
        web = WebView(this)
        setContentView(web)
        web.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true                 // la séance se souvient de son état
            mediaPlaybackRequiresUserGesture = false // le bip de fin de repos
        }
        web.addJavascriptInterface(Pont(), "AwenWidget")
        web.webViewClient = Client()
        web.webChromeClient = Chrome()
        base = Api.bases().firstOrNull() ?: ""
        if (etat != null) web.restoreState(etat) else charger(intent)
    }

    // Ouvrir Awen remet le widget à jour, même hors de la page de séance.
    override fun onResume() {
        super.onResume()
        Thread { Salle.rafraichir(applicationContext) }.start()
    }

    private fun charger(i: Intent?) {
        val chemin = i?.getStringExtra(EXTRA_CHEMIN) ?: "/"
        web.loadUrl(base.trimEnd('/') + chemin)
    }

    override fun onNewIntent(i: Intent) {
        super.onNewIntent(i)
        setIntent(i)
        if (i.hasExtra(EXTRA_CHEMIN)) charger(i)
    }

    override fun onSaveInstanceState(dehors: Bundle) {
        super.onSaveInstanceState(dehors)
        web.saveState(dehors)
    }

    @Deprecated("Le retour en arrière remonte l'historique de la page d'abord.")
    override fun onBackPressed() {
        if (web.canGoBack()) web.goBack() else super.onBackPressed()
    }

    private fun estAwen(u: Uri) = Api.bases().any { Uri.parse(it).host == u.host }

    private inner class Client : WebViewClient() {
        // Une offre d'emploi, un lien externe : dans le navigateur, pas ici.
        override fun shouldOverrideUrlLoading(v: WebView, r: WebResourceRequest): Boolean {
            if (estAwen(r.url)) return false
            runCatching { startActivity(Intent(Intent.ACTION_VIEW, r.url)) }
            return true
        }

        // Tailscale éteint à la maison : on retente par le réseau local.
        override fun onReceivedError(v: WebView, r: WebResourceRequest, e: WebResourceError) {
            if (!r.isForMainFrame) return
            val bases = Api.bases()
            val i = bases.indexOf(base)
            if (i >= 0 && i + 1 < bases.size) {
                val chemin = r.url.encodedPath + (r.url.encodedQuery?.let { "?$it" } ?: "")
                base = bases[i + 1]
                v.loadUrl(base.trimEnd('/') + chemin)
            } else {
                base = bases.firstOrNull() ?: ""
                val retour = base.trimEnd('/') + (r.url.encodedPath ?: "/")
                v.loadDataWithBaseURL(null, horsLigne(retour), "text/html", "utf-8", null)
            }
        }
    }

    // Jarvis et la dictée demandent le micro à la page.
    private inner class Chrome : WebChromeClient() {
        override fun onPermissionRequest(r: PermissionRequest) {
            if (PermissionRequest.RESOURCE_AUDIO_CAPTURE !in r.resources) {
                r.deny()
                return
            }
            if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
                r.grant(arrayOf(PermissionRequest.RESOURCE_AUDIO_CAPTURE))
            } else {
                micEnAttente = r
                requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), 1)
            }
        }
    }

    override fun onRequestPermissionsResult(code: Int, perms: Array<out String>, res: IntArray) {
        val r = micEnAttente ?: return
        micEnAttente = null
        if (res.firstOrNull() == PackageManager.PERMISSION_GRANTED) {
            r.grant(arrayOf(PermissionRequest.RESOURCE_AUDIO_CAPTURE))
        } else {
            r.deny()
        }
    }
}

private fun horsLigne(retour: String) = """<!doctype html><meta name=viewport content="width=device-width">
<body style="background:#0f1115;color:#e6e6e6;font:16px sans-serif;padding:2rem">
<h2 style="color:#6ee7b7">Awen injoignable</h2>
<p>Ni par Tailscale, ni par le réseau de la maison. Vérifie que Tailscale est
allumé sur le téléphone, puis réessaie.</p>
<p><a style="color:#6ee7b7" href="$retour">Réessayer</a></p>"""
