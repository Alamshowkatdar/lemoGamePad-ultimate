import java.util.Properties

plugins {
    id("com.android.application")
}

val keystoreFile = rootProject.file("keystore/vpad.jks")
val keystoreProps = Properties().apply {
    val f = rootProject.file("keystore/keystore.properties")
    if (f.exists()) f.inputStream().use { load(it) }
}

android {
    namespace = "com.alamshowkat.lemogamepad"
    compileSdk = 34
    // AGP 9.5.1 requires Build Tools 36+; pin it so CI and local builds agree.
    buildToolsVersion = "36.0.0"

    defaultConfig {
        applicationId = "com.alamshowkat.lemogamepad"
        minSdk = 24
        targetSdk = 34
        versionCode = 49
        versionName = "2.2.11"
    }

    signingConfigs {
        if (keystoreFile.exists()) {
            create("release") {
                storeFile = keystoreFile
                storePassword = keystoreProps.getProperty("storePassword")
                keyAlias = keystoreProps.getProperty("keyAlias")
                keyPassword = keystoreProps.getProperty("keyPassword")
            }
        }
    }

    buildTypes {
        getByName("release") {
            isMinifyEnabled = false
            isShrinkResources = false
            if (keystoreFile.exists()) {
                signingConfig = signingConfigs.getByName("release")
            }
        }
        getByName("debug") {
            applicationIdSuffix = ".debug"
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

dependencies {
    // Plain Android framework plus one pure-Java library: ZXing core decodes
    // QR codes for the pairing scanner. No AndroidX, no Play Services.
    implementation(files("libs/zxing-core-3.5.3.jar"))
}
