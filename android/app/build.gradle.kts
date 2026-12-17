import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.plugin.compose")
}

// Własny klucz podpisu (opcjonalnie): plik keystore.properties obok settings.gradle.kts z polami
// storeFile, storePassword, keyAlias, keyPassword. Bez niego wersja „release” jest podpisana kluczem debug –
// wystarczy do instalacji na własnym telefonie.
val keystoreProps = Properties().apply {
    val f = rootProject.file("keystore.properties")
    if (f.exists()) f.inputStream().use { load(it) }
}

android {
    namespace = "pl.linkgrabber.share"
    compileSdk {
        version = release(37) { minorApiLevel = 2 }
    }

    defaultConfig {
        applicationId = "pl.linkgrabber.share"
        minSdk = 29
        targetSdk = 36
        versionCode = 5
        versionName = "1.0.0"
    }

    // yt-dlp z Pythonem to biblioteki natywne – osobny APK dla każdego rodzaju procesora (mniejszy plik)
    splits {
        abi {
            isEnable = true
            reset()
            include("arm64-v8a", "armeabi-v7a", "x86_64")
            isUniversalApk = false
        }
    }

    packaging {
        jniLibs.useLegacyPackaging = true      // youtubedl-android rozpakowuje Pythona z plików .so
    }

    signingConfigs {
        if (keystoreProps.isNotEmpty()) {
            create("own") {
                storeFile = rootProject.file(keystoreProps.getProperty("storeFile"))
                storePassword = keystoreProps.getProperty("storePassword")
                keyAlias = keystoreProps.getProperty("keyAlias")
                keyPassword = keystoreProps.getProperty("keyPassword")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            signingConfig = signingConfigs.findByName("own") ?: signingConfigs.getByName("debug")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    androidResources {
        localeFilters += listOf("en", "pl")   // tylko nasze języki – bez tłumaczeń bibliotek
    }
    buildFeatures {
        compose = true
    }
}

// Nazwy plików wydania, neutralne językowo: LinkGrabber-X.Y.Z-android-64bit.apk (nowsze telefony, prawie wszystkie)
// i LinkGrabber-X.Y.Z-android-32bit.apk (starsze telefony); x86_64 tylko do emulatora.
androidComponents {
    onVariants(selector().withBuildType("release")) { variant ->
        variant.outputs.forEach { out ->
            val abi = out.filters.firstOrNull {
                it.filterType == com.android.build.api.variant.FilterConfiguration.FilterType.ABI
            }?.identifier
            val label = when (abi) {
                "arm64-v8a" -> "64bit"
                "armeabi-v7a" -> "32bit"
                else -> abi ?: "universal"
            }
            (out as? com.android.build.api.variant.impl.VariantOutputImpl)?.outputFileName
                ?.set(out.versionName.map { "LinkGrabber-$it-android-$label.apk" })
        }
    }
}

dependencies {
    val composeBom = platform("androidx.compose:compose-bom:2026.12.00")
    implementation(composeBom)
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material:material-icons-core")
    implementation("androidx.compose.ui:ui")
    implementation("androidx.activity:activity-compose:1.13.0")
    implementation("androidx.core:core-ktx:1.20.0")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.11.0")
    // skaner kodów QR z usług Google Play – bez uprawnienia do aparatu
    implementation("com.google.android.gms:play-services-code-scanner:16.1.0")
    // pobieranie na telefonie: yt-dlp z Pythonem i ffmpeg (projekt youtubedl-android)
    implementation("io.github.junkfood02.youtubedl-android:library:0.18.1")
    implementation("io.github.junkfood02.youtubedl-android:ffmpeg:0.18.1")
    implementation("androidx.work:work-runtime-ktx:2.12.0")
    implementation("androidx.fragment:fragment-ktx:1.9.2")   // usługi Play ciągną starą wersję – nowa dla zgód (ActivityResult)

    testImplementation("junit:junit:4.13.2")
}
