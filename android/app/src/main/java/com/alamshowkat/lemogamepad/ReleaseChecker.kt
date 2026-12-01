package com.alamshowkat.lemogamepad

import java.net.HttpURLConnection
import java.net.URL
import org.json.JSONObject

/**
 * Best-effort GitHub release check for the Android app.
 *
 * It runs on a background thread, never installs anything, and deliberately
 * treats every network/parsing failure as "no update" so pairing and playing
 * keep working offline. Release notes are read from the GitHub release body so
 * a new version only needs a new release, not a new hardcoded string in the app.
 */
internal object ReleaseChecker {

    internal data class Release(
        val tag: String,
        val version: String,
        val name: String,
        val url: String,
        val notes: String,
    )

    private data class ReleaseInfo(
        val tag: String,
        val name: String,
        val body: String,
    )

    private const val API_URL =
        "https://api.github.com/repos/Alamshowkatdar/lemoGamePad-ultimate/releases/latest"
    private const val TAG_API_URL =
        "https://api.github.com/repos/Alamshowkatdar/lemoGamePad-ultimate/releases/tags"
    private const val RELEASES_URL =
        "https://github.com/Alamshowkatdar/lemoGamePad-ultimate/releases"
    private const val TIMEOUT_MS = 6_000

    private val tagPattern = Regex("^[A-Za-z0-9._-]+$")
    private val numberPattern = Regex("\\d+")
    private val bulletPattern = Regex("^[-*]\\s+")
    private val cache = HashMap<String, ReleaseInfo>()

    private fun numbers(value: String): List<Int> {
        val found = numberPattern.findAll(value).map { it.value.toInt() }.toList()
        return found.ifEmpty { listOf(0) }
    }

    /** True when [latest] is a newer release than [current]. */
    fun isNewer(latest: String, current: String): Boolean {
        val a = numbers(latest)
        val b = numbers(current)
        for (index in 0 until maxOf(a.size, b.size)) {
            val left = a.getOrElse(index) { 0 }
            val right = b.getOrElse(index) { 0 }
            if (left != right) return left > right
        }
        return false
    }

    private fun parse(body: String): ReleaseInfo? {
        val json = JSONObject(body)
        val tag = json.optString("tag_name", "").trim()
        if (tag.isEmpty() || !tagPattern.matches(tag)) return null
        return ReleaseInfo(
            tag = tag,
            name = json.optString("name", "").trim().ifEmpty { "v${tag.removePrefix("v")}" },
            body = json.opt("body") as? String ?: "",
        )
    }

    /** Fetch one GitHub release once per process; failures stay silent. */
    @Synchronized
    private fun fetch(key: String, url: String): ReleaseInfo? {
        cache[key]?.let { return it }
        val connection = URL(url).openConnection() as HttpURLConnection
        return try {
            connection.connectTimeout = TIMEOUT_MS
            connection.readTimeout = TIMEOUT_MS
            connection.setRequestProperty("Accept", "application/vnd.github+json")
            connection.setRequestProperty("User-Agent", "lemoGamePad-android")
            connection.instanceFollowRedirects = true
            connection.useCaches = false
            if (connection.responseCode != HttpURLConnection.HTTP_OK) return null

            val text = connection.inputStream.use { stream ->
                stream.bufferedReader().use { it.readText() }
            }
            val info = parse(text) ?: return null
            cache[key] = info
            cache[info.tag] = info
            info
        } catch (_: Exception) {
            null
        } finally {
            connection.disconnect()
        }
    }

    @Synchronized
    private fun latestRelease(): ReleaseInfo? = cache["latest"] ?: fetch("latest", API_URL)

    /** Fetch a release by version. Tags may be plain (2.2.12) or prefixed (v1.7.0). */
    @Synchronized
    private fun releaseForVersion(version: String): ReleaseInfo? {
        val plain = version.trim().removePrefix("v")
        if (plain.isEmpty()) return null
        cache[plain]?.let { return it }
        val prefixed = "v$plain"
        cache[prefixed]?.let { return it }
        return fetch(plain, "$TAG_API_URL/$plain") ?: fetch(prefixed, "$TAG_API_URL/$prefixed")
    }

    /** Turn a GitHub Markdown body into a short plain-text dialog message. */
    private fun formatNotes(body: String): String {
        val lines = ArrayList<String>()
        var inCode = false
        for (raw in body.lineSequence()) {
            val line = raw.trim()
            if (line.startsWith("```")) {
                inCode = !inCode
                continue
            }
            if (inCode || line.isEmpty() || line.startsWith("#") || line == "---") continue
            val clean = bulletPattern.replace(line, "").replace("**", "").replace("`", "").trim()
            if (clean.length > 2) lines.add(clean)
        }
        val selected = lines.take(5)
        if (selected.isEmpty()) return ""
        val text = selected.joinToString("\n") { "• ${it.take(140)}" }
        return if (text.length > 650) text.take(647) + "..." else text
    }

    /** Fetch the latest published release, returning null unless it is newer. */
    fun latest(current: String): Release? {
        val info = latestRelease() ?: return null
        if (!isNewer(info.tag, current)) return null
        val version = info.tag.removePrefix("v")
        return Release(
            tag = info.tag,
            version = version,
            name = info.name,
            url = "$RELEASES_URL/tag/${info.tag}",
            notes = formatNotes(info.body),
        )
    }

    /** Release-body notes for the installed version, used by the What's New card. */
    fun notesFor(currentVersion: String): String {
        val info = releaseForVersion(currentVersion) ?: return ""
        return formatNotes(info.body)
    }
}
