import java.util.Properties

plugins { id("com.android.application"); id("org.jetbrains.kotlin.android") }

// One version for the PC and the phone: it is read from the desktop app. -Plm.version=9.9.9 is for the tests of the version lock.
val appinfo = file("../../lmonitor/engine/appinfo.py").readText()
val ver = (findProperty("lm.version") as String?) ?: Regex("""VERSION\s*=\s*"([\d.]+)"""").find(appinfo)!!.groupValues[1]
val code = ver.split(".").map { it.toInt() }.let { it[0] * 1_000_000 + it[1] * 1_000 + it[2] }

// The key of the releases is outside the repository and never goes into it (docs/BUILD.md). Without it only the "proof" build can be made.
val keyFile = File(System.getProperty("user.home"), ".lmonitor/lmonitor-android.properties")
val key = Properties().apply { if (keyFile.exists()) keyFile.inputStream().use { load(it) } }

android {
    namespace = "io.github.unrealhamed.lmonitor"
    compileSdk = 36
    buildToolsVersion = "36.0.0"
    defaultConfig {
        applicationId = "io.github.unrealhamed.lmonitor"
        minSdk = 26; targetSdk = 36; versionCode = code; versionName = ver
        buildConfigField("boolean", "PROOF", "false")
    }
    signingConfigs { if (key.isNotEmpty()) create("release") { storeFile = File(keyFile.parentFile, key.getProperty("file")); storePassword = key.getProperty("password"); keyAlias = key.getProperty("alias"); keyPassword = key.getProperty("password") } }
    buildTypes {
        release { isMinifyEnabled = true; isShrinkResources = true; proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "rules.pro"); signingConfig = signingConfigs.findByName("release") }
        // the release as it is, for the tests: its page can be looked into and it takes a picture of a QR code in place of the camera
        create("proof") { initWith(getByName("release")); signingConfig = signingConfigs.getByName("debug"); buildConfigField("boolean", "PROOF", "true"); matchingFallbacks += "release" }
    }
    buildFeatures { buildConfig = true }
    // the page itself has one source: native/core/phone, the same files the PC gives to browsers
    sourceSets["main"].assets.srcDirs("src/main/assets", "../../native/core/phone")
    androidResources { ignoreAssetsPattern = "!mask-*:!icon-*:!manifest.json"; localeFilters += listOf("en", "fa") }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    packaging { resources.excludes += listOf("META-INF/*.version", "META-INF/*.kotlin_module", "kotlin/**", "DebugProbesKt.bin", "META-INF/com/android/build/gradle/*") }
    dependenciesInfo { includeInApk = false; includeInBundle = false }
    lint { checkReleaseBuilds = false }
}
kotlin { jvmToolchain(17) }

dependencies {
    val camera = "1.4.2"
    implementation("androidx.activity:activity:1.10.1")
    implementation("androidx.camera:camera-core:$camera")
    implementation("androidx.camera:camera-camera2:$camera")
    implementation("androidx.camera:camera-lifecycle:$camera")
    implementation("androidx.camera:camera-view:$camera")
    implementation("com.google.zxing:core:3.5.3")
}
