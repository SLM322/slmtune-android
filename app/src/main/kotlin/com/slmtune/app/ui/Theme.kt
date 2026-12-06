package com.slmtune.app.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

enum class SlmAppearance(val id: String, val title: String) {
    Violet("violet", "Фиолетовая"),
    Dark("dark", "Тёмная"),
    Light("light", "Светлая");

    companion object {
        fun fromId(id: String) = entries.firstOrNull { it.id == id } ?: Violet
    }
}

private data class Palette(
    val ink: Color,
    val card: Color,
    val card2: Color,
    val line: Color,
    val tint: Color,
    val accent: Color,
    val accent2: Color,
    val text: Color,
    val text2: Color,
    val text3: Color,
    val ok: Color,
    val okbg: Color,
    val warn: Color,
    val err: Color,
)

private val dark = Palette(
    ink = Color(0xFF0B0B0D),
    card = Color(0xFF151518),
    card2 = Color(0xFF1C1C21),
    line = Color(0xFF403343),
    tint = Color(0xFF301C35),
    accent = Color(0xFFC43ACF),
    accent2 = Color(0xFFF093EF),
    text = Color(0xFFF8F1FA),
    text2 = Color(0xFFC3B5C8),
    text3 = Color(0xFFA28FA8),
    ok = Color(0xFF34D399),
    okbg = Color(0xFF1E3A34),
    warn = Color(0xFFF5B83D),
    err = Color(0xFFFF879F),
)

private val violet = Palette(
    ink = Color(0xFF1C0C26),
    card = Color(0xFF281338),
    card2 = Color(0xFF36194A),
    line = Color(0xFF78418F),
    tint = Color(0xFF56206D),
    accent = Color(0xFFC918DE),
    accent2 = Color(0xFFFFABFF),
    text = Color(0xFFFFF4FF),
    text2 = Color(0xFFDBC2E7),
    text3 = Color(0xFFC4A5D2),
    ok = Color(0xFF52E2AE),
    okbg = Color(0xFF163D39),
    warn = Color(0xFFFFD178),
    err = Color(0xFFFFA5BA),
)

private val light = Palette(
    ink = Color(0xFFF7F1FA),
    card = Color(0xFFFFFBFF),
    card2 = Color(0xFFF1E5F6),
    line = Color(0xFFDCC4E4),
    tint = Color(0xFFEFD8F5),
    accent = Color(0xFF9D087D),
    accent2 = Color(0xFF97027A),
    text = Color(0xFF251630),
    text2 = Color(0xFF594261),
    text3 = Color(0xFF6E5577),
    ok = Color(0xFF096A49),
    okbg = Color(0xFFD9F3E7),
    warn = Color(0xFF875400),
    err = Color(0xFFAC2346),
)

private val LocalPalette = staticCompositionLocalOf { violet }

object Slm {
    val Ink: Color
        @Composable get() = LocalPalette.current.ink
    val Card: Color
        @Composable get() = LocalPalette.current.card
    val Card2: Color
        @Composable get() = LocalPalette.current.card2
    val Line: Color
        @Composable get() = LocalPalette.current.line
    val Tint: Color
        @Composable get() = LocalPalette.current.tint
    val Accent: Color
        @Composable get() = LocalPalette.current.accent
    val Accent2: Color
        @Composable get() = LocalPalette.current.accent2
    val Text: Color
        @Composable get() = LocalPalette.current.text
    val Text2: Color
        @Composable get() = LocalPalette.current.text2
    val Text3: Color
        @Composable get() = LocalPalette.current.text3
    val Ok: Color
        @Composable get() = LocalPalette.current.ok
    val OkBg: Color
        @Composable get() = LocalPalette.current.okbg
    val Warn: Color
        @Composable get() = LocalPalette.current.warn
    val Err: Color
        @Composable get() = LocalPalette.current.err
}

@Composable
fun SlmTheme(appearance: SlmAppearance = SlmAppearance.Violet, content: @Composable () -> Unit) {
    val palette = when (appearance) {
        SlmAppearance.Violet -> violet
        SlmAppearance.Dark -> dark
        SlmAppearance.Light -> light
    }
    val base = if (appearance == SlmAppearance.Light) lightColorScheme() else darkColorScheme()
    val scheme = base.copy(
        primary = palette.accent, onPrimary = Color.White, secondary = palette.accent2,
        background = palette.ink, onBackground = palette.text, surface = palette.card, onSurface = palette.text,
        surfaceVariant = palette.card2, onSurfaceVariant = palette.text2, outline = palette.line,
        surfaceContainer = palette.card, surfaceContainerHigh = palette.card2, surfaceContainerLow = palette.ink,
        primaryContainer = palette.tint, onPrimaryContainer = palette.text, error = palette.err,
    )
    CompositionLocalProvider(LocalPalette provides palette) {
        MaterialTheme(colorScheme = scheme, content = content)
    }
}

@Composable
fun SectionTitle(text: String, modifier: Modifier = Modifier) {
    Text(
        text, modifier.padding(start = 4.dp, top = 18.dp, bottom = 8.dp),
        fontSize = 13.sp, fontWeight = FontWeight.SemiBold, color = Slm.Text2,
    )
}

@Composable
fun SlmCard(modifier: Modifier = Modifier, content: @Composable () -> Unit) {
    val shape = RoundedCornerShape(14.dp)
    Column(modifier.fillMaxWidth().background(Slm.Card, shape).border(1.dp, Slm.Line, shape).padding(14.dp)) {
        content()
    }
}

@Composable
fun Hint(text: String, modifier: Modifier = Modifier) {
    Text(text, modifier, fontSize = 12.sp, color = Slm.Text3, lineHeight = 16.sp)
}