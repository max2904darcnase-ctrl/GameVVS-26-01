plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.chaquo.python")
}
android {
    namespace = "ru.gamevvs.runelands"
    compileSdk = 35
    defaultConfig {
        applicationId = "ru.gamevvs.runelands"
        minSdk = 24
        targetSdk = 35
        versionCode = 2
        versionName = "1.1"
        ndk { abiFilters += listOf("arm64-v8a", "x86_64") }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}
chaquopy {
    defaultConfig {
        version = "3.11"
        // Нет pip-зависимостей. Компиляцию pyc выполнит Python на телефоне.
        pyc { src = false }
    }
    sourceSets {
        getByName("main") {
            srcDir("../../ProjectMAZE")
            include("*.py")
            exclude("db.py", "main.py", "login_window.py", "world.py", "boss.py", "player.py")
        }
    }
}

// Gradle собирает ресурсы Android из тех же изображений, что читает Pygame.
abstract class RuneArtTask : DefaultTask() {
    @get:InputDirectory
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val gameAssets: DirectoryProperty

    @get:OutputDirectory
    abstract val outputDirectory: DirectoryProperty

    @TaskAction
    fun copyImages() {
        val drawables = outputDirectory.dir("drawable-nodpi").get().asFile
        drawables.mkdirs()
        val images = mapOf(
            "Руна Хагалаз.png" to "hagalaz.png",
            "Руна Иса.png" to "isa.png",
            "Руна Турисаз.png" to "thurisaz.png",
            "Руна Тейваз.png" to "teivaz.png",
            "Руна Уруз.png" to "uruz.png",
            "Руна Ансуз.png" to "ansuz.png",
            "player.png" to "hero.png",
            "enemy_ram.png" to "enemy_ram.png",
            "enemy.png" to "enemy_imp.png",
            "enemy_bat.png" to "enemy_bat.png",
            "boss.png" to "boss.png",
            "floor.png" to "floor.png",
            "wall.png" to "wall.png"
        )
        for ((filename, resource) in images) {
            gameAssets.file(filename).get().asFile.copyTo(drawables.resolve(resource), overwrite = true)
        }
    }
}

androidComponents.onVariants { variant ->
    val art = tasks.register<RuneArtTask>("generate${variant.name.replaceFirstChar { it.uppercase() }}RuneArt") {
        gameAssets.set(layout.projectDirectory.dir("../../ProjectMAZE/assets"))
    }
    variant.sources.res?.addGeneratedSourceDirectory(art, RuneArtTask::outputDirectory)
}
