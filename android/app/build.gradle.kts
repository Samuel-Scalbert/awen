import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

// Les adresses du serveur et la clé des widgets viennent de local.properties,
// hors git : le dépôt est public.
val local = Properties().apply {
    val f = rootProject.file("local.properties")
    if (f.exists()) f.inputStream().use { load(it) }
}

fun texte(cle: String, defaut: String = "") =
    "\"" + (local.getProperty(cle) ?: defaut).replace("\\", "\\\\").replace("\"", "\\\"") + "\""

android {
    namespace = "fr.awen.app"
    compileSdk = 34

    defaultConfig {
        applicationId = "fr.awen.app"
        minSdk = 31
        targetSdk = 34
        versionCode = 1
        versionName = "1.0"
        buildConfigField("String", "AWEN_URL", texte("awen.url"))
        buildConfigField("String", "AWEN_URL_LAN", texte("awen.url.lan"))
        buildConfigField("String", "WIDGET_KEY", texte("awen.widget.key"))
    }

    buildTypes {
        // Une seule version, installée par câble : la version de débogage
        // suffit, signée par la clé de débogage du PC.
        debug {
            isMinifyEnabled = false
        }
    }
    buildFeatures {
        buildConfig = true
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
}
